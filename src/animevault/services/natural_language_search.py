"""Deterministic, local natural-language search over existing library models."""

from __future__ import annotations

import calendar
import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Any, Iterable

from animevault.media_types import (
    CATEGORY_LABELS,
    LITERATURE_CATEGORIES,
    MEDIA_ANIME,
    MEDIA_CATEGORIES,
    normalize_category,
    status_labels,
)
from animevault.models.anime import Anime, VALID_STATUSES
from animevault.models.literature import Literature


_GENRE_ALIASES = {
    "action": "action",
    "adventure": "adventure",
    "comedy": "comedy",
    "drama": "drama",
    "fantasy": "fantasy",
    "horror": "horror",
    "mystery": "mystery",
    "romance": "romance",
    "sci fi": "sci-fi",
    "science fiction": "sci-fi",
    "supernatural": "supernatural",
    "thriller": "thriller",
    "slice of life": "slice of life",
    "psychological": "psychological",
    "historical": "historical",
    "isekai": "isekai",
}
_GENRE_PATTERN = re.compile(
    r"\b(" + "|".join(
        re.escape(value).replace(r"\ ", r"[\s-]+")
        for value in sorted(_GENRE_ALIASES, key=len, reverse=True)
    ) + r")\b",
    re.IGNORECASE,
)
_TEXT_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "into", "is", "it", "of", "on", "or", "that", "the", "this",
    "to", "was", "with",
}
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}


@dataclass(frozen=True)
class SearchCondition:
    field: str
    operator: str
    value: Any
    label: str


@dataclass
class NaturalSearchPlan:
    query: str
    conditions: list[SearchCondition] = field(default_factory=list)
    intent: str = "filter"
    sort_field: str | None = None
    sort_descending: bool = False
    reference_title: str | None = None
    weekend_hours: float | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def categories(self) -> tuple[str, ...]:
        for condition in self.conditions:
            if condition.field == "category" and condition.operator == "one_of":
                return tuple(condition.value)
        return MEDIA_CATEGORIES


@dataclass(frozen=True)
class SearchExplanation:
    score: float | None = None
    reasons: tuple[str, ...] = ()
    remaining_minutes: int | None = None
    runtime_estimated: bool = False


@dataclass
class NaturalSearchResults:
    items: list[Any] = field(default_factory=list)
    explanations: dict[str, SearchExplanation] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


_STATUS_ALIASES = {
    "plan_to_watch": ("plan to watch", "to watch", "to read", "watchlist", "planned"),
    "watching": ("currently watching", "watching", "currently reading", "reading"),
    "completed": ("completed", "finished"),
    "on_hold": ("on hold", "on-hold", "paused", "pause"),
    "dropped": ("abandoned", "dropped"),
}

_QUERY_CONTROL_WORDS = {
    "all", "everything", "library", "media", "entries", "titles", "show",
    "find", "search", "list", "give", "me", "what", "which", "are", "there",
    "have", "has", "can", "could", "would", "should", "will", "do", "did", "does",
    "i", "you", "we", "they", "my", "your", "our", "their", "its",
    "about", "featuring", "involving", "starring", "contains",
    "containing", "set", "where", "whose", "similar", "like", "status", "genre",
    "genres", "rating", "rated", "score", "episodes", "episode", "chapters",
    "chapter", "progress", "favorite", "favourite", "favorites", "favourites",
    "watch", "watchlist", "read", "watching", "reading", "completed", "finished", "unfinished",
    "dropped", "abandoned", "planned", "plan", "paused", "hold", "currently",
    "newest", "oldest", "recently", "added", "updated", "latest", "highest", "lowest",
    "top", "shortest", "longest", "short", "long", "weekend", "today", "yesterday",
    "week", "weeks", "month", "months", "year", "years", "day", "days", "within",
    "last", "this", "ago", "between", "from", "to", "and", "at", "least", "most",
    "than", "more", "less", "over", "under", "above", "below", "greater", "fewer",
    "equal", "equals", "not", "finished", "complete", "finish", "started", "began",
    "released", "aired", "published", "one", "single", "season", "anime", "animes",
    "show", "shows", "manga", "mangas", "manhwa", "manhwas", "manhua", "manhuas",
    "literature", "sci", "fi", "fiction",
}


def _stem_search_token(token: str) -> str:
    """Apply a small deterministic suffix normalization for local keyword search."""
    if len(token) > 6 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 5 and token.endswith("ing"):
        token = token[:-3]
        if len(token) > 2 and token[-1:] == token[-2:-1]:
            token = token[:-1]
    elif len(token) > 4 and token.endswith("ed"):
        token = token[:-2]
    elif len(token) > 4 and token.endswith("es"):
        token = token[:-2]
    elif len(token) > 3 and token.endswith("s"):
        token = token[:-1]
    return token


def _descriptive_terms(text: str) -> tuple[str, ...]:
    ignored = set(_TEXT_STOP_WORDS) | _QUERY_CONTROL_WORDS
    ignored.update(_tokens(" ".join(_GENRE_ALIASES)))
    ignored.update(
        _tokens(" ".join(alias for aliases in _STATUS_ALIASES.values() for alias in aliases))
    )
    return tuple(sorted({
        _stem_search_token(token)
        for token in re.findall(r"[a-z]+", _normalise_text(text))
        if token not in ignored and token not in _NUMBER_WORDS and len(token) > 2
    }))


def _normalise_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold().replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


def _month_shift(day: date, months: int) -> date:
    month_index = day.year * 12 + day.month - 1 + months
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _period_bounds(phrase: str, today: date) -> tuple[date, date] | None:
    tomorrow = today + timedelta(days=1)
    if phrase == "today":
        return today, tomorrow
    if phrase == "yesterday":
        return today - timedelta(days=1), today
    if phrase == "this week":
        start = today - timedelta(days=today.weekday())
        return start, tomorrow
    if phrase == "last week":
        end = today - timedelta(days=today.weekday())
        return end - timedelta(days=7), end
    if phrase == "this month":
        return today.replace(day=1), tomorrow
    if phrase == "last month":
        end = today.replace(day=1)
        return _month_shift(end, -1), end
    if phrase == "this year":
        return date(today.year, 1, 1), tomorrow
    if phrase == "last year":
        return date(today.year - 1, 1, 1), date(today.year, 1, 1)
    return None


def _relative_cutoff(now: datetime, amount: int, unit: str) -> date:
    today = now.date()
    if unit.startswith("day"):
        return today - timedelta(days=amount)
    if unit.startswith("week"):
        return today - timedelta(weeks=amount)
    if unit.startswith("month"):
        return _month_shift(today, -amount)
    return _month_shift(today, -12 * amount)


def _number_value(value: str) -> int:
    return int(value) if value.isdigit() else _NUMBER_WORDS[value]


def _extract_category(text: str, default_category: str) -> tuple[str, ...]:
    if re.search(r"\b(all media|everything|entire library)\b", text):
        return MEDIA_CATEGORIES
    if re.search(r"\bliterature\b", text):
        return tuple(sorted(LITERATURE_CATEGORIES))
    matches = []
    aliases = {
        "anime": MEDIA_ANIME,
        "animes": MEDIA_ANIME,
        "shows": MEDIA_ANIME,
        "manga": "manga",
        "mangas": "manga",
        "manhwa": "manhwa",
        "manhwas": "manhwa",
        "manhua": "manhua",
        "manhuas": "manhua",
    }
    for alias, category in aliases.items():
        if re.search(rf"\b{re.escape(alias)}\b", text):
            matches.append(category)
    return tuple(category for category in MEDIA_CATEGORIES if category in matches) or (
        normalize_category(default_category),
    )


def parse_natural_query(
    query: str,
    *,
    default_category: str = MEDIA_ANIME,
    now: datetime | None = None,
    weekend_hours: float | None = None,
) -> NaturalSearchPlan:
    """Parse supported English search phrases into a validated query plan."""
    plan = NaturalSearchPlan(query=query.strip(), weekend_hours=weekend_hours)
    text = _normalise_text(query)
    if not text:
        plan.errors.append("Enter a query to search your library.")
        return plan

    local_now = now or datetime.now().astimezone()
    category_values = _extract_category(text, default_category)
    explicit_category = bool(re.search(
        r"\b(?:anime|animes|shows|manga|mangas|manhwa|manhwas|manhua|manhuas|literature|all media|everything|entire library)\b",
        text,
    ))
    plan.conditions.append(SearchCondition("category", "one_of", category_values, "Media"))

    if re.search(r"\b(?:similar to|like)\b", text):
        match = re.search(r"\b(?:similar to|like)\s+(.+?)\s*[?.!]*$", text)
        if match:
            reference = match.group(1).strip(" .?!\"'")
            reference = re.split(
                r"\b(?:with|rated|status|genre|in my)\b", reference, maxsplit=1
            )[0].strip()
            if reference:
                plan.intent = "similarity"
                plan.reference_title = reference
                plan.conditions.append(
                    SearchCondition("similarity", "equals", reference, "Similar to")
                )
            else:
                plan.errors.append("Specify a library title to compare with.")

    negative_completed = re.search(
        r"\b(?:not finished|not completed|unfinished|haven't finished|have not finished)\b",
        text,
    )
    if negative_completed:
        plan.conditions.append(
            SearchCondition("status", "not_equals", "completed", "Status")
        )
    else:
        for status, aliases in _STATUS_ALIASES.items():
            if any(re.search(rf"\b{re.escape(alias)}\b", text) for alias in aliases):
                plan.conditions.append(
                    SearchCondition("status", "equals", status, "Status")
                )

    if re.search(r"\b(?:currently reading|to read|reading)\b", text):
        if explicit_category and not any(category in category_values for category in LITERATURE_CATEGORIES):
            plan.errors.append("Reading statuses cannot be combined with an Anime-only category.")
        elif not explicit_category:
            category_values = tuple(sorted(LITERATURE_CATEGORIES))
            plan.conditions[0] = SearchCondition("category", "one_of", category_values, "Media")
    if re.search(r"\b(?:currently watching|to watch|watching)\b", text):
        if explicit_category and any(category in category_values for category in LITERATURE_CATEGORIES):
            plan.errors.append("Watching statuses cannot be combined with a literature-only category.")
        elif not explicit_category:
            category_values = (MEDIA_ANIME,)
            plan.conditions[0] = SearchCondition("category", "one_of", category_values, "Media")
    if re.search(r"\bwatchlist\b", text) and not any(
        condition.field == "status" for condition in plan.conditions
    ):
        plan.conditions.append(
            SearchCondition("status", "equals", "plan_to_watch", "Status")
        )

    explicit_genre = re.search(
        r"\bgenres?\s*(?::|=|is|of)?\s*([a-z][a-z -]*?)"
        r"(?=\s+(?:with|rated|score|status|episodes?|chapters?|from|started|and\s+(?:rating|score))\b|$)",
        text,
    )
    found_genres: list[str] = []
    for match in _GENRE_PATTERN.finditer(text):
        alias = _normalise_text(match.group(0)).replace("-", " ")
        canonical = _GENRE_ALIASES.get(alias, alias)
        if canonical not in found_genres:
            found_genres.append(canonical)
    if explicit_genre:
        explicit_value = explicit_genre.group(1).strip(" -")
        explicit_normalised = _normalise_text(explicit_value).replace("-", " ")
        known = _GENRE_ALIASES.get(explicit_normalised)
        if known:
            found_genres = list(dict.fromkeys([*found_genres, known]))
        elif explicit_value and explicit_normalised not in found_genres:
            found_genres.append(explicit_normalised)
    for genre in found_genres:
        plan.conditions.append(
            SearchCondition("genres", "contains_any", (genre,), "Genre")
        )

    range_rating = re.search(
        r"\b(?:rating|rated|score)\s+(?:between|from)\s+"
        r"(\d+(?:\.\d+)?)\s+(?:and|to)\s+(\d+(?:\.\d+)?)",
        text,
    )
    rating_patterns = (
        r"\b(?:rating|score)\s*(?:(?:is|of)\s*)?"
        r"(at least|no less than|greater than or equal to|>=|"
        r"at most|no more than|less than or equal to|<=|"
        r"greater than|more than|above|over|less than|below|under|>|<|equal to|equals?)\s*"
        r"(\d+(?:\.\d+)?)",
        r"\brated\s+(at least|no less than|greater than or equal to|>=|"
        r"at most|no more than|less than or equal to|<=|"
        r"greater than|more than|above|over|less than|below|under|>|<)\s*"
        r"(\d+(?:\.\d+)?)",
    )
    if range_rating:
        low, high = map(float, range_rating.groups())
        if not (0 <= low <= high <= 10):
            plan.errors.append("Anime ratings must be between 0 and 10.")
        else:
            plan.conditions.append(
                SearchCondition("score", "between", (low, high), "Rating")
            )
    else:
        for pattern in rating_patterns:
            match = re.search(pattern, text)
            if not match:
                continue
            phrase, raw_value = match.groups()
            value = float(raw_value)
            operator_phrase = phrase.casefold()
            operator = {
                "at least": "greater_than_or_equal",
                "no less than": "greater_than_or_equal",
                "greater than or equal to": "greater_than_or_equal",
                ">=": "greater_than_or_equal",
                "at most": "less_than_or_equal",
                "no more than": "less_than_or_equal",
                "less than or equal to": "less_than_or_equal",
                "<=": "less_than_or_equal",
                "greater than": "greater_than",
                "more than": "greater_than",
                "above": "greater_than",
                "over": "greater_than",
                "less than": "less_than",
                "below": "less_than",
                "under": "less_than",
                ">": "greater_than",
                "<": "less_than",
                "equal to": "equals",
                "equals": "equals",
                "equal": "equals",
            }[operator_phrase]
            if not 0 <= value <= 10:
                plan.errors.append("Anime ratings must be between 0 and 10.")
            else:
                plan.conditions.append(SearchCondition("score", operator, value, "Rating"))
            break
    if re.search(r"\b(?:highest|top)\s*(?:-| )?rated\b", text):
        plan.sort_field, plan.sort_descending = "score", True
        plan.conditions.append(SearchCondition("score", "not_missing", True, "Rating"))
    elif re.search(r"\blowest\s*(?:-| )?rated\b", text):
        plan.sort_field, plan.sort_descending = "score", False
        plan.conditions.append(SearchCondition("score", "not_missing", True, "Rating"))
    elif any(condition.field == "score" for condition in plan.conditions):
        plan.sort_field, plan.sort_descending = "score", True

    count_match = re.search(
        r"\b(fewer than|less than|under|below|at most|no more than|"
        r"more than|over|greater than|at least|no less than|"
        r"greater than or equal to|less than or equal to|>=|<=|>|<)\s*"
        r"(\d+)\s*(episodes?|chapters?)\b",
        text,
    )
    if count_match:
        phrase, raw_count, unit = count_match.groups()
        operator = {
            "fewer than": "less_than",
            "less than": "less_than",
            "under": "less_than",
            "below": "less_than",
            "at most": "less_than_or_equal",
            "no more than": "less_than_or_equal",
            "more than": "greater_than",
            "over": "greater_than",
            "greater than": "greater_than",
            "at least": "greater_than_or_equal",
            "no less than": "greater_than_or_equal",
            "greater than or equal to": "greater_than_or_equal",
            "less than or equal to": "less_than_or_equal",
            ">=": "greater_than_or_equal",
            "<=": "less_than_or_equal",
            ">": "greater_than",
            "<": "less_than",
        }[phrase]
        field_name = "episodes" if unit.startswith("episode") else "chapters"
        plan.conditions.append(
            SearchCondition(field_name, operator, int(raw_count), "Episodes" if field_name == "episodes" else "Chapters")
        )
    elif re.search(r"\bshort\s+anime\b", text):
        plan.conditions.append(SearchCondition("episodes", "less_than", 13, "Episodes"))
        plan.warnings.append("“Short anime” uses the explicit heuristic of fewer than 13 episodes.")
    elif re.search(r"\bshort\s+manga\b", text):
        plan.conditions.append(SearchCondition("chapters", "less_than", 50, "Chapters"))
        plan.warnings.append("“Short manga” uses the explicit heuristic of fewer than 50 chapters.")
    elif re.search(r"\blong\s+anime\b", text):
        plan.conditions.append(SearchCondition("episodes", "greater_than_or_equal", 24, "Episodes"))
        plan.warnings.append("“Long anime” uses the explicit heuristic of at least 24 episodes.")
    elif re.search(r"\blong\s+manga\b", text):
        plan.conditions.append(SearchCondition("chapters", "greater_than", 100, "Chapters"))
        plan.warnings.append("“Long manga” uses the explicit heuristic of more than 100 chapters.")
    if re.search(r"\b(?:one|single)[ -]season\b", text):
        plan.errors.append("Season count is not stored in the library, so one-season queries cannot be verified.")

    remaining = re.search(
        r"\bremaining\s+(episodes?|chapters?)\s*"
        r"(under|below|less than|at most|more than|over|at least|>|<)?\s*(\d+)?",
        text,
    )
    if remaining:
        unit, phrase, raw_value = remaining.groups()
        field_name = "remaining_episodes" if unit.startswith("episode") else "remaining_chapters"
        if raw_value is None:
            operator, value = "greater_than", 0
        else:
            operator = {
                "under": "less_than", "below": "less_than", "less than": "less_than",
                "at most": "less_than_or_equal", "more than": "greater_than",
                "over": "greater_than", "at least": "greater_than_or_equal",
                ">": "greater_than", "<": "less_than",
            }.get(phrase or "", "less_than")
            value = int(raw_value)
        plan.conditions.append(SearchCondition(field_name, operator, value, "Remaining episodes" if "episodes" in field_name else "Remaining chapters"))

    if re.search(r"\b(?:unfinished|not finished|not completed|haven't finished|have not finished)\b", text):
        plan.conditions.extend((
            SearchCondition("progress_percent", "greater_than_or_equal", 0, "Progress"),
            SearchCondition("progress_percent", "less_than", 100, "Progress"),
        ))
    if re.search(r"\bpartially\s+(?:watched|read)\b", text):
        plan.conditions.extend((
            SearchCondition("progress_percent", "greater_than", 0, "Progress"),
            SearchCondition("progress_percent", "less_than", 100, "Progress"),
        ))
    progress_match = re.search(
        r"\bprogress\s+(above|over|greater than|below|under|less than|at least|at most)\s*(\d+(?:\.\d+)?)\s*%",
        text,
    )
    if progress_match:
        phrase, value = progress_match.groups()
        operator = {
            "above": "greater_than", "over": "greater_than", "greater than": "greater_than",
            "below": "less_than", "under": "less_than", "less than": "less_than",
            "at least": "greater_than_or_equal", "at most": "less_than_or_equal",
        }[phrase]
        numeric_value = float(value)
        if not 0 <= numeric_value <= 100:
            plan.errors.append("Progress percentages must be between 0 and 100.")
        else:
            plan.conditions.append(
                SearchCondition("progress_percent", operator, numeric_value, "Progress")
            )

    if re.search(r"\b(?:favorite|favourite)s?\b", text):
        plan.conditions.append(SearchCondition("favorite", "equals", True, "Favorite"))

    if re.search(r"\b(?:finish|complete)\s+(?:it\s+)?this\s+weekend\b|\bthis\s+weekend\b", text):
        plan.intent = "weekend"
        plan.sort_field = "remaining_minutes"
        plan.sort_descending = False
        if not explicit_category:
            category_values = (MEDIA_ANIME,)
            plan.conditions[0] = SearchCondition("category", "one_of", category_values, "Media")
        elif MEDIA_ANIME not in category_values:
            plan.errors.append("Weekend runtime estimates are available only for Anime.")
        plan.conditions.append(
            SearchCondition("status", "one_of", ("watching", "plan_to_watch"), "Status")
        )

    abandoned_period = re.search(
        r"\b(?:abandoned|dropped)\s+(?:more than|over|longer than)\s+"
        r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s+(days?|weeks?|months?|years?)\s+ago\b",
        text,
    )
    if abandoned_period:
        amount = _number_value(abandoned_period.group(1))
        cutoff = _relative_cutoff(local_now, amount, abandoned_period.group(2))
        plan.conditions.append(
            SearchCondition("status_changed_at", "before", cutoff.isoformat(), "Abandoned on")
        )
    elif re.search(r"\b(?:abandoned|dropped)\s+(?:this year|last year)\b", text):
        period = "this year" if "this year" in text else "last year"
        start, end = _period_bounds(period, local_now.date())
        plan.conditions.append(
            SearchCondition("status_changed_at", "between", (start.isoformat(), end.isoformat()), "Abandoned on")
        )

    _parse_date_constraints(plan, text, local_now)

    if re.search(r"\b(?:most recently updated|recently updated|latest updates)\b", text):
        plan.warnings.append(
            "A general edit timestamp is not stored; use start, progress, completion, or status-change dates instead."
        )
    if re.search(r"\bpopular(?:ity)?\b", text):
        plan.errors.append("Popularity data is not available in the local library.")

    _infer_sorting(plan, text)
    terms_source = text
    if plan.reference_title:
        terms_source = terms_source.replace(_normalise_text(plan.reference_title), " ")
    descriptive_terms = _descriptive_terms(terms_source)
    if descriptive_terms:
        plan.conditions.append(
            SearchCondition("text", "contains_any", descriptive_terms, "About")
        )
        if plan.sort_field is None:
            plan.sort_field, plan.sort_descending = "relevance", True
    _validate_plan(plan)
    return plan


def _parse_date_constraints(plan: NaturalSearchPlan, text: str, now: datetime) -> None:
    if re.search(r"\b(?:abandoned|dropped)\s+(?:more than|over|longer than|this year|last year)\b", text):
        return

    period = re.search(
        r"\b(today|yesterday|this week|last week|this month|last month|this year|last year)\b",
        text,
    )
    within_days = re.search(r"\b(?:within|in)\s+the\s+last\s+(\d+)\s+days?\b", text)
    older_than = re.search(
        r"\bmore than\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s+(days?|weeks?|months?|years?)\s+ago\b",
        text,
    )
    date_range = re.search(
        r"\bbetween\s+(\d{4}-\d{2}-\d{2})\s+and\s+(\d{4}-\d{2}-\d{2})\b",
        text,
    )
    if not any((period, within_days, older_than, date_range)):
        return

    if re.search(r"\b(?:started|began)\b", text):
        field_name, label = "first_progress_at", "Started"
    elif re.search(r"\b(?:completed|finished)\b", text):
        field_name, label = "completed_date", "Completion date"
    elif re.search(r"\b(?:aired|released|published)\b", text):
        field_name, label = "release_date", "Release date"
    else:
        field_name, label = "last_progress_at", "Last progress"

    try:
        if date_range:
            start = date.fromisoformat(date_range.group(1))
            end = date.fromisoformat(date_range.group(2))
            if start > end:
                plan.errors.append("The start date must be on or before the end date.")
                return
            value = (start.isoformat(), (end + timedelta(days=1)).isoformat())
        elif older_than:
            cutoff = _relative_cutoff(now, _number_value(older_than.group(1)), older_than.group(2))
            value = cutoff.isoformat()
            plan.conditions.append(SearchCondition(field_name, "before", value, label))
            return
        elif within_days:
            cutoff = now.date() - timedelta(days=int(within_days.group(1)))
            value = (cutoff.isoformat(), (now.date() + timedelta(days=1)).isoformat())
        else:
            value = tuple(
                boundary.isoformat()
                for boundary in _period_bounds(period.group(1), now.date())
            )
    except ValueError:
        plan.errors.append("Use valid ISO dates in YYYY-MM-DD format.")
        return

    plan.conditions.append(SearchCondition(field_name, "between", value, label))


def _infer_sorting(plan: NaturalSearchPlan, text: str) -> None:
    if plan.sort_field is not None:
        return
    if re.search(r"\b(?:most recently added|newest first|recently added)\b", text):
        plan.sort_field, plan.sort_descending = "added", True
        plan.warnings.append("Added dates are unavailable; database insertion order is used.")
    elif re.search(r"\b(?:oldest entries|oldest first)\b", text):
        plan.sort_field, plan.sort_descending = "added", False
        plan.warnings.append("Added dates are unavailable; database insertion order is used.")
    elif re.search(r"\b(?:shortest first|shortest titles|short anime|short manga)\b", text):
        plan.sort_field, plan.sort_descending = "total", False
    elif re.search(r"\b(?:longest first|long anime|long manga)\b", text):
        plan.sort_field, plan.sort_descending = "total", True


def _validate_plan(plan: NaturalSearchPlan) -> None:
    allowed_operators = {
        "equals", "not_equals", "greater_than", "greater_than_or_equal",
        "less_than", "less_than_or_equal", "contains", "contains_any",
        "contains_all", "before", "after", "within_last", "within_next",
        "between", "one_of", "not_missing",
    }
    supported_fields = {
        "category", "status", "genres", "tags", "text", "score", "episodes", "chapters",
        "remaining_episodes", "remaining_chapters", "progress_percent", "favorite",
        "status_changed_at", "first_progress_at", "last_progress_at",
        "completed_date", "release_date", "similarity",
    }
    for condition in plan.conditions:
        if condition.field not in supported_fields or condition.operator not in allowed_operators:
            plan.errors.append("The query contains an unsupported search condition.")
            break

    categories = plan.categories
    for condition in plan.conditions:
        if condition.field == "score" and not any(category == MEDIA_ANIME for category in categories):
            plan.errors.append("Ratings are available only for Anime records.")
            break
        if condition.field == "episodes" and not any(category == MEDIA_ANIME for category in categories):
            plan.errors.append("Episode counts apply only to Anime records.")
            break
        if condition.field == "chapters" and not any(category in LITERATURE_CATEGORIES for category in categories):
            plan.errors.append("Chapter counts apply only to Manga, Manhwa, and Manhua.")
            break

    statuses = [
        condition.value
        for condition in plan.conditions
        if condition.field == "status" and condition.operator == "equals"
    ]
    status_sets = [
        set(condition.value)
        for condition in plan.conditions
        if condition.field == "status" and condition.operator == "one_of"
    ]
    if len(set(statuses)) > 1 or any(
        status not in allowed
        for status in statuses
        for allowed in status_sets
    ):
        plan.errors.append("The query requests mutually exclusive statuses.")

    rating_ranges = [
        condition for condition in plan.conditions if condition.field == "score"
    ]
    lower = max(
        (float(condition.value) for condition in rating_ranges if condition.operator in {"greater_than", "greater_than_or_equal", "equals"}),
        default=None,
    )
    upper = min(
        (float(condition.value) for condition in rating_ranges if condition.operator in {"less_than", "less_than_or_equal", "equals"}),
        default=None,
    )
    for condition in rating_ranges:
        if condition.operator == "between":
            lower = max(lower if lower is not None else -float("inf"), float(condition.value[0]))
            upper = min(upper if upper is not None else float("inf"), float(condition.value[1]))
    if lower is not None and upper is not None and lower > upper:
        plan.errors.append("The rating conditions contradict each other.")


def _normalise_genre(value: str) -> str:
    normalised = _normalise_text(value).replace("-", " ")
    return _GENRE_ALIASES.get(normalised, normalised)


def _record_category(record: Any) -> str:
    return MEDIA_ANIME if isinstance(record, Anime) else normalize_category(
        getattr(record, "category", MEDIA_ANIME)
    )


def _record_total_and_progress(record: Any) -> tuple[int | None, int]:
    if isinstance(record, Anime):
        total = record.episodes
        progress = record.episodes_watched
    else:
        total = record.chapters
        progress = record.chapters_read
    return (total if isinstance(total, int) and total > 0 else None, max(0, int(progress or 0)))


def _parse_local_date(value: Any, now: datetime) -> date | None:
    if not value:
        return None
    try:
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, date):
            return value
        else:
            text = str(value).strip().replace("Z", "+00:00")
            try:
                parsed = datetime.fromisoformat(text)
            except ValueError:
                return date.fromisoformat(text[:10])
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=now.tzinfo)
        return parsed.astimezone(now.tzinfo).date()
    except (TypeError, ValueError, OverflowError):
        return None


def _field_value(record: Any, field_name: str, now: datetime) -> Any:
    if field_name == "text":
        fields = [
            getattr(record, name, "")
            for name in ("title", "title_en", "title_ja", "title_native", "synopsis")
        ]
        fields.extend(
            getattr(record, name, []) or []
            for name in ("synonyms", "genres", "tags", "studios", "authors", "artists")
        )
        text = " ".join(
            str(value)
            for group in fields
            for value in (group if isinstance(group, (list, tuple, set)) else [group])
        )
        return {
            _stem_search_token(token)
            for token in re.findall(r"[a-z]+", _normalise_text(text))
            if len(token) > 2
        }
    if field_name == "category":
        return _record_category(record)
    if field_name == "status":
        return getattr(record, "status", None)
    if field_name == "score":
        if not isinstance(record, Anime):
            return None
        score = record.score
        return float(score) if isinstance(score, (int, float)) and not isinstance(score, bool) else None
    if field_name == "episodes":
        return record.episodes if isinstance(record, Anime) and record.episodes > 0 else None
    if field_name == "chapters":
        return record.chapters if isinstance(record, Literature) and record.chapters > 0 else None
    if field_name in {"remaining_episodes", "remaining_chapters", "progress_percent"}:
        total, progress = _record_total_and_progress(record)
        if total is None:
            return None
        if field_name == "remaining_episodes" and isinstance(record, Anime):
            return max(0, total - progress)
        if field_name == "remaining_chapters" and isinstance(record, Literature):
            return max(0, total - progress)
        if field_name == "progress_percent":
            return min(100.0, progress * 100.0 / total)
        return None
    if field_name == "favorite":
        return bool(getattr(record, "favorite", False))
    if field_name == "genres":
        return [_normalise_genre(value) for value in getattr(record, "genres", []) or []]
    if field_name == "tags":
        return [_normalise_genre(value) for value in getattr(record, "tags", []) or []]
    if field_name == "status_changed_at":
        return _parse_local_date(getattr(record, "status_changed_at", None), now)
    if field_name == "first_progress_at":
        value = record.first_watched if isinstance(record, Anime) else record.first_read
        return _parse_local_date(value, now)
    if field_name == "last_progress_at":
        value = record.last_watched if isinstance(record, Anime) else record.last_read
        return _parse_local_date(value, now)
    if field_name == "completed_date":
        return _parse_local_date(getattr(record, "completed_date", None), now)
    if field_name == "release_date":
        value = record.aired_from if isinstance(record, Anime) else record.started_at
        return _parse_local_date(value, now)
    return None


def _compare(actual: Any, condition: SearchCondition, now: datetime) -> bool:
    if condition.operator == "not_missing":
        return actual is not None
    if actual is None:
        return False
    expected = condition.value
    operator = condition.operator
    if operator == "equals":
        return actual == expected
    if operator == "not_equals":
        return actual != expected
    if operator == "one_of":
        return actual in expected
    if operator == "contains":
        return str(expected) in str(actual)
    if operator in {"contains_any", "contains_all"}:
        actual_values = set(actual if isinstance(actual, (list, tuple, set)) else [actual])
        expected_values = set(expected if isinstance(expected, (list, tuple, set)) else [expected])
        return bool(actual_values & expected_values) if operator == "contains_any" else expected_values <= actual_values
    if operator in {"before", "after", "within_last", "within_next"} or (
        operator == "between" and isinstance(actual, date)
    ):
        actual_date = actual if isinstance(actual, date) else _parse_local_date(actual, now)
        if actual_date is None:
            return False
        if operator == "before":
            return actual_date < date.fromisoformat(str(expected))
        if operator == "after":
            return actual_date > date.fromisoformat(str(expected))
        if operator == "between":
            start, end = (date.fromisoformat(value) for value in expected)
            return start <= actual_date < end
        amount = int(expected)
        boundary = now.date()
        if operator == "within_last":
            return boundary - timedelta(days=amount) <= actual_date <= boundary
        return boundary <= actual_date <= boundary + timedelta(days=amount)
    if operator == "between":
        return expected[0] <= actual <= expected[1]
    comparisons = {
        "greater_than": actual > expected,
        "greater_than_or_equal": actual >= expected,
        "less_than": actual < expected,
        "less_than_or_equal": actual <= expected,
    }
    return comparisons.get(operator, False)


def _condition_matches(record: Any, condition: SearchCondition, now: datetime) -> bool:
    return _compare(_field_value(record, condition.field, now), condition, now)


def _stable_key(record: Any) -> str:
    category = _record_category(record)
    record_id = getattr(record, "id", None)
    return f"{category}:{record_id}" if record_id is not None else f"{category}:{id(record)}"


def _tokens(value: str) -> set[str]:
    normalized = _normalise_text(value)
    return {
        token for token in re.findall(r"[a-z0-9]+", normalized)
        if len(token) > 2 and token not in _TEXT_STOP_WORDS
    }


def _jaccard(left: Iterable[str], right: Iterable[str]) -> float:
    left_set, right_set = set(left), set(right)
    if not left_set or not right_set:
        return 0.0
    return len(left_set & right_set) / len(left_set | right_set)


def _title_aliases(record: Any) -> set[str]:
    values = [
        getattr(record, "title", ""),
        getattr(record, "title_en", ""),
        getattr(record, "title_ja", ""),
        getattr(record, "title_native", ""),
        *(getattr(record, "synonyms", []) or []),
    ]
    return {_normalise_text(str(value)) for value in values if value}


def _similarity(reference: Any, candidate: Any) -> SearchExplanation | None:
    weights = {
        "tags": 0.30,
        "synopsis": 0.25,
        "genres": 0.20,
        "format": 0.10,
        "creators": 0.05,
        "publication": 0.10,
    }
    ref_genres = {_normalise_genre(value) for value in getattr(reference, "genres", []) or []}
    item_genres = {_normalise_genre(value) for value in getattr(candidate, "genres", []) or []}
    ref_tags = {_normalise_genre(value) for value in getattr(reference, "tags", []) or []}
    item_tags = {_normalise_genre(value) for value in getattr(candidate, "tags", []) or []}
    ref_synopsis = _tokens(getattr(reference, "synopsis", "") or "")
    item_synopsis = _tokens(getattr(candidate, "synopsis", "") or "")
    ref_creators = {
        _normalise_text(value)
        for value in [*(getattr(reference, "authors", []) or []), *(getattr(reference, "artists", []) or [])]
    }
    item_creators = {
        _normalise_text(value)
        for value in [*(getattr(candidate, "authors", []) or []), *(getattr(candidate, "artists", []) or [])]
    }
    ref_format = getattr(reference, "format", "") or getattr(reference, "media_type", "")
    item_format = getattr(candidate, "format", "") or getattr(candidate, "media_type", "")
    ref_publication = getattr(reference, "serialization", "") or getattr(reference, "season", "")
    item_publication = getattr(candidate, "serialization", "") or getattr(candidate, "season", "")

    features: list[tuple[str, float, float, set[str]]] = []
    if ref_tags and item_tags:
        features.append(("tags", weights["tags"], _jaccard(ref_tags, item_tags), ref_tags & item_tags))
    if ref_synopsis and item_synopsis:
        features.append(("synopsis", weights["synopsis"], _jaccard(ref_synopsis, item_synopsis), ref_synopsis & item_synopsis))
    if ref_genres and item_genres:
        features.append(("genres", weights["genres"], _jaccard(ref_genres, item_genres), ref_genres & item_genres))
    if ref_format and item_format:
        same = float(_normalise_text(str(ref_format)) == _normalise_text(str(item_format)))
        features.append(("format", weights["format"], same, set()))
    if ref_creators and item_creators:
        features.append(("creators", weights["creators"], _jaccard(ref_creators, item_creators), ref_creators & item_creators))
    if ref_publication and item_publication:
        same = float(_normalise_text(str(ref_publication)) == _normalise_text(str(item_publication)))
        features.append(("publication", weights["publication"], same, set()))

    strong = any(name in {"tags", "synopsis", "creators"} for name, *_ in features)
    if len(features) < 2 or not strong:
        return None
    denominator = sum(weight for _, weight, _, _ in features)
    if denominator <= 0:
        return None
    score = sum(weight * value for _, weight, value, _ in features) / denominator
    if score <= 0:
        return None
    reasons = []
    shared_genres = next((shared for name, _, _, shared in features if name == "genres"), set())
    shared_tags = next((shared for name, _, _, shared in features if name == "tags"), set())
    synopsis_score = next((value for name, _, value, _ in features if name == "synopsis"), None)
    shared_creators = next((shared for name, _, _, shared in features if name == "creators"), set())
    if shared_tags:
        reasons.append(f"Shared tags: {', '.join(sorted(shared_tags))}")
    if shared_genres:
        reasons.append(f"Shared genres: {', '.join(sorted(shared_genres))}")
    if synopsis_score is not None:
        reasons.append(f"Synopsis overlap: {synopsis_score:.0%}")
    if shared_creators:
        reasons.append(f"Shared creators: {', '.join(sorted(shared_creators))}")
    return SearchExplanation(score=score, reasons=tuple(reasons))


def _execute_similarity(
    records: list[Any],
    plan: NaturalSearchPlan,
    now: datetime,
) -> NaturalSearchResults:
    result = NaturalSearchResults(warnings=list(plan.warnings), errors=list(plan.errors))
    if result.errors:
        return result
    reference_title = _normalise_text(plan.reference_title or "")
    categories = plan.categories
    matches = [
        record for record in records
        if _record_category(record) in categories and reference_title in _title_aliases(record)
    ]
    if not matches:
        result.errors.append("Reference title not found in this library.")
        return result
    if len(matches) > 1:
        result.errors.append("Reference title matches multiple items; refine the title.")
        return result
    reference = matches[0]
    candidate_conditions = [
        condition for condition in plan.conditions if condition.field != "similarity"
    ]
    ranked = []
    for candidate in records:
        if (
            _record_category(candidate) not in categories
            or _stable_key(candidate) == _stable_key(reference)
            or not all(
                _condition_matches(candidate, condition, now)
                for condition in candidate_conditions
            )
        ):
            continue
        explanation = _similarity(reference, candidate)
        if explanation is not None:
            ranked.append((candidate, explanation))
    ranked.sort(key=lambda pair: pair[1].score or 0, reverse=True)
    result.items = [record for record, _ in ranked]
    result.explanations = {
        _stable_key(record): explanation
        for record, explanation in ranked
    }
    if not ranked:
        result.warnings.append(
            "Insufficient shared metadata to rank results; genre overlap alone is not treated as similarity."
        )
    result.warnings.append(
        "Similarity scores are weighted local metadata comparisons, not probabilities."
    )
    return result


def execute_natural_query(
    records: Iterable[Any],
    plan: NaturalSearchPlan,
    *,
    now: datetime | None = None,
    weekend_hours: float | None = None,
) -> NaturalSearchResults:
    """Validate and execute a plan over in-memory model records only."""
    records = list(records)
    local_now = now or datetime.now().astimezone()
    if plan.intent == "similarity":
        return _execute_similarity(records, plan, local_now)

    result = NaturalSearchResults(warnings=list(plan.warnings), errors=list(plan.errors))
    if result.errors:
        return result
    candidates = [
        record for record in records
        if all(_condition_matches(record, condition, local_now) for condition in plan.conditions)
    ]
    if any(condition.field in {"genres", "tags"} for condition in plan.conditions):
        if candidates == [] and not any(getattr(record, "genres", None) for record in records):
            result.warnings.append("No genre metadata is available in this library.")

    if plan.intent == "weekend":
        budget = weekend_hours if weekend_hours is not None else plan.weekend_hours
        duration_matches = []
        excluded_unknown = 0
        assumed_runtime_count = 0
        for record in candidates:
            if not isinstance(record, Anime):
                continue
            if record.status not in {"watching", "plan_to_watch"}:
                continue
            total, progress = _record_total_and_progress(record)
            if total is None:
                excluded_unknown += 1
                continue
            remaining = max(0, total - progress)
            if remaining == 0:
                continue
            runtime = record.duration if record.duration and record.duration > 0 else 24
            estimated = not bool(record.duration and record.duration > 0)
            assumed_runtime_count += int(estimated)
            minutes = remaining * runtime
            if budget is not None and minutes > budget * 60:
                continue
            explanation = SearchExplanation(
                remaining_minutes=minutes,
                runtime_estimated=estimated,
                reasons=(f"{runtime} min/episode" + (" (assumed)" if estimated else " (metadata)"),),
            )
            duration_matches.append((record, explanation))
        duration_matches.sort(key=lambda pair: pair[1].remaining_minutes or 0)
        result.items = [record for record, _ in duration_matches]
        result.explanations = {
            _stable_key(record): explanation for record, explanation in duration_matches
        }
        if budget is None:
            result.warnings.append(
                "Weekend feasibility is unknown until viewing hours are configured; results are ranked by remaining runtime."
            )
        if excluded_unknown:
            result.warnings.append("Titles with unknown episode totals were excluded from duration estimates.")
        if assumed_runtime_count:
            result.warnings.append("Missing runtime is estimated at 24 minutes per episode.")
        return result

    if plan.sort_field == "score":
        candidates.sort(
            key=lambda record: record.score if isinstance(record, Anime) and record.score is not None else (
                float("-inf") if plan.sort_descending else float("inf")
            ),
            reverse=plan.sort_descending,
        )
    elif plan.sort_field == "total":
        candidates.sort(
            key=lambda record: _record_total_and_progress(record)[0] or (
                -1 if plan.sort_descending else float("inf")
            ),
            reverse=plan.sort_descending,
        )
    elif plan.sort_field == "added":
        candidates.sort(
            key=lambda record: getattr(record, "id", 0) or 0,
            reverse=plan.sort_descending,
        )
    elif plan.sort_field == "relevance":
        text_condition = next(
            (condition for condition in plan.conditions if condition.field == "text"),
            None,
        )
        if text_condition is not None:
            query_terms = set(text_condition.value)
            candidates.sort(
                key=lambda record: len(
                    query_terms & _field_value(record, "text", local_now)
                ),
                reverse=True,
            )
    result.items = candidates
    return result


def update_condition_value(
    plan: NaturalSearchPlan, index: int, raw_value: str
) -> None:
    """Validate and replace one user-edited condition value in-place."""
    condition = plan.conditions[index]
    value: Any = raw_value.strip()
    if condition.field == "text":
        value = _descriptive_terms(value.replace(",", " "))
        if not value:
            raise ValueError("Enter at least one descriptive keyword.")
    elif condition.field == "category":
        categories = tuple(
            part.strip().casefold() for part in value.split(",") if part.strip()
        )
        if not categories or any(category not in MEDIA_CATEGORIES for category in categories):
            raise ValueError("Use Anime, Manga, Manhwa, or Manhua.")
        value = tuple(category for category in MEDIA_CATEGORIES if category in categories)
    elif condition.field == "status":
        status_alias = {
            "watching": "watching", "reading": "watching",
            "completed": "completed", "finished": "completed",
            "plan to watch": "plan_to_watch", "plan to read": "plan_to_watch",
            "on hold": "on_hold", "dropped": "dropped", "abandoned": "dropped",
        }
        if condition.operator == "one_of":
            parts = [_normalise_text(part) for part in value.split(",") if part.strip()]
            statuses = tuple(dict.fromkeys(status_alias.get(part, part) for part in parts))
            if not statuses or any(status not in VALID_STATUSES for status in statuses):
                raise ValueError("Use supported library statuses separated by commas.")
            value = statuses
        else:
            value = status_alias.get(_normalise_text(value))
        if condition.operator != "one_of" and value not in VALID_STATUSES:
            raise ValueError("Use a supported library status.")
    elif condition.field == "score":
        value = tuple(float(part.strip()) for part in value.split(",")) if condition.operator == "between" else float(value)
        numbers = value if isinstance(value, tuple) else (value,)
        if any(number < 0 or number > 10 for number in numbers):
            raise ValueError("Anime ratings must be between 0 and 10.")
    elif condition.field in {"episodes", "chapters", "remaining_episodes", "remaining_chapters"}:
        value = int(value)
        if value < 0:
            raise ValueError("Counts cannot be negative.")
    elif condition.field == "progress_percent":
        value = float(value)
        if not 0 <= value <= 100:
            raise ValueError("Progress percentages must be between 0 and 100.")
    elif condition.field == "genres":
        value = tuple(_normalise_genre(part.strip()) for part in value.split(",") if part.strip())
        if not value:
            raise ValueError("Enter at least one genre.")
    elif condition.field in {"status_changed_at", "first_progress_at", "last_progress_at", "completed_date", "release_date"}:
        value = date.fromisoformat(value).isoformat()
    elif condition.field == "favorite":
        if _normalise_text(value) not in {"true", "false", "yes", "no"}:
            raise ValueError("Enter yes or no.")
        value = _normalise_text(value) in {"true", "yes"}
    else:
        raise ValueError("This condition cannot be edited.")
    plan.conditions[index] = replace(condition, value=value)
    plan.errors.clear()
    plan.warnings.clear()
    _validate_plan(plan)


def format_condition(
    condition: SearchCondition,
    plan: NaturalSearchPlan,
    catalog: dict[str, str] | None = None,
) -> str:
    """Format one condition using the application's locale catalog."""
    catalog = catalog or {}
    label = catalog.get(condition.label, condition.label)
    value = condition.value
    if condition.field == "category":
        value = ", ".join(catalog.get(CATEGORY_LABELS[item], CATEGORY_LABELS[item]) for item in value)
    elif condition.field == "status":
        statuses = value if isinstance(value, (tuple, list, set)) else (value,)
        status_names = []
        for category in plan.categories:
            for status in statuses:
                label_value = status_labels(category).get(status, str(status))
                translated = catalog.get(label_value, catalog.get(str(status), label_value))
                if translated not in status_names:
                    status_names.append(translated)
        value = " / ".join(status_names)
    elif condition.field == "genres" or condition.field == "tags":
        value = ", ".join(str(item).title() for item in value)
    elif condition.operator == "between" and isinstance(value, tuple):
        value = f"{value[0]} – {value[1]}"
    elif isinstance(value, bool):
        value = "yes" if value else "no"
    elif isinstance(value, tuple):
        value = ", ".join(map(str, value))
    operator = {
        "equals": "=",
        "not_equals": "≠",
        "one_of": "∈",
        "contains": "contains",
        "contains_any": "contains any",
        "contains_all": "contains all",
        "greater_than": ">",
        "greater_than_or_equal": "≥",
        "less_than": "<",
        "less_than_or_equal": "≤",
        "before": "before",
        "after": "after",
        "between": "between",
        "not_missing": "is known",
    }.get(condition.operator, condition.operator.replace("_", " "))
    return f"{label} {operator} {value}"
