"""The landing page's showcase data must be exactly what the current engine produces."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _close(a: object, b: object) -> bool:
    """Equal, allowing one unit in the last rounded digit for floats (platform BLAS differences)."""
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= 0.011 + 1e-6 * abs(b)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    return a == b


def test_committed_showcase_matches_engine():
    spec = importlib.util.spec_from_file_location("build_showcase", ROOT / "scripts" / "build_showcase.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fresh = json.loads(json.dumps(mod.build(), ensure_ascii=False))
    committed = json.loads((ROOT / "frontend" / "public" / "showcase.json").read_text(encoding="utf-8"))
    assert _close(committed, fresh), "frontend/public/showcase.json is stale: run `python scripts/build_showcase.py`"
    assert all(s["synthetic"] for s in committed["samples"])


def test_committed_gallery_matches_engine():
    """Every sample card on the landing page shows what the engine produces for that sample, run
    exactly as the samples endpoint runs it (same file, config and membership file)."""
    spec = importlib.util.spec_from_file_location("build_gallery", ROOT / "scripts" / "build_gallery.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fresh = json.loads(json.dumps(mod.build(), ensure_ascii=False))
    committed = json.loads((ROOT / "frontend" / "public" / "gallery.json").read_text(encoding="utf-8"))
    assert _close(committed, fresh), "frontend/public/gallery.json is stale: run `python scripts/build_gallery.py`"
    from autopsy_engine.synthetic import SAMPLES

    assert [s["id"] for s in committed["samples"]] == list(SAMPLES) and all(s["synthetic"] for s in committed["samples"])
