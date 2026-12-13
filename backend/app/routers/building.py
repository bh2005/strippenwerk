"""Gebäudetechnik (Sonderbereich): Gebäudeautomation, Klima/Lüftung/Heizung, Lichtsteuerung, Sensoren und Zähler.

Die Ansichten sind lesend. Schreibzugriffe auf diese Geräte und ihre Kabel sind ohne die Freigabe gesperrt (Datenbank-Trigger, Migration 0052)."""
from .area_inventory import area_router

BUILDING_TYPES = ("bms", "hvac", "lighting", "building_sensor")
router = area_router("building", BUILDING_TYPES)
