"""Configuration dataclass and JSON persistence for Clack."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
from typing import Any

from .presets import DEFAULT_PRESET_ID, clone_content, get_preset

DEFAULT_DRUM = (
    " ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    ".:,-/!?+'\"()"
)

REFRESH_MODES = ("manual", "interval", "rpm")

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "clack"
CONFIG_PATH = CONFIG_DIR / "config.json"


@dataclass
class ClackConfig:
    """Persistent application and renderer configuration."""

    preset: str = DEFAULT_PRESET_ID
    rows: int = 4
    cols: int = 16
    flip_speed_ms: int = 55
    stagger_ms: int = 28
    drum: str = DEFAULT_DRUM

    # Refresh / repeat cadence
    refresh_mode: str = "manual"  # manual | interval | rpm
    refresh_interval_sec: float = 10.0
    refresh_rpm: float = 1.0

    # Colors (hex strings)
    background_color: str = "#0b0c0e"
    tile_color: str = "#0f1014"
    text_color: str = "#f7f7f5"
    accent_color: str = "#e5e7eb"
    header_icon_color: str = "#e5e7eb"
    header_title_color: str = "#e5e7eb"
    status_ok_color: str = "#22c55e"
    status_warn_color: str = "#f59e0b"
    status_alert_color: str = "#ef4444"

    # Header / tabular chrome
    title: str = "DEPARTURES"
    subtitle: str = ""
    show_header: bool = False
    header_icon: str = "plane"
    headers: list[str] = field(default_factory=list)

    # Active display content (strings for minimal, dicts for status/airport)
    content: list[Any] = field(default_factory=list)

    # Preserved edits per preset id so switching presets never discards user work
    user_content_by_preset: dict[str, list[Any]] = field(default_factory=dict)

    # Export settings
    export_resolution: str = "1920x1080"
    export_format: str = "png"
    export_fill_frame: bool = False
    export_margin_pct: int = 6

    # Video export settings
    export_video_format: str = "mp4"  # mp4 | webm
    export_video_fps: int = 30
    export_video_duration_sec: float = 4.0

    def to_dict(self) -> dict[str, Any]:
        # Always mirror active content into user_content_by_preset before serializing
        self.user_content_by_preset[self.preset] = clone_content(self.content)
        return asdict(self)

    def to_renderer_config(
        self,
        *,
        for_export: bool = False,
        fill_frame: bool | None = None,
        margin_pct: int | None = None,
    ) -> dict[str, Any]:
        """Return the config payload expected by ClackEngine.setConfig()."""
        use_fill = self.export_fill_frame if fill_frame is None else fill_frame
        use_margin = self.export_margin_pct if margin_pct is None else margin_pct
        return {
            "preset": self.preset,
            "rows": max(1, min(20, int(self.rows))),
            "cols": max(1, min(60, int(self.cols))),
            "flipSpeedMs": max(15, min(300, int(self.flip_speed_ms))),
            "staggerMs": max(0, min(200, int(self.stagger_ms))),
            "drum": self.drum or DEFAULT_DRUM,
            "backgroundColor": self.background_color,
            "tileColor": self.tile_color,
            "textColor": self.text_color,
            "accentColor": self.accent_color,
            "headerIconColor": self.header_icon_color or self.accent_color,
            "headerTitleColor": self.header_title_color or self.accent_color,
            "statusOkColor": self.status_ok_color,
            "statusWarnColor": self.status_warn_color,
            "statusAlertColor": self.status_alert_color,
            "title": self.title,
            "subtitle": self.subtitle,
            "showHeader": bool(self.show_header),
            "headerIcon": self.header_icon,
            "headers": list(self.headers),
            "forExport": bool(for_export),
            "fillFrame": bool(use_fill),
            "marginPct": max(0, min(25, int(use_margin))),
        }

    def get_refresh_interval_ms(self) -> int | None:
        """Return repeat flip interval in milliseconds, or None when manual."""
        mode = (self.refresh_mode or "manual").lower()
        if mode == "interval":
            sec = max(1.0, float(self.refresh_interval_sec or 10.0))
            return int(round(sec * 1000))
        if mode == "rpm":
            rpm = max(0.1, float(self.refresh_rpm or 1.0))
            return int(round((60.0 / rpm) * 1000))
        return None

    def save_current_content(self) -> None:
        """Persist current active content under the active preset key."""
        self.user_content_by_preset[self.preset] = clone_content(self.content)

    def apply_preset(
        self,
        preset_id: str,
        reset_content: bool = False,
        preserve_user_content: bool = True,
    ) -> None:
        """Apply visual defaults from a preset while preserving per-preset edits."""
        if preserve_user_content and self.content:
            self.save_current_content()

        preset = get_preset(preset_id)
        self.preset = preset.id
        self.rows = preset.rows
        self.cols = preset.cols
        self.flip_speed_ms = preset.flip_speed_ms
        self.stagger_ms = preset.stagger_ms
        self.background_color = preset.background_color
        self.tile_color = preset.tile_color
        self.text_color = preset.text_color
        self.accent_color = preset.accent_color
        self.header_icon_color = preset.header_icon_color or preset.accent_color
        self.header_title_color = preset.header_title_color or preset.accent_color
        self.status_ok_color = preset.status_ok_color
        self.status_warn_color = preset.status_warn_color
        self.status_alert_color = preset.status_alert_color
        self.title = preset.title
        self.subtitle = preset.subtitle
        self.show_header = preset.show_header
        self.header_icon = preset.header_icon
        self.headers = list(preset.headers)

        if reset_content or not preserve_user_content:
            self.content = clone_content(preset.default_content)
            self.user_content_by_preset[preset.id] = clone_content(self.content)
        elif preset.id in self.user_content_by_preset:
            self.content = clone_content(self.user_content_by_preset[preset.id])
            self.rows = max(self.rows, len(self.content))
        else:
            self.content = clone_content(preset.default_content)
            self.user_content_by_preset[preset.id] = clone_content(self.content)

    def reset_preset_content(self, preset_id: str | None = None) -> None:
        """Explicitly restore default sample data for one preset only."""
        target_id = preset_id or self.preset
        preset = get_preset(target_id)
        fresh = clone_content(preset.default_content)
        self.user_content_by_preset[target_id] = fresh
        if target_id == self.preset:
            self.content = clone_content(fresh)
            self.rows = preset.rows
            self.cols = preset.cols

    @classmethod
    def from_preset(cls, preset_id: str = DEFAULT_PRESET_ID) -> ClackConfig:
        cfg = cls()
        cfg.apply_preset(preset_id, reset_content=True, preserve_user_content=False)
        return cfg

    @classmethod
    def load(cls, path: Path | None = None) -> ClackConfig:
        target = path or CONFIG_PATH
        if not target.exists():
            return cls.from_preset(DEFAULT_PRESET_ID)
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls.from_preset(DEFAULT_PRESET_ID)

        if not isinstance(raw, dict):
            return cls.from_preset(DEFAULT_PRESET_ID)

        preset_id = str(raw.get("preset", DEFAULT_PRESET_ID))
        cfg = cls.from_preset(preset_id)
        valid_fields = set(asdict(cfg).keys())
        for key, value in raw.items():
            if key in valid_fields:
                setattr(cfg, key, value)

        if not isinstance(cfg.user_content_by_preset, dict):
            cfg.user_content_by_preset = {}

        # Migrate legacy config without user_content_by_preset
        if cfg.preset not in cfg.user_content_by_preset and cfg.content:
            cfg.user_content_by_preset[cfg.preset] = clone_content(cfg.content)

        # Migrate legacy config without header_icon_color
        if "header_icon_color" not in raw or not cfg.header_icon_color:
            cfg.header_icon_color = cfg.accent_color

        # Migrate legacy config without header_title_color
        if "header_title_color" not in raw or not cfg.header_title_color:
            cfg.header_title_color = cfg.accent_color

        # Ensure refresh_mode is valid
        if cfg.refresh_mode not in REFRESH_MODES:
            cfg.refresh_mode = "manual"

        return cfg

    def save(self, path: Path | None = None) -> Path:
        target = path or CONFIG_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return target
