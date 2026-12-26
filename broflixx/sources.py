from dataclasses import dataclass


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
