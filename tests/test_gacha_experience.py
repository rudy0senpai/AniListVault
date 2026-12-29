from types import SimpleNamespace
from pathlib import Path
import re

from PySide6.QtCore import QObject

from animevault.ui.main_window import MainWindow
from animevault.ui.settings_panel import SettingsBridge
from animevault.ui.settings_service import Settings


class VisibilityStub:
    def __init__(self):
        self.visible = True

    def setVisible(self, visible):
        self.visible = bool(visible)


def test_gacha_switch_hides_classic_chrome_without_mutating_palette():
    setter = getattr(MainWindow, "set_application_experience", None)
    assert callable(setter), "MainWindow needs an application-experience switch"

    palette = {"bg": "#10131a", "accent": "#a3eee2"}
    widgets = [VisibilityStub() for _ in range(4)]
    window = SimpleNamespace(
        _experience_id="classic",
        _web_view=object(),
        _experience_chrome_widgets=widgets,
        _saved_settings=SimpleNamespace(colors=palette.copy()),
    )
    window._apply_experience_visibility = lambda: MainWindow._apply_experience_visibility(window)

    setter(window, "gacha-vault")

    assert window._experience_id == "gacha-vault"
    assert [widget.visible for widget in widgets] == [False] * 4
    assert window._saved_settings.colors == palette


class SettingsOwner(QObject):
    def __init__(self):
        super().__init__()
        self.experience = None

    def set_application_experience(self, value):
        self.experience = value

    def set_appearance(self, **kwargs):
        pass

    def set_library_defaults(self, **kwargs):
        pass

    def apply_additional_settings(self, settings):
        pass


def test_settings_apply_routes_experience_to_running_window():
    owner = SettingsOwner()
    bridge = SettingsBridge(owner)
    settings = Settings()
    settings.experienceId = "gacha-vault"

    bridge._apply_settings(settings)

    assert owner.experience == "gacha-vault"


def test_saved_experience_is_injected_into_library_web_settings():
    scripts = []
    page = SimpleNamespace(runJavaScript=scripts.append)
    window = SimpleNamespace(
        _experience_id="gacha-vault",
        _shared_bridge=None,
        _web_view=SimpleNamespace(page=lambda: page),
        _saved_settings=SimpleNamespace(language={}),
        _appearance_preferences={"colors": {}, "reduce": False, "glass": 0},
        _library_preferences={},
        _card_effects_preferences={},
    )

    MainWindow._apply_settings_to_library_web(window)

    assert len(scripts) == 1
    assert '"experienceId": "gacha-vault"' in scripts[0]


def test_saved_experience_activates_shell_when_additional_settings_load():
    widgets = [VisibilityStub() for _ in range(4)]
    noop = lambda *args, **kwargs: None
    window = SimpleNamespace(
        _experience_id="classic",
        _web_view=object(),
        _experience_chrome_widgets=widgets,
        _settings=SimpleNamespace(setValue=noop, sync=noop),
        _card_effects_preferences={},
        _notification_service=SimpleNamespace(
            set_enabled=noop, set_episodes=noop, set_reminders=noop, set_badge_count=noop,
        ),
        _cache_service=SimpleNamespace(set_max_size=noop),
        _maybe_create_scheduled_backup=noop,
        _apply_native_localization=noop,
        _apply_settings_to_library_web=noop,
        findChildren=lambda _kind: [],
    )
    window._apply_experience_visibility = lambda: MainWindow._apply_experience_visibility(window)
    settings = Settings(experienceId="gacha-vault")

    MainWindow.apply_additional_settings(window, settings)

    assert window._experience_id == "gacha-vault"
    assert [widget.visible for widget in widgets] == [False] * 4


def test_settings_ui_exposes_a_separate_application_experience_choice():
    source = (Path(__file__).parents[1] / "src/animevault/ui/web/src/LiquidSettings.jsx").read_text(encoding="utf-8")

    defaults = source.split("const DEFAULTS = {", 1)[1].split("};", 1)[0]
    appearance_index = source.split("const APPEARANCE_INDEX = [", 1)[1].split("];", 1)[0]
    assert 'experienceId: "classic"' in defaults
    assert '"Application experience"' in appearance_index
    assert ".sv-exp-card{" in source
    assert 'd.experienceId === "gacha-vault" ? " sv--gacha"' in source
    assert ".sv--gacha .sv-glass" in source
    assert 'set({ experienceId: "gacha-vault" })' in source
    assert "Application experience" in source


def test_main_window_registers_native_chrome_widgets_for_experience_switching():
    source = (Path(__file__).parents[1] / "src/animevault/ui/main_window.py").read_text(encoding="utf-8")

    assert "self._experience_chrome_widgets = (" in source
    assert "navbar, header, toolbar" in source
    assert "self._natural_search_bar" in source
    assert "self._native_selection_toolbar" in source


def test_webview_failure_restores_classic_chrome():
    widgets = [VisibilityStub() for _ in range(4)]
    for widget in widgets:
        widget.setVisible(False)
    failed_view = SimpleNamespace(hide=lambda: None, deleteLater=lambda: None)
    window = SimpleNamespace(
        _web_view=failed_view,
        _library_surface=SimpleNamespace(setCurrentWidget=lambda _widget: None),
        _grid=object(),
        _experience_id="gacha-vault",
        _experience_chrome_widgets=widgets,
        _log_native_renderer=lambda *_args: None,
        refresh=lambda: None,
    )
    window._apply_experience_visibility = lambda: MainWindow._apply_experience_visibility(window)

    MainWindow._on_library_web_load_finished(window, False)

    assert window._web_view is None
    assert [widget.visible for widget in widgets] == [True] * 4


def test_react_app_routes_to_gacha_only_for_saved_experience():
    root = Path(__file__).parents[1] / "src/animevault/ui/web/src"
    app_source = (root / "App.jsx").read_text(encoding="utf-8")

    assert 'experienceId === "gacha-vault"' in app_source
    assert 'setExperienceId(next.experienceId)' in app_source
    assert 'import GachaVault from "./GachaVault.jsx"' in app_source


def test_gacha_vault_surface_module_exists_for_application_route():
    component = Path(__file__).parents[1] / "src/animevault/ui/web/src/GachaVault.jsx"
    assert component.is_file(), "the application route needs a real Gacha Vault surface"


def test_gacha_surface_styles_are_responsive_and_reduce_motion_aware():
    stylesheet = Path(__file__).parents[1] / "src/animevault/ui/web/src/gacha-vault.css"
    assert stylesheet.is_file(), "Gacha Vault needs its own application-experience stylesheet"
    source = stylesheet.read_text(encoding="utf-8")
    assert ".gv-card-grid" in source
    assert ".gv-card-art" in source and "aspect-ratio" in source
    assert "rgba(var(--rarity-rgb" in source
    assert "@media (max-width:800px)" in source
    assert "@media (prefers-reduced-motion: reduce)" in source
    assert not any(line.startswith("+") for line in source.splitlines())
    assert not re.search(r"font:[^;]*\s+inherit(?:!important)?", source)


def test_gacha_vault_uses_saved_view_and_front_facing_non_grid_modes():
    root = Path(__file__).parents[1] / "src/animevault/ui/web/src"
    app = (root / "App.jsx").read_text(encoding="utf-8")
    vault = (root / "GachaVault.jsx").read_text(encoding="utf-8")
    card = (root / "GachaCard.jsx").read_text(encoding="utf-8")
    css = (root / "gacha-cards.css").read_text(encoding="utf-8")
    assert 'view={preferences.view || "Grid"}' in app
    assert 'const dataView = requestedView === "list" ? "list" : requestedView === "compact" ? "compact" : "grid";' in vault
    assert "data-view={String(view).toLowerCase()}" in card
    assert 'isFlatView ? t("Activate to open details")' in card
    assert '.gvc-card[data-view="compact"] .gvc-crest' in css
    assert '.gvc-card[data-view="list"] .gvc-plate' in css
