from dataclasses import dataclass
import re
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class Source:
    """A source with an explicit provenance label; labels are not legal advice."""

    url: str
    kind: str
    provider: str
    verified: bool = False


LEGAL_SOURCE_KINDS = {"official_streaming", "public_domain", "authorized_third_party", "local_file"}
UNVERIFIED_SOURCE_KINDS = {"unverified", "reported_unauthorized"}


def classify_source(provider: str, url: str, *, local: bool = False) -> Source:
    if local:
        return Source(url, "local_file", provider, verified=True)
    if provider == "Internet Archive":
        return Source(url, "public_domain", provider, verified=True)
    if provider in {"YouTube", "Dailymotion"}:
        return Source(url, "authorized_third_party", provider, verified=False)
    return Source(url, "unverified", provider, verified=False)


def validate_source_url(url: str) -> bool:
    """Allow local paths and HTTP(S) URLs; reject executable or ambiguous schemes."""
    if not isinstance(url, str) or not url.strip() or any(ch in url for ch in ("\n", "\r", "\x00")):
        return False
    parsed = urlparse(url)
    windows_path = bool(re.match(r"^[A-Za-z]:[\\/].*", url))
    return parsed.scheme in {"http", "https", "file"} or windows_path or (not parsed.scheme and url.startswith(("/", "\\")))
