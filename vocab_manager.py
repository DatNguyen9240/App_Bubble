from __future__ import annotations

import csv
import json
import random
from pathlib import Path
from typing import Iterable

from models import AppSettings, VocabItem

DEFAULT_VOCAB: list[dict] = []

EMPTY_PLACEHOLDER = VocabItem(
    id="0",
    word="Chưa có từ vựng",
    phonetic="",
    meaning="Bấm nút Cài đặt góc trên phải để dán từ hoặc Import JSON/CSV",
    example="Hỗ trợ dán JSON hoặc từng dòng: word | phonetic | meaning | example",
    topic="Trống",
    lang="en-US",
    familiarity=0,
)

CSV_FIELDS = [
    "id",
    "word",
    "phonetic",
    "meaning",
    "example",
    "topic",
    "lang",
    "familiarity",
]


class VocabManager:
    """Manages vocabulary storage, SRS weighting, navigation history, and JSON/CSV I/O."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or (Path(__file__).resolve().parent / "data")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.vocab_path = self.data_dir / "vocab.json"
        self.settings_path = self.data_dir / "settings.json"

        self.items: list[VocabItem] = []
        self.settings: AppSettings = AppSettings()
        self._history: list[int] = []
        self._history_pos: int = -1

        self.load_settings()
        self.load_vocab()

    def load_settings(self) -> AppSettings:
        if self.settings_path.exists():
            try:
                raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
                self.settings = AppSettings.from_dict(raw)
                return self.settings
            except Exception:
                pass
        self.settings = AppSettings()
        self.save_settings()
        return self.settings

    def save_settings(self) -> None:
        self.settings_path.write_text(
            json.dumps(self.settings.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_vocab(self) -> list[VocabItem]:
        if not self.vocab_path.exists():
            self.items = []
            self.save_vocab()
        else:
            try:
                raw = json.loads(self.vocab_path.read_text(encoding="utf-8"))
                self.items = [
                    VocabItem.from_dict(d, fallback_id=str(i + 1))
                    for i, d in enumerate(raw)
                    if isinstance(d, dict) and str(d.get("word", "")).strip()
                ]
            except Exception:
                self.items = []

        self._history = [0] if self.items else []
        self._history_pos = 0 if self.items else -1
        return self.items

    def save_vocab(self) -> None:
        payload = [item.to_dict() for item in self.items]
        self.vocab_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @property
    def current_item(self) -> VocabItem:
        if not self.items:
            return EMPTY_PLACEHOLDER
        if self._history_pos < 0 or self._history_pos >= len(self._history):
            self._history = [0]
            self._history_pos = 0
        idx = self._history[self._history_pos]
        if idx < 0 or idx >= len(self.items):
            idx = 0
            self._history[self._history_pos] = 0
        return self.items[idx]

    def _srs_weight(self, item: VocabItem) -> float:
        """
        Simple SRS weighting:
        - familiarity <= 0 ("Chưa nhớ"): highest weight (appears frequently)
        - familiarity == 1: medium-high
        - familiarity >= 2 ("Đã thuộc"): exponentially lower frequency
        """
        fam = max(-2, min(8, item.familiarity))
        if fam <= 0:
            return 10.0 + abs(fam) * 4.0
        return max(0.5, 10.0 / (2.0 ** fam))

    def next_item(self) -> VocabItem:
        if not self.items:
            return EMPTY_PLACEHOLDER

        # If user stepped back in history, step forward first
        if self._history_pos < len(self._history) - 1:
            self._history_pos += 1
            return self.current_item

        if len(self.items) == 1:
            return self.items[0]

        current_idx = self._history[self._history_pos] if self._history else 0
        candidates = [i for i in range(len(self.items)) if i != current_idx]
        weights = [self._srs_weight(self.items[i]) for i in candidates]
        chosen_idx = random.choices(candidates, weights=weights, k=1)[0]

        self._history.append(chosen_idx)
        if len(self._history) > 100:
            self._history = self._history[-100:]
        self._history_pos = len(self._history) - 1
        return self.items[chosen_idx]

    def prev_item(self) -> VocabItem:
        if not self.items:
            return EMPTY_PLACEHOLDER
        if self._history_pos > 0:
            self._history_pos -= 1
            return self.current_item
        # Wrap to previous index if at start of history
        current_idx = self._history[0] if self._history else 0
        prev_idx = (current_idx - 1) % len(self.items)
        self._history.insert(0, prev_idx)
        self._history_pos = 0
        return self.items[prev_idx]

    def mark_unknown(self) -> VocabItem:
        """Mark current word as 'Chưa nhớ' -> reset/lower familiarity so it repeats more often."""
        if not self.items:
            return EMPTY_PLACEHOLDER
        item = self.current_item
        item.familiarity = max(-2, min(0, item.familiarity - 1))
        self.save_vocab()
        return item

    def mark_known(self) -> VocabItem:
        """Mark current word as 'Đã thuộc' -> increase familiarity so interval widens."""
        if not self.items:
            return EMPTY_PLACEHOLDER
        item = self.current_item
        item.familiarity = min(8, max(1, item.familiarity + 1))
        self.save_vocab()
        return item

    def clear_all(self) -> None:
        self.items = []
        self._history = []
        self._history_pos = -1
        self.save_vocab()

    def parse_pasted_text(self, text: str) -> list[VocabItem]:
        """
        Parse pasted vocabulary from either:
        1) JSON array (standard schema, partial fields allowed)
        2) Line-by-line text:
           - word | phonetic | meaning | example | topic
           - word ; meaning ...
           - word <tab> meaning ...
           - word - meaning  or  word : meaning
        """
        raw = text.strip()
        if not raw:
            return []

        if raw.startswith("[") or raw.startswith("{"):
            data = json.loads(raw)
            if isinstance(data, dict):
                data = [data]
            if not isinstance(data, list):
                raise ValueError("JSON phải là một mảng [...] hoặc đối tượng {...}.")
            return [
                VocabItem.from_dict(d, fallback_id=str(i + 1))
                for i, d in enumerate(data)
                if isinstance(d, dict) and str(d.get("word", "")).strip()
            ]

        parsed: list[VocabItem] = []
        for idx, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            parts: list[str] = []
            for sep in ("|", "\t", ";"):
                if sep in line:
                    parts = [p.strip() for p in line.split(sep)]
                    break

            if not parts:
                for sep in (" - ", " – ", ": "):
                    if sep in line:
                        parts = [p.strip() for p in line.split(sep, 1)]
                        break

            if not parts:
                parts = [line, ""]

            word = parts[0]
            if not word:
                continue

            if len(parts) == 2:
                phonetic, meaning, example, topic = "", parts[1], "", "General"
            elif len(parts) == 3:
                # Could be: word | phonetic | meaning  OR  word | meaning | example
                if parts[1].startswith("/") or parts[1].startswith("["):
                    phonetic, meaning, example, topic = parts[1], parts[2], "", "General"
                else:
                    phonetic, meaning, example, topic = "", parts[1], parts[2], "General"
            else:
                phonetic = parts[1] if len(parts) > 1 else ""
                meaning = parts[2] if len(parts) > 2 else ""
                example = parts[3] if len(parts) > 3 else ""
                topic = parts[4] if len(parts) > 4 and parts[4] else "General"

            parsed.append(
                VocabItem(
                    id=str(idx),
                    word=word,
                    phonetic=phonetic,
                    meaning=meaning,
                    example=example,
                    topic=topic,
                    lang="en-US",
                    familiarity=0,
                )
            )
        return parsed

    def stats(self) -> tuple[int, int, int]:
        """Return (total, mastered (familiarity >= 2), learning (familiarity <= 0))."""
        total = len(self.items)
        mastered = sum(1 for x in self.items if x.familiarity >= 2)
        learning = sum(1 for x in self.items if x.familiarity <= 0)
        return total, mastered, learning

    def add_or_replace_items(self, new_items: Iterable[VocabItem], replace: bool = False) -> int:
        valid = [x for x in new_items if x.word]
        if not valid:
            return 0
        if replace:
            self.items = valid
        else:
            existing_words = {x.word.lower(): i for i, x in enumerate(self.items)}
            next_id = len(self.items) + 1
            for item in valid:
                key = item.word.lower()
                if key in existing_words:
                    self.items[existing_words[key]] = item
                else:
                    if not item.id:
                        item.id = str(next_id)
                        next_id += 1
                    self.items.append(item)
        self._history = [0]
        self._history_pos = 0
        self.save_vocab()
        return len(valid)

    def export_json(self, file_path: Path) -> int:
        payload = [item.to_dict() for item in self.items]
        file_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return len(payload)

    def import_json(self, file_path: Path, replace: bool = False) -> int:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("JSON file must contain an array of vocabulary objects.")
        parsed = [
            VocabItem.from_dict(d, fallback_id=str(i + 1))
            for i, d in enumerate(raw)
            if isinstance(d, dict)
        ]
        return self.add_or_replace_items(parsed, replace=replace)

    def export_csv(self, file_path: Path) -> int:
        with file_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for item in self.items:
                writer.writerow(item.to_dict())
        return len(self.items)

    def import_csv(self, file_path: Path, replace: bool = False) -> int:
        parsed: list[VocabItem] = []
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=1):
                parsed.append(VocabItem.from_dict(row, fallback_id=str(idx)))
        return self.add_or_replace_items(parsed, replace=replace)
