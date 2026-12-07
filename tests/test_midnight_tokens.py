"""Contract tests for the shared AnimeVault Midnight tokens."""

from __future__ import annotations

import re
from pathlib import Path

from animevault.ui.midnight_qss import MIDNIGHT

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "src" / "animevault" / "ui" / "web" / "src" / "midnight.css"


def _css_values(css: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for prefix, suffix, value in re.findall(
        r"--(av-midnight|av-radius|av-space)-([a-z0-9-]+):\s*([^;]+);", css
    ):
        if prefix == "av-midnight":
            key = suffix.replace("-", "_")
        else:
            key = f"{prefix.replace('av-', '')}_{suffix}"
        out[key] = value.strip()
    return out


def test_midnight_css_and_python_tokens_agree():
    css_values = _css_values(CSS.read_text())
    assert css_values, "Midnight CSS tokens were not found"
    for key, value in MIDNIGHT.items():
        assert key in css_values, f"Midnight token missing from CSS: {key}"
        assert css_values[key] == value, f"Token drift for {key}: CSS={css_values[key]} Python={value}"


def test_midnight_css_scopes_are_classic_only():
    css = CSS.read_text()
    assert ".dv-page:not(.rc-page--gacha)" in css
    assert ".sv:not(.sv--gacha)" in css
    assert ".av-app .av-card" in css
    assert "backdrop-filter: none !important" in css
    assert "backdrop-filter: blur" not in css.lower()


def test_midnight_qss_has_no_glass_gradients():
    from animevault.ui.midnight_qss import ADD_MEDIA_DIALOG_QSS, BULK_PROGRESS_DIALOG_QSS

    for qss in (ADD_MEDIA_DIALOG_QSS, BULK_PROGRESS_DIALOG_QSS):
        lowered = qss.lower()
        assert "qradialgradient" not in lowered
        assert "qlineargradient" not in lowered
        assert "#7ee8d0" in qss