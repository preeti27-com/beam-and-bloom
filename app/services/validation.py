"""Input checks shared by every form. Each returns the cleaned value or raises."""
import re


class CafeError(Exception):
    """A problem worth showing to the user in plain words."""


def name(text):
    text = " ".join(str(text).split())
    if len(text) < 2 or len(text) > 60 or not any(c.isalpha() for c in text):
        raise CafeError("Please enter a name between 2 and 60 letters.")
    return text


def phone(text):
    digits = re.sub(r"[\s\-().]", "", str(text))
    if not re.fullmatch(r"\+?\d{10,14}", digits):
        raise CafeError("Please enter a valid phone number with at least 10 digits.")
    return digits


def email(text):
    text = str(text).strip()
    if text and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", text):
        raise CafeError("That email address doesn't look right. You can also leave it empty.")
    return text


def password(text):
    if len(str(text)) < 8:
        raise CafeError("Use a password with at least 8 characters.")
    return str(text)


def whole_number(text, label, low, high):
    try:
        number = int(str(text).strip())
    except ValueError:
        raise CafeError(f"{label} must be a whole number.") from None
    if not low <= number <= high:
        raise CafeError(f"{label} must be between {low} and {high}.")
    return number


def clock(text, label):
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", str(text).strip())
    if not match or int(match[1]) > 23 or int(match[2]) > 59:
        raise CafeError(f"{label} must look like 16:30.")
    return f"{int(match[1]):02d}:{match[2]}"
