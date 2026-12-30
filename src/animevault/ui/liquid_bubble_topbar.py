"""Native PySide6 top bar for the Classic Library.

The layout follows the approved Classic Mode mockup: a utility bar with a
collapse control, a primary row of actions and live summary pills, a divider,
a filter row (search, search mode, status, type, sort, view, advanced),
a collapsible advanced bar, and a dynamic caption.

All values come from the application's live models.  There is no mock count
data at runtime.  Filter and sort changes use the existing handlers in
``MainWindow``; this module adds no backend endpoints.
"""

from __future__ import annotations

from html import escape
from typing import Iterable, Mapping, Sequence

from animevault.media_types import (
    MEDIA_MANGA,
    MEDIA_MANHUA,
    MEDIA_MANHWA,
    is_literature,
    status_labels,
)
from animevault.models.anime import VALID_STATUSES
from animevault.tiers import TIERS
from PySide6.QtCore import QPropertyAnimation, QEasingCurve, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


DEFAULT_CATEGORIES = {
    "anime": "Anime",
    "manga": "Manga",
    "manhwa": "Manhwa",
    "manhua": "Manhua",
}

DEFAULT_SUMMARY_FIELDS = (
    ("anime_total", "Anime"),
    ("anime_watching", "Watching/Reading"),
    ("anime_completed", "Completed"),
    ("anime_planned", "Plan to watch/Read"),
    ("manga_total", "Manga"),
    ("manhwa_total", "Manhwa"),
    ("manhua_total", "Manhua"),
)

SUMMARY_FIELDS_BY_CATEGORY = {
    "anime": (
        ("anime_total", "Anime"),
        ("anime_watching", "Watching"),
        ("anime_completed", "Complete"),
        ("anime_planned", "Plan to watch"),
    ),
    "manga": (
        ("manga_total", "Manga"),
        ("manga_reading", "Reading"),
        ("manga_completed", "Complete"),
        ("manga_planned", "Plan to read"),
    ),
    "manhwa": (
        ("manhwa_total", "Manhwa"),
        ("manhwa_reading", "Reading"),
        ("manhwa_completed", "Complete"),
        ("manhwa_planned", "Plan to read"),
    ),
    "manhua": (
        ("manhua_total", "Manhua"),
        ("manhua_reading", "Reading"),
        ("manhua_completed", "Complete"),
        ("manhua_planned", "Plan to read"),
    ),
}

SUMMARY_META_BY_CATEGORY = {
    "anime": {
        "anime_total": ("reset", "All"),
        "anime_watching": ("status", "watching"),
        "anime_completed": ("status", "completed"),
        "anime_planned": ("status", "plan_to_watch"),
    },
    "manga": {
        "manga_total": ("category", MEDIA_MANGA),
        "manga_reading": ("status", "watching"),
        "manga_completed": ("status", "completed"),
        "manga_planned": ("status", "plan_to_watch"),
    },
    "manhwa": {
        "manhwa_total": ("category", MEDIA_MANHWA),
        "manhwa_reading": ("status", "watching"),
        "manhwa_completed": ("status", "completed"),
        "manhwa_planned": ("status", "plan_to_watch"),
    },
    "manhua": {
        "manhua_total": ("category", MEDIA_MANHUA),
        "manhua_reading": ("status", "watching"),
        "manhua_completed": ("status", "completed"),
        "manhua_planned": ("status", "plan_to_watch"),
    },
}

STATUS_ORDER = ("watching", "plan_to_watch", "completed", "dropped", "on_hold")
STATUS_LABELS = {
    "watching": "Watching/Reading",
    "plan_to_watch": "Plan to watch/Read",
    "completed": "Completed",
    "dropped": "Dropped",
    "on_hold": "On Hold",
}

ANIME_TYPE_OPTIONS = (
    ("All", "all"),
    ("TV", "TV"),
    ("OVA", "OVA"),
    ("ONA", "ONA"),
    ("Movie", "MOVIE"),
    ("Special", "SPECIAL"),
    ("Music", "MUSIC"),
)

LITERATURE_TYPE_OPTIONS = {
    MEDIA_MANGA: (
        ("All", "all"),
        ("Manga", "MANGA"),
        ("Novel", "NOVEL"),
        ("One Shot", "ONE_SHOT"),
    ),
    MEDIA_MANHWA: (
        ("All", "all"),
        ("Manhwa", "MANHWA"),
        ("Novel", "NOVEL"),
        ("One Shot", "ONE_SHOT"),
    ),
    MEDIA_MANHUA: (
        ("All", "all"),
        ("Manhua", "MANHUA"),
        ("Novel", "NOVEL"),
        ("One Shot", "ONE_SHOT"),
    ),
}

DEFAULT_SORT_OPTIONS = (
    ("A-Z", "title"),
    ("Z-A", "title_desc"),
    ("Tier", "tier"),
    ("Episode/Chapter", "episodes"),
    ("Release year", "year"),
    ("Progress", "progress"),
    ("Recent Added", "added"),
    ("Recent updated", "updated"),
)

PALETTE = {
    "bg_top": "#131b2b",
    "bg_bottom": "#0f1521",
    "button": "#171f2e",
    "button_hover": "#1e293b",
    "input": "#0d131f",
    "input_focus": "#0e1624",
    "menu": "#131c2e",
    "text": "#f8fafc",
    "muted": "#94a3b8",
    "dim": "#64748b",
    "border": "rgba(148, 163, 184, 36)",
    "border_soft": "rgba(148, 163, 184, 64)",
    "border_strong": "rgba(148, 163, 184, 90)",
    "emerald": "#10b981",
    "emerald_hi": "#2dd4bf",
    "emerald_ink": "#042f2e",
    "blue": "#3b82f6",
    "purple": "#8b5cf6",
    "teal": "#2dd4bf",
}


def _coerce_options(options: Iterable[str | tuple[str, str]]) -> list[tuple[str, str]]:
    """Normalize ``("Label", "value")`` pairs and plain labels."""
    result: list[tuple[str, str]] = []
    for item in options:
        if isinstance(item, (tuple, list)) and len(item) == 2:
            result.append((str(item[0]), str(item[1])))
        else:
            result.append((str(item), str(item)))
    return result or [("All", "all")]


class BubbleButton(QToolButton):
    """Flat, reference-styled action button with an optional menu arrow."""

    def __init__(
        self,
        text: str,
        *,
        variant: str = "normal",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.setMinimumHeight(38)
        self.setMaximumHeight(42)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setProperty("bubbleVariant", variant)
        self.setStyleSheet(_button_qss(variant))


def _button_qss(variant: str) -> str:
    common = f"""
    QToolButton {{
        color: {PALETTE['text']};
        background: {PALETTE['button']};
        border: 1px solid {PALETTE['border']};
        border-radius: 10px;
        padding: 8px 14px;
        min-height: 22px;
        font-size: 12px;
        font-weight: 600;
    }}
    QToolButton:hover {{
        background: {PALETTE['button_hover']};
        border-color: {PALETTE['border_soft']};
    }}
    QToolButton:pressed {{
        background: #0f1521;
    }}
    QToolButton:checked {{
        background: rgba(30, 58, 138, 72);
        border: 1px solid #4a7ec7;
        color: #ffffff;
    }}
    QToolButton:disabled {{
        color: rgba(148, 163, 184, 140);
        background: {PALETTE['button']};
        border-color: rgba(148, 163, 184, 26);
    }}
    QToolButton::menu-indicator {{
        width: 0;
        image: none;
    }}
    """
    if variant == "primary":
        common += f"""
        QToolButton {{
            color: {PALETTE['emerald_ink']};
            background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                stop:0 #34d399, stop:1 {PALETTE['emerald']});
            border: 1px solid rgba(45, 212, 191, 160);
            font-weight: 750;
        }}
        QToolButton:hover {{
            background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                stop:0 #4ade80, stop:1 #34d399);
        }}
        QToolButton:pressed {{
            background: #059669;
        }}
        """
    elif variant == "danger":
        common += """
        QToolButton {
            color: #ffd7dc;
            background: #2a1a1f;
            border: 1px solid rgba(248, 113, 113, 80);
        }
        QToolButton:hover {
            background: #3b2026;
            border-color: rgba(248, 113, 113, 140);
        }
        QToolButton:pressed {
            background: #1f1216;
        }
        """
    return common


class SummaryPill(QFrame):
    """Live count pill with an optional status colour and click filtering."""

    clicked = Signal(str, str)

    def __init__(
        self,
        label: str,
        value: int | str = 0,
        parent: QWidget | None = None,
        *,
        kind: str = "neutral",
        filter_key: str = "reset",
        filter_value: str = "All",
    ) -> None:
        super().__init__(parent)
        self.setObjectName("BubbleSummaryPill")
        self.setMinimumWidth(142)
        self.setMinimumHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._kind = kind
        self._filter_key = filter_key
        self._filter_value = filter_value
        self.setToolTip(self._tooltip())

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 5, 10, 5)
        lay.setSpacing(1)

        value_row = QHBoxLayout()
        value_row.setContentsMargins(0, 0, 0, 0)
        value_row.setSpacing(6)
        dot = QLabel("●")
        dot.setStyleSheet(
            f"color: {self._dot_color()}; font-size: 13px; background: transparent; border: 0;"
        )
        self._value_label = QLabel(str(value))
        self._value_label.setObjectName("BubbleSummaryValue")
        self._value_label.setMinimumWidth(20)
        self.value_label = self._value_label
        value_row.addWidget(dot)
        value_row.addWidget(self._value_label)
        value_row.addStretch(1)
        lay.addLayout(value_row)

        self._caption_label = QLabel(label)
        self._caption_label.setObjectName("BubbleSummaryCaption")
        self._caption_label.setStyleSheet(
            f"color: {PALETTE['muted']}; background: transparent; border: 0; font-size: 10px;"
        )
        for label_widget in (self._value_label, self._caption_label):
            label_widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self._caption_label)
        self.caption_label = self._caption_label

    def _dot_color(self) -> str:
        return {
            "blue": PALETTE["blue"],
            "emerald": PALETTE["emerald"],
            "purple": PALETTE["purple"],
            "teal": PALETTE["teal"],
        }.get(self._kind, PALETTE["muted"])

    def _tooltip(self) -> str:
        if self._filter_key == "category":
            return f"Show {self._filter_value}"
        if self._filter_key == "status":
            return f"Filter by {self._filter_value}"
        if self._filter_key == "type":
            return f"Filter by type {self._filter_value}"
        return "Reset all filters"

    def set_value(self, value: int | str) -> None:
        self._value_label.setText(str(value))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self._filter_key, self._filter_value)
        super().mouseReleaseEvent(event)


class LiquidBubbleTopBar(QFrame):
    """Classic Library top bar with live counts, filters, and sorting."""

    category_changed = Signal(str)
    category_requested = Signal(str)
    dashboard_requested = Signal()
    recommendations_requested = Signal()
    help_action = Signal(str)
    upload_action = Signal(str)
    export_action = Signal(str)
    delete_requested = Signal()
    selection_mode_requested = Signal(bool)
    fetch_missing_requested = Signal()
    retry_failed_requested = Signal()
    add_requested = Signal()
    search_changed = Signal(str)
    search_submitted = Signal(str)
    search_cleared = Signal()
    search_mode_changed = Signal(str)
    tier_changed = Signal(str)
    status_changed = Signal(str)
    media_format_changed = Signal(str)
    sort_changed = Signal(str)
    view_changed = Signal(str)
    filters_reset = Signal()

    def __init__(
        self,
        *,
        categories: Mapping[str, str] | None = None,
        summary_fields: Sequence[tuple[str, str]] = DEFAULT_SUMMARY_FIELDS,
        tier_options: Iterable[str | tuple[str, str]] = ("All", *TIERS),
        status_options: Iterable[str | tuple[str, str]] | None = None,
        format_options: Iterable[str | tuple[str, str]] | None = None,
        sort_options: Sequence[tuple[str, str]] = DEFAULT_SORT_OPTIONS,
        initial_category: str = "anime",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("LiquidBubbleTopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.categories = dict(categories or DEFAULT_CATEGORIES)
        self._summary_fields = tuple(summary_fields)
        self._summary_meta = {
            "anime_total": ("reset", "All"),
            "anime_watching": ("status", "watching"),
            "anime_completed": ("status", "completed"),
            "anime_planned": ("status", "plan_to_watch"),
            "manga_total": ("category", MEDIA_MANGA),
            "manhwa_total": ("category", MEDIA_MANHWA),
            "manhua_total": ("category", MEDIA_MANHUA),
        }
        self._summary_pills: dict[str, SummaryPill] = {}
        self._current_category = initial_category
        self._search_mode = "standard"
        self._current_view = "Grid"
        self._advanced_open = False
        self._collapsed = False
        self._tier_options = _coerce_options(tier_options)
        self._status_options = self._status_options_for(initial_category)
        if status_options is not None:
            self._status_options = _coerce_options(status_options)
        self._format_options = self._type_options_for(initial_category)
        if format_options is not None:
            self._format_options = _coerce_options(format_options)
        self._sort_options = _coerce_options(sort_options)

        self._add_button: BubbleButton | None = None
        self._search_field: QLineEdit | None = None
        self._search_button: BubbleButton | None = None
        self._search_mode_combo: QComboBox | None = None
        self._tier_combo: QComboBox | None = None
        self._status_combo: QComboBox | None = None
        self._format_combo: QComboBox | None = None
        self._sort_combo: QComboBox | None = None
        self._delete_button: BubbleButton | None = None
        self._selection_button: BubbleButton | None = None
        self._retry_button: BubbleButton | None = None
        self._view_buttons: dict[str, QToolButton] = {}
        self._sliders_button: QToolButton | None = None
        self._advanced_bar: QWidget | None = None
        self._caption_label: QLabel | None = None
        self._toast: QLabel | None = None
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._hide_toast)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(0)
        self.setMinimumWidth(520)

        root.addWidget(self._build_utility_bar())
        self._body_host = QWidget(self)
        self._body_host.setObjectName("BubbleBodyHost")
        self._body_layout = QVBoxLayout(self._body_host)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(8)
        root.addWidget(self._body_host, 1)
        self._body_host.setMaximumHeight(100000)

        self._build_body()
        self._build_toast()
        self.summary_pills = self._summary_pills
        self.add_button = self._add_button
        self.search_field = self._search_field
        self.search_button = self._search_button
        self.search_mode_combo = self._search_mode_combo
        self.tier_combo = self._tier_combo
        self.status_combo = self._status_combo
        self.format_combo = self._format_combo
        self.sort_combo = self._sort_combo
        self.delete_button = self._delete_button
        self.select_button = self._selection_button
        self.retry_button = self._retry_button
        self.setStyleSheet(self.styleSheet() + _topbar_qss())

        self.set_category(initial_category)
        self._set_collapsed(False, animate=False)

    # ── option vocabularies ───────────────────────────────────────

    def _status_options_for(self, category: str) -> list[tuple[str, str]]:
        labels = status_labels(category)
        return [("All", "all")] + [(labels.get(key, STATUS_LABELS[key]), key) for key in STATUS_ORDER if key in VALID_STATUSES]

    def _type_options_for(self, category: str) -> list[tuple[str, str]]:
        if is_literature(category):
            return list(LITERATURE_TYPE_OPTIONS.get(category, LITERATURE_TYPE_OPTIONS[MEDIA_MANGA]))
        return list(ANIME_TYPE_OPTIONS)

    def _set_combo_options(
        self,
        combo: QComboBox,
        options: Sequence[tuple[str, str]],
        current_data: str | None,
    ) -> None:
        combo.blockSignals(True)
        combo.clear()
        for label, value in options:
            combo.addItem(label, value)
        index = combo.findData(current_data)
        combo.setCurrentIndex(max(0, index))
        combo.blockSignals(False)

    @staticmethod
    def _set_combo_data(combo: QComboBox, data: str | None) -> None:
        if data is None:
            return
        index = combo.findData(data)
        if index < 0:
            index = combo.findText(str(data))
        if index >= 0:
            combo.setCurrentIndex(index)

    # ── construction ──────────────────────────────────────────────

    def _build_utility_bar(self) -> QWidget:
        host = QWidget(self)
        host.setObjectName("BubbleUtilityBar")
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        collapse = QToolButton(host)
        collapse.setObjectName("BubbleCollapseButton")
        collapse.setText("Collapse")
        collapse.setArrowType(Qt.ArrowType.DownArrow)
        collapse.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        collapse.setCursor(Qt.CursorShape.PointingHandCursor)
        collapse.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        collapse.clicked.connect(lambda: self._set_collapsed(not self._collapsed))
        row.addWidget(collapse)
        self._collapse_button = collapse
        return host

    def _build_body(self) -> None:
        self._body_layout.addWidget(self._build_primary_row())
        divider = QWidget(self._body_host)
        divider.setObjectName("BubbleDivider")
        divider.setFixedHeight(1)
        self._body_layout.addWidget(divider)
        self._body_layout.addWidget(self._build_filter_row())
        self._build_advanced_bar()
        caption = QLabel(self._body_host)
        caption.setObjectName("BubbleCaption")
        caption.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        caption.setMinimumHeight(20)
        caption.setText("Filters · Sort by <b>A-Z</b>")
        self._caption_label = caption
        self._body_layout.addWidget(caption)
        self._update_caption()

    def _build_summary_group(self) -> QWidget:
        host = QWidget(self._body_host)
        host.setObjectName("BubbleSummaryGroup")
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        for key, label in self._summary_fields:
            filter_key, filter_value = self._summary_meta.get(key, ("reset", "All"))
            if key == "anime_total":
                kind = "neutral"
            elif key.endswith("_total"):
                kind = "teal"
            elif key.endswith("_reading") or key.endswith("_watching"):
                kind = "blue"
            elif key.endswith("_completed"):
                kind = "emerald"
            elif key.endswith("_planned"):
                kind = "purple"
            else:
                kind = "neutral"
            pill = SummaryPill(
                label,
                0,
                host,
                kind=kind,
                filter_key=filter_key,
                filter_value=filter_value,
            )
            pill.clicked.connect(self._on_summary_clicked)
            self._summary_pills[key] = pill
            row.addWidget(pill)
        return host

    def _build_actions_row(self) -> QWidget:
        host = QWidget(self._body_host)
        host.setObjectName("BubbleActionsRow")
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)

        add = BubbleButton("＋  Add Anime", variant="normal", parent=host)
        add.setObjectName("addButton")
        add.clicked.connect(self.add_requested.emit)
        self._add_button = add
        row.addWidget(add)

        rec = BubbleButton("🎯  Recommendations", variant="primary", parent=host)
        rec.setObjectName("primaryButton")
        rec.clicked.connect(self.recommendations_requested.emit)
        row.addWidget(rec)

        select = BubbleButton("✓  Select", parent=host)
        select.setCheckable(True)
        select.toggled.connect(self._on_selection_toggled)
        self._selection_button = select
        row.addWidget(select)

        tools = self._make_menu_button(
            "Tools",
            [
                ("Import library from csv", lambda: self.upload_action.emit("csv")),
                ("Import library from sql", lambda: self.upload_action.emit("sql")),
                ("Import library from xlsx", lambda: self.upload_action.emit("xlsx")),
                None,
                ("Export Library to csv", lambda: self.export_action.emit("csv")),
                ("Export Library to sql", lambda: self.export_action.emit("sql")),
                ("Export Library to xlsx", lambda: self.export_action.emit("xlsx")),
                None,
                ("Fetch missing data", self.fetch_missing_requested.emit),
                ("Dashboard", self.dashboard_requested.emit),
            ],
        )
        row.addWidget(tools)

        about = self._make_menu_button(
            "About",
            [
                ("Keyboard Shortcuts", lambda: self.help_action.emit("keyboard_shortcuts")),
                ("Documentation (README)", lambda: self.help_action.emit("open_readme")),
                ("Developer Profile", lambda: self.help_action.emit("developer_profile")),
            ],
        )
        row.addWidget(about)

        delete = BubbleButton("🗑", variant="danger", parent=host)
        delete.setFixedWidth(38)
        delete.setToolTip("Delete selected")
        delete.clicked.connect(self.delete_requested.emit)
        self._delete_button = delete
        row.addWidget(delete)

        retry = BubbleButton("↻", parent=host)
        retry.setFixedWidth(38)
        retry.setToolTip("Retry failed enrichment")
        retry.clicked.connect(self.retry_failed_requested.emit)
        self._retry_button = retry
        row.addWidget(retry)
        return host

    def _build_primary_row(self) -> QWidget:
        host = QWidget(self._body_host)
        host.setObjectName("BubblePrimaryRow")
        self._primary_row = host
        self._actions_row = self._build_actions_row()
        self._summary_group = self._build_summary_group()
        self._primary_grid = QGridLayout(host)
        self._primary_grid.setContentsMargins(0, 0, 0, 0)
        self._primary_grid.setSpacing(12)
        self._layout_primary_row(host.width() >= 2200)
        return host

    def _layout_primary_row(self, wide: bool) -> None:
        """Put actions and stats side by side on wide screens, stacked otherwise."""
        host = getattr(self, "_primary_row", None)
        grid = getattr(self, "_primary_grid", None)
        if host is None or grid is None:
            return
        while grid.count():
            item = grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(host)
        if wide:
            grid.addWidget(self._actions_row, 0, 0)
            grid.addWidget(self._summary_group, 0, 2)
            grid.setColumnStretch(1, 1)
            grid.setRowStretch(0, 0)
        else:
            grid.addWidget(self._actions_row, 0, 0)
            grid.addWidget(self._summary_group, 1, 0)
            grid.setColumnStretch(1, 0)
            grid.setRowStretch(0, 0)
            grid.setRowStretch(1, 0)
        self._primary_wide = wide

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        wide = self.width() >= 2200
        if getattr(self, "_primary_wide", None) != wide:
            self._layout_primary_row(wide)

    def _build_filter_row(self) -> QWidget:
        scroll = QScrollArea(self._body_host)
        scroll.setObjectName("BubbleFilterScroll")
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(56)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        host = QWidget(scroll)
        host.setObjectName("BubbleFilterRow")
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        search_host = QWidget(host)
        search_host.setObjectName("BubbleSearchBox")
        search_row = QHBoxLayout(search_host)
        search_row.setContentsMargins(0, 0, 0, 0)
        search_row.setSpacing(6)
        icon = QLabel("⌕", search_host)
        icon.setStyleSheet(f"color: {PALETTE['dim']}; font-size: 15px; background: transparent; border: 0;")
        search_row.addWidget(icon)
        search = QLineEdit(search_host)
        search.setObjectName("BubbleSearch")
        search.setPlaceholderText("Search AnimeVault...")
        search.setClearButtonEnabled(True)
        search.setMinimumWidth(170)
        search.setMinimumHeight(38)
        search.textChanged.connect(self._on_search_text_changed)
        search.returnPressed.connect(lambda: self.search_submitted.emit(search.text()))
        self._search_field = search
        search_button = BubbleButton("Search", variant="primary", parent=host)
        search_button.setMinimumWidth(84)
        search_button.setVisible(False)
        search_button.clicked.connect(lambda: self.search_submitted.emit(search.text()))
        self._search_button = search_button
        search_row.addWidget(search, 1)
        search_row.addWidget(search_button)
        row.addWidget(search_host, 1)

        mode = QComboBox(host)
        mode.setObjectName("BubbleCombo")
        mode.addItem("Standard search", "standard")
        mode.addItem("Natural language search", "natural")
        mode.setMinimumWidth(180)
        mode.setMaximumWidth(200)
        mode.setMinimumHeight(38)
        mode.setToolTip("Search mode")
        mode.currentIndexChanged.connect(self._on_search_mode_index_changed)
        self._search_mode_combo = mode
        row.addWidget(mode)

        status = self._make_filter_combo(self._status_options, "Filter by status", 170)
        status.currentIndexChanged.connect(
            lambda index: self.status_changed.emit(str(status.itemData(index) or "all"))
        )
        self._status_combo = status
        row.addWidget(status)

        fmt = self._make_filter_combo(self._format_options, "Filter by type", 130)
        fmt.currentIndexChanged.connect(
            lambda index: self.media_format_changed.emit(str(fmt.itemData(index) or "all"))
        )
        self._format_combo = fmt
        row.addWidget(fmt)

        sort = QComboBox(host)
        sort.setObjectName("BubbleCombo")
        for label, value in self._sort_options:
            sort.addItem(label, value)
        sort.setMinimumWidth(160)
        sort.setMaximumWidth(190)
        sort.setMinimumHeight(38)
        sort.setToolTip("Sort order")
        sort.currentIndexChanged.connect(
            lambda index: self.sort_changed.emit(str(sort.itemData(index) or "title"))
        )
        self._sort_combo = sort
        row.addWidget(sort)

        tier = self._make_filter_combo(self._tier_options, "Filter by tier", 130)
        tier.currentIndexChanged.connect(
            lambda index: self.tier_changed.emit(str(tier.itemData(index) or "All"))
        )
        self._tier_combo = tier
        row.addWidget(tier)

        view_host = QWidget(host)
        view_host.setObjectName("BubbleViewToggle")
        view_row = QHBoxLayout(view_host)
        view_row.setContentsMargins(2, 2, 2, 2)
        view_row.setSpacing(2)
        for mode_name in ("Grid", "List", "Compact"):
            button = QToolButton(view_host)
            button.setObjectName("BubbleViewButton")
            button.setText(mode_name)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.clicked.connect(lambda checked=False, m=mode_name: self._set_view_mode(m))
            view_row.addWidget(button)
            self._view_buttons[mode_name] = button
        row.addWidget(view_host)

        sliders = QToolButton(host)
        sliders.setObjectName("BubbleIconButton")
        sliders.setText("☰")
        sliders.setToolTip("Advanced filters")
        sliders.setCursor(Qt.CursorShape.PointingHandCursor)
        sliders.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        sliders.setCheckable(True)
        sliders.clicked.connect(self._toggle_advanced)
        self._sliders_button = sliders
        row.addWidget(sliders)

        scroll.setWidget(host)
        return scroll

    def _make_filter_combo(
        self,
        options: Sequence[tuple[str, str]],
        tooltip: str,
        width: int,
    ) -> QComboBox:
        combo = QComboBox()
        combo.setObjectName("BubbleCombo")
        for label, value in options:
            combo.addItem(label, value)
        combo.setMinimumWidth(width)
        combo.setMaximumWidth(width + 20)
        combo.setMinimumHeight(38)
        combo.setToolTip(tooltip)
        return combo

    def _build_advanced_bar(self) -> None:
        bar = QWidget(self._body_host)
        bar.setObjectName("BubbleAdvancedBar")
        bar.setMaximumHeight(0)
        bar.setVisible(True)
        row = QHBoxLayout(bar)
        row.setContentsMargins(10, 8, 10, 8)
        row.setSpacing(12)
        hint = QLabel(
            "Tip: click any overview pill to jump between statuses and media types. "
            "Press / to focus search.",
            bar,
        )
        hint.setObjectName("BubbleAdvancedHint")
        hint.setWordWrap(True)
        row.addWidget(hint, 1)
        reset = BubbleButton("Reset all filters", parent=bar)
        reset.setObjectName("BubbleResetButton")
        reset.clicked.connect(lambda: self._reset_filters())
        row.addWidget(reset)
        self._advanced_bar = bar

    def _build_toast(self) -> None:
        toast = QLabel(self)
        toast.setObjectName("BubbleToast")
        toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        toast.hide()
        self._toast = toast

    # ── public API ────────────────────────────────────────────────

    def _apply_summary_fields(self, category: str) -> None:
        fields = SUMMARY_FIELDS_BY_CATEGORY.get(category, DEFAULT_SUMMARY_FIELDS)
        meta = SUMMARY_META_BY_CATEGORY.get(category, {})
        self._summary_fields = tuple(fields)
        self._summary_meta = dict(meta)
        self._summary_pills.clear()
        old = self._summary_group
        self._summary_group = self._build_summary_group()
        if old is not None:
            self._layout_primary_row(bool(getattr(self, "_primary_wide", False)))
            old.setParent(None)
            old.deleteLater()

    def set_category(self, category: str, *, emit: bool = False) -> None:
        if category not in self.categories:
            return
        changed = category != self._current_category
        self._current_category = category
        self._apply_summary_fields(category)
        label = self.categories[category]
        if self._add_button is not None:
            self._add_button.setText(f"＋  Add {label}")
        if self._search_field is not None:
            self._search_field.setPlaceholderText(
                "Ask about your library, e.g. completed fantasy anime rated above 8."
                if self._search_mode == "natural"
                else f"Search {label}..."
            )
        self._set_combo_options(
            self._status_combo,
            self._status_options_for(category),
            self._status_combo.currentData(),
        )
        self._set_combo_options(
            self._format_combo,
            self._type_options_for(category),
            self._format_combo.currentData(),
        )
        if emit and changed:
            self.category_changed.emit(category)

    def set_search_mode(self, mode: str, *, emit: bool = True) -> None:
        index = self._search_mode_combo.findData(mode) if self._search_mode_combo else -1
        if index < 0:
            return
        if emit:
            self._search_mode_combo.setCurrentIndex(index)
        else:
            block = self._search_mode_combo.blockSignals(True)
            self._search_mode_combo.setCurrentIndex(index)
            self._search_mode_combo.blockSignals(block)
            self._apply_search_mode(mode, emit=False)

    def category(self) -> str:
        return self._current_category

    def set_summary(self, values: Mapping[str, int | str]) -> None:
        for key, value in values.items():
            pill = self._summary_pills.get(key)
            if pill is not None:
                pill.set_value(value)

    def set_delete_enabled(self, enabled: bool) -> None:
        if self._delete_button is not None:
            self._delete_button.setEnabled(bool(enabled))

    def set_selection_mode(self, enabled: bool) -> None:
        if self._selection_button is None:
            return
        block = self._selection_button.blockSignals(True)
        self._selection_button.setChecked(bool(enabled))
        self._selection_button.blockSignals(block)
        self._selection_button.setText("✓  Selecting" if enabled else "✓  Select")

    def set_retry_enabled(self, enabled: bool) -> None:
        if self._retry_button is not None:
            self._retry_button.setEnabled(bool(enabled))

    def set_add_label(self, label: str) -> None:
        if self._add_button is not None:
            self._add_button.setText(label)

    def set_search_text(self, text: str) -> None:
        if self._search_field is not None:
            self._search_field.setText(text)

    def type_options_for(self, category: str) -> list[tuple[str, str]]:
        """Return the canonical display/data options for a category."""
        return self._type_options_for(category)

    def set_filter_options(
        self,
        *,
        tier: Iterable[str | tuple[str, str]] | None = None,
        status: Iterable[str | tuple[str, str]] | None = None,
        media_format: Iterable[str | tuple[str, str]] | None = None,
    ) -> None:
        if tier is not None:
            self._set_combo_options(
                self._tier_combo,
                _coerce_options(tier),
                self._tier_combo.currentData(),
            )
        if status is not None:
            self._set_combo_options(
                self._status_combo,
                _coerce_options(status),
                self._status_combo.currentData(),
            )
        if media_format is not None:
            self._set_combo_options(
                self._format_combo,
                _coerce_options(media_format),
                self._format_combo.currentData(),
            )

    def set_filter_values(
        self,
        *,
        tier: str | None = None,
        status: str | None = None,
        media_format: str | None = None,
        sort_value: str | None = None,
    ) -> None:
        self._set_combo_data(self._tier_combo, tier)
        self._set_combo_data(self._status_combo, status)
        self._set_combo_data(self._format_combo, media_format)
        if sort_value is not None:
            self._set_combo_data(self._sort_combo, sort_value)

    def set_view_mode(self, mode: str, *, emit: bool = True) -> None:
        self._set_view_mode(mode, emit=emit)

    # ── internal behaviour ────────────────────────────────────────

    def _on_selection_toggled(self, enabled: bool) -> None:
        if self._selection_button is not None:
            self._selection_button.setText("✓  Selecting" if enabled else "✓  Select")
        self.selection_mode_requested.emit(bool(enabled))

    def _on_search_text_changed(self, text: str) -> None:
        if self._search_mode == "standard":
            self.search_changed.emit(text)
        elif not text.strip():
            self.search_cleared.emit()

    def _on_search_mode_index_changed(self, index: int) -> None:
        mode = str(self._search_mode_combo.itemData(index) or "standard")
        self._apply_search_mode(mode, emit=True)

    def _apply_search_mode(self, mode: str, *, emit: bool) -> None:
        if mode == self._search_mode:
            return
        self._search_mode = mode
        if self._search_field is not None:
            self._search_field.setPlaceholderText(
                "Ask about your library, e.g. completed fantasy anime rated above 8."
                if mode == "natural"
                else f"Search {self.categories.get(self._current_category, 'library')}..."
            )
        if self._search_button is not None:
            self._search_button.setVisible(mode == "natural")
        if emit:
            self.search_mode_changed.emit(mode)
        self._update_caption()

    def _make_menu_button(
        self,
        label: str,
        entries: Sequence[tuple[str, callable] | None],
    ) -> QToolButton:
        button = BubbleButton(f"{label}  ▾", parent=self)
        button.setObjectName("BubbleMenuButton")
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setArrowType(Qt.ArrowType.NoArrow)
        menu = QMenu(button)
        menu.setObjectName("BubbleMenu")
        for entry in entries:
            if entry is None:
                menu.addSeparator()
                continue
            text, handler = entry
            action = QAction(text, menu)
            action.triggered.connect(lambda checked=False, h=handler: h())
            menu.addAction(action)
        button.setMenu(menu)
        return button

    def _on_summary_clicked(self, filter_key: str, filter_value: str) -> None:
        if filter_key == "category":
            self.category_requested.emit(filter_value)
        elif filter_key == "status":
            self._set_combo_data(self._format_combo, "all")
            self._set_combo_data(self._status_combo, filter_value)
            self._update_caption()
        elif filter_key == "type":
            self._set_combo_data(self._status_combo, "all")
            self._set_combo_data(self._format_combo, filter_value)
            self._update_caption()
        else:
            self._reset_filters()

    def _toggle_advanced(self) -> None:
        self._set_advanced_open(not self._advanced_open)

    def _set_advanced_open(self, open_: bool) -> None:
        if self._advanced_open == open_ or self._advanced_bar is None:
            return
        self._advanced_open = open_
        if self._sliders_button is not None:
            self._sliders_button.setChecked(open_)
        animation = QPropertyAnimation(self._advanced_bar, b"maximumHeight", self)
        animation.setDuration(180)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        start = self._advanced_bar.height()
        end = self._advanced_bar.sizeHint().height() if open_ else 0
        animation.setStartValue(max(0, start))
        animation.setEndValue(end)
        if open_:
            self._advanced_bar.setVisible(True)
            self._advanced_bar.setMaximumHeight(0)
        else:
            self._advanced_bar.setVisible(True)
        animation.finished.connect(
            lambda: self._advanced_bar.setVisible(open_) if not open_ else None
        )
        animation.start()

    def _reset_filters(self, *, emit: bool = True) -> None:
        for combo in (
            self._tier_combo,
            self._status_combo,
            self._format_combo,
            self._sort_combo,
            self._search_mode_combo,
        ):
            if combo is None:
                continue
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            combo.blockSignals(False)
        if self._search_field is not None:
            block = self._search_field.blockSignals(True)
            self._search_field.clear()
            self._search_field.blockSignals(block)
        self._apply_search_mode("standard", emit=False)
        self._set_view_mode("Grid", emit=False)
        self._set_advanced_open(False)
        self._update_caption()
        if emit:
            self.filters_reset.emit()
            self._show_toast("Filters reset")

    def _set_view_mode(self, mode: str, *, emit: bool = True) -> None:
        mode = mode if mode in self._view_buttons else "Grid"
        self._current_view = mode
        for name, button in self._view_buttons.items():
            button.setChecked(name == mode)
        if emit:
            self.view_changed.emit(mode)

    def _update_caption(self) -> None:
        if self._caption_label is None:
            return
        parts: list[str] = []
        status_data = self._status_combo.currentData() if self._status_combo else None
        if status_data and status_data != "all" and self._status_combo is not None:
            parts.append(self._status_combo.currentText())
        format_data = self._format_combo.currentData() if self._format_combo else None
        if format_data and format_data != "all" and self._format_combo is not None:
            parts.append(self._format_combo.currentText())
        tier_data = self._tier_combo.currentData() if self._tier_combo else None
        if tier_data and tier_data != "All" and self._tier_combo is not None:
            parts.append(f"Tier {tier_data}")
        search_text = self._search_field.text().strip() if self._search_field else ""
        if search_text:
            parts.append(f"Search “{escape(search_text)}”")
        filter_text = f"Filters: {', '.join(parts)}" if parts else "Filters"
        sort_text = self._sort_combo.currentText() if self._sort_combo else "A-Z"
        self._caption_label.setText(
            f"{filter_text} · Sort by <b>{escape(sort_text)}</b>"
        )

    def _show_toast(self, message: str) -> None:
        if self._toast is None:
            return
        self._toast.setText(message)
        self._toast.adjustSize()
        x = max(0, (self.width() - self._toast.width()) // 2)
        self._toast.setGeometry(x, 8, self._toast.width(), self._toast.height())
        self._toast.show()
        self._toast.raise_()
        self._toast_timer.start(2400)

    def _hide_toast(self) -> None:
        if self._toast is not None:
            self._toast.hide()

    def _set_collapsed(self, collapsed: bool, *, animate: bool = True) -> None:
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        if self._collapse_button is not None:
            self._collapse_button.setText("Expand" if collapsed else "Collapse")
            self._collapse_button.setArrowType(
                Qt.ArrowType.RightArrow if collapsed else Qt.ArrowType.DownArrow
            )
        if not animate:
            self._body_host.setVisible(not collapsed)
            self._body_host.setMaximumHeight(100000 if not collapsed else 0)
            self.adjustSize()
            return
        animation = QPropertyAnimation(self._body_host, b"maximumHeight", self)
        animation.setDuration(220)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        start = self._body_host.height()
        end = 0 if collapsed else self._body_host.sizeHint().height()
        animation.setStartValue(max(0, start))
        animation.setEndValue(end)
        if not collapsed:
            self._body_host.setVisible(True)
            self._body_host.setMaximumHeight(0)
        animation.finished.connect(
            lambda: self._body_host.setMaximumHeight(100000 if not collapsed else 0)
        )
        animation.start()
        if collapsed:
            animation.finished.connect(lambda: self._body_host.setVisible(False))
        else:
            animation.finished.connect(lambda: self._body_host.setVisible(True))


def _topbar_qss() -> str:
    p = PALETTE
    return f"""
    QFrame#LiquidBubbleTopBar {{
        background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
            stop:0 {p['bg_top']}, stop:1 {p['bg_bottom']});
        border: 1px solid {p['border']};
        border-radius: 16px;
    }}
    QWidget#BubbleUtilityBar, QWidget#BubblePrimaryRow, QWidget#BubbleFilterRow,
    QWidget#BubbleAdvancedBar, QWidget#BubbleCaptionRow, QWidget#BubbleBodyHost {{
        background: transparent;
    }}
    QWidget#BubbleDivider {{
        background: rgba(148, 163, 184, 26);
    }}
    QLabel#BubbleCaption {{
        color: {p['dim']};
        font-size: 11px;
        background: transparent;
        border: 0;
    }}
    QLabel#BubbleAdvancedHint {{
        color: {p['muted']};
        font-size: 11px;
        background: transparent;
        border: 0;
    }}
    QFrame#BubbleSummaryPill {{
        background: rgba(23, 31, 46, 185);
        border: 1px solid rgba(148, 163, 184, 33);
        border-radius: 8px;
    }}
    QFrame#BubbleSummaryPill:hover {{
        background: rgba(30, 41, 59, 217);
        border-color: rgba(148, 163, 184, 66);
    }}
    QLabel#BubbleSummaryValue {{
        color: #ffffff;
        background: transparent;
        border: 0;
        font-size: 13px;
        font-weight: 800;
    }}
    QLabel#BubbleSummaryCaption {{
        color: {p['muted']};
        background: transparent;
        border: 0;
        font-size: 10px;
    }}
    QToolButton#BubbleCollapseButton {{
        background: transparent;
        border: 1px solid transparent;
        color: {p['muted']};
        padding: 4px 10px;
        border-radius: 8px;
        font-size: 12px;
    }}
    QToolButton#BubbleCollapseButton:hover {{
        background: rgba(255, 255, 255, 13);
        border-color: {p['border']};
        color: {p['text']};
    }}
    QToolButton#BubbleViewButton {{
        background: transparent;
        border: 1px solid transparent;
        color: {p['dim']};
        padding: 5px 10px;
        border-radius: 7px;
        font-size: 11px;
    }}
    QToolButton#BubbleViewButton:hover {{
        color: {p['text']};
        background: rgba(255, 255, 255, 10);
    }}
    QToolButton#BubbleViewButton:checked {{
        background: #243147;
        border-color: rgba(148, 163, 184, 51);
        color: {p['text']};
    }}
    QToolButton#BubbleIconButton {{
        background: {p['button']};
        border: 1px solid {p['border']};
        color: {p['muted']};
        border-radius: 8px;
        padding: 0;
        font-size: 15px;
    }}
    QToolButton#BubbleIconButton:hover {{
        background: {p['button_hover']};
        border-color: {p['border_soft']};
        color: {p['text']};
    }}
    QLineEdit#BubbleSearch, QComboBox#BubbleCombo {{
        color: {p['text']};
        background: {p['input']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 8px 12px;
        min-height: 26px;
        font-size: 12px;
        selection-background-color: #2563eb;
        selection-color: #ffffff;
    }}
    QLineEdit#BubbleSearch:focus, QComboBox#BubbleCombo:focus {{
        border: 1px solid rgba(56, 189, 248, 165);
        background: {p['input_focus']};
    }}
    QLineEdit#BubbleSearch::placeholder {{
        color: {p['dim']};
    }}
    QComboBox#BubbleCombo::drop-down {{
        border: 0;
        width: 22px;
    }}
    QComboBox#BubbleCombo QAbstractItemView {{
        color: {p['text']};
        background: {p['menu']};
        border: 1px solid rgba(148, 163, 184, 46);
        selection-background-color: rgba(59, 130, 246, 46);
        selection-color: #ffffff;
        outline: none;
        padding: 4px;
    }}
    QMenu#BubbleMenu {{
        color: {p['text']};
        background: {p['menu']};
        border: 1px solid rgba(148, 163, 184, 46);
        border-radius: 11px;
        padding: 6px;
    }}
    QMenu#BubbleMenu::item {{
        padding: 8px 22px;
        border-radius: 7px;
        color: {p['muted']};
    }}
    QMenu#BubbleMenu::item:selected {{
        background: rgba(59, 130, 246, 46);
        color: #93c5fd;
    }}
    QMenu#BubbleMenu::separator {{
        height: 1px;
        background: rgba(148, 163, 184, 26);
        margin: 4px 8px;
    }}
    QScrollArea#BubbleFilterScroll {{
        background: transparent;
        border: 0;
    }}
    QScrollBar:horizontal {{
        height: 5px;
        background: transparent;
        margin: 0 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {p['border_strong']};
        border-radius: 2px;
        min-width: 24px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}
    QLabel#BubbleToast {{
        color: {p['text']};
        background: rgba(15, 23, 42, 240);
        border: 1px solid rgba(148, 163, 184, 56);
        border-radius: 10px;
        padding: 10px 18px;
        font-size: 13px;
    }}
    """