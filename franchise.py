"""Compatibility re-export for the original repository-root location.

The implementation lives in :mod:`animevault.franchise`; this shim keeps old
``import franchise`` call sites working while the package is the canonical
home.
"""

from animevault.franchise import (  # noqa: F401
    SERIES,
    URL,
    FranchiseRateLimitError,
    air_date,
    build_cards,
    fetch_chain,
    linked_ids,
    load_cache,
    make_card,
    resolve_anilist_id,
    resolve_mal_to_anilist,
    save_cache,
)

__all__ = [
    "SERIES",
    "URL",
    "FranchiseRateLimitError",
    "air_date",
    "build_cards",
    "fetch_chain",
    "linked_ids",
    "load_cache",
    "make_card",
    "resolve_anilist_id",
    "resolve_mal_to_anilist",
    "save_cache",
]