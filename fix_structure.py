#!/usr/bin/env python3
"""Fix the set_theme and mouseMoveEvent duplicates in bubble_nav_header.py."""

import re

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Remove the duplicate set_theme at line 203 (the bad one with old implementation)
# The bad set_theme is followed by another set_theme at line 240 (actually mouseMoveEvent)
# So the pattern is: 'def set_theme(...old impl...)def set_theme(...' 

# The bad set_theme has the old implementation (with self.nav_buttons references)
# We want to remove the bad one, keeping the new one at line 188

# Find the first set_theme (good one at line 188)
good_set_theme_start = content.find('    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this header')

# Find the second set_theme (bad one at line 203)
# It starts with the same signature but has the old implementation
bad_set_theme_start = content.find('    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this header', good_set_theme_start + 1)

if good_set_theme_start != -1 and bad_set_theme_start != -1:
    # The bad set_theme ends with '        self.update()\n\n    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'
    # Find the end of the bad set_theme
    bad_end_marker = '    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'
    bad_end = content.find(bad_end_marker, bad_set_theme_start)
    
    if bad_end != -1:
        # The bad set_theme is from bad_set_theme_start to bad_end
        # Replace it with the good set_theme
        good_set_theme = content[good_set_theme_start:bad_set_theme_start]
        content = content[:bad_set_theme_start] + good_set_theme + content[bad_end:]
        print('Removed duplicate set_theme')
    else:
        print('ERROR: bad_end not found')
else:
    print('ERROR: set_theme not found')

# 2. Remove the duplicate mouseMoveEvent at line 240 (in BubbleSettingsButton)
# The pattern is: '    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'
# We want to keep only one

dup_mouse_pattern = '    def mouseMoveEvent(self, event) -> None:    def mouseMoveEvent(self, event) -> None:'

if dup_mouse_pattern in content:
    # Replace with just one mouseMoveEvent
    content = content.replace(dup_mouse_pattern, '    def mouseMoveEvent(self, event) -> None:', 1)
    print('Removed duplicate mouseMoveEvent (BubbleSettingsButton)')
    # Check if there's another duplicate
    if dup_mouse_pattern in content:
        content = content.replace(dup_mouse_pattern, '    def mouseMoveEvent(self, event) -> None:', 1)
        print('Removed duplicate mouseMoveEvent (BubbleNavHeader)')

# 3. Verify the structure
set_theme_count = content.count('def set_theme(self, colors: Mapping[str, str]')
mouse_event_count = content.count('def mouseMoveEvent(self, event) -> None:')
print(f'set_theme count: {set_theme_count}')
print(f'mouseMoveEvent count: {mouse_event_count}')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('Done. File length:', len(content))
