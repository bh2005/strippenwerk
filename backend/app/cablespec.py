"""Kabelaufbau als Text: Anzahl parallel, Adern je Kabel, Querschnitt – z. B. ``3x (1×300 mm²)``, ``4×16 mm²``, ``2x (4×16 mm²)``."""
from __future__ import annotations

from typing import Optional


def spec_text(parallel: Optional[int], cores: Optional[int], cross_section: Optional[float]) -> str:
    if not cross_section:
        return ""
    cs = f"{cross_section:g}".replace(".", ",")
    base = f"{cores or 1}×{cs} mm²"
    return f"{parallel}x ({base})" if parallel and parallel > 1 else base
