#!/usr/bin/env python3
"""Add theme support to bubble_nav_header.py.

This script adds:
1. set_theme() to BubbleNavButton (updates only its own shadow)
2. set_theme() to BubbleSettingsButton (updates only its own shadow)
3. set_theme() to BubbleNavHeader (propagates to all child widgets)
"""

import sys

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# 1. Add set_theme to BubbleNavButton
# ============================================================
# The set_theme method should be added AFTER the mouseMoveEvent method
# in BubbleNavButton (before the next class or the first method after it)

bubble_nav_button_set_theme = '''    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
        """Apply a theme palette to this bubble button.

        Updates the shadow colour to match the selected palette.
        """
        self._theme_id = theme_id
        theme = get_theme()
        if self._active > 0.2:
            glow = QColor(112, 225, 209, 115)
            self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 95), glow, self._active))
        else:
            self._shadow.setColor(QColor(0, 0, 0, 95))
        self.update()

    def mouseMoveEvent(self, event) -> None:'''

# Find BubbleNavButton's mouseMoveEvent (first occurrence)
first_mouse = content.find('    def mouseMoveEvent(self, event) -> None:')
if first_mouse != -1:
    content = content[:first_mouse] + bubble_nav_button_set_theme + content[first_mouse:]
    print('Added set_theme to BubbleNavButton')
else:
    print('ERROR: bubble_nav_button mouseMoveEvent not found')

# ============================================================
# 2. Add set_theme to BubbleSettingsButton
# ============================================================
# The set_theme method should be added AFTER the mouseMoveEvent method
# in BubbleSettingsButton

bubble_settings_set_theme = '''    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
        """Apply a theme palette to this settings button.

        Updates the shadow colour to match the selected palette.
        """
        self._theme_id = theme_id
        theme = get_theme()
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), theme.accent_secondary, self._hover))
        self.update()

    def mouseMoveEvent(self, event) -> None:'''

# Find the next mouseMoveEvent after BubbleNavButton's mouseMoveEvent
# This is BubbleSettingsButton's mouseMoveEvent
next_mouse = content.find('    def mouseMoveEvent(self, event) -> None:', first_mouse + 1)
if next_mouse != -1:
    content = content[:next_mouse] + bubble_settings_set_theme + content[next_mouse + len('    def mouseMoveEvent(self, event) -> None:'):]
    print('Added set_theme to BubbleSettingsButton')
else:
    print('ERROR: bubble_settings mouseMoveEvent not found')

# ============================================================
# 3. Add set_theme to BubbleNavHeader
# ============================================================
# The set_theme method should be added AFTER the mouseMoveEvent method
# in BubbleNavHeader (before the end of the class)

bubble_nav_header_set_theme = '''    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
        """Apply a theme palette to this header and all its child widgets.

        The header retains the supplied palette and propagates it down to
        every child custom widget so they repaint with the new colours
        immediately, without restarting the application.

        Args:
            colors: A mapping of palette fields -- bg, surface, accent,
                secondary, text -- plus optional derived variants.  All
                values are strings with # hex prefixes.
            theme_id: Optional identifier for the theme (e.g. Tokyo Night).
                Stored on the header for debugging and future use.
        """
        self._theme_id = theme_id
        self._colors = dict(colors)
        self._current_surface = colors.get('surface', self._colors.get('bg', '#0a0c10'))
        self._current_accent = colors.get('accent', '#a3eee2')
        self._current_text = colors.get('text', '#f4f6fb')

        # Apply stylesheets to child widgets so they recolor immediately.
        for btn in self.nav_buttons.values():
            btn.setStyleSheet(_nav_tab_stylesheet(colors))
        for btn in self.nav_buttons.values():
            btn._update_shadow_colours()
            btn.update()
        if self.settings_button is not None:
            self.settings_button.setStyleSheet(
                'QPushButton { background: transparent; border: 0; padding: 0; }'
            )
            self.settings_button._update_shadow_colours()
            self.settings_button.update()
        for pill in self._header_summary_pills.values():
            pill.setStyleSheet(_pill_stylesheet(colors))
            pill.update()
        self.update()

    def mouseMoveEvent(self, event) -> None:'''

# Find the BubbleNavHeader class and add set_theme before its mouseMoveEvent
# The BubbleNavHeader class starts at line 570 (or wherever it starts)
# It has mouseMoveEvent at line 654 (or wherever it is)

# Find the last mouseMoveEvent (in BubbleNavHeader)
last_mouse = content.rfind('    def mouseMoveEvent(self, event) -> None:')
if last_mouse != -1:
    # The last mouseMoveEvent should be in BubbleNavHeader
    # But we need to make sure we're not modifying the wrong one
    # The BubbleNavHeader class ends at the end of the file (it's the last class)
    # So the last mouseMoveEvent should be the one we want
    content = content[:last_mouse] + bubble_nav_header_set_theme + content[last_mouse:]
    print('Added set_theme to BubbleNavHeader')
else:
    print('ERROR: bubble_nav_header mouseMoveEvent not found')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
