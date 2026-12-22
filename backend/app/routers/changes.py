"""Change-Log eines Objekts: wer hat wann welches Feld von welchem auf welchen Wert geändert (Vorher/Nachher)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import audit
from ..auth import Principal, current_principal
from .meta import OBJECT_TYPES, _readable

router = APIRouter(prefix="/api/changes", tags=["changes"])


@router.get("/{object_type}/{object_id}")
def object_changes(object_type: str, object_id: int, limit: int = 100, offset: int = 0, me: Principal = Depends(current_principal)):
    """Feldänderungen des Objekts, neueste zuerst. Sichtbar für alle, die das Objekt lesen dürfen."""
    if object_type not in OBJECT_TYPES:
        raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(OBJECT_TYPES)})")
    if not _readable(me, object_type, object_id):
        raise HTTPException(404, "Objekt nicht gefunden")
    return audit.object_history(object_type, object_id, limit, offset)
