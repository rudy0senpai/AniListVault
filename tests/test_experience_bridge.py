from PySide6.QtCore import QObject

from animevault.ui.web_view import LibraryBridge


class SearchFieldStub:
    def __init__(self):
        self.text = ""
        self.blocked = False

    def blockSignals(self, value):
        previous = self.blocked
        self.blocked = bool(value)
        return previous

    def setText(self, value):
        self.text = value


class SearchOwner(QObject):
    def __init__(self):
        super().__init__()
        self._search_field = SearchFieldStub()
        self.calls = []

    def _on_search_mode_changed(self, mode):
        self.calls.append(("mode", mode))

    def _on_search_changed(self, query):
        self.calls.append(("title", query))

    def _on_natural_search_submitted(self, query):
        self.calls.append(("natural", query))

    def _on_search_cleared(self):
        self.calls.append(("clear",))


def test_web_search_bridge_preserves_title_and_local_description_routes():
    owner = SearchOwner()
    bridge = LibraryBridge(owner)
    search = getattr(bridge, "searchLibrary", None)
    assert callable(search), "LibraryBridge needs the Gacha search route"

    search("Cowboy Bebop", False)
    search("time-loop mystery", True)

    assert owner.calls == [
        ("mode", "standard"), ("title", "Cowboy Bebop"),
        ("mode", "natural"), ("natural", "time-loop mystery"),
    ]
    assert owner._search_field.text == "time-loop mystery"
