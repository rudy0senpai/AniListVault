#!/usr/bin/env python3
"""Add set_theme to BubbleNavHeader, BubbleNavButton, BubbleSettingsButton."""

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# 1. Add set_theme to BubbleNavButton
# Find the end of the paintEvent of BubbleNavButton (before 'class BubbleSettingsButton')
# ============================================================
class_settings_pos = content.find('class BubbleSettingsButton(QPushButton):', 258)
if class_settings_pos == -1:
    print('ERROR: BubbleSettingsButton class not found')
    exit(1)

# Find the end of the paintEvent of BubbleNavButton
# The paintEvent ends with '    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())'
# followed by a blank line
paint_event_end_marker = '    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())'
paint_event_end = content.find(paint_event_end_marker, 48)  # Search from start of file
if paint_event_end == -1:
    print('ERROR: paintEvent end marker not found')
    exit(1)

# Add set_theme after the paintEvent (after the blank line)
bubble_nav_button_set_theme = (
    '\n'
    '    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n'
    '        """Apply a theme palette to this bubble button.\n'
    '\n'
    '        Updates the shadow colour to match the selected palette.\n'
    '        """\n'
    '        self._theme_id = theme_id\n'
    '        theme = get_theme()\n'
    '        if self._active > 0.2:\n'
    '            glow = QColor(112, 225, 209, 115)\n'
    '            self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 95), glow, self._active))\n'
    '        else:\n'
    '            self._shadow.setColor(QColor(0, 0, 0, 95))\n'
    '        self.update()\n'
    '\n'
)

content = content[:paint_event_end + 1] + bubble_nav_button_set_theme + content[paint_event_end + 1:]
print('Added set_theme to BubbleNavButton')

# ============================================================
# 2. Add set_theme to BubbleSettingsButton
# Find the end of the paintEvent of BubbleSettingsButton (before 'def QBrush_from')
# ============================================================
q_brush_pos = content.find('def QBrush_from(grad: QLinearGradient):')
if q_brush_pos == -1:
    print('ERROR: QBrush_from not found')
    exit(1)

# Find the end of the paintEvent of BubbleSettingsButton
# The paintEvent ends with '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)'
# followed by a blank line
paint_event_end_marker = '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)'
paint_event_end = content.find(paint_event_end_marker, 272)  # Search from BubbleSettingsButton class
if paint_event_end == -1:
    print('ERROR: paintEvent end marker not found in BubbleSettingsButton')
    exit(1)

bubble_settings_set_theme = (
    '\n'
    '    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n'
    '        """Apply a theme palette to this settings button.\n'
    '\n'
    '        Updates the shadow colour to match the selected palette.\n'
    '        """\n'
    '        self._theme_id = theme_id\n'
    '        theme = get_theme()\n'
    '        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), theme.accent_secondary, self._hover))\n'
    '        self.update()\n'
    '\n'
)

content = content[:paint_event_end + 1] + bubble_settings_set_theme + content[paint_event_end + 1:]
print('Added set_theme to BubbleSettingsButton')

# ============================================================
# 3. Add set_theme to BubbleNavHeader
# Find the end of the paintEvent of BubbleNavHeader (at the end of the file)
# ============================================================
last_paint = content.rfind('    def paintEvent(self, _event) -> None:')
if last_paint == -1:
    print('ERROR: paintEvent not found in BubbleNavHeader')
    exit(1)

# Find the end of the paintEvent method
# The paintEvent ends with '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)'
# followed by a blank line
paint_event_end_marker = '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)'
paint_event_end = content.find(paint_event_end_marker, last_paint)
if paint_event_end == -1:
    print('ERROR: paintEvent end marker not found in BubbleNavHeader')
    exit(1)

# Find the next blank line after the paintEvent end marker
after_paint_event = content.find('\n\n', paint_event_end + len(paint_event_end_marker))

bubble_nav_header_set_theme = (
    '\n'
    '    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n'
    '        """Apply a theme palette to this header and all its child widgets.\n'
    '\n'
    '        The header retains the supplied palette and propagates it down to\n'
    '        every child custom widget so they repaint with the new colours\n'
    '        immediately, without restarting the application.\n'
    '\n'
    '        Args:\n'
    '            colors: A mapping of palette fields -- bg, surface, accent,\n'
    '                secondary, text -- plus optional derived variants.  All\n'
    '                values are strings with # hex prefixes.\n'
    '            theme_id: Optional identifier for the theme (e.g. Tokyo Night).\n'
    '                Stored on the header for debugging and future use.\n'
    '        """\n'
    '        self._theme_id = theme_id\n'
    '        self._colors = dict(colors)\n'
    '        self._current_surface = colors.get("surface", self._colors.get("bg", "#0a0c10"))\n'
    '        self._current_accent = colors.get("accent", "#a3eee2")\n'
    '        self._current_text = colors.get("text", "#f4f6fb")\n'
    '\n'
    '        # Apply stylesheets to child widgets so they recolor immediately.\n'
    '        for btn in self.nav_buttons.values():\n'
    '            btn.setStyleSheet(_nav_tab_stylesheet(colors))\n'
    '            btn._update_shadow_colours()\n'
    '            btn.update()\n'
    '        if self.settings_button is not None:\n'
    '            self.settings_button.setStyleSheet(\n'
    '                "QPushButton { background: transparent; border: 0; padding: 0; }"\n'
    '            )\n'
    '            self.settings_button._update_shadow_colours()\n'
    '            self.settings_button.update()\n'
    '        for pill in self._header_summary_pills.values():\n'
    '            pill.setStyleSheet(_pill_stylesheet(colors))\n'
    '            pill.update()\n'
    '        self.update()\n'
    '\n'
)

# Use the position after the paintEvent end marker (or end of file)
insert_pos = after_paint_event if after_paint_event != -1 else len(content)
content = content[:insert_pos] + bubble_nav_header_set_theme + content[insert_pos:]
print('Added set_theme to BubbleNavHeader')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
