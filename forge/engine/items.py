"""Forging outcomes and Wandering Soul Merchant items for ForgeNux."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from forge.engine.weapons import WeaponBlueprint, unlocked_weapons


class StrikeOutcome(str, Enum):
    """Five possible consequences of hammering a sword on the anvil."""

    BREAK = "BREAK"
    DAMAGED = "DAMAGED"
    KEEP = "KEEP"
    SUCCESS = "SUCCESS"
    BIG_SUCCESS = "BIG_SUCCESS"


OUTCOME_ORDER: tuple[StrikeOutcome, ...] = (
    StrikeOutcome.BREAK,
    StrikeOutcome.DAMAGED,
    StrikeOutcome.KEEP,
    StrikeOutcome.SUCCESS,
    StrikeOutcome.BIG_SUCCESS,
)


class ItemKind(str, Enum):
    """Behavior category for Soul Merchant items."""

    PERMANENT_SLOT = "PERMANENT_SLOT"
    CONSUMABLE_SLOT = "CONSUMABLE_SLOT"
    BLADE_BUFF = "BLADE_BUFF"
    INSTANT_UTILITY = "INSTANT_UTILITY"
    REVIVE_BLADE = "REVIVE_BLADE"
    LIFE_RESTORE = "LIFE_RESTORE"


@dataclass(frozen=True)
class SoulItem:
    """Merchandise offered by the Wandering Soul Merchant."""

    id: str
    name: str
    cost: int
    kind: ItemKind
    short_desc: str
    description: str
    slot_deltas: tuple[tuple[StrikeOutcome, int], ...] = ()
    zero_outcomes: tuple[StrikeOutcome, ...] = ()
    effect_id: str = ""
    amount: int = 0


SOUL_ITEMS: tuple[SoulItem, ...] = (
    # Permanent Slot Upgrades
    SoulItem(
        id="whetstone",
        name="Whetstone",
        cost=40,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm +1 SUCCESS slot",
        description="Permanently adds +1 SUCCESS slot.",
        slot_deltas=((StrikeOutcome.SUCCESS, 1),),
    ),
    SoulItem(
        id="starlight_dust",
        name="Starlight Dust",
        cost=75,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm +1 BIG_SUC slot",
        description="Permanently adds +1 BIG SUCCESS slot.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 1),),
    ),
    SoulItem(
        id="bellows_charm",
        name="Bellows Charm",
        cost=55,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm -1 DAMAGED slot",
        description="Permanently removes 1 DAMAGED slot (min 0).",
        slot_deltas=((StrikeOutcome.DAMAGED, -1),),
    ),
    SoulItem(
        id="anvil_seal",
        name="Anvil Seal",
        cost=80,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm -1 BREAK slot",
        description="Permanently removes 1 BREAK slot (min 0).",
        slot_deltas=((StrikeOutcome.BREAK, -1),),
    ),
    SoulItem(
        id="keep_stone",
        name="Keep Stone",
        cost=45,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm +1 KEEP slot",
        description="Permanently adds +1 KEEP slot (safer buffer).",
        slot_deltas=((StrikeOutcome.KEEP, 1),),
    ),
    SoulItem(
        id="keen_file",
        name="Keen File",
        cost=50,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm -1 KEEP slot",
        description="Permanently removes 1 KEEP slot (sharper rolls).",
        slot_deltas=((StrikeOutcome.KEEP, -1),),
    ),
    SoulItem(
        id="master_whetstone",
        name="Master Whetstone",
        cost=85,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm +2 SUCCESS",
        description="Permanently adds +2 SUCCESS slots.",
        slot_deltas=((StrikeOutcome.SUCCESS, 2),),
    ),
    SoulItem(
        id="eclipse_shard",
        name="Eclipse Shard",
        cost=135,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm +2 BIG, +1 BRK",
        description="Permanently +2 BIG SUCCESS slots, but +1 BREAK slot.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 2), (StrikeOutcome.BREAK, 1)),
    ),
    SoulItem(
        id="warden_rune",
        name="Warden Rune",
        cost=115,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm -1 BRK & -1 DMG",
        description="Permanently removes 1 BREAK and 1 DAMAGED slot.",
        slot_deltas=((StrikeOutcome.BREAK, -1), (StrikeOutcome.DAMAGED, -1)),
    ),
    SoulItem(
        id="chaos_die",
        name="Chaos Die",
        cost=70,
        kind=ItemKind.PERMANENT_SLOT,
        short_desc="Perm +2 BIG, -2 KEEP",
        description="Permanently +2 BIG SUCCESS slots and -2 KEEP slots.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 2), (StrikeOutcome.KEEP, -2)),
    ),
    # Consumables (stored in inventory, used via [U])
    SoulItem(
        id="quench_vial",
        name="Quench Vial",
        cost=45,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: 0% BREAK",
        description="Next strike has 0 BREAK slots (0% Break risk).",
        zero_outcomes=(StrikeOutcome.BREAK,),
    ),
    SoulItem(
        id="sun_oil",
        name="Sun Oil",
        cost=60,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: +4 BIG_SUC",
        description="Next strike gains +4 BIG SUCCESS slots.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 4),),
    ),
    SoulItem(
        id="steady_chalk",
        name="Steady Chalk",
        cost=35,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: 0 DMG & KEEP",
        description="Next strike has 0 DAMAGED and 0 KEEP slots.",
        zero_outcomes=(StrikeOutcome.DAMAGED, StrikeOutcome.KEEP),
    ),
    SoulItem(
        id="divine_resin",
        name="Divine Resin",
        cost=85,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: Only SUC/BIG",
        description="Next strike has 0 BREAK, 0 DAMAGED, and 0 KEEP slots.",
        zero_outcomes=(StrikeOutcome.BREAK, StrikeOutcome.DAMAGED, StrikeOutcome.KEEP),
    ),
    SoulItem(
        id="dragon_oil",
        name="Dragon Oil",
        cost=95,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: +8 BIG, 0 BRK",
        description="Next strike gains +8 BIG SUCCESS slots and 0 BREAK.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 8),),
        zero_outcomes=(StrikeOutcome.BREAK,),
    ),
    SoulItem(
        id="precision_wax",
        name="Precision Wax",
        cost=40,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: +6 SUCCESS",
        description="Next strike gains +6 SUCCESS slots.",
        slot_deltas=((StrikeOutcome.SUCCESS, 6),),
    ),
    SoulItem(
        id="iron_salve",
        name="Iron Salve",
        cost=55,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: 0 BRK & DMG",
        description="Next strike has 0 BREAK and 0 DAMAGED slots.",
        zero_outcomes=(StrikeOutcome.BREAK, StrikeOutcome.DAMAGED),
    ),
    SoulItem(
        id="gamblers_flux",
        name="Gambler's Flux",
        cost=50,
        kind=ItemKind.CONSUMABLE_SLOT,
        short_desc="Next: +10 BIG, 0 KEP",
        description="Next strike gains +10 BIG SUCCESS and 0 KEEP slots.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 10),),
        zero_outcomes=(StrikeOutcome.KEEP,),
    ),
    # Active-Blade Consumables (stored in inventory, used via [U])
    SoulItem(
        id="polish_cloth",
        name="Polish Cloth",
        cost=45,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Sword +25% $ value",
        description="Increases active sword's $ value by +25% immediately.",
        effect_id="value_pct",
        amount=25,
    ),
    SoulItem(
        id="gilded_lacquer",
        name="Gilded Lacquer",
        cost=95,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Sword +50% $ value",
        description="Increases active sword's $ value by +50% immediately.",
        effect_id="value_pct",
        amount=50,
    ),
    SoulItem(
        id="frenzy_tonic",
        name="Frenzy Tonic",
        cost=55,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Blade +5 Frenzy hits",
        description="Adds +5 Hit Frenzy progress to the active sword.",
        effect_id="frenzy_hits",
        amount=5,
    ),
    SoulItem(
        id="berserk_elixir",
        name="Berserk Elixir",
        cost=85,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Start Frenzy now!",
        description="Immediately triggers Hit Frenzy on the active sword.",
        effect_id="start_frenzy",
        amount=5,
    ),
    SoulItem(
        id="temper_scroll",
        name="Temper Scroll",
        cost=65,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Sword +1 safe Lv",
        description="Safely upgrades active sword by +1 Strike level.",
        effect_id="add_levels",
        amount=1,
    ),
    SoulItem(
        id="ascension_tome",
        name="Ascension Tome",
        cost=130,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Sword +3 safe Lv",
        description="Safely upgrades active sword by +3 Strike levels.",
        effect_id="add_levels",
        amount=3,
    ),
    SoulItem(
        id="mirror_shard",
        name="Mirror Shard",
        cost=140,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Clone active sword",
        description="Clones active sword into your Sword List (unselected).",
        effect_id="clone_blade",
        amount=1,
    ),
    SoulItem(
        id="starlight_scroll",
        name="Starlight Scroll",
        cost=160,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Evolve to next stage",
        description="Safely evolves active sword to its next stage (Lv 10-50).",
        effect_id="evolve_next",
        amount=1,
    ),
    SoulItem(
        id="bounty_tag",
        name="Bounty Tag",
        cost=75,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Blade +50% Tribute $",
        description="Marks active sword as Blessed (+50% Tribute & $ value).",
        effect_id="bless_tribute",
        amount=50,
    ),
    SoulItem(
        id="phoenix_vial",
        name="Phoenix Vial",
        cost=90,
        kind=ItemKind.BLADE_BUFF,
        short_desc="Ward: 1st BREAK->KEEP",
        description="Wards active blade: its next BREAK becomes KEEP (persists).",
        effect_id="phoenix_ward",
        amount=1,
    ),
    SoulItem(
        id="soul_mender",
        name="Soul Mender",
        cost=65,
        kind=ItemKind.REVIVE_BLADE,
        short_desc="Revive broken sword",
        description="Use after a sword breaks to return it to the anvil.",
    ),
    # Instant Utilities & Life Restore
    SoulItem(
        id="relic_token",
        name="Relic Token",
        cost=75,
        kind=ItemKind.INSTANT_UTILITY,
        short_desc="+1 Relic Sword now",
        description="Immediately grants +1 Relic Sword credit for [M] Shop.",
        effect_id="relic_swords",
        amount=1,
    ),
    SoulItem(
        id="relic_cache",
        name="Relic Cache",
        cost=135,
        kind=ItemKind.INSTANT_UTILITY,
        short_desc="+2 Relic Swords now",
        description="Immediately grants +2 Relic Sword credits for [M] Shop.",
        effect_id="relic_swords",
        amount=2,
    ),
    SoulItem(
        id="mystery_bundle",
        name="Mystery Bundle",
        cost=60,
        kind=ItemKind.INSTANT_UTILITY,
        short_desc="+2 random swords",
        description="Immediately adds 2 random unlocked swords to Sword List.",
        effect_id="bonus_swords",
        amount=2,
    ),
    SoulItem(
        id="soul_bell",
        name="Soul Bell",
        cost=30,
        kind=ItemKind.INSTANT_UTILITY,
        short_desc="Refresh Soul Shop",
        description="Rings to refresh the Soul Merchant's swords & items now.",
        effect_id="refresh_shop",
        amount=1,
    ),
    SoulItem(
        id="relic_chisel",
        name="Relic Chisel",
        cost=35,
        kind=ItemKind.INSTANT_UTILITY,
        short_desc="Refresh [M] Relics",
        description="Immediately refreshes the daily [M] Relic Machine stock.",
        effect_id="refresh_relics",
        amount=1,
    ),
    SoulItem(
        id="soul_ember",
        name="Soul Ember",
        cost=90,
        kind=ItemKind.LIFE_RESTORE,
        short_desc="+1 Life (max 3)",
        description="Restores +1 Life immediately (up to 3/3).",
    ),
)

SOUL_ITEM_BY_ID: dict[str, SoulItem] = {item.id: item for item in SOUL_ITEMS}

MERCHANT_SWORD_PRICES: dict[str, int] = {
    "branch": 25,
    "dagger": 30,
    "nail": 35,
    "spoon": 40,
    "longsword": 45,
    "shard": 60,
    "greatsword": 75,
    "runeblade": 95,
}


def roll_soul_shop(
    day: int,
    rng: random.Random,
    sword_count: int = 2,
    item_count: int = 4,
) -> tuple[list[tuple[WeaponBlueprint, int]], list[SoulItem]]:
    """Roll merchandise (swords + items) for the Wandering Soul Merchant."""
    pool = unlocked_weapons(day)
    swords: list[tuple[WeaponBlueprint, int]] = []
    for _ in range(sword_count):
        bp = rng.choice(pool)
        price = MERCHANT_SWORD_PRICES.get(bp.id, 50)
        swords.append((bp, price))

    items = rng.sample(list(SOUL_ITEMS), k=min(item_count, len(SOUL_ITEMS)))
    return swords, items
