"""Keep private links out of reports, finding ids, the dashboard and the model's context."""

import re

SECRET_PARAMS = ("k", "key", "token", "secret", "auth", "signature", "password", "code")
SECRET_QUERY = re.compile(rf"([?&;](?:{'|'.join(SECRET_PARAMS)})=)[^&#\s'\"<>]+", re.IGNORECASE)
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
# A path segment of 20 or more letters and digits, with at least one of each.
TOKEN = re.compile(r"(?<=/)(?=[a-z]*\d)(?=\d*[a-z])[a-z0-9]{20,}(?=[/?#\s'\"<>]|$)", re.I)


def _shorten(match: re.Match) -> str:
    value = match.group(0)
    return f"{value[:4]}...{value[-4:]}"


def sanitize_url(url: str) -> str:
    """Mask secret query values as *** and shorten UUIDs and long tokens in the path to their
    first and last 4 characters. Also works on text with links in it."""
    url = SECRET_QUERY.sub(r"\1***", url)
    url = UUID.sub(_shorten, url)
    return TOKEN.sub(_shorten, url)
