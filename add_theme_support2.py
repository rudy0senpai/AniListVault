#!/usr/bin/env python3
"""Add set_theme to BubbleNavHeader, BubbleNavButton, BubbleSettingsButton."""

target = 'src/animevault/ui/bubble_nav_header.py'

with open(target, 'r', encoding='utf-8') as f:
    content = f.read()

# ============================================================
# 1. Add set_theme to BubbleNavButton
# It goes after the last method in the class (before the next class)
# BubbleNavButton ends at line 257 (before 'class BubbleSettingsButton')
# The class has mouseMoveEvent at line 160, mousePressEvent at 165, mouseReleaseEvent at 172, paintEvent at 179
# We add set_theme after paintEvent
# ============================================================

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

# Find the start of BubbleSettingsButton class (it's after BubbleNavButton's paintEvent)
# BubbleNavButton's paintEvent is at line 179
# We need to find the position after the last paintEvent method of BubbleNavButton
# The paintEvent of BubbleNavButton ends before 'class BubbleSettingsButton'
class_settings_start = content.find('class BubbleSettingsButton(QPushButton):', 258)
if class_settings_start == -1:
    print('ERROR: BubbleSettingsButton class not found')
    exit(1)

# The paintEvent of BubbleNavButton ends before this class
# We need to add set_theme before the class
# Find the last occurrence of 'def paintEvent' before the class
paint_event_pos = content.rfind('    def paintEvent(self, _event) -> None:', 48, class_settings_start)
if paint_event_pos == -1:
    print('ERROR: paintEvent not found in BubbleNavButton')
    exit(1)

# Add set_theme before the class (after the paintEvent)
# We need to find the end of the paintEvent method
# The paintEvent ends with the closing brace of the method
# Let's find the next blank line after the paintEvent
after_paint = content.find('\n\n', paint_event_pos + 1)
if after_paint == -1:
    after_paint = paint_event_pos + 1

content = content[:after_paint] + bubble_nav_button_set_theme + content[after_paint:]
print('Added set_theme to BubbleNavButton')

# ============================================================
# 2. Add set_theme to BubbleSettingsButton
# It goes after its paintEvent, before QBrush_from function
# ============================================================
# Find QBrush_from function
q_brush_pos = content.find('def QBrush_from(grad: QLinearGradient):')
if q_brush_pos == -1:
    print('ERROR: QBrush_from not found')
    exit(1)

# The paintEvent of BubbleSettingsButton is before this
# Find the last paintEvent before QBrush_from
paint_event_pos = content.rfind('    def paintEvent(self, _event) -> None:', 258, q_brush_pos)
if paint_event_pos == -1:
    print('ERROR: paintEvent not found in BubbleSettingsButton')
    exit(1)

# Add set_theme after the paintEvent
# Find the end of the paintEvent method
after_paint = content.find('\n\n', paint_event_pos + 1)
if after_paint == -1:
    after_paint = paint_event_pos + 1

bubble_settings_set_theme = '''    def set_theme(self, colors: Mapping[str, str], theme_id: str | None = None) -> None:
        """Apply a theme palette to this settings button.

        Updates the shadow colour to match the selected palette.
        """
        self._theme_id = theme_id
        theme = get_theme()
        self._shadow.setColor(_lerp_color(QColor(0, 0, 0, 100), theme.accent_secondary, self._hover))
        self.update()

    def mouseMoveEvent(self, event) -> None:'''

content = content[:after_paint] + bubble_settings_set_theme + content[after_paint:]
print('Added set_theme to BubbleSettingsButton')

# ============================================================
# 3. Add set_theme to BubbleNavHeader
# It goes after its paintEvent, before the end of the file
# ============================================================
# Find the end of the file
# The last method in BubbleNavHeader is paintEvent
# Find the last occurrence of 'def paintEvent'
last_paint = content.rfind('    def paintEvent(self, _event) -> None:')
if last_paint == -1:
    print('ERROR: paintEvent not found in BubbleNavHeader')
    exit(1)

# Add set_theme after the paintEvent
# Find the end of the paintEvent method
after_paint = content.find('\n\n', last_paint + 1)
if after_paint == -1:
    after_paint = len(content)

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

content = content[:after_paint] + bubble_nav_header_set_theme + content[after_paint:]
print('Added set_theme to BubbleNavHeader')

with open(target, 'w', encoding='utf-8') as f:
    f.write(content)

print('File length:', len(content))
