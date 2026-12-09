"""Usernames: a second way to log in besides the email."""

# A login string with "@" is an email, without it a username; so a username
# can't contain it (checked at registration).
EMAIL_MARK = "@"
# Generated usernames (none given at registration) come from the email's local
# part; if nothing usable is left, from this word.
GENERATED_USERNAME_PREFIX = "user"
