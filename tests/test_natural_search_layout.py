from PySide6.QtWidgets import QApplication

from animevault.ui.liquid_bubble_topbar import LiquidBubbleTopBar


def test_natural_search_button_does_not_overlap_search_input():
    app = QApplication.instance() or QApplication([])
    bar = LiquidBubbleTopBar()
    bar.resize(1200, 260)
    bar.show()
    app.processEvents()

    bar.set_search_mode("natural")
    app.processEvents()

    search = bar.search_field
    button = bar.search_button
    assert button.isVisible()
    assert search.geometry().right() < button.geometry().left()

    bar.set_search_mode("standard")
    app.processEvents()
    assert button.isHidden()
    bar.set_search_mode("natural")
    app.processEvents()
    assert search.geometry().right() < button.geometry().left()

    bar.close()
    app.processEvents()
