"""Built-in visual preset definitions for Clack."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULT_PRESET_ID = "minimal"

HEADER_ICON_OPTIONS: tuple[tuple[str, str], ...] = (
    ("plane", "Plane"),
    ("train", "Train"),
    ("bus", "Bus"),
    ("ferry", "Ferry"),
    ("rocket", "Rocket"),
    ("none", "None (Hidden)"),
)


@dataclass(frozen=True)
class Preset:
    id: str
    label: str
    description: str
    rows: int
    cols: int
    flip_speed_ms: int
    stagger_ms: int
    background_color: str
    tile_color: str
    text_color: str
    accent_color: str
    status_ok_color: str = "#22c55e"
    status_warn_color: str = "#f59e0b"
    status_alert_color: str = "#ef4444"
    title: str = ""
    subtitle: str = ""
    show_header: bool = False
    header_icon: str = "plane"
    header_icon_color: str = ""
    header_title_color: str = ""
    headers: tuple[str, ...] = field(default_factory=tuple)
    default_content: tuple[Any, ...] = field(default_factory=tuple)


PRESETS: dict[str, Preset] = {
    "minimal": Preset(
        id="minimal",
        label="Minimal",
        description="Centered pure-black matrix tiles with crisp white monospace characters.",
        rows=4,
        cols=16,
        flip_speed_ms=52,
        stagger_ms=26,
        background_color="#0b0c0e",
        tile_color="#0f1014",
        text_color="#f7f7f5",
        accent_color="#e5e7eb",
        show_header=False,
        default_content=(
            "HELLO FEDORA",
            "SPLIT FLAP",
            "CLACK DISPLAY",
            "{DAY} {HH:MM:SS}",
        ),
    ),
    "status": Preset(
        id="status",
        label="Status Board",
        description="Retro mechanical board with header, hinge pins, and color-coded status flaps.",
        rows=5,
        cols=30,
        flip_speed_ms=58,
        stagger_ms=22,
        background_color="#101216",
        tile_color="#1a1d24",
        text_color="#f3f4f6",
        accent_color="#f59e0b",
        status_ok_color="#22c55e",
        status_warn_color="#f59e0b",
        status_alert_color="#ef4444",
        title="DEPARTURES",
        subtitle="SYSTEM STATUS",
        show_header=True,
        headers=("SERVICE", "TIME", "STATUS"),
        default_content=(
            {"label": "ZURICH   LX 140", "meta": "09:40", "status": "ON TIME", "state": "ok"},
            {"label": "MILAN    AZ 218", "meta": "10:15", "status": "BOARDING", "state": "warn"},
            {"label": "VIENNA   OS 552", "meta": "10:50", "status": "DELAYED", "state": "alert"},
            {"label": "MUNICH   LH 304", "meta": "11:20", "status": "ON TIME", "state": "ok"},
            {"label": "GENEVA   LX 088", "meta": "{HH:MM}", "status": "GATE 14", "state": "warn"},
        ),
    ),
    "airport": Preset(
        id="airport",
        label="Airport",
        description="Classic Solari board with amber-on-black flaps, glossy finish, and metallic frame.",
        rows=5,
        cols=28,
        flip_speed_ms=48,
        stagger_ms=20,
        background_color="#0e1013",
        tile_color="#111214",
        text_color="#ffbe2e",
        accent_color="#ffaa00",
        status_ok_color="#ffd166",
        status_warn_color="#ff9f1c",
        status_alert_color="#ef4444",
        title="FLIGHT INFORMATION",
        subtitle="TERMINAL 1",
        show_header=True,
        headers=("DESTINATION", "DEP. TIME", "COUNTER"),
        default_content=(
            {"col1": "FRANKFURT", "col2": "08:30", "col3": "A 12"},
            {"col1": "LONDON LHR", "col2": "09:05", "col3": "B 04"},
            {"col1": "TOKYO HND", "col2": "10:40", "col3": "C 19"},
            {"col1": "NEW YORK", "col2": "12:15", "col3": "A 07"},
            {"col1": "SINGAPORE", "col2": "{HH:MM}", "col3": "D 02"},
        ),
    ),
    "calendar": Preset(
        id="calendar",
        label="Calendar & Clock",
        description="Live mechanical clock and date board with dynamic time, day, month, and year tokens.",
        rows=3,
        cols=14,
        flip_speed_ms=46,
        stagger_ms=20,
        background_color="#0c0d10",
        tile_color="#14161b",
        text_color="#f5f5f4",
        accent_color="#60a5fa",
        status_ok_color="#22c55e",
        status_warn_color="#f59e0b",
        status_alert_color="#ef4444",
        title="CLOCK & CALENDAR",
        subtitle="LIVE",
        show_header=True,
        header_icon="none",
        headers=(),
        default_content=(
            "{HH:MM:SS}",
            "{DAY} {MONTH} {YEAR}",
            "{DATE}",
        ),
    ),
}

PRESET_ORDER: tuple[str, ...] = ("minimal", "status", "airport", "calendar")


def get_preset(preset_id: str) -> Preset:
    """Return the requested preset, falling back to the default preset."""
    return PRESETS.get(preset_id, PRESETS[DEFAULT_PRESET_ID])


def list_presets() -> list[Preset]:
    """Return all presets in display order."""
    return [PRESETS[pid] for pid in PRESET_ORDER]


def clone_content(content: Any) -> list[Any]:
    """Deep-copy a preset content list (strings or row dicts)."""
    return [
        dict(row) if isinstance(row, dict) else str(row)
        for row in content
    ]
