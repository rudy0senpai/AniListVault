"""Build the JavaScript snippet that pushes settings into the Library WebView."""

from __future__ import annotations

import json
from typing import Any


def build_library_settings_script(
    *,
    experience_id: str,
    appearance: dict[str, Any],
    library: dict[str, Any],
    card_effects: dict[str, Any],
    language: str,
    date_format: str,
) -> str:
    """Return an IIFE string that updates CSS tokens and dispatches settings-applied."""
    reduce = bool(appearance.get("reduce", False))
    glass = max(0, min(100, int(appearance.get("glass", 70))))
    blur = (
        "blur(0px) saturate(100%) brightness(1)"
        if reduce
        else f"blur({glass * 0.16:g}px) saturate(175%) brightness(1.06)"
    )
    payload = json.dumps(
        {
            "experienceId": experience_id,
            "appearance": appearance,
            "library": library,
            "cardEffects": card_effects,
            "language": language,
            "dateFormat": date_format,
        },
        ensure_ascii=False,
    )
    return f"""(() => {{
      const s = {payload};
      window.AV_settings = s;
      const root = document.documentElement;

      const c = s.appearance.colors || {{}};
      const set = (name, value) => value && root.style.setProperty(name, value);
      set('--av-accent', c.accent || '#a3eee2');
      set('--av-secondary', c.secondary || '#c7b6ff');
      set('--av-bg', c.bg || '#0a0c10');
      set('--av-surface', c.surface || '#121722');
      set('--av-text', c.text || '#f4f6fb');
      set('--lg-teal', c.accent || '#a3eee2');
      set('--lg-text', c.text || '#f4f6fb');
      // Detect light palettes from the background luminance.
      const probe = document.createElement('canvas').getContext('2d');
      let normalizedBackground = '#0a0c10';

      if (probe) {{
        probe.fillStyle = '#0a0c10';
        probe.fillStyle = String(c.bg || '#0a0c10');
        normalizedBackground = probe.fillStyle;
      }}

      const hexMatch = normalizedBackground.match(/^#([0-9a-f]{{6}})$/i);
      const rgbMatch = normalizedBackground.match(
        /^rgba?\\(\\s*(\\d+)\\s*,\\s*(\\d+)\\s*,\\s*(\\d+)/i
      );

      let rgb = null;

      if (hexMatch) {{
        const value = parseInt(hexMatch[1], 16);
        rgb = [(value >> 16) & 255, (value >> 8) & 255, value & 255];
      }} else if (rgbMatch) {{
        rgb = [Number(rgbMatch[1]), Number(rgbMatch[2]), Number(rgbMatch[3])];
      }}

      const linear = n => {{
        const v = n / 255;
        return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
      }};

      const backgroundLuminance = rgb
        ? 0.2126 * linear(rgb[0]) +
          0.7152 * linear(rgb[1]) +
          0.0722 * linear(rgb[2])
        : 1;

      root.classList.toggle('av-light', !!rgb && backgroundLuminance >= 0.45);

      set('--lg-blur', {json.dumps(blur)});
      root.classList.toggle('av-reduce-effects', !!s.appearance.reduce);
      root.classList.toggle('av-no-animations', !s.appearance.animations || !!s.appearance.reduce);
      window.dispatchEvent(new CustomEvent('animevault:settings-applied', {{ detail: s }}));
    }})()"""
