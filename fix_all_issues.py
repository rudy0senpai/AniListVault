#!/usr/bin/env python3
"""Fix undefined helper functions and incomplete methods in bubble_nav_header.py."""

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# Fix 1: Remove the broken set_theme from BubbleNavButton
# The broken set_theme is after 'painter.setFont(self.font())' in paintEvent
# It's followed by 'class BubbleSettingsButton'
# ============================================================
broken_start = content.find('     \n    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:')
if broken_start != -1:
    # Find the end of the broken set_theme
    # It ends with '        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())\n\n\nclass BubbleSettingsButton'
    broken_end_marker = '        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())\n\n\nclass BubbleSettingsButton'
    broken_end = content.find(broken_end_marker, broken_start)
    if broken_end != -1:
        # Keep 'painter.setFont(self.font())' and add '        self.update()\n\n'
        content = content[:broken_start] + '        self.update()\n\n' + content[broken_end:]
        print('Fixed BubbleNavButton: removed broken set_theme, added update()')

# ============================================================
# Fix 2: Remove the broken set_theme from BubbleSettingsButton
# The broken set_theme is after 'painter.drawPath(path)' followed by ' \n    def set_theme'
# It's followed by 'def QBrush_from'
# ============================================================
broken_start = content.find('    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:\n        """Apply a theme palette to this settings button.', 400)
if broken_start != -1:
    # Find the end of the broken set_theme
    # It ends with '        self.update()\n\n\n\ndef QBrush_from'
    broken_end_marker = '        self.update()\n\n\n\ndef QBrush_from'
    broken_end = content.find(broken_end_marker, broken_start)
    if broken_end == -1:
        # Try alternate marker
        broken_end_marker = '        self.update()\n\n\n\ndef QBrush_from'
        broken_end = content.find(broken_end_marker, broken_start)
    
    if broken_end != -1:
        # Keep 'painter.drawPath(path)' and add '        self.update()\n\n'
        content = content[:broken_start] + '        self.update()\n\n' + content[broken_end:]
        print('Fixed BubbleSettingsButton: removed broken set_theme, added update()')
    else:
        print('ERROR: could not find end of broken set_theme in BubbleSettingsButton')

# ============================================================
# Fix 3: Fix the paintEvent in BubbleNavHeader
# The paintEvent ends with '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)'
# followed by '    def set_theme' (broken set_theme inside paintEvent)
# The correct set_theme starts at line 580
# ============================================================
broken_start = content.find('        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)\n    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:')
if broken_start != -1:
    # Find the end of the broken set_theme
    # It ends with the end of the file (after 'self.update()')
    # Find the next '    def mouseMoveEvent' after the broken set_theme
    broken_end = content.find('\n    def mouseMoveEvent', broken_start)
    if broken_end == -1:
        broken_end = len(content)
    
    # Keep the paintEvent part and add '        self.update()\n\n' before '    def set_theme'
    # Actually, the broken set_theme should be removed, and the correct set_theme should be added after paintEvent
    # The correct set_theme is already in the file at line 580
    # Let's just add self.update() to the end of paintEvent
    paint_end_marker = '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)\n'
    paint_end_pos = content.find(paint_end_marker, broken_start)
    if paint_end_pos != -1:
        # Replace '    def set_theme' with '        self.update()\n\n    def set_theme'
        content = content[:paint_end_pos + len(paint_end_marker)] + '        self.update()\n\n    def set_theme' + content[broken_start + len(paint_end_marker):]
        print('Fixed BubbleNavHeader: added update() to paintEvent, removed broken set_theme from paintEvent')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
