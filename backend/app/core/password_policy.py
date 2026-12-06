"""Password rules (NIST SP 800-63B-4): length over composition rules.

- at least 15 characters (single-factor passwords), at most 128
- every printable character and spaces allowed; no forced symbol/digit mix
- rejected if common/breached-style, a single repeated character, an obvious
  sequence, or built around the account's email or name
"""
from __future__ import annotations

MIN_LENGTH = 15
MAX_LENGTH = 128

_COMMON = {
    "password", "passw0rd", "123456", "12345678", "123456789", "1234567890", "qwerty", "qwertyuiop",
    "letmein", "welcome", "admin", "iloveyou", "monkey", "dragon", "football", "baseball", "sunshine",
    "princess", "abc123", "trustno1", "changeme", "directact", "direct act", "directact-ai", "secret",
    "password123", "passwordpassword", "qwerty123", "1q2w3e4r", "zaq12wsx", "asdfghjkl", "superman",
}
_SEQS = ("abcdefghijklmnopqrstuvwxyz", "0123456789", "qwertyuiopasdfghjklzxcvbnm")


def _core(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def password_problem(password: str, email: str = "", name: str = "") -> str | None:
    """Human-readable reason the password is not acceptable, or None."""
    if len(password) < MIN_LENGTH:
        return f"Use at least {MIN_LENGTH} characters. A few unrelated words make a strong, memorable password."
    if len(password) > MAX_LENGTH:
        return f"Use at most {MAX_LENGTH} characters."
    core = _core(password)
    if len(set(password)) <= 2:
        return "That password is too repetitive."
    for common in _COMMON:
        c = _core(common)
        if c and core and (core == c or core.strip("0123456789") == c or core == c * (len(core) // max(1, len(c)))):
            return "That password is too common. Choose something less predictable."
    for seq in _SEQS:
        if len(core) >= 8 and (core in seq * 3 or core in seq[::-1] * 3):
            return "That password is an easy-to-guess sequence."
    local = _core(email.split("@", 1)[0]) if email else ""
    if local and len(local) >= 4 and local in core and len(core) - len(local) < 8:
        return "Don't build your password around your email address."
    nm = _core(name)
    if nm and len(nm) >= 4 and nm in core and len(core) - len(nm) < 8:
        return "Don't build your password around your name."
    return None
