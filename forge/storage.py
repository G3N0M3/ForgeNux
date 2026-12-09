"""Atomic JSON persistence for ForgeNux high scores and run history."""

from __future__ import annotations

import json
import os
import random
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from forge.engine.engine import ForgeEngine

DEFAULT_HISTORY_PATH = Path(__file__).resolve().parents[1] / "data" / "history.json"
DEFAULT_SAVES_PATH = Path(__file__).resolve().parents[1] / "data" / "saves.json"
DEFAULT_ENCYCLOPEDIA_PATH = Path(__file__).resolve().parents[1] / "data" / "encyclopedia.json"
MAX_RECENT_RUNS = 10
MAX_SAVE_SLOTS = 3


def default_data_dir() -> Path:
    """Return the active persistence directory, honoring FORGENUX_DATA_DIR if set."""
    override = os.environ.get("FORGENUX_DATA_DIR", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[1] / "data"


def _atomic_write_json(path: Path, prefix: str, payload: dict) -> None:
    """Atomically write a JSON dictionary to disk via temp file + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=prefix,
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


@dataclass(frozen=True)
class RunSummary:
    """Compact summary of a completed ForgeNux run."""

    timestamp: str
    day_reached: int
    dragon_slain: bool
    highest_blade_value: int
    total_tribute_paid: int
    swords_forged: int
    swords_shattered: int
    relic_count: int

    @classmethod
    def from_dict(cls, data: dict) -> RunSummary:
        return cls(
            timestamp=str(data.get("timestamp", "")),
            day_reached=int(data.get("day_reached", 1)),
            dragon_slain=bool(data.get("dragon_slain", False)),
            highest_blade_value=int(data.get("highest_blade_value", 0)),
            total_tribute_paid=int(data.get("total_tribute_paid", 0)),
            swords_forged=int(data.get("swords_forged", 0)),
            swords_shattered=int(data.get("swords_shattered", 0)),
            relic_count=int(data.get("relic_count", 0)),
        )


@dataclass
class HistoryData:
    """Aggregate lifetime stats and recent runs."""

    runs_played: int = 0
    victories: int = 0
    best_day: int = 0
    highest_blade_value: int = 0
    total_swords_forged: int = 0
    total_shattered: int = 0
    recent_runs: list[RunSummary] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> HistoryData:
        raw_runs = data.get("recent_runs", [])
        runs: list[RunSummary] = []
        if isinstance(raw_runs, list):
            for entry in raw_runs[:MAX_RECENT_RUNS]:
                if isinstance(entry, dict):
                    runs.append(RunSummary.from_dict(entry))
        return cls(
            runs_played=int(data.get("runs_played", 0)),
            victories=int(data.get("victories", 0)),
            best_day=int(data.get("best_day", 0)),
            highest_blade_value=int(data.get("highest_blade_value", 0)),
            total_swords_forged=int(data.get("total_swords_forged", 0)),
            total_shattered=int(data.get("total_shattered", 0)),
            recent_runs=runs,
        )


class HistoryManager:
    """Loads and atomically saves ForgeNux run history to JSON."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_data_dir() / "history.json"
        self.data: HistoryData = self.load()

    def load(self) -> HistoryData:
        """Load history from disk, falling back cleanly if missing or corrupt."""
        if not self.path.exists():
            return HistoryData()
        try:
            raw = self.path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                return HistoryData()
            return HistoryData.from_dict(parsed)
        except (OSError, ValueError, TypeError):
            return HistoryData()

    def save(self) -> None:
        """Atomically persist history via temp file + os.replace."""
        _atomic_write_json(self.path, ".history_", asdict(self.data))

    def record_run(self, engine: ForgeEngine) -> RunSummary:
        """Record a finished run from ForgeEngine and save atomically."""
        summary = RunSummary(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M"),
            day_reached=engine.day,
            dragon_slain=engine.dragon_slain,
            highest_blade_value=engine.highest_blade_value,
            total_tribute_paid=engine.total_tribute_paid,
            swords_forged=engine.swords_forged,
            swords_shattered=engine.swords_shattered,
            relic_count=len(engine.relics),
        )
        self.data.runs_played += 1
        if engine.dragon_slain:
            self.data.victories += 1
        self.data.best_day = max(self.data.best_day, engine.day)
        self.data.highest_blade_value = max(
            self.data.highest_blade_value,
            engine.highest_blade_value,
        )
        self.data.total_swords_forged += engine.swords_forged
        self.data.total_shattered += engine.swords_shattered
        self.data.recent_runs.insert(0, summary)
        self.data.recent_runs = self.data.recent_runs[:MAX_RECENT_RUNS]
        self.save()
        return summary


@dataclass(frozen=True)
class SaveSlot:
    """Metadata and serialized run snapshot for one save slot (1..3)."""

    slot_id: int
    saved_at: str
    day: int
    endless: bool
    lives: int
    max_lives: int
    money: int
    sword_count: int
    relic_count: int
    active_blade_name: str
    engine_state: dict

    def to_dict(self) -> dict:
        return {
            "slot_id": self.slot_id,
            "saved_at": self.saved_at,
            "day": self.day,
            "endless": self.endless,
            "lives": self.lives,
            "max_lives": self.max_lives,
            "money": self.money,
            "sword_count": self.sword_count,
            "relic_count": self.relic_count,
            "active_blade_name": self.active_blade_name,
            "engine_state": self.engine_state,
        }

    @classmethod
    def from_dict(cls, data: dict) -> SaveSlot:
        return cls(
            slot_id=int(data.get("slot_id", 1)),
            saved_at=str(data.get("saved_at", "")),
            day=max(1, int(data.get("day", 1))),
            endless=bool(data.get("endless", False)),
            lives=max(0, int(data.get("lives", 3))),
            max_lives=max(1, int(data.get("max_lives", 3))),
            money=max(0, int(data.get("money", 0))),
            sword_count=max(0, int(data.get("sword_count", 0))),
            relic_count=max(0, int(data.get("relic_count", 0))),
            active_blade_name=str(data.get("active_blade_name", "None")),
            engine_state=dict(data.get("engine_state", {})),
        )


class SaveSlotManager:
    """Loads and atomically persists up to 3 in-progress ForgeNux run save slots."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_data_dir() / "saves.json"
        self.slots: dict[int, SaveSlot] = self.load()

    def load(self) -> dict[int, SaveSlot]:
        """Load save slots from disk, falling back cleanly if missing or corrupt."""
        if not self.path.exists():
            return {}
        try:
            raw = self.path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                return {}
            raw_slots = parsed.get("slots", {})
            if not isinstance(raw_slots, dict):
                return {}
            loaded: dict[int, SaveSlot] = {}
            for key, entry in raw_slots.items():
                slot_id = int(key)
                if 1 <= slot_id <= MAX_SAVE_SLOTS and isinstance(entry, dict):
                    loaded[slot_id] = SaveSlot.from_dict({**entry, "slot_id": slot_id})
            return loaded
        except (OSError, ValueError, TypeError):
            return {}

    def save(self) -> None:
        """Atomically persist all save slots via temp file + os.replace."""
        payload = {
            "slots": {str(slot_id): slot.to_dict() for slot_id, slot in sorted(self.slots.items())}
        }
        _atomic_write_json(self.path, ".saves_", payload)

    def list_slots(self) -> list[SaveSlot | None]:
        """Return the ordered list of slots [Slot 1, Slot 2, Slot 3]."""
        return [self.slots.get(i) for i in range(1, MAX_SAVE_SLOTS + 1)]

    def has_any_save(self) -> bool:
        return bool(self.slots)

    def save_slot(self, slot_id: int, engine: ForgeEngine) -> SaveSlot:
        """Snapshot an in-progress ForgeEngine into slot 1..3 and persist atomically."""
        if not (1 <= slot_id <= MAX_SAVE_SLOTS):
            raise ValueError(f"Save slot must be 1..{MAX_SAVE_SLOTS}, got {slot_id}")
        active_name = (
            f"{engine.blade.name} (Lv {engine.blade.strikes})"
            if engine.blade is not None
            else "Empty anvil"
        )
        slot = SaveSlot(
            slot_id=slot_id,
            saved_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
            day=engine.day,
            endless=engine.endless,
            lives=engine.lives,
            max_lives=engine.max_lives,
            money=engine.money,
            sword_count=len(engine.swords) + (1 if engine.blade is not None else 0),
            relic_count=len(engine.relics),
            active_blade_name=active_name,
            engine_state=engine.to_dict(),
        )
        self.slots[slot_id] = slot
        self.save()
        return slot

    def load_engine(
        self,
        slot_id: int,
        rng: random.Random | None = None,
    ) -> ForgeEngine | None:
        """Restore the ForgeEngine stored in slot 1..3, or None if empty."""
        from forge.engine.engine import ForgeEngine

        slot = self.slots.get(slot_id)
        if slot is None:
            return None
        return ForgeEngine.from_dict(slot.engine_state, rng=rng)

    def delete_slot(self, slot_id: int) -> bool:
        """Delete a save slot and persist atomically."""
        if slot_id not in self.slots:
            return False
        del self.slots[slot_id]
        self.save()
        return True


class EncyclopediaManager:
    """Persist all seen sword evolution forms (`weapon_id:stage`) across runs."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_data_dir() / "encyclopedia.json"
        self.seen: set[str] = self.load()

    def load(self) -> set[str]:
        """Load discovered sword forms from disk, recovering cleanly on corruption."""
        if not self.path.exists():
            return set()
        try:
            raw = self.path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                return set()
            entries = parsed.get("seen", [])
            if not isinstance(entries, list):
                return set()
            return {str(e) for e in entries if ":" in str(e)}
        except (OSError, ValueError, TypeError):
            return set()

    def save(self) -> None:
        """Atomically persist encyclopedia entries via temp file + os.replace."""
        _atomic_write_json(self.path, ".encyclopedia_", {"seen": sorted(self.seen)})

    def record_forms(self, forms: Iterable[str]) -> bool:
        """Record any newly seen forms; persist if anything new was discovered."""
        new_items = {str(f) for f in forms if ":" in str(f)} - self.seen
        if not new_items:
            return False
        self.seen.update(new_items)
        self.save()
        return True

    def is_seen(self, weapon_id: str, stage: int) -> bool:
        return f"{weapon_id}:{stage}" in self.seen

    def discovered_count(self) -> int:
        from forge.engine.weapons import WEAPONS_BY_ID

        valid = 0
        for token in self.seen:
            wid, _, st = token.partition(":")
            if wid in WEAPONS_BY_ID and st.isdigit() and 0 <= int(st) <= 5:
                valid += 1
        return valid

    def total_forms(self) -> int:
        from forge.engine.weapons import WEAPONS

        return len(WEAPONS) * 6
