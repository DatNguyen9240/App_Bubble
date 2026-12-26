from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class VocabItem:
    """Vocabulary item matching the cross-platform shared JSON schema."""

    id: str
    word: str
    phonetic: str
    meaning: str
    example: str
    topic: str = "General"
    lang: str = "en-US"
    familiarity: int = 0

    @classmethod
    def from_dict(cls, data: dict[str, Any], fallback_id: str = "1") -> "VocabItem":
        return cls(
            id=str(data.get("id", fallback_id)),
            word=str(data.get("word", "")).strip(),
            phonetic=str(data.get("phonetic", "")).strip(),
            meaning=str(data.get("meaning", "")).strip(),
            example=str(data.get("example", "")).strip(),
            topic=str(data.get("topic", "General")).strip() or "General",
            lang=str(data.get("lang", "en-US")).strip() or "en-US",
            familiarity=int(data.get("familiarity", 0) or 0),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AppSettings:
    """Persisted user preferences for the Floating Vocabulary Bubble."""

    opacity: float = 0.90  # 0.40 to 1.00
    ui_scale: float = 1.00  # 0.75 to 1.50
    rotate_interval_sec: int = 20
    tts_speed: float = 1.0  # 0.8 or 1.0
    tts_lang_override: str = "auto"  # "auto" or e.g. "en-US", "zh-CN"
    snap_to_edge: bool = True
    click_through: bool = False
    auto_dim: bool = False
    pos_x: int | None = None
    pos_y: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppSettings":
        opacity = float(data.get("opacity", 0.90))
        opacity = max(0.40, min(1.00, opacity))
        ui_scale = float(data.get("ui_scale", 1.00))
        ui_scale = max(0.75, min(1.50, ui_scale))
        interval = max(5, min(300, int(data.get("rotate_interval_sec", 20))))
        speed = float(data.get("tts_speed", 1.0))
        if speed not in (0.8, 1.0):
            speed = 1.0
        return cls(
            opacity=opacity,
            ui_scale=ui_scale,
            rotate_interval_sec=interval,
            tts_speed=speed,
            tts_lang_override=str(data.get("tts_lang_override", "auto")),
            snap_to_edge=bool(data.get("snap_to_edge", True)),
            click_through=bool(data.get("click_through", False)),
            auto_dim=bool(data.get("auto_dim", False)),
            pos_x=data.get("pos_x"),
            pos_y=data.get("pos_y"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
