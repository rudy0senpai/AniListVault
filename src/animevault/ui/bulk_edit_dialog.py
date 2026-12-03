"""Configuration dialog for editing a property across selected media records."""

from __future__ import annotations

from collections import Counter

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from animevault.media_types import (
    CATEGORY_LABELS,
    MEDIA_ANIME,
    MEDIA_CATEGORIES,
    normalize_category,
    status_labels,
)
from animevault.models.anime import VALID_STATUSES, Anime
from animevault.models.literature import Literature


class BulkEditDialog(QDialog):
    """Choose one property and value for the selected records."""

    PROPERTY_OPTIONS = (("status", "Status"),)

    def __init__(self, records: list[Anime | Literature], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if not records:
            raise ValueError("Bulk Edit requires at least one selected record")

        self.setWindowTitle("Bulk Edit Selected")
        self.setModal(True)
        self.records = tuple(records)
        self.categories = self._categories_for(self.records)
        self.category_counts = Counter(self.categories_for_record(record) for record in self.records)

        root = QVBoxLayout(self)
        root.addWidget(QLabel(f"Selected records: {len(self.records)}"))
        root.addWidget(QLabel(f"Category breakdown: {self.category_summary}"))

        form = QFormLayout()
        self.property_combo = QComboBox()
        for key, label in self.PROPERTY_OPTIONS:
            self.property_combo.addItem(label, key)
        form.addRow("Property", self.property_combo)

        self.value_label = QLabel("New status")
        self.value_combo = QComboBox()
        form.addRow(self.value_label, self.value_combo)
        root.addLayout(form)
        self.property_combo.currentIndexChanged.connect(self._populate_values)
        self._populate_values()

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = QPushButton("Cancel")
        self.apply_button = QPushButton(f"Apply to {len(self.records)} Items")
        self.apply_button.setDefault(True)
        self.cancel_button.clicked.connect(self.reject)
        self.apply_button.clicked.connect(self.accept)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.apply_button)
        root.addLayout(buttons)

    @staticmethod
    def categories_for_record(record: Anime | Literature) -> str:
        if isinstance(record, Anime):
            return MEDIA_ANIME
        if isinstance(record, Literature):
            category = normalize_category(record.category)
            if category in MEDIA_CATEGORIES:
                return category
        raise ValueError(f"Unsupported selected record: {type(record).__name__}")

    @classmethod
    def _categories_for(cls, records: tuple[Anime | Literature, ...]) -> tuple[str, ...]:
        present = {cls.categories_for_record(record) for record in records}
        return tuple(category for category in MEDIA_CATEGORIES if category in present)

    @property
    def category_summary(self) -> str:
        return " · ".join(
            f"{CATEGORY_LABELS[category]}: {self.category_counts[category]}"
            for category in self.categories
        )

    @property
    def property_name(self) -> str:
        return str(self.property_combo.currentData())

    @property
    def value(self) -> str:
        return str(self.value_combo.currentData())

    def _populate_values(self) -> None:
        property_name = self.property_name
        self.value_combo.clear()
        if property_name != "status":
            return

        labels_by_category = {
            category: status_labels(category)
            for category in self.categories
        }
        for status in VALID_STATUSES:
            labels = list(dict.fromkeys(
                labels_by_category[category].get(status, status)
                for category in self.categories
            ))
            self.value_combo.addItem(" / ".join(labels), status)
