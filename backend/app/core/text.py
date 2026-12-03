"""Input normalisation shared by sign-up, sign-in and the seed settings."""

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 64


def remove_spaces(value):
    """Drop every whitespace character (ends and middle). Non-strings pass through for validation."""
    return "".join(value.split()) if isinstance(value, str) else value
