#!/usr/bin/env python3
"""Fix the set_theme and mouseMoveEvent duplicates in bubble_nav_header.py."""

import sys

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 1: Remove the bad set_theme from BubbleSettingsButton
# It's at line 405, followed by 'def mouseMoveEvent' at line 405 (duplicate)
# The bad set_theme has the old implementation

bad_start_marker = '    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this header and all its child widgets.'
bad_start = content.find(bad_start_marker, 350)
if bad_start == -1:
    print('ERROR: bad set_theme not found')
    sys.exit(1)

bad_end_marker = '    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'
bad_end = content.find(bad_end_marker, bad_start + 1)
if bad_end == -1:
    bad_end = content.find('    def mouseMoveEvent(self, event) -> None:', bad_start + 1)
    if bad_end == -1:
        print('ERROR: bad set_theme end not found')
        sys.exit(1)

# Remove the bad set_theme
content = content[:bad_start] + content[bad_end:]
print('Removed bad set_theme from BubbleSettingsButton')

# Fix 2: Add correct set_theme to BubbleSettingsButton
settings_set_theme = """    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
        \"\"\"Apply a theme palette to this settings button.

        Updates the shadow colour to match the selected palette.
        \"\"\"
        self._theme_id = theme_id
        theme = get_theme()
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), theme.accent_secondary, self._hover))
        self.update()

    def mouseMoveEvent(self, event) -> None:"""

# Find the mouseMoveEvent in BubbleSettingsButton
settings_mouse = content.find('    def mouseMoveEvent(self, event) -> None:', 310)
if settings_mouse != -1:
    # Replace the duplicate mouseMoveEvent with the correct one
    content = content[:settings_mouse] + settings_set_theme + content[settings_mouse + len('    def mouseMoveEvent(self, event) -> None:'):]
    print('Added correct set_theme to BubbleSettingsButton')

# Fix 3: Remove duplicate mouseMoveEvent in BubbleNavHeader
dup_mouse = '    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'
if dup_mouse in content:
    content = content.replace(dup_mouse, '    def mouseMoveEvent(self, event) -> None:', 1)
    print('Removed duplicate mouseMoveEvent in BubbleNavHeader')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
