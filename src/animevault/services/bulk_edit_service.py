"""Model-backed bulk updates for selected library records."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from animevault.database import get_connection
from animevault.media_types import (
    MEDIA_ANIME,
    LITERATURE_CATEGORIES,
    normalize_category,
    status_labels,
)
from animevault.models.anime import VALID_STATUSES, Anime
from animevault.models.literature import Literature

logger = logging.getLogger(__name__)

MediaRecord = Anime | Literature


@dataclass(frozen=True)
class BulkEditFailure:
    record_key: str
    title: str
    reason: str


@dataclass
class BulkEditResult:
    updated: list[MediaRecord] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    failures: list[BulkEditFailure] = field(default_factory=list)
    duplicate_count: int = 0


def _record_key(record: Any) -> str:
    if isinstance(record, Anime):
        prefix = MEDIA_ANIME
    elif isinstance(record, Literature):
        prefix = normalize_category(record.category)
        if prefix not in LITERATURE_CATEGORIES:
            raise ValueError(f"Unsupported literature category: {record.category!r}")
    else:
        raise TypeError(f"Unsupported record type: {type(record).__name__}")

    if record.id is None:
        raise ValueError("Selected record has no database ID")
    return f"{prefix}:{record.id}"


def _load_record(reference: MediaRecord) -> MediaRecord | None:
    if reference.id is None:
        return None
    if isinstance(reference, Anime):
        return Anime.find_by_id(reference.id)
    if isinstance(reference, Literature):
        return Literature.find_by_id(reference.id)
    raise TypeError(f"Unsupported record type: {type(reference).__name__}")


def _apply_status(records: Iterable[MediaRecord], value: Any) -> BulkEditResult:
    if value not in VALID_STATUSES:
        raise ValueError(f"Unsupported status: {value!r}")

    result = BulkEditResult()
    seen: set[str] = set()
    for index, reference in enumerate(records):
        title = str(getattr(reference, "title", "") or f"Selected item {index + 1}")
        try:
            key = _record_key(reference)
            if key in seen:
                result.duplicate_count += 1
                continue
            seen.add(key)

            record = _load_record(reference)
            if record is None:
                raise LookupError("Record no longer exists")
            category = (
                MEDIA_ANIME
                if isinstance(record, Anime)
                else normalize_category(record.category)
            )
            if value not in status_labels(category):
                raise ValueError(
                    f"Status {value!r} is not valid for {category}"
                )
            title = record.title
            if record.status == value:
                result.unchanged.append(title)
                continue

            record.status = value
            with get_connection() as connection:
                try:
                    record.save(commit=False)
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
            result.updated.append(record)
        except Exception as exc:
            key = f"selected:{index + 1}"
            try:
                key = _record_key(reference)
            except (TypeError, ValueError):
                pass
            logger.exception("Bulk status update failed for %s", key)
            result.failures.append(
                BulkEditFailure(key, title, f"{type(exc).__name__}: {exc}")
            )
    return result


_PROPERTY_APPLIERS: dict[str, Callable[[Iterable[MediaRecord], Any], BulkEditResult]] = {
    "status": _apply_status,
}


def apply_bulk_edit(
    records: Iterable[MediaRecord],
    property_name: str,
    value: Any,
) -> BulkEditResult:
    """Apply one validated property update to records, continuing per-record failures."""
    applier = _PROPERTY_APPLIERS.get(property_name)
    if applier is None:
        raise ValueError(f"Unsupported bulk-edit property: {property_name!r}")
    return applier(records, value)
