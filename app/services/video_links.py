"""Normalize supported social links before storing or embedding them."""
import re
from urllib.parse import urlsplit

from app.services.youtube import extract_youtube_video_id


def video_source(value: str) -> tuple[str, str] | None:
    """Return the video identifier and canonical URL, dropping share parameters."""
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme not in {"http", "https"} or parsed.username is not None:
            return None
        if parsed.netloc.lower() in {"instagram.com", "www.instagram.com", "m.instagram.com"}:
            match = re.fullmatch(r"/(?:[A-Za-z0-9_.]+/)?(reels?|p)/([A-Za-z0-9_-]{5,32})/?", parsed.path)
            if not match:
                return None
            kind, code = match.groups()
            kind = "p" if kind == "p" else "reel"
            return code, f"https://www.instagram.com/{kind}/{code}/"
        code = extract_youtube_video_id(value)
        if code:
            return code, f"https://www.youtube.com/watch?v={code}"
    except ValueError:
        return None
    return None
