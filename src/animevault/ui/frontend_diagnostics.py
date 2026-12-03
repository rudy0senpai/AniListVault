"""Local diagnostics for the active library renderer and frontend bundle."""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def frontend_build_info(index_path: Path) -> dict[str, str | bool]:
    """Return local bundle identity and whether its rarity assets are present."""
    index_path = index_path.resolve()
    markup = index_path.read_text(encoding="utf-8")
    references = re.findall(
        r"""(?:src|href)=["']([^"']+\.(?:js|css))["']""",
        markup,
    )
    assets = []
    for reference in references:
        relative = Path(reference)
        if relative.is_absolute() or ".." in relative.parts:
            continue
        asset = (index_path.parent / relative).resolve()
        if asset.is_file():
            assets.append((asset, asset.read_text(encoding="utf-8")))
    identity = "+".join(asset.name for asset, _content in assets) or "assets-not-found"
    modified = max(
        [index_path.stat().st_mtime, *(asset.stat().st_mtime for asset, _ in assets)]
    )
    bundle_source = "\n".join(content for _asset, content in assets)
    rarity_markers = (
        "av-rarity--",
        "av-poster-wrap",
        "av-poster-holo",
        "av-tier-badge",
    )
    return {
        "path": str(index_path),
        "build_id": identity,
        "build_timestamp": datetime.fromtimestamp(modified).astimezone().isoformat(timespec="seconds"),
        "tier_presentation": all(marker in bundle_source for marker in rarity_markers),
    }


def write_frontend_diagnostic(message: str) -> None:
    """Persist the current renderer identity without touching library data."""
    logger.info(message)
    app_data = Path(os.environ.get("APPDATA", Path.home() / ".local"))
    log_path = app_data / "AnimeVault" / "logs" / "frontend-startup.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(message + "\n", encoding="utf-8")
    except OSError:
        logger.exception("Could not write frontend startup diagnostic to %s", log_path)
