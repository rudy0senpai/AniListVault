import sys
sys.path.insert(0, "C:/Users/Rudy0senpai/T450/goto/git/AniListVault/src")

from animevault.ui.liquid_bubble_topbar import LiquidBubbleTopBar

# Create topbar to trigger the error
topbar = LiquidBubbleTopBar(
    categories={"anime": "Anime"},
    initial_category="anime",
)
print("LiquidBubbleTopBar created successfully")
