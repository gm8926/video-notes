"""Links that open a video at a given second."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def _on(host, *domains):
    return any(host == d or host.endswith("." + d) for d in domains)


def time_url(url, sec):
    """Return url with its start time set to sec, or "" when the site is not supported."""
    if not url:
        return ""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    query = parse_qsl(parts.query, keep_blank_values=True)
    if _on(host, "bilibili.com"):
        query = [(k, v) for k, v in query if k == "p"]  # keep the part number, drop tracking
    elif _on(host, "youtube.com", "youtu.be"):
        query = [(k, v) for k, v in query if k not in ("t", "start")]
    else:
        return ""
    query.append(("t", str(int(sec))))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
