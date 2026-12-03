"""Compact interpretation and refinement controls for natural-language search."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from animevault.services.natural_language_search import (
    NaturalSearchPlan,
    NaturalSearchResults,
    format_condition,
)


class NaturalSearchBar(QFrame):
    condition_removed = Signal(int)
    condition_edit_requested = Signal(int)
    weekend_hours_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("naturalSearchBar")
        self.setStyleSheet(
            "QFrame#naturalSearchBar { background: rgba(18, 24, 40, 220); "
            "border-top: 1px solid rgba(255,255,255,32); "
            "border-bottom: 1px solid rgba(255,255,255,32); border-radius: 12px; }"
        )
        self._catalog: dict[str, str] = {}
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(14, 8, 14, 8)
        self._root.setSpacing(6)

        heading = QHBoxLayout()
        self._title = QLabel("Interpreted as")
        self._title.setStyleSheet("font-weight: 700;")
        heading.addWidget(self._title)
        heading.addStretch(1)
        self._result_count = QLabel()
        heading.addWidget(self._result_count)
        self._root.addLayout(heading)

        self._condition_host = QWidget(self)
        self._condition_layout = QHBoxLayout(self._condition_host)
        self._condition_layout.setContentsMargins(0, 0, 0, 0)
        self._condition_layout.setSpacing(6)
        self._condition_layout.addStretch(1)
        self._root.addWidget(self._condition_host)

        self._weekend_row = QWidget(self)
        budget_layout = QHBoxLayout(self._weekend_row)
        budget_layout.setContentsMargins(0, 0, 0, 0)
        self._budget_label = QLabel("Weekend viewing hours (0 = unset)")
        self._budget = QDoubleSpinBox(self._weekend_row)
        self._budget.setRange(0, 80)
        self._budget.setDecimals(1)
        self._budget.setSingleStep(0.5)
        self._budget.setSuffix(" h")
        self._budget.setToolTip("Set a local weekend viewing-time budget.")
        self._budget.valueChanged.connect(self.weekend_hours_changed.emit)
        budget_layout.addWidget(self._budget_label)
        budget_layout.addWidget(self._budget)
        budget_layout.addStretch(1)
        self._root.addWidget(self._weekend_row)

        self._messages = QLabel()
        self._messages.setWordWrap(True)
        self._messages.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._root.addWidget(self._messages)
        self.hide()

    def set_search_state(
        self,
        plan: NaturalSearchPlan | None,
        results: NaturalSearchResults | None,
        *,
        catalog: dict[str, str] | None = None,
        weekend_hours: float | None = None,
    ) -> None:
        self._catalog = catalog or {}
        self._clear_conditions()
        if plan is None:
            self.hide()
            return

        self._title.setText(self._catalog.get("Interpreted as", "Interpreted as"))
        count = len(results.items) if results is not None else 0
        count_template = self._catalog.get("Results: {count} titles", "Results: {count} titles")
        self._result_count.setText(count_template.format(count=count))

        for index, condition in enumerate(plan.conditions):
            chip = QWidget(self._condition_host)
            chip.setObjectName("searchConditionChip")
            chip.setStyleSheet(
                "QWidget#searchConditionChip { background: rgba(255,255,255,18); "
                "border: 1px solid rgba(255,255,255,36); border-radius: 11px; }"
            )
            chip_layout = QHBoxLayout(chip)
            chip_layout.setContentsMargins(8, 2, 4, 2)
            chip_layout.setSpacing(4)
            edit = QPushButton(format_condition(condition, plan, self._catalog), chip)
            edit.setFlat(True)
            edit.setToolTip(self._catalog.get("Edit condition", "Edit condition"))
            edit.clicked.connect(
                lambda checked=False, item_index=index: self.condition_edit_requested.emit(item_index)
            )
            remove = QToolButton(chip)
            remove.setText("×")
            remove.setAutoRaise(True)
            remove.setToolTip(self._catalog.get("Remove condition", "Remove condition"))
            remove.clicked.connect(
                lambda checked=False, item_index=index: self.condition_removed.emit(item_index)
            )
            chip_layout.addWidget(edit)
            chip_layout.addWidget(remove)
            self._condition_layout.insertWidget(self._condition_layout.count() - 1, chip)

        self._weekend_row.setVisible(plan.intent == "weekend")
        previous = self._budget.blockSignals(True)
        self._budget.setValue(float(weekend_hours or 0))
        self._budget.blockSignals(previous)
        self._budget_label.setText(
            self._catalog.get(
                "Weekend viewing hours (0 = unset)",
                "Weekend viewing hours (0 = unset)",
            )
        )
        self._budget.setToolTip(
            self._catalog.get("Set a local weekend viewing-time budget.", "Set a local weekend viewing-time budget.")
        )

        messages = []
        if plan.errors:
            messages.extend(self._translate_message(message) for message in plan.errors)
        if results is not None:
            messages.extend(self._translate_message(message) for message in results.errors)
            messages.extend(self._translate_message(message) for message in results.warnings)
            messages.extend(self._explanation_lines(results))
        messages.extend(self._translate_message(message) for message in plan.warnings)
        messages.append(
            self._catalog.get(
                "English query understanding is supported; other input languages are not parsed.",
                "English query understanding is supported; other input languages are not parsed.",
            )
        )
        self._messages.setText("\n".join(dict.fromkeys(messages)))
        self.show()

    def _clear_conditions(self) -> None:
        while self._condition_layout.count() > 1:
            item = self._condition_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _translate_message(self, message: str) -> str:
        return self._catalog.get(message, message)

    def _explanation_lines(self, results: NaturalSearchResults) -> list[str]:
        lines = []
        for explanation in list(results.explanations.values())[:3]:
            if explanation.score is not None:
                lines.append(
                    f"{self._catalog.get('Similarity', 'Similarity')}: {explanation.score:.0%}"
                    + (f" — {'; '.join(explanation.reasons)}" if explanation.reasons else "")
                )
            elif explanation.remaining_minutes is not None:
                marker = self._catalog.get("Estimated", "Estimated") if explanation.runtime_estimated else ""
                lines.append(
                    f"{marker} {explanation.remaining_minutes // 60}h "
                    f"{explanation.remaining_minutes % 60}m — {', '.join(explanation.reasons)}".strip()
                )
        if lines:
            lines.insert(0, self._catalog.get("Top result explanations", "Top result explanations"))
        return lines
