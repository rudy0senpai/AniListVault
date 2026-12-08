"""Qt recommendation dialog (compatibility entry point).

The recommendation dashboard exposes the same engine through the web UI, but
this module keeps the original Qt dialog API available for integrations and
tests.  It is intentionally small: filters, a resizable card grid and a
details dialog.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QLabel,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from animevault.models.anime import Anime
from animevault.models.literature import Literature
from animevault.services.recommendation_engine import RecommendationEngine


def _load_library_items():
    """Return anime + literature items, raising when nothing can be read."""
    try:
        anime_items = list(Anime.all())
    except Exception:
        anime_items = []
    try:
        literature_items = list(Literature.all())
    except Exception:
        literature_items = []
    items = anime_items + literature_items
    if not items:
        raise RuntimeError("Unable to load library items")
    return items


class _RecommendationDetailsDialog(QDialog):
    """Simple details view for a recommendation result."""

    def __init__(self, result, parent=None):
        super().__init__(parent)
        self.result = result
        self.setWindowTitle(getattr(result, "title", "Recommendation"))
        self.setMinimumSize(480, 320)
        layout = QVBoxLayout(self)
        title = QLabel(f"<b>{getattr(result, 'title', '')}</b>")
        layout.addWidget(title)
        synopsis = QLabel(getattr(result, "synopsis", "") or "")
        synopsis.setWordWrap(True)
        layout.addWidget(synopsis)
        meta = " · ".join(
            str(value)
            for value in (
                getattr(result, "media_type", ""),
                getattr(result, "category", ""),
                getattr(result, "score", ""),
            )
            if value not in ("", None)
        )
        if meta:
            layout.addWidget(QLabel(meta))
        layout.addStretch(1)


class RecommendationDialog(QDialog):
    """Filterable recommendation grid."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Recommendations")
        self.setMinimumSize(760, 560)
        self._cards: list = []
        self._columns = 1
        self._build_ui()
        self._load_and_render()

    def _load_and_render(self) -> None:
        try:
            items = _load_library_items()
        except Exception:
            items = []
        try:
            engine = RecommendationEngine(items)
            results = engine.get_recommendations(n=24)
        except Exception:
            results = []
        self._render_cards(results)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        filters = QWidget(self)
        filter_layout = QGridLayout(filters)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(8)

        self._category_filter = QComboBox(filters)
        self._category_filter.addItem("All", None)
        self._category_filter.addItem("Fantasy", "fantasy")
        self._category_filter.addItem("Action", "action")
        self._category_filter.addItem("Romance", "romance")
        filter_layout.addWidget(self._category_filter, 0, 0)

        self._genre_filter = QComboBox(filters)
        self._genre_filter.addItem("All", None)
        self._genre_filter.addItem("Action", "Action")
        self._genre_filter.addItem("Comedy", "Comedy")
        self._genre_filter.addItem("Romance", "Romance")
        filter_layout.addWidget(self._genre_filter, 0, 1)

        self._format_filter = QComboBox(filters)
        self._format_filter.addItem("All", None)
        self._format_filter.addItem("Movie", "Movie")
        self._format_filter.addItem("TV", "TV")
        filter_layout.addWidget(self._format_filter, 0, 2)

        self._score_filter = QSlider(Qt.Orientation.Horizontal, filters)
        self._score_filter.setRange(0, 100)
        self._score_filter.setValue(50)
        filter_layout.addWidget(self._score_filter, 0, 3)

        root.addWidget(filters)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._content_host = QWidget()
        self._content_layout = QGridLayout(self._content_host)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(10)
        self._scroll.setWidget(self._content_host)
        root.addWidget(self._scroll, 1)

    def _current_filters(self) -> dict:
        return {
            "category": self._category_filter.currentData(),
            "genre_filter": self._genre_filter.currentText(),
            "media_type_filter": self._format_filter.currentData(),
            "min_score": self._score_filter.value() / 100.0,
        }

    def _make_card(self, item) -> QLabel:
        label = QLabel(str(getattr(item, "title", item)))
        label.setWordWrap(True)
        label.setMinimumHeight(80)
        return label

    def _render_cards(self, cards) -> None:
        self._cards = list(cards)
        self._reflow_cards()

    def _reflow_cards(self) -> None:
        width = self._scroll.viewport().width()
        self._columns = 2 if width >= 800 else 1
        while self._content_layout.count():
            self._content_layout.takeAt(0).widget().deleteLater()
        for index, item in enumerate(self._cards):
            row, column = divmod(index, self._columns)
            self._content_layout.addWidget(self._make_card(item), row, column)