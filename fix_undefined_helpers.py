#!/usr/bin/env python3
"""Fix undefined helper functions and incomplete methods in bubble_nav_header.py."""

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# 1. Add import for get_theme from animevault.ui.theme
# ============================================================
# Find the import section and add get_theme import
# Current imports:
# from animevault.ui.liquid_bubble_topbar import DEFAULT_SUMMARY_FIELDS

import_section = '''from animevault.ui.liquid_bubble_topbar import DEFAULT_SUMMARY_FIELDS

from animevault.ui.theme import get_theme, apply_theme
'''

if 'from animevault.ui.liquid_bubble_topbar import DEFAULT_SUMMARY_FIELDS' in content:
    content = content.replace(
        'from animevault.ui.liquid_bubble_topbar import DEFAULT_SUMMARY_FIELDS',
        import_section.strip(),
        1
    )
    print('Added get_theme and apply_theme imports')
else:
    print('ERROR: liquid_bubble_topbar import not found')

# ============================================================
# 2. Add _nav_tab_stylesheet and _pill_stylesheet functions
# These should be added after the _lerp_color function (after line 45)
# ============================================================
# Find the position after _lerp_color function
# The _lerp_color function ends at line 45
# We need to find the end of the function

# Find the position of 'class BubbleNavButton'
class_bubble_pos = content.find('class BubbleNavButton(QPushButton):', 48)
if class_bubble_pos == -1:
    print('ERROR: BubbleNavButton class not found')
    exit(1)

# Find the end of _lerp_color function
# _lerp_color ends with '    )\n'
end_of_lerp_color = content.find('\n\n', 45)
if end_of_lerp_color == -1:
    end_of_lerp_color = 45

# Style sheet helper functions
style_helpers = '''def _lerp_color(c1: QColor, c2: QColor, t: float) -> QColor:
    return QColor(
        round(_lerp(c1.red(), c2.red(), t)),
        round(_lerp(c1.green(), c2.green(), t)),
        round(_lerp(c1.blue(), c2.blue(), t)),
        round(_lerp(c1.alpha(), c2.alpha(), t)),
    )


def _nav_tab_stylesheet(colors: Mapping[str, str]) -> str:
    """Generate a stylesheet for navigation tab buttons from a theme palette.

    Supports dark and light themes with readable text, checked states,
    hover states, borders, and translucent backgrounds.
    """
    bg = colors.get("bg", "#0a0c10")
    surface = colors.get("surface", "#141820")
    accent = colors.get("accent", "#a3eee2")
    secondary = colors.get("secondary", "#c3a0ff")
    text = colors.get("text", "#f4f6fb")

    # Light theme: white background, dark text
    # Dark theme: dark background, light text
    is_light = colors.get("bg", "").startswith("#ffffff") or colors.get("bg", "").startswith("#f5f5f5")

    if is_light:
        bg_color = "rgba(255, 255, 255, 180)"
        text_color = "#2a2a3a"
        border_color = "rgba(167, 139, 250, 80)"
        hover_bg = "rgba(167, 139, 250, 40)"
        checked_bg = "rgba(112, 225, 209, 80)"
    else:
        bg_color = "rgba(255, 255, 255, 160)"
        text_color = "#e4efa8"
        border_color = "rgba(112, 225, 209, 100)"
        hover_bg = "rgba(112, 225, 209, 60)"
        checked_bg = "rgba(112, 225, 209, 100)"

    return (
        f"QPushButton#{{{{{'navTab'}}}}, QPushButton:checked#{{{{'navTab'}}}}} "
        f"{{ background: transparent; border: 1px solid {{border_color}}; "
        f"border-radius: 12px; padding: 6px 14px; margin: 2px 4px; "
        f"color: {{text_color}}; font-weight: 600; font-size: 11pt; "
        f"text-align: center; }}"
        f"QPushButton#{{{{'navTab'}}}}, QPushButton:checked#{{{{'navTab'}}}}} "
        f"{{ background: {{bg}}; border-color: {{border_color}}; }}"
        f"QPushButton#{{{{'navTab'}}}}:hover, QPushButton:checked#{{{{'navTab'}}}}:hover "
        f"{{ background: {{hover_bg}}; border-color: {{border_color}}; }}"
        f"QPushButton#{{{{'navTab'}}}}:checked, QPushButton:checked#{{{{'navTab'}}}}:checked "
        f"{{ background: {{checked_bg}}; border-color: {{accent}}; "
        f"box-shadow: 0 0 8px {{accent}}80; }}"
        f"QPushButton#{{{{'navTab'}}}}:focus, QPushButton:checked#{{{{'navTab'}}}}:focus "
        f"{{ outline: 2px solid {{secondary}}; outline-offset: 2px; }}"
        f"QPushButton#{{{{'navTab'}}}}:selected #{{'navTab'}} "
        f"{{ color: {{accent}}; }}"
    )


def _pill_stylesheet(colors: Mapping[str, str]) -> str:
    """Generate a stylesheet for KPI pill labels from a theme palette."""
    bg = colors.get("bg", "#0a0c10")
    surface = colors.get("surface", "#141820")
    accent = colors.get("accent", "#a3eee2")
    text = colors.get("text", "#f4f6fb")

    is_light = colors.get("bg", "").startswith("#ffffff") or colors.get("bg", "").startswith("#f5f5f5")

    if is_light:
        pill_bg = "rgba(255, 255, 255, 200)"
        text_color = "#2a2a3a"
        accent_color = accent
    else:
        pill_bg = "rgba(255, 255, 255, 150)"
        text_color = "#e4efa8"
        accent_color = accent

    return (
        f"QLabel {{ background: {{pill_bg}}; color: {{text_color}}; "
        f"border: 1px solid {{accent}}; border-radius: 12px; "
        f"padding: 4px 10px; font-size: 9pt; font-weight: 800; "
        f"text-align: center; }}"
        f"QLabel:hover {{ background: rgba(167, 139, 250, 50); "
        f"border-color: {{accent}}; }}"
        f"QLabel:selected {{ background: rgba(112, 225, 209, 100); "
        f"color: #0a0c10; }}"
    )

'''

# Insert style helpers after _lerp_color function
content = content[:end_of_lerp_color] + style_helpers + content[end_of_lerp_color:]

print('Added _nav_tab_stylesheet and _pill_stylesheet functions')

# ============================================================
# 3. Add _update_shadow_colours method to BubbleNavButton
# It should be added after the set_theme method in BubbleNavButton
# Find the set_theme method end in BubbleNavButton (before 'class BubbleSettingsButton')
# ============================================================
class_settings_pos = content.find('class BubbleSettingsButton(QPushButton):', 273)
if class_settings_pos == -1:
    print('ERROR: BubbleSettingsButton class not found')
    exit(1)

# Find the end of the set_theme method in BubbleNavButton
# The set_theme ends with '        self.update()\n\n\n    def mouseMoveEvent(self, event) -> None:'
# Actually, the current structure is broken - the set_theme is inside paintEvent
# Let's find the end of the paintEvent method first
# The paintEvent ends with '     \n    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:'
# Wait, that's the broken structure. Let me find the first set_theme in BubbleNavButton

# The set_theme method starts at line 256
# It ends with '        self.update()\n\n\n'
end_of_nav_button_set_theme = content.find('        self.update()\n\n\n    def mouseMoveEvent(self, event) -> None:', 256)
if end_of_nav_button_set_theme == -1:
    print('ERROR: set_theme end not found in BubbleNavButton')
    exit(1)

# Add _update_shadow_colours after set_theme
update_shadow_method = '''        self.update()

    def _update_shadow_colours(self) -> None:
        """Update the drop shadow colour to match the current theme palette."""
        theme = get_theme()
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 95), theme.accent, self._active))
        self.update()

    def mouseMoveEvent(self, event) -> None:'''

content = content[:end_of_nav_button_set_theme] + update_shadow_method + content[end_of_nav_button_set_theme:]
print('Added _update_shadow_colours to BubbleNavButton')

# ============================================================
# 4. Add _update_shadow_colours to BubbleSettingsButton
# Find the set_theme method in BubbleSettingsButton
# The set_theme method in BubbleSettingsButton starts at 'def set_theme' after line 426
# ============================================================
# Find the set_theme method in BubbleSettingsButton
# It starts after 'def paintEvent(self, _event) -> None:' at line 361
# The set_theme method is at line 426

# Find the set_theme in BubbleSettingsButton
settings_set_theme_pos = content.find('    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:', 426)
if settings_set_theme_pos == -1:
    print('ERROR: set_theme not found in BubbleSettingsButton')
    exit(1)

# Find the end of the set_theme method in BubbleSettingsButton
# It ends with '        self.update()\n\n\n    def paintEvent(self, _event) -> None:'
# Actually, the set_theme in BubbleSettingsButton is also inside paintEvent
# Let's find the end of the set_theme method

# Find the next method after set_theme in BubbleSettingsButton
# It should be '    def paintEvent(self, _event) -> None:'
end_of_settings_set_theme = content.find('    def paintEvent(self, _event) -> None:', settings_set_theme_pos + 1)
if end_of_settings_set_theme == -1:
    print('ERROR: set_theme end not found in BubbleSettingsButton')
    exit(1)

# Add _update_shadow_colours before paintEvent
settings_shadow_method = '''        self.update()

    def _update_shadow_colours(self) -> None:
        """Update the drop shadow colour to match the current theme palette."""
        theme = get_theme()
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), theme.accent_secondary, self._hover))
        self.update()

    def paintEvent(self, _event) -> None:'''

content = content[:end_of_settings_set_theme] + settings_shadow_method + content[end_of_settings_set_theme:]
print('Added _update_shadow_colours to BubbleSettingsButton')

# ============================================================
# 5. Fix the paintEvent in BubbleNavHeader (add self.update() at end)
# The paintEvent ends with '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)'
# and is immediately followed by '    def set_theme'
# ============================================================
# Find the paintEvent in BubbleNavHeader
# It's at line 538
# The paintEvent ends with '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)\n    def set_theme'
paint_end_marker = '        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)\n    def set_theme'
paint_end_pos = content.find(paint_end_marker)
if paint_end_pos == -1:
    print('ERROR: paintEvent end not found in BubbleNavHeader')
    exit(1)

# Add self.update() at the end of paintEvent
content = content[:paint_end_pos + len(paint_end_marker)] + '\n        self.update()\n' + content[paint_end_pos + len(paint_end_marker):]
print('Fixed paintEvent in BubbleNavHeader')

# ============================================================
# 6. Fix the paintEvent in BubbleNavButton (add missing self.update() at end)
# The paintEvent ends with '        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())'
# followed by '    def set_theme' at line 270
# ============================================================
# Find the paintEvent end in BubbleNavButton
# It ends with '        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())\n\n    def set_theme'
paint_end_marker = '        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())\n\n    def set_theme'
paint_end_pos = content.find(paint_end_marker)
if paint_end_pos == -1:
    print('ERROR: paintEvent end not found in BubbleNavButton')
    exit(1)

# Add self.update() at the end of paintEvent
content = content[:paint_end_pos + len(paint_end_marker)] + '\n        self.update()\n' + content[paint_end_pos + len(paint_end_marker):]
print('Fixed paintEvent in BubbleNavButton')

# ============================================================
# 7. Fix the paintEvent in BubbleSettingsButton (add missing self.update() at end)
# The paintEvent ends with '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)'
# followed by '    def set_theme' at line 436
# ============================================================
# Find the paintEvent end in BubbleSettingsButton
# It ends with '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)\n\n    def set_theme'
paint_end_marker = '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)\n\n    def set_theme'
paint_end_pos = content.find(paint_end_marker)
if paint_end_pos == -1:
    print('ERROR: paintEvent end not found in BubbleSettingsButton')
    exit(1)

# Add self.update() at the end of paintEvent
content = content[:paint_end_pos + len(paint_end_marker)] + '\n        self.update()\n' + content[paint_end_pos + len(paint_end_marker):]
print('Fixed paintEvent in BubbleSettingsButton')

# ============================================================
# 8. Fix the incomplete set_theme methods in BubbleNavButton and BubbleSettingsButton
# The set_theme in BubbleNavButton is inside paintEvent, so we need to extract it
# ============================================================
# Find the set_theme in BubbleNavButton
# It starts after 'paintEvent' ends
# The set_theme in BubbleNavButton starts with 'def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:'
# and ends with '        self.update()\n\n\n    def mouseMoveEvent(self, event) -> None:'

# Find the first set_theme in BubbleNavButton (the broken one)
# It's at line 256
# Find the end of this set_theme
# It ends with '        self.update()\n\n\n    def mouseMoveEvent(self, event) -> None:'
# But this set_theme is inside paintEvent, so we need to remove it first

# Let's find the complete set_theme in BubbleNavButton
# The original set_theme should be after paintEvent, but it's incorrectly placed
# Let's find the set_theme that's outside paintEvent (the real one)

# Find all set_theme occurrences and find the one after paintEvent
set_themes = []
pos = 0
while True:
    pos = content.find('def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:', pos)
    if pos == -1:
        break
    set_themes.append(pos)
    pos += 1

print(f'Found {len(set_themes)} set_theme methods')

# The first set_theme is inside paintEvent (broken)
# The second set_theme should be outside (correct)
if len(set_themes) >= 2:
    # Remove the first (broken) set_theme
    # Find the end of the first set_theme
    first_set_theme = set_themes[0]
    # The first set_theme should end with '        self.update()\n\n\n'
    # Let's find the next '\n\n\n' after the first set_theme
    end_of_first = content.find('\n\n\n', first_set_theme + 1)
    if end_of_first == -1:
        end_of_first = first_set_theme + 1
    
    # Remove the broken set_theme
    content = content[:first_set_theme] + content[end_of_first:]
    print('Removed broken set_theme inside paintEvent in BubbleNavButton')

# Check if the second set_theme is correct
if len(set_themes) >= 2:
    second_set_theme = set_themes[1]
    # Verify it's outside paintEvent
    # It should be after a '\n\n\n' and before 'def mouseMoveEvent'
    # Let's check the context
    before = content[second_set_theme - 50:second_set_theme + 50]
    print(f'Second set_theme context: {before}')

# ============================================================
# 9. Fix the incomplete set_theme in BubbleSettingsButton
# The set_theme in BubbleSettingsButton is inside paintEvent, so we need to extract it
# ============================================================
# Find the set_theme in BubbleSettingsButton
# It starts after 'paintEvent' ends
# Let's find the set_theme in BubbleSettingsButton

# Find all set_theme occurrences after the first one
remaining_set_themes = set_themes[1:] if len(set_themes) >= 2 else []
for st_pos in remaining_set_themes:
    # Find the end of this set_theme
    # It ends with '        self.update()\n\n\n' or the end of the file
    end_of_set_theme = content.find('\n\n\n', st_pos + 1)
    if end_of_set_theme == -1:
        end_of_set_theme = content.find('\n\n', st_pos + 1)
    if end_of_set_theme == -1:
        end_of_set_theme = len(content)
    
    # Find the next method after this set_theme
    next_method = content.find('    def ', st_pos + 1)
    if next_method != -1 and next_method < end_of_set_theme:
        end_of_set_theme = next_method
    
    # Find the previous method before this set_theme
    prev_method = content.rfind('\n    def ', 0, st_pos)
    
    # Check if this set_theme is inside paintEvent (broken)
    # The paintEvent in BubbleSettingsButton ends with '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)'
    # followed by '    def set_theme'
    paint_end_marker = '        painter.drawEllipse(QPointF(0, 0), 2.5, 2.5)\n    def set_theme'
    if prev_method != -1 and paint_end_marker in content[prev_method:st_pos]:
        # This is the broken set_theme inside paintEvent
        # Remove it
        content = content[:st_pos] + content[end_of_set_theme:]
        print('Removed broken set_theme inside paintEvent in BubbleSettingsButton')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
