"""Pure deterministic Day 30 Boss Battle combat rules for ForgeNux (zero Rich imports)."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from forge.engine.engine import Blade

AMBUSH_MIN_STRIKES = 20
DRAGON_MAX_HP = 450


def can_survive_ambush(blade: Blade | None) -> bool:
    """Return True if the strongest remaining blade can parry Ignis-Vael's Day 30 ambush."""
    return blade is not None and blade.strikes >= AMBUSH_MIN_STRIKES


@dataclass(frozen=True)
class CombatStats:
    """Combat ATK, BLK, and Form 6/6 Apex Spell data derived from sword type & level."""

    atk: int
    blk: int
    has_spell: bool
    spell_name: str
    spell_cooldown: int
    spell_desc: str


def compute_combat_stats(blade: Blade) -> CombatStats:
    """Compute attack, block, and Apex Spell availability for a Blade."""
    bp = blade.blueprint
    atk = max(1, int(round(bp.base_atk + blade.strikes * bp.atk_per_lv)))
    blk = max(1, int(round(bp.base_blk + blade.strikes * bp.blk_per_lv)))
    return CombatStats(
        atk=atk,
        blk=blk,
        has_spell=(blade.evolution_stage == 5),
        spell_name=bp.spell_name,
        spell_cooldown=bp.spell_cooldown,
        spell_desc=bp.spell_desc,
    )


class DragonIntent(str, Enum):
    """Telegraphed Ignis-Vael attack intent."""

    CLAW_SWIPE = "Claw Swipe"
    TAIL_SMASH = "Tail Smash"
    CINDER_BREATH = "Cinder Breath"


@dataclass(frozen=True)
class CombatTurnResult:
    """Outcome of one Attack / Block / Spell combat turn."""

    ok: bool
    message: str
    player_dmg_dealt: int = 0
    dragon_dmg_dealt: int = 0
    healed: int = 0
    battle_over: bool = False
    player_won: bool = False


def endless_dragon_profile(dragons_slain: int) -> tuple[str, int, float]:
    """Return (name, max_hp, damage_mult) for an Endless Mode Rival Wyrm confrontation."""
    tier = max(1, dragons_slain)
    names = {
        1: "Ashen Wyrm",
        2: "Cinder Sovereign",
        3: "Abyssal Drake",
    }
    name = names.get(tier, f"Elder Wyrm Mk.{tier}")
    max_hp = DRAGON_MAX_HP + 100 * tier
    dmg_mult = 1.0 + 0.10 * tier
    return name, max_hp, dmg_mult


class DragonBattle:
    """Deterministic turn-based Attack / Block / Spell battle against Ignis-Vael or a Rival Wyrm."""

    def __init__(
        self,
        blade: Blade,
        lives: int,
        money: int,
        rng: random.Random | None = None,
        dragon_name: str = "Ignis-Vael",
        dragon_max_hp: int = DRAGON_MAX_HP,
        damage_mult: float = 1.0,
    ) -> None:
        self.rng = rng or random.Random()
        self.blade = blade
        self.stats = compute_combat_stats(blade)
        self.money = max(0, money)
        self.dragon_name = dragon_name
        self.base_damage_mult = max(0.5, damage_mult)

        self.player_max_hp = 100 + max(1, lives) * 20
        self.player_hp = self.player_max_hp
        self.dragon_max_hp = max(100, dragon_max_hp)
        self.dragon_hp = self.dragon_max_hp

        self.turn = 1
        self.spell_cd = 0
        self.dragon_dmg_mult = 1.0
        self.dragon_stunned = False

        self.next_intent, self.next_intent_dmg = self._roll_intent()
        self.log: list[str] = [
            f"{self.dragon_name} towers above! Wielding {blade.name} (ATK:{self.stats.atk} BLK:{self.stats.blk})."
        ]
        self.over = False
        self.player_won = False

    def _add_log(self, line: str) -> None:
        self.log.append(line)
        if len(self.log) > 10:
            self.log = self.log[-10:]

    def _roll_intent(self) -> tuple[DragonIntent, int]:
        if self.turn % 3 == 0:
            dmg = int(round(self.rng.randint(52, 62) * self.base_damage_mult))
            return DragonIntent.CINDER_BREATH, dmg
        if self.rng.random() < 0.45:
            dmg = int(round(self.rng.randint(34, 42) * self.base_damage_mult))
            return DragonIntent.TAIL_SMASH, dmg
        dmg = int(round(self.rng.randint(22, 28) * self.base_damage_mult))
        return DragonIntent.CLAW_SWIPE, dmg

    def _heal_player(self, amount: int) -> int:
        if amount <= 0:
            return 0
        old = self.player_hp
        self.player_hp = min(self.player_max_hp, self.player_hp + amount)
        return self.player_hp - old

    def _resolve_turn(
        self,
        player_dmg: int,
        healed: int,
        lead_msg: str,
        *,
        blocked: bool = False,
        shield_full: bool = False,
        reflect_pct: float = 0.0,
        cd_tick: int = 1,
        spell_cast: bool = False,
    ) -> CombatTurnResult:
        total_dealt = 0
        if player_dmg > 0:
            self.dragon_hp = max(0, self.dragon_hp - player_dmg)
            total_dealt += player_dmg

        if self.dragon_hp <= 0:
            self.over = True
            self.player_won = True
            msg = f"{lead_msg} {self.dragon_name} falls!"
            self._add_log(msg)
            return CombatTurnResult(
                ok=True,
                message=msg,
                player_dmg_dealt=total_dealt,
                healed=healed,
                battle_over=True,
                player_won=True,
            )

        dragon_dealt = 0
        if self.dragon_stunned:
            self.dragon_stunned = False
            self.dragon_dmg_mult = 1.0
            turn_note = f"{self.dragon_name} is STUNNED and misses its turn!"
        else:
            raw = max(1, int(round(self.next_intent_dmg * self.dragon_dmg_mult)))
            self.dragon_dmg_mult = 1.0
            intent_name = self.next_intent.value

            if reflect_pct > 0:
                reflected = max(1, int(round(raw * reflect_pct)))
                self.dragon_hp = max(0, self.dragon_hp - reflected)
                total_dealt += reflected
            else:
                reflected = 0

            if shield_full:
                taken = 0
                turn_note = f"Solar Aegis blocks all dmg from {intent_name}!"
            elif blocked:
                taken = max(4, raw - self.stats.blk)
                turn_note = f"Blocked {intent_name} ({raw} -> {taken} dmg)!"
            else:
                taken = raw
                turn_note = f"{self.dragon_name} uses {intent_name} for {taken} dmg!"

            if reflected > 0:
                turn_note += f" (Reflected {reflected}!)"

            dragon_dealt = taken
            self.player_hp = max(0, self.player_hp - taken)

        if self.dragon_hp <= 0:
            self.over = True
            self.player_won = True
            msg = f"{lead_msg} {turn_note} {self.dragon_name} collapses!"
            self._add_log(msg)
            return CombatTurnResult(
                ok=True,
                message=msg,
                player_dmg_dealt=total_dealt,
                dragon_dmg_dealt=dragon_dealt,
                healed=healed,
                battle_over=True,
                player_won=True,
            )

        if self.player_hp <= 0:
            self.over = True
            self.player_won = False
            msg = f"{lead_msg} {turn_note} You fell!"
            self._add_log(msg)
            return CombatTurnResult(
                ok=True,
                message=msg,
                player_dmg_dealt=total_dealt,
                dragon_dmg_dealt=dragon_dealt,
                healed=healed,
                battle_over=True,
                player_won=False,
            )

        if not spell_cast:
            self.spell_cd = max(0, self.spell_cd - cd_tick)
        self.turn += 1
        self.next_intent, self.next_intent_dmg = self._roll_intent()
        full_msg = f"{lead_msg} {turn_note}"
        self._add_log(full_msg)
        return CombatTurnResult(
            ok=True,
            message=full_msg,
            player_dmg_dealt=total_dealt,
            dragon_dmg_dealt=dragon_dealt,
            healed=healed,
        )

    def player_attack(self) -> CombatTurnResult:
        """Strike Ignis-Vael with the wielded sword."""
        if self.over:
            return CombatTurnResult(False, "Battle has already ended.")
        dmg = self.stats.atk
        return self._resolve_turn(
            player_dmg=dmg,
            healed=0,
            lead_msg=f"You strike for {dmg} dmg!",
        )

    def player_block(self) -> CombatTurnResult:
        """Guard against Ignis-Vael using sword BLK, still taking reduced chip damage."""
        if self.over:
            return CombatTurnResult(False, "Battle has already ended.")
        return self._resolve_turn(
            player_dmg=0,
            healed=0,
            lead_msg="You raise your blade to Block!",
            blocked=True,
            cd_tick=2,
        )

    def player_spell(self) -> CombatTurnResult:
        """Cast the Form 6/6 (Lv 50+) unique Apex Spell."""
        if self.over:
            return CombatTurnResult(False, "Battle has already ended.")
        if not self.stats.has_spell:
            return CombatTurnResult(
                False,
                "Spells require a fully evolved Form 6/6 (Lv 50+) sword!",
            )
        if self.spell_cd > 0:
            return CombatTurnResult(
                False,
                f"{self.stats.spell_name} on cooldown ({self.spell_cd} turns).",
            )

        wid = self.blade.weapon_id
        atk = self.stats.atk
        dmg = atk
        healed = 0
        shield_full = False
        reflect_pct = 0.0

        if wid == "dagger":
            dmg = int(round(atk * 1.8))
            self.dragon_dmg_mult = min(self.dragon_dmg_mult, 0.50)
            lead = f"Phantom Sever deals {dmg} dmg & Blinds {self.dragon_name}!"
        elif wid == "longsword":
            dmg = int(round(atk * 1.4))
            healed = self._heal_player(int(round(self.player_max_hp * 0.25)))
            shield_full = True
            lead = f"Solar Aegis deals {dmg} dmg & heals +{healed} HP!"
        elif wid == "branch":
            dmg = atk
            healed = self._heal_player(int(round(self.player_max_hp * 0.35)))
            self.dragon_dmg_mult = min(self.dragon_dmg_mult, 0.60)
            lead = f"World Tree Bloom heals +{healed} HP & deals {dmg} dmg!"
        elif wid == "nail":
            dmg = int(round(atk * 1.7))
            healed = self._heal_player(max(1, int(round(dmg * 0.40))))
            lead = f"Soul Reap deals {dmg} dmg & drains +{healed} HP!"
        elif wid == "greatsword":
            dmg = int(round(atk * 2.3))
            lead = f"Cataclysm Cleave smashes for {dmg} dmg!"
        elif wid == "shard":
            dmg = int(round(atk * 2.0))
            reflect_pct = 0.50
            lead = f"Supernova Prism deals {dmg} dmg & raises 50% reflect!"
        elif wid == "spoon":
            bonus = min(60, max(5, self.money // 40))
            dmg = int(round(atk * 1.5)) + bonus
            lead = f"Gilded Edict deals {dmg} dmg (+{bonus} Gold)!"
        elif wid == "runeblade":
            dmg = int(round(atk * 2.1))
            self.dragon_stunned = True
            lead = f"Wyrmbane Nova deals {dmg} dmg & Stuns {self.dragon_name}!"
        else:
            dmg = int(round(atk * 1.5))
            lead = f"Arcane Strike deals {dmg} dmg!"

        self.spell_cd = self.stats.spell_cooldown
        return self._resolve_turn(
            player_dmg=dmg,
            healed=healed,
            lead_msg=lead,
            shield_full=shield_full,
            reflect_pct=reflect_pct,
            spell_cast=True,
        )
