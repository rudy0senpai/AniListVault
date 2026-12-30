"""Responsive card grid.

Widgets are created once and only re-parented when the column count
changes, so resizing the window never rebuilds or re-decodes artwork —
the usual cause of a sluggish grid.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QScrollArea, QVBoxLayout, QWidget

from animevault.ui.scroll_animation import ScrollRevealArea

#: Cards never get narrower than this.
MIN_CARD_WIDTH = 268
GRID_H_SPACING = 14
GRID_V_SPACING = 14


class CardGrid(ScrollRevealArea):
    """A scrollable, self-reflowing grid of cards."""

    card_clicked = Signal(object)
    # Signals that proxy card events to the parent panel.
    details_requested = Signal(int)
    to_plan_requested = Signal(int)
    to_library_requested = Signal(int)
    not_interested_requested = Signal(int)
    refresh_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("cardGrid")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QScrollArea.Shape.NoFrame)

        self._host = QWidget()
        self._host.setObjectName("gridHost")
        self._layout = QGridLayout(self._host)
        self._layout.setContentsMargins(16, 8, 16, 20)
        self._layout.setSpacing(GRID_V_SPACING)
        self._layout.setHorizontalSpacing(GRID_H_SPACING)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.setWidget(self._host)

        self._cards: list = []
        self._columns = 0
        self._view_mode = "Grid"
        self._min_card_width = MIN_CARD_WIDTH

    def set_view_mode(self, mode: str) -> None:
        """Switch between grid, compact grid, and list layouts."""
        mode = mode if mode in {"Grid", "List", "Compact"} else "Grid"
        if mode == self._view_mode:
            return
        self._view_mode = mode
        self._min_card_width = 220 if mode == "Compact" else MIN_CARD_WIDTH

        old_layout = self._layout
        for card in self._cards:
            old_layout.removeWidget(card)
        self._host.setLayout(None)

        if mode == "List":
            layout = QVBoxLayout(self._host)
            layout.setContentsMargins(16, 8, 16, 20)
            layout.setSpacing(8)
            for card in self._cards:
                layout.addWidget(card)
            self._columns = 1
        else:
            layout = QGridLayout(self._host)
            layout.setContentsMargins(16, 8, 16, 20)
            layout.setSpacing(10 if mode == "Compact" else GRID_V_SPACING)
            columns = self._column_count_for_width(self.viewport().width())
            for index, card in enumerate(self._cards):
                layout.addWidget(card, index // columns, index % columns)
            self._columns = columns

        self._layout = layout
        self._host.adjustSize()

    # ── Content ────────────────────────────────────────────────────

    def set_cards(self, cards: list) -> None:
        """Replace the grid contents with *cards*."""
        self.clear()
        self._cards = list(cards)
        self._relayout(force=True)
        self.refresh_reveal_targets()

    def clear(self) -> None:
        for card in self._cards:
            self._layout.removeWidget(card)
            card.setParent(None)
            card.deleteLater()
        self._cards = []
        self._columns = 0
        self._layout.invalidate()
        self.refresh_reveal_targets()

    @property
    def cards(self) -> list:
        return list(self._cards)

    def card_count(self) -> int:
        return len(self._cards)

    # ── Layout ─────────────────────────────────────────────────────

    def _column_count_for_width(self, width: int) -> int:
        """How many cards fit in *width* pixels."""
        if width <= 0:
            return 1
        usable = width - self._layout.contentsMargins().left() - self._layout.contentsMargins().right()
        per_card = self._min_card_width + GRID_H_SPACING
        columns = int(usable // per_card)
        return max(1, columns)

    def _relayout(self, force: bool = False) -> None:
        """Place cards into the current column count, reusing widgets."""
        viewport = self.viewport().width()
        columns = self._column_count_for_width(viewport)
        if not force and columns == self._columns:
            return
        self._columns = columns

        if self._view_mode == "List":
            for card in self._cards:
                self._layout.addWidget(card)
            self._host.adjustSize()
            return

        # Detach everything so the grid can be rebuilt without deleting.
        for card in self._cards:
            self._layout.removeWidget(card)

        for index, card in enumerate(self._cards):
            row = index // columns
            col = index % columns
            self._layout.addWidget(card, row, col)
        self._host.adjustSize()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._relayout()