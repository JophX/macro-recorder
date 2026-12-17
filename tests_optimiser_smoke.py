"""Smoke test for the Script Optimiser engine."""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, ".")

from core.actions import (
    MouseClickAction, MouseMoveAction, WaitAction, KeyPressAction
)
from core.optimiser import MacroOptimiser, build_ai_prompt, parse_ai_response
import time

print("=== OPTIMISER SMOKE TEST ===\n")

# Build a test macro with known patterns
actions = []
base_t = time.time()

# 1. Jittery clicks — 4 clicks near (500, 300) with ±8px spread
for i, (x, y) in enumerate([(498, 297), (503, 302), (500, 300), (505, 295)]):
    actions.append(MouseClickAction(timestamp=base_t + i * 0.5, x=str(x), y=str(y), button="left", click_type="single"))

# 2. Noisy mouse path — 30+ random-ish points
path = [(100 + i*3, 200 + (i%5)*2, i * 0.01) for i in range(40)]
actions.append(MouseMoveAction(timestamp=base_t + 3, path=path, duration="0.4"))

# 3. Consecutive waits
actions.append(WaitAction(timestamp=base_t + 4, duration_ms="500"))
actions.append(WaitAction(timestamp=base_t + 4.5, duration_ms="300"))
actions.append(WaitAction(timestamp=base_t + 4.8, duration_ms="200"))

# 4. Duplicate key presses  
for i in range(4):
    actions.append(KeyPressAction(timestamp=base_t + 5 + i*0.1, key="a", press_type="tap"))

# 5. Repeated block: same 3-action sequence twice
for rep in range(2):
    offset = 6 + rep * 1.5
    actions.append(MouseClickAction(timestamp=base_t + offset, x="100", y="200", button="left", click_type="single"))
    actions.append(WaitAction(timestamp=base_t + offset + 0.3, duration_ms="300"))
    actions.append(KeyPressAction(timestamp=base_t + offset + 0.6, key="enter", press_type="tap"))

print(f"Test macro: {len(actions)} actions\n")

# Run analysis
optimiser = MacroOptimiser(actions)
report = optimiser.analyse()

print(f"Suggestions found: {len(report.suggestions)}")
print(f"Complexity score: {report.complexity_score}/100")
print(f"Stats: {report.stats}\n")

for sug in report.suggestions:
    status = "AUTO" if sug.auto_fixable else "MANUAL"
    print(f"  [{sug.severity.upper():>9}] [{status}] {sug.title}")
    print(f"             {sug.description[:80]}...")
    print(f"             Rows: {sug.affected_rows}\n")

# Test apply
all_ids = [s.id for s in report.suggestions]
result = optimiser.apply(report, all_ids)
print(f"After optimisation: {len(actions)} -> {len(result)} actions")

# Test AI prompt builder
prompt = build_ai_prompt(actions)
print(f"\nAI prompt length: {len(prompt)} chars (first 200 chars shown):")
print(prompt[:200] + "...")

# Test AI response parser
fake_response = '```json\n[{"action_type": "mouse_click", "x": "500", "y": "300", "button": "left", "click_type": "single", "timestamp": 0}]\n```'
parsed = parse_ai_response(fake_response)
print(f"\nAI response parser test: parsed {len(parsed) if parsed else 0} actions")

print("\n=== ALL TESTS PASSED ===")