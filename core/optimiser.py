"""Macro script optimiser — detects repeated patterns, noise, and suggests improvements."""

import copy
import math
import statistics
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from core.actions import (
    Action, MouseClickAction, MouseMoveAction, ScrollAction,
    KeyPressAction, TextAction, WaitAction, WindowFocusAction,
    FindImageAction, OCRAction, FindPixelAction, VariableAction,
    IfAction, EndIfAction, GotoAction, LabelAction,
    GroupAction, EndGroupAction, BeepAction, StringOperationAction,
    WaitKeyAction, CheckKeyStateAction
)


@dataclass
class Suggestion:
    """A single optimisation suggestion."""
    id: str                         # unique ID for selection
    category: str                   # "jitter", "noise", "waits", "duplicates", "timing", "loops"
    title: str                      # human-readable title
    description: str                # detailed explanation
    affected_rows: List[int] = field(default_factory=list)
    severity: str = "info"          # "info", "warning", "important"
    auto_fixable: bool = True       # can be applied locally?

    # Internal data for the apply step
    _fix_data: dict = field(default_factory=dict, repr=False)


@dataclass
class OptimiserReport:
    """Result of running the optimiser analysis."""
    suggestions: List[Suggestion] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    complexity_score: int = 0       # 0-100, high = "consider using AI"


def _action_signature(action: Action) -> str:
    """Create a comparable signature string for an action, ignoring timestamp."""
    d = action.to_dict()
    d.pop("timestamp", None)
    d.pop("enabled", None)
    d.pop("label", None)
    d.pop("comment", None)
    return str(sorted(d.items()))


def _rdp_simplify(points: List[Tuple[int, int, float]], epsilon: float) -> List[Tuple[int, int, float]]:
    """Ramer-Douglas-Peucker algorithm to simplify a mouse path.
    
    Reduces point count while preserving the overall shape.
    """
    if len(points) <= 2:
        return points

    # Find the point with the maximum distance from the line start->end
    start = points[0]
    end = points[-1]

    max_dist = 0.0
    max_idx = 0

    # Line vector
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    line_len_sq = dx * dx + dy * dy

    for i in range(1, len(points) - 1):
        px, py = points[i][0] - start[0], points[i][1] - start[1]
        if line_len_sq == 0:
            dist = math.sqrt(px * px + py * py)
        else:
            t = max(0, min(1, (px * dx + py * dy) / line_len_sq))
            proj_x = t * dx
            proj_y = t * dy
            dist = math.sqrt((px - proj_x) ** 2 + (py - proj_y) ** 2)

        if dist > max_dist:
            max_dist = dist
            max_idx = i

    if max_dist > epsilon:
        left = _rdp_simplify(points[:max_idx + 1], epsilon)
        right = _rdp_simplify(points[max_idx:], epsilon)
        return left[:-1] + right
    else:
        return [points[0], points[-1]]


class MacroOptimiser:
    """Analyses a macro action list and suggests optimisations."""

    def __init__(self, actions: List[Action]):
        self._original = actions
        self._actions = [a.clone() for a in actions]

    def analyse(self, coord_tolerance: int = 15) -> OptimiserReport:
        """Run all detectors and produce a report."""
        suggestions: List[Suggestion] = []
        
        suggestions.extend(self._detect_coordinate_jitter(coord_tolerance))
        suggestions.extend(self._detect_path_noise())
        suggestions.extend(self._detect_redundant_waits())
        suggestions.extend(self._detect_duplicate_actions())
        suggestions.extend(self._detect_timing_anomalies())
        suggestions.extend(self._detect_repeated_blocks())

        # Compute complexity score
        total = len(self._actions)
        unique_types = len(set(a.action_type for a in self._actions))
        has_logic = any(isinstance(a, (IfAction, GotoAction, VariableAction)) for a in self._actions)
        has_vision = any(isinstance(a, (FindImageAction, OCRAction, FindPixelAction)) for a in self._actions)

        complexity = min(100, int(
            (total / 5) +
            (unique_types * 5) +
            (30 if has_logic else 0) +
            (20 if has_vision else 0)
        ))

        stats = {
            "total_actions": total,
            "suggestion_count": len(suggestions),
            "auto_fixable": sum(1 for s in suggestions if s.auto_fixable),
            "unique_types": unique_types,
        }

        return OptimiserReport(
            suggestions=suggestions,
            stats=stats,
            complexity_score=complexity
        )

    def apply(self, report: OptimiserReport, selected_ids: List[str]) -> List[Action]:
        """Apply selected suggestions and return a new action list."""
        actions = [a.clone() for a in self._actions]
        selected = {s.id: s for s in report.suggestions if s.id in selected_ids}

        # Apply in a specific order to avoid index conflicts:
        # 1. Coordinate fixes (in-place modification)
        # 2. Path smoothing (in-place modification)
        # 3. Timing normalisation (in-place modification)
        # 4. Merges and removals (modify list length — apply in reverse order)
        # 5. Loop wrapping (adds new actions — apply last)

        # ── Phase 1: In-place modifications ──
        for sid, sug in selected.items():
            if sug.category == "jitter" and sug._fix_data:
                avg_x = sug._fix_data["avg_x"]
                avg_y = sug._fix_data["avg_y"]
                for row in sug.affected_rows:
                    if row < len(actions) and isinstance(actions[row], MouseClickAction):
                        actions[row].x = str(avg_x)
                        actions[row].y = str(avg_y)

            elif sug.category == "noise" and sug._fix_data:
                row = sug._fix_data["row"]
                epsilon = sug._fix_data["epsilon"]
                if row < len(actions) and isinstance(actions[row], MouseMoveAction):
                    smoothed = _rdp_simplify(actions[row].path, epsilon)
                    actions[row].path = smoothed

            elif sug.category == "timing" and sug._fix_data:
                median_gap = sug._fix_data["median_gap"]
                for row in sug.affected_rows:
                    if row > 0 and row < len(actions):
                        actions[row].timestamp = actions[row - 1].timestamp + median_gap

        # ── Phase 2: Removals (reverse order to preserve indices) ──
        rows_to_remove = set()
        for sid, sug in selected.items():
            if sug.category == "duplicates" and sug._fix_data:
                rows_to_remove.update(sug._fix_data.get("remove_rows", []))
            elif sug.category == "waits" and sug._fix_data:
                # Keep the first wait, remove the rest, set merged duration
                keep_row = sug._fix_data["keep_row"]
                merge_rows = sug._fix_data["merge_rows"]
                total_ms = sug._fix_data["total_ms"]
                if keep_row < len(actions) and isinstance(actions[keep_row], WaitAction):
                    actions[keep_row].duration_ms = str(total_ms)
                rows_to_remove.update(merge_rows)

        # Remove in reverse order
        for row in sorted(rows_to_remove, reverse=True):
            if row < len(actions):
                actions.pop(row)

        # ── Phase 3: Loop wrapping ──
        for sid, sug in selected.items():
            if sug.category == "loops" and sug._fix_data:
                block_start = sug._fix_data["block_start"]
                block_size = sug._fix_data["block_size"]
                repeat_count = sug._fix_data["repeat_count"]

                # After removals, indices may have shifted — recalculate
                # We need to find the block in the current action list
                # For safety, only apply if the block_start is still valid
                if block_start < len(actions):
                    # Remove the repeated copies (keep first occurrence)
                    total_to_remove = block_size * (repeat_count - 1)
                    remove_start = block_start + block_size
                    for _ in range(min(total_to_remove, len(actions) - remove_start)):
                        if remove_start < len(actions):
                            actions.pop(remove_start)

                    # Add loop control: counter variable + Label + Goto
                    import time as _time
                    counter_name = f"_loop_{block_start}"

                    # Insert: Set counter = 0 before the block
                    var_action = VariableAction(
                        timestamp=actions[block_start].timestamp - 0.001 if block_start < len(actions) else _time.time(),
                        variable_name=counter_name,
                        variable_value="0",
                        var_type="number",
                        operation="set"
                    )
                    actions.insert(block_start, var_action)

                    # Insert: Label at start of block (after counter init)
                    label_action = LabelAction(
                        timestamp=actions[block_start].timestamp,
                        label_name=f"loop_{block_start}"
                    )
                    actions.insert(block_start + 1, label_action)

                    # Insert: counter += 1 after the block
                    end_pos = block_start + 2 + block_size  # +2 for var+label
                    inc_action = VariableAction(
                        timestamp=_time.time(),
                        variable_name=counter_name,
                        variable_value="1",
                        var_type="number",
                        operation="add"
                    )
                    actions.insert(min(end_pos, len(actions)), inc_action)

                    # Insert: If counter < repeat_count -> Goto label
                    if_action = IfAction(
                        timestamp=_time.time(),
                        condition_type="variable_matches",
                        variable_name=counter_name,
                        match_type="less than",
                        expected_text=str(repeat_count)
                    )
                    actions.insert(min(end_pos + 1, len(actions)), if_action)

                    goto_action = GotoAction(
                        timestamp=_time.time(),
                        target_label=f"loop_{block_start}"
                    )
                    actions.insert(min(end_pos + 2, len(actions)), goto_action)

                    endif_action = EndIfAction(timestamp=_time.time())
                    actions.insert(min(end_pos + 3, len(actions)), endif_action)

        return actions

    # ── Detectors ──────────────────────────────────────────────────────────

    def _detect_coordinate_jitter(self, tolerance: int = 15) -> List[Suggestion]:
        """Find clusters of clicks targeting nearly the same position."""
        suggestions = []
        clicks = [(i, a) for i, a in enumerate(self._actions)
                  if isinstance(a, MouseClickAction) and a.x and a.y]

        if len(clicks) < 2:
            return suggestions

        # Group consecutive clicks that are within tolerance
        groups = []
        current_group = [clicks[0]]

        for j in range(1, len(clicks)):
            idx_prev, prev = current_group[-1]
            idx_curr, curr = clicks[j]
            try:
                dx = abs(int(float(prev.x)) - int(float(curr.x)))
                dy = abs(int(float(prev.y)) - int(float(curr.y)))
            except (ValueError, TypeError):
                # Variable references — skip
                current_group = [clicks[j]]
                continue

            if dx <= tolerance and dy <= tolerance and curr.button == prev.button:
                current_group.append(clicks[j])
            else:
                if len(current_group) >= 2:
                    groups.append(current_group)
                current_group = [clicks[j]]

        if len(current_group) >= 2:
            groups.append(current_group)

        for g_idx, group in enumerate(groups):
            rows = [idx for idx, _ in group]
            xs = [int(float(a.x)) for _, a in group]
            ys = [int(float(a.y)) for _, a in group]
            avg_x = int(statistics.mean(xs))
            avg_y = int(statistics.mean(ys))
            spread = max(max(xs) - min(xs), max(ys) - min(ys))

            suggestions.append(Suggestion(
                id=f"jitter_{g_idx}",
                category="jitter",
                title=f"Stabilise {len(group)} clicks (±{spread}px)",
                description=f"Steps {rows[0]+1}–{rows[-1]+1}: {len(group)} clicks near ({avg_x}, {avg_y}) "
                            f"with {spread}px spread. Replace all with exact ({avg_x}, {avg_y}).",
                affected_rows=rows,
                severity="warning" if spread > 10 else "info",
                _fix_data={"avg_x": avg_x, "avg_y": avg_y}
            ))

        return suggestions

    def _detect_path_noise(self, min_points: int = 20) -> List[Suggestion]:
        """Find mouse paths that have excessive points and can be simplified."""
        suggestions = []
        for i, action in enumerate(self._actions):
            if isinstance(action, MouseMoveAction) and action.path and len(action.path) >= min_points:
                original_count = len(action.path)
                # Try simplification with epsilon=3
                epsilon = 3.0
                simplified = _rdp_simplify(action.path, epsilon)
                new_count = len(simplified)
                reduction = int((1 - new_count / original_count) * 100)

                if reduction >= 20:
                    suggestions.append(Suggestion(
                        id=f"noise_{i}",
                        category="noise",
                        title=f"Smooth mouse path (step {i+1}, {original_count}→{new_count} pts)",
                        description=f"Step {i+1}: Mouse path has {original_count} points. "
                                    f"Can be simplified to {new_count} points ({reduction}% reduction) "
                                    f"while preserving shape.",
                        affected_rows=[i],
                        severity="info",
                        _fix_data={"row": i, "epsilon": epsilon}
                    ))
        return suggestions

    def _detect_redundant_waits(self) -> List[Suggestion]:
        """Find consecutive WaitActions that can be merged."""
        suggestions = []
        i = 0
        while i < len(self._actions):
            if isinstance(self._actions[i], WaitAction):
                group_start = i
                total_ms = 0
                merge_rows = []

                while i < len(self._actions) and isinstance(self._actions[i], WaitAction):
                    try:
                        total_ms += int(float(self._actions[i].duration_ms))
                    except (ValueError, TypeError):
                        break  # Variable-based duration — can't merge
                    i += 1

                count = i - group_start
                if count >= 2:
                    all_rows = list(range(group_start, i))
                    merge_rows = list(range(group_start + 1, i))

                    from core.actions import format_duration_ms
                    suggestions.append(Suggestion(
                        id=f"waits_{group_start}",
                        category="waits",
                        title=f"Merge {count} consecutive waits → 1 ({format_duration_ms(total_ms)})",
                        description=f"Steps {group_start+1}–{group_start+count}: {count} consecutive "
                                    f"Wait actions totalling {format_duration_ms(total_ms)}. Merge into one.",
                        affected_rows=all_rows,
                        severity="info",
                        _fix_data={"keep_row": group_start, "merge_rows": merge_rows, "total_ms": total_ms}
                    ))
            else:
                i += 1
        return suggestions

    def _detect_duplicate_actions(self) -> List[Suggestion]:
        """Find consecutive identical actions."""
        suggestions = []
        i = 0
        while i < len(self._actions):
            sig = _action_signature(self._actions[i])
            dup_start = i
            i += 1
            while i < len(self._actions) and _action_signature(self._actions[i]) == sig:
                i += 1

            count = i - dup_start
            if count >= 2:
                # Don't flag KeyPress tap/press sequences as duplicates (they might be intentional)
                action = self._actions[dup_start]
                if isinstance(action, KeyPressAction) and action.press_type == "tap":
                    # Repeated key taps might be intentional (e.g., pressing 'a' 5 times)
                    # Only flag if it's something unusual like > 3 repeats
                    if count <= 3:
                        continue

                remove_rows = list(range(dup_start + 1, dup_start + count))
                suggestions.append(Suggestion(
                    id=f"dup_{dup_start}",
                    category="duplicates",
                    title=f"Remove {count-1} duplicate action(s) at step {dup_start+1}",
                    description=f"Steps {dup_start+1}–{dup_start+count}: The same {action.action_type} "
                                f"action is repeated {count} times consecutively. Keep one, remove {count-1}.",
                    affected_rows=list(range(dup_start, dup_start + count)),
                    severity="warning" if count > 3 else "info",
                    _fix_data={"remove_rows": remove_rows}
                ))
        return suggestions

    def _detect_timing_anomalies(self) -> List[Suggestion]:
        """Find inter-action gaps that deviate significantly from the median."""
        if len(self._actions) < 4:
            return []

        gaps = []
        for i in range(1, len(self._actions)):
            gap = self._actions[i].timestamp - self._actions[i - 1].timestamp
            if 0 < gap < 3600:  # Ignore corrupted timestamps
                gaps.append((i, gap))

        if len(gaps) < 3:
            return []

        gap_values = [g for _, g in gaps]
        median_gap = statistics.median(gap_values)

        if median_gap <= 0:
            return []

        anomalies = []
        for row, gap in gaps:
            ratio = gap / median_gap
            if ratio > 3.0 or ratio < 0.3:
                anomalies.append(row)

        if not anomalies:
            return []

        return [Suggestion(
            id="timing_norm",
            category="timing",
            title=f"Normalise {len(anomalies)} timing anomalies",
            description=f"Median gap between actions is {median_gap*1000:.0f}ms. "
                        f"{len(anomalies)} gaps deviate by >3x. "
                        f"Normalise them to the median for consistent playback rhythm.",
            affected_rows=anomalies,
            severity="info",
            _fix_data={"median_gap": median_gap}
        )]

    def _detect_repeated_blocks(self, min_block: int = 3, max_block: int = 15,
                                  min_repeats: int = 2) -> List[Suggestion]:
        """Find repeated consecutive blocks of actions using signature hashing."""
        suggestions = []
        if len(self._actions) < min_block * min_repeats:
            return suggestions

        sigs = [_action_signature(a) for a in self._actions]
        found_ranges = set()  # Track covered indices to avoid overlapping suggestions

        for block_size in range(max_block, min_block - 1, -1):  # Prefer larger blocks
            i = 0
            while i <= len(sigs) - block_size * min_repeats:
                if i in found_ranges:
                    i += 1
                    continue

                block = tuple(sigs[i:i + block_size])
                repeat_count = 1
                j = i + block_size

                while j + block_size <= len(sigs):
                    next_block = tuple(sigs[j:j + block_size])
                    if next_block == block:
                        repeat_count += 1
                        j += block_size
                    else:
                        break

                if repeat_count >= min_repeats:
                    total_range = range(i, i + block_size * repeat_count)
                    if not any(r in found_ranges for r in total_range):
                        found_ranges.update(total_range)

                        suggestions.append(Suggestion(
                            id=f"loop_{i}_{block_size}",
                            category="loops",
                            title=f"Repeated block: steps {i+1}–{i+block_size} (×{repeat_count})",
                            description=f"A block of {block_size} actions starting at step {i+1} "
                                        f"is repeated {repeat_count} times consecutively. "
                                        f"Can be wrapped in a loop to reduce {block_size * repeat_count} "
                                        f"actions down to {block_size + 6}.",
                            affected_rows=list(total_range),
                            severity="important" if repeat_count >= 3 else "warning",
                            auto_fixable=True,
                            _fix_data={
                                "block_start": i,
                                "block_size": block_size,
                                "repeat_count": repeat_count
                            }
                        ))
                i += 1

        return suggestions


def build_ai_prompt(actions: List[Action], system_prompt: bool = True) -> str:
    """Build a clipboard-ready prompt for an AI to optimise the macro.
    
    Returns a string containing the action JSON and instructions.
    """
    import json

    actions_data = [a.to_dict() for a in actions]

    parts = []
    if system_prompt:
        parts.append("""=== MACRO OPTIMISER — AI ASSISTANT ===
You are analysing a macro automation script. The data below is a JSON array of action objects.

AVAILABLE ACTION TYPES AND THEIR FIELDS:
- mouse_click: x, y (str), button (left/right/middle), click_type (single/double/triple)
- mouse_move: path (list of [x,y,offset] tuples), duration (str), x/y (str, overrides path)
- mouse_scroll: x, y (int), dx, dy (str)
- key_press: key (str), press_type (press/release/tap)
- text_output: text (str), typing_mode (instant/key_by_key)
- wait_time: duration_ms (str, milliseconds)
- window_focus: window_title, window_class
- find_image: template_b64, threshold, target_variable, out_x_var, out_y_var
- ocr: scan_mode, target_variable, target_text
- find_pixel: target_color (#HEX), tolerance, target_variable
- variable_set: variable_name, variable_value, var_type (text/number/boolean), operation (set/add/subtract/multiply/divide), is_expression (bool)
- string_operation: source_text, operation (regex_extract/replace/split/trim/upper/lower/extract_number), pattern, replace_with, target_variable
- if_condition: condition_type, variable_name, match_type, expected_text  (must be followed by end_if)
- end_if: (closes an if_condition block)
- goto: target_label (jumps to a label)
- label: label_name (anchor point for goto)
- group_start: group_name (visual grouping, paired with group_end)
- group_end: (closes a group_start)
- beep: frequency, duration_ms
- wait_hotkey: wait_mode (any/specific), target_key, timeout_ms
- check_key_state: target_key, out_state_var

All actions have: action_type, timestamp (float), enabled (bool), label (str), comment (str)

YOUR TASK:
1. Analyse the macro for patterns, redundancy, noise, and inefficiency
2. Suggest optimisations: stabilise jittery coordinates, remove duplicates, merge waits, add loops for repeated blocks, smooth mouse paths
3. Return ONLY a JSON array of the optimised actions (same schema as input)
4. Preserve the action_type and all required fields exactly
5. Wrap your JSON output in ```json code fences

=== MACRO DATA ===
""")

    parts.append(json.dumps(actions_data, indent=2, ensure_ascii=False))
    return "\n".join(parts)


def parse_ai_response(text: str) -> Optional[List[Action]]:
    """Parse an AI response containing a JSON action array.
    
    Looks for JSON inside ```json fences or raw JSON arrays.
    Returns a list of Action objects, or None on failure.
    """
    import json
    import re

    # Try to find JSON in code fences
    match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if match:
        json_str = match.group(1).strip()
    else:
        # Try to find a raw JSON array
        match = re.search(r'\[.*\]', text, re.DOTALL)
        if match:
            json_str = match.group(0).strip()
        else:
            return None

    try:
        data = json.loads(json_str)
        if not isinstance(data, list):
            return None
        return [Action.from_dict(item) for item in data]
    except (json.JSONDecodeError, Exception):
        return None
