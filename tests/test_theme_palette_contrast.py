from types import SimpleNamespace

from animevault.ui.main_window import MainWindow


class _Page:
    def __init__(self):
        self.script = ""

    def runJavaScript(self, script):
        self.script = script


class _WebView:
    def __init__(self):
        self._page = _Page()

    def page(self):
        return self._page


def test_one_dark_palette_does_not_apply_light_card_surfaces():
    web_view = _WebView()
    host = SimpleNamespace(
        _saved_settings=None,
        _shared_bridge=None,
        _web_view=web_view,
        _appearance_preferences={
            "colors": {
                "accent": "#61afef",
                "secondary": "#c678dd",
                "bg": "#282c34",
                "surface": "#353b45",
                "text": "#abb2bf",
            },
            "glass": 70,
            "animations": True,
            "reduce": False,
        },
        _library_preferences={},
        _card_effects_preferences={},
    )

    MainWindow._apply_settings_to_library_web(host)

    script = web_view.page().script
    assert "probe.fillStyle = String(c.bg || '#0a0c10')" in script
    assert "backgroundLuminance >= 0.45" in script
    assert r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)" in script
    assert "textLuminance" not in script
