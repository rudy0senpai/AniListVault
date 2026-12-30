"""Native card and season-list dialog for a grouped AniList franchise."""

from __future__ import annotations

from typing import Optional, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QMessageBox,
    QVBoxLayout,
)

from animevault.ui.media_card import MediaCard


class FranchiseCard(MediaCard):
    """A card representing all seasons of one anime series.

    The underlying :class:`~animevault.ui.media_card.MediaCard` layout is reused
    with the first season as its poster/status source; the title and episode
    count describe the whole franchise.  Clicking the card opens a list of every
    season instead of a single-record detail dialog.
    """

    def __init__(
        self,
        members: Sequence[object],
        card: Optional[dict] = None,
        parent=None,
    ) -> None:
        if not members:
            raise ValueError("FranchiseCard requires at least one member")
        self._members = list(members)
        self._card = dict(card or {})

        first = self._members[0]
        titles = [str(getattr(m, "title", "") or "") for m in self._members]
        title = self._card.get("title") or next((t for t in titles if t), "Franchise")
        total = sum(max(0, int(getattr(m, "episodes", 0) or 0)) for m in self._members)
        season_count = len(self._members)
        count_label = (
            f"{season_count} season{'s' if season_count != 1 else ''}"
            + (f" · {total} ep" if total else "")
        )
        super().__init__(
            first,
            title=title,
            type_label="Franchise",
            count_label=count_label,
            progress_text=f"{total} episodes total" if total else "—",
            progress_percent=0,
            status_text=str(getattr(first, "status", "") or "").replace("_", " ").title(),
            status_key=getattr(first, "status", ""),
            tier=getattr(first, "tier", None),
            poster_path=getattr(first, "poster_path", "") or "",
            kind="anime",
        )

    @property
    def member_records(self) -> list:
        return list(self._members)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self._select_mode:
                self.set_selected(not self._selected)
                self.selection_changed.emit(self._members[0], self._selected)
            else:
                # Emit the card, not the first season, so MainWindow can show
                # the season list.
                self.details_requested.emit(self)
            event.accept()
            return
        super().mousePressEvent(event)

    def _on_menu_action(self, action) -> None:
        action_name = action.data()
        if action_name == "details":
            self.details_requested.emit(self)
        elif action_name == "delete":
            self.deleted.emit(self)
        elif action_name == "refresh":
            self.refresh_requested.emit(self)
        else:
            super()._on_menu_action(action)


class FranchiseSeasonsDialog(QDialog):
    """List every season in a franchise and confirm deleting them all."""

    delete_requested = Signal()

    def __init__(self, members: Sequence[object], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Seasons in this franchise")
        self.setMinimumWidth(520)
        self._members = list(members)

        layout = QVBoxLayout(self)
        heading = QLabel("This card represents several seasons. Choose an action below.")
        heading.setWordWrap(True)
        layout.addWidget(heading)

        self._list = QListWidget()
        for index, member in enumerate(self._members, start=1):
            season = getattr(member, "season", "") or "—"
            year = getattr(member, "season_year", None)
            episodes = getattr(member, "episodes", 0) or 0
            title = getattr(member, "title", "") or "Untitled"
            dates = " → ".join(
                part for part in (
                    str(getattr(member, "aired_from", "") or ""),
                    str(getattr(member, "aired_to", "") or ""),
                ) if part
            )
            detail = f"Season {season}{f' ({year})' if year else ''} · {episodes} ep"
            if dates:
                detail += f" · {dates}"
            self._list.addItem(f"{index}. {title} — {detail}")
        layout.addWidget(self._list, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )
        delete_button = buttons.addButton(
            "Delete Seasons", QDialogButtonBox.ButtonRole.DestructiveRole
        )
        buttons.accepted.connect(self.reject)
        buttons.rejected.connect(self.reject)
        delete_button.clicked.connect(self._confirm_delete)
        layout.addWidget(buttons)

    def _confirm_delete(self) -> None:
        if not self._members:
            self.reject()
            return
        names = "\n".join(f"• {getattr(m, 'title', 'Untitled')}" for m in self._members[:20])
        if len(self._members) > 20:
            names += f"\n… and {len(self._members) - 20} more"
        reply = QMessageBox.question(
            self,
            "Delete franchise seasons",
            f"Delete all {len(self._members)} seasons in this franchise?\n\n{names}\n\n"
            "This removes each season row from your library.",
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.delete_requested.emit()
            self.accept()