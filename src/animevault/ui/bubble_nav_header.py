"""Native PySide6 Bubble Liquid Glass navigation header for AnimeVault."""

from __future__ import annotations

import math
from typing import Mapping, Sequence

from PySide6.QtCore import QEasingCurve, Property, QPointF, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QWidget,
    QFrame,
)

from animevault.ui.visual_effects import RadialGradientLabel
from animevault.ui.liquid_bubble_topbar import DEFAULT_SUMMARY_FIELDS
from animevault.ui.theme import get_theme

def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_color(c1: QColor, c2: QColor, t: float) -> QColor:
    return QColor(
        round(_lerp(c1.red(), c2.red(), t)),
        round(_lerp(c1.green(), c2.green(), t)),
        round(_lerp(c1.blue(), c2.blue(), t)),
        round(_lerp(c1.alpha(), c2.alpha(), t)),
    )

def _palette_color(colors, key, fallback):
    value = colors.get(key, fallback)
    return value if isinstance(value, str) and value else fallback


def _nav_tab_stylesheet(colors):
    text = _palette_color(colors, "text", "#f4f6fb")
    secondary = _palette_color(colors, "secondary", "#b4c0d3")
    accent = _palette_color(colors, "accent", "#a3eee2")
    surface = _palette_color(colors, "surface", "#121722")

    return f"""
        QPushButton#navTab {{
            color: {secondary};
            background: transparent;
            border: 1px solid transparent;
            padding: 5px 12px;
        }}
        QPushButton#navTab:hover {{
            color: {text};
            background: rgba(255, 255, 255, 18);
        }}
        QPushButton#navTab:checked {{
            color: {accent};
            background: {surface};
            border: 1px solid {accent};
        }}
        QPushButton#navTab:focus {{
            border: 1px solid {accent};
        }}
    """


def _pill_stylesheet(colors):
    text = _palette_color(colors, "text", "#f4f6fb")
    accent = _palette_color(colors, "accent", "#a3eee2")
    surface = _palette_color(colors, "surface", "#121722")

    return f"""
        QLabel {{
            color: {text};
            background: {surface};
            border: 1px solid {accent};
            border-radius: 9px;
            padding: 3px 8px;
            font-size: 9pt;
            font-weight: 700;
        }}
    """

class BubbleNavButton(QPushButton):
    """Convex 3D Liquid Glass category bubble with smooth hover, press, and active animations."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("navTab")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setStyleSheet("QPushButton { background: transparent; border: 0; padding: 0; }")

        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold)
        font.setPointSize(max(10, font.pointSize()))
        self.setFont(font)

        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(max(82, self.fontMetrics().horizontalAdvance(text) + 36))

        self._hover = 0.0
        self._press = 0.0
        self._active = 1.0 if self.isChecked() else 0.0
        self._mouse_pos: QPointF | None = None

        self._hover_anim = QPropertyAnimation(self, b"hoverProgress", self)
        self._hover_anim.setDuration(210)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._press_anim = QPropertyAnimation(self, b"pressProgress", self)
        self._press_anim.setDuration(110)
        self._press_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._active_anim = QPropertyAnimation(self, b"activeProgress", self)
        self._active_anim.setDuration(240)
        self._active_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(14)
        self._shadow.setOffset(0, 3)
        self._shadow.setColor(QColor(0, 0, 0, 95))
        self.setGraphicsEffect(self._shadow)

        self.toggled.connect(self._on_toggled)

    def sizeHint(self) -> QSize:
        w = max(82, self.fontMetrics().horizontalAdvance(self.text()) + 38)
        return QSize(w, 38)

    def _update_shadow(self) -> None:
        glow = max(self._active, self._hover * 0.65)
        self._shadow.setBlurRadius(12 + 12 * glow)
        self._shadow.setOffset(
            0,
            2 + 2 * self._hover - 1.5 * self._press,
        )

        accent = QColor(
            getattr(self, "_colors", {}).get("accent", "#70e1d1")
        )
        accent.setAlpha(115)

        self._shadow.setColor(
            _lerp_color(
                QColor(0, 0, 0, 95),
                accent,
                self._active,
            )
        )

    def getHoverProgress(self) -> float:
        return self._hover

    def setHoverProgress(self, value: float) -> None:
        self._hover = float(value)
        self._update_shadow()
        self.update()

    hoverProgress = Property(float, getHoverProgress, setHoverProgress)

    def getPressProgress(self) -> float:
        return self._press

    def setPressProgress(self, value: float) -> None:
        self._press = float(value)
        self._update_shadow()
        self.update()

    pressProgress = Property(float, getPressProgress, setPressProgress)

    def getActiveProgress(self) -> float:
        return self._active

    def setActiveProgress(self, value: float) -> None:
        self._active = float(value)
        self._update_shadow()
        self.update()

    activeProgress = Property(float, getActiveProgress, setActiveProgress)

    def _on_toggled(self, checked: bool) -> None:
        self._active_anim.stop()
        self._active_anim.setStartValue(self._active)
        self._active_anim.setEndValue(1.0 if checked else 0.0)
        self._active_anim.start()

    def enterEvent(self, event) -> None:
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        self._mouse_pos = None
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:
        self._mouse_pos = event.position()
        self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press)
        self._press_anim.setEndValue(1.0)
        self._press_anim.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press)
        self._press_anim.setEndValue(0.0)
        self._press_anim.start()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        lift = self._hover * 1.6 - self._press * 1.6
        shrink = self._press * 0.8
        rect = QRectF(self.rect()).adjusted(2 + shrink, 3 - lift, -2 - shrink, -3 - lift)
        radius = rect.height() / 2.0

        a = self._active
        h = self._hover

        # Ambient outer halo for active/hovered bubble
        if a > 0.02 or h > 0.05:
            halo_alpha = int(55 * a + 24 * h * (1.0 - a))
            halo = QRadialGradient(rect.center(), rect.width() * 0.72)
            halo.setColorAt(0.0, QColor(112, 225, 209, halo_alpha))
            halo.setColorAt(0.55, QColor(167, 139, 250, int(halo_alpha * 0.55)))
            halo.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawRoundedRect(rect.adjusted(-2, -2, 2, 2), radius + 2, radius + 2)

        # Convex bubble body gradient (inactive dark translucent -> active illuminated cyan/violet glass)
        top_c = _lerp_color(QColor(255, 255, 255, 34 + int(22 * h)), QColor(150, 245, 232, 135), a)
        mid_c = _lerp_color(QColor(30, 40, 72, 145 + int(35 * h)), QColor(68, 128, 152, 185), a)
        bot_c = _lerp_color(QColor(15, 21, 40, 185), QColor(56, 52, 118, 210), a)

        body_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        body_grad.setColorAt(0.0, top_c)
        body_grad.setColorAt(0.24, _lerp_color(QColor(255, 255, 255, 18 + int(18 * h)), QColor(167, 139, 250, 85), a))
        body_grad.setColorAt(0.58, mid_c)
        body_grad.setColorAt(1.0, bot_c)

        # Iridescent edge rim
        edge_grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        edge_grad.setColorAt(0.0, _lerp_color(QColor(255, 255, 255, 75 + int(55 * h)), QColor(175, 250, 240, 225), a))
        edge_grad.setColorAt(0.5, _lerp_color(QColor(167, 139, 250, 45 + int(45 * h)), QColor(199, 182, 255, 185), a))
        edge_grad.setColorAt(1.0, _lerp_color(QColor(112, 225, 209, 55 + int(45 * h)), QColor(255, 165, 215, 175), a))

        painter.setPen(QPen(QBrush_from(edge_grad), 1.1 + 0.4 * a + 0.25 * h))
        painter.setBrush(body_grad)
        painter.drawRoundedRect(rect, radius, radius)

        # Top dome specular highlight
        shine = QRadialGradient(
            rect.left() + rect.width() * 0.28,
            rect.top() + rect.height() * 0.14,
            rect.width() * 0.65,
        )
        shine.setColorAt(0.0, QColor(255, 255, 255, 65 + int(65 * a) + int(40 * h)))
        shine.setColorAt(0.45, QColor(255, 255, 255, 14 + int(22 * a)))
        shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shine)
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), max(1.0, radius - 1), max(1.0, radius - 1))

        # Cursor-following specular highlight
        if self._mouse_pos is not None and self.underMouse():
            spot = QRadialGradient(self._mouse_pos, max(28.0, rect.width() * 0.52))
            spot.setColorAt(0.0, QColor(255, 255, 255, 72))
            spot.setColorAt(0.55, QColor(112, 225, 209, 24))
            spot.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(spot)
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), max(1.0, radius - 1), max(1.0, radius - 1))

        # Focus ring
        if self.hasFocus():
            painter.setPen(QPen(QColor(112, 225, 209, 210), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), radius + 1, radius + 1)

        # Crisp text
        text_color = _lerp_color(QColor(186, 198, 224, 235), QColor(245, 249, 255, 255), max(a, h * 0.75))
        painter.setPen(text_color)
        painter.setFont(self.font())
        self.update()

        self.update()

    def set_theme(
        self,
        colors: Mapping[str, str],
        theme_id: str | None = None,
    ) -> None:
        self._theme_id = theme_id

        secondary = QColor(
            colors.get("secondary", "#c7b6ff")
        )
        secondary.setAlpha(125)

        self._shadow.setColor(
            _lerp_color(
                QColor(0, 0, 0, 100),
                secondary,
                self._hover,
            )
        )
        self.update()

        # Crisp text
        text_color = _lerp_color(
            QColor(186, 198, 224, 235),
            QColor(245, 249, 255, 255),
            max(a, h * 0.75),
        )

    def set_theme(
        self,
        colors: Mapping[str, str],
        theme_id: str | None = None,
    ) -> None:
        self._theme_id = theme_id
        self._colors = dict(colors)
        self._update_shadow()
        self.update()

class BubbleSettingsButton(QPushButton):
    """Circular 3D Liquid Glass settings gear bubble with smooth rotation on hover."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("", parent)
        self.setObjectName("settingsButton")
        self.setToolTip("Settings")
        self.setAccessibleName("Settings")
        self.setFixedSize(38, 38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setStyleSheet("QPushButton { background: transparent; border: 0; padding: 0; }")

        self._hover = 0.0
        self._press = 0.0
        self._mouse_pos: QPointF | None = None

        self._hover_anim = QPropertyAnimation(self, b"hoverProgress", self)
        self._hover_anim.setDuration(240)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._press_anim = QPropertyAnimation(self, b"pressProgress", self)
        self._press_anim.setDuration(110)
        self._press_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(14)
        self._shadow.setOffset(0, 3)
        self._shadow.setColor(QColor(0, 0, 0, 100))
        self.setGraphicsEffect(self._shadow)

    def getHoverProgress(self) -> float:
        return self._hover

    def setHoverProgress(self, value: float) -> None:
        self._hover = float(value)
        self._shadow.setBlurRadius(14 + 10 * self._hover)
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), QColor(167, 139, 250, 125), self._hover))
        self.update()

    hoverProgress = Property(float, getHoverProgress, setHoverProgress)

    def getPressProgress(self) -> float:
        return self._press

    def setPressProgress(self, value: float) -> None:
        self._press = float(value)
        self.update()

    pressProgress = Property(float, getPressProgress, setPressProgress)

    def enterEvent(self, event) -> None:
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        self._mouse_pos = None
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:
        self._mouse_pos = event.position()
        self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press)
        self._press_anim.setEndValue(1.0)
        self._press_anim.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press)
        self._press_anim.setEndValue(0.0)
        self._press_anim.start()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        lift = self._hover * 1.4 - self._press * 1.4
        shrink = self._press * 0.8
        rect = QRectF(self.rect()).adjusted(2 + shrink, 2 - lift, -2 - shrink, -2 - lift)
        radius = rect.width() / 2.0

        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, QColor(255, 255, 255, 48 + int(42 * self._hover)))
        grad.setColorAt(0.45, QColor(36, 46, 84, 175))
        grad.setColorAt(1.0, QColor(16, 22, 42, 210))

        edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
        edge.setColorAt(0.0, _lerp_color(QColor(255, 255, 255, 110), QColor(112, 225, 209, 220), self._hover))
        edge.setColorAt(1.0, _lerp_color(QColor(167, 139, 250, 85), QColor(255, 158, 175, 195), self._hover))

        painter.setPen(QPen(QBrush_from(edge), 1.15 + 0.35 * self._hover))
        painter.setBrush(grad)
        painter.drawEllipse(rect)

        shine = QRadialGradient(rect.left() + rect.width() * 0.3, rect.top() + rect.height() * 0.22, rect.width() * 0.55)
        shine.setColorAt(0.0, QColor(255, 255, 255, 95 + int(55 * self._hover)))
        shine.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shine)
        painter.drawEllipse(rect.adjusted(1, 1, -1, -1))

        if self._mouse_pos is not None and self.underMouse():
            spot = QRadialGradient(self._mouse_pos, radius * 1.1)
            spot.setColorAt(0.0, QColor(255, 255, 255, 80))
            spot.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(spot)
            painter.drawEllipse(rect.adjusted(1, 1, -1, -1))

        if self.hasFocus():
            painter.setPen(QPen(QColor(112, 225, 209, 210), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rect.adjusted(-1, -1, 1, 1))

        # Vector gear icon rotated smoothly on hover
        painter.save()
        painter.translate(rect.center())
        painter.rotate(self._hover * 28.0)

        gear_color = _lerp_color(QColor(225, 234, 252, 235), QColor(112, 225, 209, 255), self._hover)
        painter.setPen(QPen(gear_color, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        teeth = 8
        outer_r = 7.4
        inner_r = 5.3
        path = QPainterPath()
        for i in range(teeth * 2):
            angle = (i * math.pi) / teeth
            r = outer_r if i % 2 == 0 else inner_r
            pt = QPointF(math.cos(angle) * r, math.sin(angle) * r)
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)
        painter.restore()

    def set_theme(
        self,
        colors: Mapping[str, str],
        theme_id: str | None = None,
    ) -> None:
        """Apply the selected theme to the settings button."""

        self._theme_id = theme_id

        secondary = QColor(
            colors.get("secondary", "#c7b6ff")
        )
        secondary.setAlpha(125)

        self._shadow.setColor(
            _lerp_color(
                QColor(0, 0, 0, 100),
                secondary,
                self._hover,
            )
        )

        self.update()


def QBrush_from(grad: QLinearGradient):
    return QBrush(grad)


class BubbleNavHeader(QWidget):
    """Full-width inflated Bubble Liquid Glass navigation header."""

    def __init__(
        self,
        categories: Sequence[tuple[str, str]],
        *,
        initial_category: str,
        on_category_changed,
        on_settings_clicked,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("headerBar")
        self.setFixedHeight(58)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self._mouse_pos: QPointF | None = None

        row = QHBoxLayout(self)
        row.setContentsMargins(20, 6, 20, 6)
        row.setSpacing(10)

        icon = QLabel("◐", self)
        icon.setObjectName("appIcon")
        icon.setStyleSheet("QLabel#appIcon { color: #c3a0ff; font-size: 22px; font-weight: 700; background: transparent; }")
        row.addWidget(icon)

        title = RadialGradientLabel("AnimeVault", self)
        title.setObjectName("appTitle")
        title.setStyleSheet("QLabel#appTitle { font-size: 21px; font-weight: 700; background: transparent; }")
        row.addWidget(title)

        row.addSpacing(12)

        self.nav_buttons: dict[str, BubbleNavButton] = {}
        for cat_key, label in categories:
            btn = BubbleNavButton(label, self)
            btn.clicked.connect(lambda _checked=False, c=cat_key: on_category_changed(c))
            self.nav_buttons[cat_key] = btn
            row.addWidget(btn)

        if initial_category in self.nav_buttons:
            self.nav_buttons[initial_category].setChecked(True)

        row.addStretch(1)

        self.settings_button = BubbleSettingsButton(self)
        self.settings_button.clicked.connect(on_settings_clicked)
        row.addWidget(self.settings_button)

        # Summary KPI row (moved out of the library toolbar into the header).
        self._header_summary_pills: dict[str, QLabel] = {}
        row.addSpacing(6)
        summary_scroll = QScrollArea(self)
        summary_scroll.setObjectName("headerSummaryScroll")
        summary_scroll.setWidgetResizable(True)
        summary_scroll.setFixedHeight(36)
        summary_scroll.setFrameShape(QFrame.Shape.NoFrame)
        summary_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        summary_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        summary_scroll.viewport().setStyleSheet("background: transparent; border: none;")
        summary_content = QWidget(summary_scroll)
        summary_content.setObjectName("headerSummaryContent")
        summary_layout = QHBoxLayout(summary_content)
        summary_layout.setContentsMargins(6, 2, 6, 2)
        summary_layout.setSpacing(10)
        for key, label in DEFAULT_SUMMARY_FIELDS:
            pill = QLabel(summary_content)
            pill.setObjectName(f"headerSummaryPill_{key}")
            pill.setMinimumWidth(80)
            pill.setStyleSheet(
                "QLabel { color: #e4efa8; background: transparent; border: 0; "
                "font-size: 9pt; font-weight: 800; background: rgba(255,255,255,30); "
                "border-radius: 9px; padding: 3px 8px; }"
            )
            self._header_summary_pills[key] = pill
            summary_layout.addWidget(pill)
        summary_layout.addStretch(1)
        summary_content.setLayout(summary_layout)
        summary_scroll.setWidget(summary_content)
        row.addWidget(summary_scroll, 0)

    def mouseMoveEvent(self, event) -> None:
        self._mouse_pos = event.position()
        self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._mouse_pos = None
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = QRectF(self.rect()).adjusted(10, 4, -10, -4)
        radius = rect.height() / 2.0

        # Soft drop shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 88))
        painter.drawRoundedRect(rect.adjusted(0, 2, 0, 3), radius, radius)

        # Inflated dark glass capsule background
        bg = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        bg.setColorAt(0.0, QColor(34, 46, 82, 205))
        bg.setColorAt(0.35, QColor(20, 27, 48, 215))
        bg.setColorAt(1.0, QColor(12, 17, 32, 228))

        rim = QLinearGradient(rect.topLeft(), rect.bottomRight())
        rim.setColorAt(0.0, QColor(255, 255, 255, 130))
        rim.setColorAt(0.35, QColor(112, 225, 209, 95))
        rim.setColorAt(0.7, QColor(167, 139, 250, 95))
        rim.setColorAt(1.0, QColor(255, 158, 175, 110))

        painter.setPen(QPen(QBrush_from(rim), 1.2))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        # Top dome reflection
        dome = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + rect.height() * 0.5))
        dome.setColorAt(0.0, QColor(255, 255, 255, 48))
        dome.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dome)
        painter.drawRoundedRect(rect.adjusted(2, 1, -2, -rect.height() * 0.45), radius - 2, radius - 2)

        # Subtle caustic cyan/violet glow at left/right edges
        caustic = QRadialGradient(rect.left() + rect.width() * 0.12, rect.bottom(), rect.width() * 0.35)
        caustic.setColorAt(0.0, QColor(167, 139, 250, 36))
        caustic.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(caustic)
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)
        if self._mouse_pos is not None and self.underMouse():
            spot = QRadialGradient(self._mouse_pos, 150.0)
            spot.setColorAt(0.0, QColor(255, 255, 255, 34))
            spot.setColorAt(0.55, QColor(112, 225, 209, 14))
            spot.setColorAt(1.0, QColor(255, 255, 255, 0))

            painter.setBrush(spot)
            painter.drawRoundedRect(
                rect.adjusted(1, 1, -1, -1),
                radius - 1,
                radius - 1,
            )

    def set_theme(
        self,
        colors: Mapping[str, str],
        theme_id: str | None = None,
    ) -> None:
        self._theme_id = theme_id
        self._colors = dict(colors)

        self._current_surface = colors.get(
            "surface",
            colors.get("bg", "#0a0c10"),
        )
        self._current_accent = colors.get("accent", "#a3eee2")
        self._current_text = colors.get("text", "#f4f6fb")

        for btn in self.nav_buttons.values():
            btn.setStyleSheet(_nav_tab_stylesheet(colors))
            btn.set_theme(colors, theme_id)

        if self.settings_button is not None:
            self.settings_button.setStyleSheet(
                "QPushButton { background: transparent; border: 0; padding: 0; }"
            )
            self.settings_button.set_theme(colors, theme_id)

        for pill in self._header_summary_pills.values():
            pill.setStyleSheet(_pill_stylesheet(colors))
            pill.update()

        self.update()

        # Cursor-following ambient specular highlight
        if self._mouse_pos is not None and self.underMouse():
            spot = QRadialGradient(self._mouse_pos, 150.0)
            spot.setColorAt(0.0, QColor(255, 255, 255, 34))
            spot.setColorAt(0.55, QColor(112, 225, 209, 14))
            spot.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(spot)
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)
