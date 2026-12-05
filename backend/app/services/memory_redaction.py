"""Redaction of sensitive values before anything is written to memory.

Never stored: payment card numbers, CVV/CVC codes, passwords/secrets, bearer
or JWT tokens, API keys, one-time codes. Redaction is conservative: when in
doubt, the value is masked.
"""
import re

_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
_LABELLED = re.compile(
    r"(?i)\b(password|passwd|pwd|passcode|pin|cvv2?|cvc2?|csc|security code|otp|one[- ]time (?:code|password)|"
    r"verification code|2fa code|api[_ -]?key|secret|access[_ -]?token|refresh[_ -]?token|auth[_ -]?token|session[_ -]?id|cookie)"
    r"(\s*(?:is|=|:)\s*)(\"[^\"]*\"|'[^']*'|\S+)"
)
_BARE_CODE = re.compile(r"(?i)\b(cvv2?|cvc2?|csc|pin|otp)\s+(\d{3,8})\b")
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9\-._~+/]+=*")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_KEYLIKE = re.compile(r"\b(?:sk|pk|rk|ghp|gho|xox[abp]|AIza)[-_A-Za-z0-9]{16,}\b")
_URL_SECRET = re.compile(r"(?i)([?&](?:token|access_token|code|key|sig|signature|password|session|auth)=)[^&#\s]+")


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if alt:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        alt = not alt
    return total % 10 == 0


def _mask_card(match: re.Match) -> str:
    raw = match.group(0)
    digits = re.sub(r"\D", "", raw)
    if 13 <= len(digits) <= 19 and _luhn_ok(digits):
        return f"[card ••••{digits[-4:]}]"
    return raw


def redact(text: str | None) -> str:
    if not text:
        return text or ""
    out = _CARD.sub(_mask_card, text)
    out = _LABELLED.sub(lambda m: f"{m.group(1)}{m.group(2)}[redacted]", out)
    out = _BARE_CODE.sub(lambda m: f"{m.group(1)} [redacted]", out)
    out = _BEARER.sub("Bearer [redacted]", out)
    out = _JWT.sub("[redacted token]", out)
    out = _KEYLIKE.sub("[redacted key]", out)
    out = _URL_SECRET.sub(lambda m: f"{m.group(1)}[redacted]", out)
    return out


def redact_obj(value):
    """Recursively redact strings inside JSON-like structures; drop keys that
    name secrets outright."""
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [redact_obj(v) for v in value]
    if isinstance(value, dict):
        clean = {}
        for k, v in value.items():
            if re.search(r"(?i)password|passwd|cvv|cvc|secret|token|cookie|api_?key", str(k)):
                clean[k] = "[redacted]"
            else:
                clean[k] = redact_obj(v)
        return clean
    return value
