#!/usr/bin/env python3
"""
ISO 6346 validator and rectifier.
Provides validate_and_rectify(container_number, iso_code) → result dict.

We implement a pragmatic validator:
- Normalizes obvious OCR confusions (O→0, I→1, B→8, S→5, Z→2, Q→0).
- Checks basic ISO code pattern: 4 letters (owner + category) + 7 digits.
- Computes and verifies the ISO 6346 checksum when pattern fits.

If invalid after normalization, returns valid=False and rectified=False with summary.
"""

from typing import Dict, Any, Tuple

_CHAR_MAP = {
    'O': '0',  # O → 0
    'Q': '0',  # Q → 0
    'I': '1',  # I → 1
    'L': '1',  # L → 1
    'Z': '2',  # Z → 2
    'S': '5',  # S → 5
    'B': '8',  # B → 8
    'G': '6',  # G → 6 
}

_LETTER_VALUES = {
    # ISO 6346 letter to number mapping (A=10, B=12, C=13, ...; skipping 11,22,33 etc by rule 2^n)
    'A': 10, 'B': 12, 'C': 13, 'D': 14, 'E': 15, 'F': 16, 'G': 17, 'H': 18,
    'I': 19, 'J': 20, 'K': 21, 'L': 23, 'M': 24, 'N': 25, 'O': 26, 'P': 27,
    'Q': 28, 'R': 29, 'S': 30, 'T': 31, 'U': 32, 'V': 34, 'W': 35, 'X': 36,
    'Y': 37, 'Z': 38,
}


def _normalize(s: str) -> Tuple[str, bool]:
    if not s:
        return "", False
    s = s.strip().upper().replace(" ", "")
    changed = False
    chars = []
    for ch in s:
        if ch in _CHAR_MAP:
            chars.append(_CHAR_MAP[ch])
            changed = True
        else:
            chars.append(ch)
    return "".join(chars), changed


def _compute_checksum(code_without_check: str) -> int:
    # code_without_check length expected 10 (owner 4 incl. category + serial 6)
    total = 0
    for idx, ch in enumerate(code_without_check):
        if ch.isdigit():
            val = int(ch)
        else:
            val = _LETTER_VALUES.get(ch, 0)
        weight = 2 ** idx
        total += val * weight
    return (total % 11) % 10


class ISO6346Validator:
    @staticmethod
    def validate_and_rectify(container_number: str, iso_code: str) -> Dict[str, Any]:
        raw = (iso_code or "").strip()
        norm, changed = _normalize(raw)

        result: Dict[str, Any] = {
            'input_iso': raw,
            'normalized_iso': norm,
            'rectified': False,
            'valid': False,
            'iso_code': norm or raw,
            'container_number': (container_number or '').strip(),
            'summary': '',
        }

        # Basic pattern: 4 alphanum (expected letters; allow category letter in 4th) + 7 digits
        import re
        if not norm:
            result['summary'] = 'empty ISO code'
            return result

        # Allow common formats without check digit (11 chars: 4 letters + 7 digits)
        # or with check digit (11 chars total where last is digit). Canonical is 11.
        if not re.match(r'^[A-Z]{3}[A-Z][0-9]{7}$', norm):
            result['summary'] = 'pattern mismatch after normalization'
            return result

        body = norm[:10]
        check_digit_char = norm[10]
        try:
            expected = _compute_checksum(body)
            actual = int(check_digit_char)
            if expected == actual:
                result['valid'] = True
                result['iso_code'] = norm
                result['rectified'] = changed
                result['summary'] = 'valid checksum' if not changed else 'valid after normalization'
                return result
            else:
                # Try minimal rectifications on numeric part (e.g., S→5 already applied); nothing else to try
                result['valid'] = False
                result['iso_code'] = norm
                result['rectified'] = changed
                result['summary'] = f'checksum mismatch (expected {expected}, got {actual})'
                return result
        except Exception:
            result['summary'] = 'checksum evaluation failed'
            return result