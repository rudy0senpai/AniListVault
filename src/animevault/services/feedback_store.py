"""Persistent, thread-safe storage for recommendation pool and user feedback."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any


_KEEP_FIELDS = ("id", "malId", "title", "tags", "studios", "type", "year", "episodes")


def default_state_dir() -> Path:
    """Return the default AnimeVault user-data directory for recommendation state."""
    return Path(os.environ.get("APPDATA", Path.home() / ".local")) / "AnimeVault" / "recommendation_state"


def _empty_feedback() -> dict[str, dict[str, Any]]:
    return {"liked": {}, "disliked": {}, "hidden": {}}


def _normalize_feedback(raw: Any) -> dict[str, dict[str, Any]]:
    fb = _empty_feedback()
    if not isinstance(raw, dict):
        return fb
    for key in ("liked", "disliked", "hidden"):
        val = raw.get(key)
        if isinstance(val, dict):
            fb[key] = dict(val)
    return fb


class FeedbackStore:
    """Thread-safe, atomic JSON persistence for recommendation state and feedback."""

    def __init__(self, state_dir: str | Path | None = None) -> None:
        self.state_dir = Path(state_dir) if state_dir is not None else default_state_dir()
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "state.json"
        self._lock = threading.RLock()

    def load_state(self) -> dict[str, Any]:
        """Load the full state dictionary safely, returning defaults on error."""
        with self._lock:
            try:
                with open(self.state_path, encoding="utf-8") as fh:
                    data = json.load(fh)
                if not isinstance(data, dict):
                    return {"feedback": _empty_feedback()}
            except (OSError, ValueError, TypeError):
                return {"feedback": _empty_feedback()}

            data["feedback"] = _normalize_feedback(data.get("feedback"))
            if not isinstance(data.get("pool"), list):
                data["pool"] = []
            return data

    def _save_state_unlocked(self, state: dict[str, Any]) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.state_path.with_name(f"{self.state_path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False)
        os.replace(tmp_path, self.state_path)

    def load_feedback(self) -> dict[str, dict[str, Any]]:
        """Return normalized feedback buckets: liked, disliked, hidden."""
        return self.load_state()["feedback"]

    def update_pool(self, *, pool: list[dict[str, Any]], sig: str, meta: dict[str, Any], shuffle: int) -> None:
        """Persist a refreshed candidate pool while preserving existing feedback."""
        with self._lock:
            state = self.load_state()
            state["pool"] = list(pool)
            state["sig"] = sig
            state["meta"] = dict(meta or {})
            state["shuffle"] = int(shuffle)
            state["feedback"] = _normalize_feedback(state.get("feedback"))
            self._save_state_unlocked(state)

    def get_candidate(self, candidate_id: int | str) -> dict[str, Any] | None:
        """Return the cached candidate dict matching *candidate_id*, or None."""
        try:
            target = int(candidate_id)
        except (TypeError, ValueError):
            target = candidate_id
        with self._lock:
            state = self.load_state()
            for item in state.get("pool", []):
                if item.get("id") == target:
                    return dict(item)
        return None

    def record_feedback(self, action: str, candidate_id: int | str, candidate: dict[str, Any] | None = None) -> bool:
        """Record like, dislike, or hide feedback for *candidate_id*."""
        act = str(action or "").strip().lower()
        if act not in ("like", "dislike", "hide"):
            raise ValueError(f"Unsupported feedback action: {action!r}")

        key = str(candidate_id)
        with self._lock:
            state = self.load_state()
            fb = _normalize_feedback(state.get("feedback"))

            if act in ("like", "dislike"):
                item = candidate or next((x for x in state.get("pool", []) if str(x.get("id")) == key), None)
                if not item:
                    return False
                snapshot = {k: item.get(k) for k in _KEEP_FIELDS}
                if act == "like":
                    fb["liked"][key] = snapshot
                    fb["disliked"].pop(key, None)
                    fb["hidden"].pop(key, None)
                else:
                    fb["disliked"][key] = snapshot
                    fb["liked"].pop(key, None)
                    fb["hidden"].pop(key, None)
            elif act == "hide":
                fb["hidden"][key] = time.time()

            state["feedback"] = fb
            self._save_state_unlocked(state)
            return True

    def reset_feedback(self) -> None:
        """Clear all like, dislike, and hide feedback while preserving the pool."""
        with self._lock:
            state = self.load_state()
            state["feedback"] = _empty_feedback()
            self._save_state_unlocked(state)
