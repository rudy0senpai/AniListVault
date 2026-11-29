#!/usr/bin/env python3
"""Remove duplicate set_theme from BubbleNavButton in bubble_nav_header.py."""

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# Find the first set_theme (good one at line 188)
good_set_theme_start = content.find('    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this bubble button.')
if good_set_theme_start == -1:
    print('ERROR: good set_theme not found')
    exit(1)

# Find the second set_theme (bad duplicate at line 203)
bad_set_theme_start = content.find('    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this bubble button.', good_set_theme_start + 1)
if bad_set_theme_start == -1:
    print('No duplicate set_theme found')
    exit(0)

# Find the end of the bad set_theme
# It ends with '        self.update()\n\n    def mouseMoveEvent(self, event) -> None:'
# But the next mouseMoveEvent is at line 240 (duplicate) and line 431 (duplicate)
# The bad set_theme ends before the first duplicate mouseMoveEvent

# Let me find the bad set_theme's end by looking for the next method after it
# The bad set_theme is followed by 'def mouseMoveEvent' at line 240 (duplicate)
# The good set_theme is followed by 'def mouseMoveEvent' at line 240 (also duplicate)

# Actually, let me just find the text between the two set_theme methods
# and remove the bad one

# The bad set_theme starts right after the good one ends
# The good set_theme ends with '        self.update()\n\n'
# The bad set_theme starts with '    def set_theme(self, colors: Mapping[str, str]'

# Let me find the exact text to remove
# The bad set_theme is the second one (line 203), which has the old implementation

# Find the end of the bad set_theme
bad_end = content.find('    def mouseMoveEvent(self, event) -> None:', bad_set_theme_start + 1)
if bad_end == -1:
    print('ERROR: bad set_theme end not found')
    exit(1)

# The bad set_theme spans from bad_set_theme_start to bad_end
# Replace it with just the good set_theme's ending
# Actually, we need to remove the bad set_theme entirely
# The good set_theme ends with '        self.update()\n\n'
# The bad set_theme starts with '    def set_theme(self, colors: Mapping[str, str]'

# Find the good set_theme's end
good_set_theme = content[good_set_theme_start:bad_set_theme_start]
# Find the end of the good set_theme (it ends with '        self.update()\n\n')
good_end = good_set_theme.find('        self.update()\n\n')
if good_end == -1:
    print('ERROR: good set_theme end not found')
    exit(1)
good_set_theme_end = good_set_theme_start + good_end + len('        self.update()\n\n')

# The bad set_theme is from bad_set_theme_start to bad_end
# We want to keep the good set_theme and remove the bad one
# So we remove: content[bad_set_theme_start:bad_end]

# But we also need to remove the duplicate '        self.update()\n\n' that follows the good set_theme
# The good set_theme ends with '        self.update()\n\n'
# The bad set_theme starts with '    def set_theme(self, colors: Mapping[str, str]'

# Remove the bad set_theme
bad_set_theme_text = content[bad_set_theme_start:bad_end]
content = content[:bad_set_theme_start] + content[bad_end:]

print('Removed duplicate set_theme')
print('File length:', len(content))
with open(target, 'w', encoding='utf-8') as f:
    f.write(content)
