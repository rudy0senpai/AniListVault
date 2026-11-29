#!/usr/bin/env python3
"""Fix the set_theme and mouseMoveEvent duplicates in bubble_nav_header.py."""

import sys

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Remove the bad set_theme from BubbleSettingsButton
# The bad set_theme is from line 395 to line 431 (before mouseMoveEvent at line 432)
# It has the old implementation (with self.nav_buttons, self.settings_button, etc.)

bad_start_marker = '    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this header and all its child widgets.'
bad_start = content.find(bad_start_marker, 300)
if bad_start == -1:
    print('ERROR: bad set_theme not found')
    sys.exit(1)

bad_end_marker = '    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'
bad_end = content.find(bad_end_marker, bad_start + 1)
if bad_end == -1:
    print('ERROR: bad set_theme end not found')
    sys.exit(1)

# Remove the bad set_theme
content = content[:bad_start] + content[bad_end:]
print('Removed bad set_theme from BubbleSettingsButton')

# 2. Add set_theme to BubbleSettingsButton (updates only its own widget)
settings_set_theme = '''    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
        """Apply a theme palette to this settings button.

        Updates the shadow colour to match the selected palette.
        """
        self._theme_id = theme_id
        theme = get_theme()
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), theme.accent_secondary, self._hover))
        self.update()

    def mouseMoveEvent(self, event) -> None:'''

# Find the next mouseMoveEvent after BubbleSettingsButton
next_mouse = content.find('    def mouseMoveEvent(self, event) -> None:', 430)
if next_mouse != -1:
    # The current mouseMoveEvent is the first one (the bad one)
    # Replace the bad mouseMoveEvent with the correct one
    content = content[:next_mouse] + settings_set_theme + content[next_mouse + len('    def mouseMoveEvent(self, event) -> None:'):]

print('Added set_theme to BubbleSettingsButton')

# 3. Add set_theme to BubbleNavHeader
header_set_theme = '''    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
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
# The BubbleNavHeader class starts at line 608
# It has mouseMoveEvent at line 692

# Find the second mouseMoveEvent (in BubbleNavHeader)
# The first mouseMoveEvent is the duplicate in BubbleSettingsButton
# The second is the original in BubbleNavHeader

# Find all mouseMoveEvent occurrences
mouse_events = [m.start() for m in __import__('re').finditer(r'    def mouseMoveEvent\(self, event\) -> None:', content)]
print(f'Mouse event count: {len(mouse_events)}')

if len(mouse_events) >= 3:
    # The third one is in BubbleNavHeader
    third_mouse = mouse_events[2]
    content = content[:third_mouse] + header_set_theme + content[third_mouse:]
    print('Added set_theme to BubbleNavHeader')
else:
    print(f'Not enough mouse events found: {len(mouse_events)}')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
