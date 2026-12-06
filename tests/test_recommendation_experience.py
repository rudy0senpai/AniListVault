from pathlib import Path

from animevault.ui import recommendations_window
from animevault.ui.recommendations_window import RecommendationsWindow
from animevault.ui.settings_service import Settings


def test_recommendations_preferences_script_keeps_palette_and_experience_separate():
    settings = Settings()
    settings.experienceId = "gacha-vault"
    settings.colors.update({"bg": "#13243a", "accent": "#75c8ff", "text": "#f2f5fb"})
    palette = dict(settings.colors)
    make_script = getattr(recommendations_window, "_ui_preferences_script", None)
    assert callable(make_script), "recommendations need to receive saved presentation preferences"

    script = make_script(settings)

    assert '"experienceId": "gacha-vault"' in script
    assert "#13243a" in script and "#75c8ff" in script and "#f2f5fb" in script
    assert settings.colors == palette


def test_recommendations_surface_switches_from_saved_experience():
    root = Path(__file__).parents[1] / "src/animevault/ui/recommendations_web/src"
    component = (root / "Recommendations.jsx").read_text(encoding="utf-8")
    stylesheet_path = root / "recommendations-gacha.css"

    assert "rc-page--gacha" in component
    assert "animevault:settings-applied" in component
    assert "window.AV_settings?.experienceId" in component
    assert stylesheet_path.is_file(), "the recommendations window needs a Gacha Vault skin"
    stylesheet = stylesheet_path.read_text(encoding="utf-8")
    assert ".rc-page--gacha .rc-card" in stylesheet
    assert "var(--av-accent" in stylesheet and "var(--av-bg" in stylesheet


def test_recommendations_window_sends_preferences_to_loaded_webview():
    settings = Settings()
    settings.experienceId = "gacha-vault"
    scripts = []
    page = type("Page", (), {"runJavaScript": lambda self, script: scripts.append(script)})()
    window = type("Window", (), {"view": type("View", (), {"page": lambda self: page})()})()
    apply_preferences = getattr(RecommendationsWindow, "apply_ui_preferences", None)
    assert callable(apply_preferences), "the recommendations window needs a preference bridge"

    apply_preferences(window, settings)

    assert scripts == [recommendations_window._ui_preferences_script(settings)]


def test_recommendations_load_applies_presentation_after_document_ready():
    calls = []
    window = type("Window", (), {
        "view": type("View", (), {})(),
        "apply_ui_preferences": lambda self: calls.append("applied"),
    })()

    RecommendationsWindow._on_load_finished(window, True)

    assert calls == ["applied"]
