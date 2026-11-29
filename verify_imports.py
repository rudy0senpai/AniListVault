import sys
import os

sys.path.insert(0, "C:/Users/Rudy0senpai/T450/goto/git/AniListVault")

try:
    from animevault.ui.bubble_nav_header import BubbleNavHeader, BubbleNavButton, BubbleSettingsButton
    print("✓ bubble_nav_header imports OK")
except Exception as e:
    print(f"✗ Import error: {e}")
    import traceback
    traceback.print_exc()

try:
    from animevault.ui.liquid_bubble_topbar import LiquidBubbleTopBar
    print("✓ liquid_bubble_topbar imports OK")
except Exception as e:
    print(f"✗ Import error: {e}")
    import traceback
    traceback.print_exc()

try:
    from animevault.ui.theme import application_stylesheet
    print("✓ theme imports OK")
except Exception as e:
    print(f"✗ Import error: {e}")
    import traceback
    traceback.print_exc()

try:
    from animevault.ui.main_window import MainWindow
    print("✓ main_window imports OK")
except Exception as e:
    print(f"✗ Import error: {e}")
    import traceback
    traceback.print_exc()
