"""Sicherheitstechnik (Sonderbereich): Brandmelde- und Einbruchmeldeanlagen, Zutritt, Video.

Die Ansichten sind lesend. Schreibzugriffe auf diese Geräte und ihre Kabel sind ohne die Freigabe gesperrt (Datenbank-Trigger, Migration 0052)."""
from .area_inventory import area_router

SECURITY_TYPES = ("fire_panel", "fire_detector", "alarm_panel", "access_control", "card_reader", "camera", "video_recorder")
router = area_router("security", SECURITY_TYPES)
