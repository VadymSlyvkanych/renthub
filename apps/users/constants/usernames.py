"""Usernames: a second way to log in besides the email."""

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 30
# Stored lowercase. Starts with a letter; letters, digits, "_", "." and "-".
# No "@": a login string with "@" is always an email, without it a username.
USERNAME_REGEX = rf"^[a-z][a-z0-9_.-]{{{USERNAME_MIN_LENGTH - 1},{USERNAME_MAX_LENGTH - 1}}}$"
USERNAME_HELP = (
    f"{USERNAME_MIN_LENGTH}-{USERNAME_MAX_LENGTH} characters: latin letters, digits, "
    '"_", "." or "-", starting with a letter.'
)
# Generated usernames (no username given at registration): from the email's
# local part; too short ones get this prefix.
GENERATED_USERNAME_PREFIX = "user"
