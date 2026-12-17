"""Smart number parser for extracting values from OCR."""

import re

_SUFFIX_MAP = {
    'K':1e3,  'M':1e6,  'B':1e9,  'T':1e12, 'Q':1e15,
    'Sx':1e21,'Sp':1e24,'Oc':1e27,'No':1e30,'Dc':1e33,
    'Ud':1e36,'Dd':1e39,'Td':1e42,'Qd':1e45,'Qnd':1e48,
    'Sxd':1e51,'Spd':1e54,'Ocd':1e57,'Nod':1e60,
    'Vg':1e63,'Uvg':1e66,'Dvg':1e69,'Tvg':1e72,'Qvg':1e75,
    'Qnvg':1e78,'Sxvg':1e81,'Spvg':1e84,'Ocvg':1e87,'Novg':1e90,
    'Tg':1e93,'Qtg':1e96,
    'aa':1e24,'ab':1e27,'ac':1e30,'ad':1e33,'ae':1e36,
    'af':1e39,'ag':1e42,'ah':1e45,'ai':1e48,'aj':1e51,
    'ak':1e54,'al':1e57,'am':1e60,
    'k':1e3,  'm':1e6,  'b':1e9,  't':1e12, 'q':1e15,
}

_SUFFIX_PARSE_ORDER   = sorted(_SUFFIX_MAP.keys(), key=len, reverse=True)
_SUFFIX_PATTERN       = '|'.join(re.escape(s) for s in _SUFFIX_PARSE_ORDER)
_SUFFIX_RE = re.compile(r'(-?[\d,.\s]+)\s*(' + _SUFFIX_PATTERN + r')(?:\b|$)')

_VALID_SUFFIX_CHARS = set(''.join(_SUFFIX_MAP.keys()))
_OCR_FIXES = {'O':'0','o':'0','l':'1','I':'1','|':'1','Z':'2'}

def parse_number(text: str, separator: str = 'auto'):
    """Extracts a valid math number from messy text, handling suffixes (M, B, etc)."""
    if not text: return None
    text = text.strip()
    
    # Common OCR glitch fixes
    text = re.sub(r'(\.\d{2})\s*8(?:\b|$)', r'\g<1>B', text, flags=re.IGNORECASE)
    text = ''.join(_OCR_FIXES.get(ch,ch) if ch not in _VALID_SUFFIX_CHARS else ch for ch in text)
    
    multiplier = 1.0
    m = _SUFFIX_RE.search(text)
    if m: 
        text = m.group(1).strip()
        multiplier = _SUFFIX_MAP.get(m.group(2), 1.0)
    else:
        simple = re.search(r'(-?[\d,.\s]+)([KMBTQkmbtq])(?:\b|$)', text)
        if simple:
            suffix = simple.group(2)
            text = simple.group(1).strip()
            multiplier = _SUFFIX_MAP.get(suffix, _SUFFIX_MAP.get(suffix.upper(), 1.0))
            
    if separator == 'auto':
        cc, pc = text.count(','), text.count('.')
        if cc > 1: text = text.replace(',', '')
        elif pc > 1: text = text.replace('.', '')
        elif cc == 1 and pc == 1:
            if text.rindex(',') > text.rindex('.'): text = text.replace('.', '').replace(',', '.')
            else: text = text.replace(',', '')
        elif cc == 1:
            parts = text.split(',')
            text = text.replace(',', '') if (len(parts) == 2 and len(parts[1]) == 3 and parts[1].isdigit()) else text.replace(',', '.')
            
    text = re.sub(r'\s+', '', text)
    match = re.search(r'-?\d+(?:\.\d+)?', text)
    if match:
        try: 
            return float(match.group()) * multiplier
        except ValueError: 
            pass
            
    return None
