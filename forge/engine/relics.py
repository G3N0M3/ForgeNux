"""Relic catalog (sword-cost 1-4) and Relic Machine shop rolling for ForgeNux."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

from forge.engine.items import StrikeOutcome


class RelicTier(str, Enum):
    """Rarity / risk classification for relics."""

    COMMON = "COMMON"
    RARE = "RARE"
    EPIC = "EPIC"
    CURSED = "CURSED"

    @property
    def badge(self) -> str:
        return f"[{self.value}]"

    @property
    def style(self) -> str:
        return {
            RelicTier.COMMON: "white",
            RelicTier.RARE: "bright_cyan",
            RelicTier.EPIC: "bright_magenta",
            RelicTier.CURSED: "bold bright_red",
        }[self]


@dataclass(frozen=True)
class Relic:
    """A passive rule-bending relic purchased with swords from the Relic Machine."""

    id: str
    name: str
    tier: RelicTier
    sword_cost: int
    short_desc: str
    description: str
    slot_deltas: tuple[tuple[StrikeOutcome, int], ...] = ()


RELICS: tuple[Relic, ...] = (
    # 1-Sword Relics (Common, 8)
    Relic(
        id="iron_wedge",
        name="Iron Wedge",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="+2 SUCCESS slots",
        description="Adds +2 SUCCESS slots to every strike.",
        slot_deltas=((StrikeOutcome.SUCCESS, 2),),
    ),
    Relic(
        id="steady_tongs",
        name="Steady Tongs",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="-1 DMG, +1 SUC slot",
        description="-1 DAMAGED slot and +1 SUCCESS slot on every strike.",
        slot_deltas=((StrikeOutcome.DAMAGED, -1), (StrikeOutcome.SUCCESS, 1)),
    ),
    Relic(
        id="quench_oil",
        name="Quench Oil",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="Save 1 break/day",
        description="First BREAK roll each day is saved and becomes KEEP.",
    ),
    Relic(
        id="master_blueprint",
        name="Master Blueprint",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="+25% starting $ val",
        description="Every new sword starts with +25% higher base $ value.",
    ),
    Relic(
        id="dragons_greed",
        name="Dragon's Greed",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="+25% Tribute $",
        description="Swords handed to the Dragon grant +25% Tribute & $.",
    ),
    Relic(
        id="blazing_tempo",
        name="Blazing Tempo",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="+20% Frenzy value",
        description="Value gained during Frenzy strikes is increased by 20%.",
    ),
    Relic(
        id="coal_shovel",
        name="Coal Shovel",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="+$5 on KEEP",
        description="KEEP strikes add +$5 value to the active sword.",
    ),
    Relic(
        id="apprentice_bellows",
        name="Apprentice Bellows",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="+$15 on day clear",
        description="Gain +$15 bonus money whenever you clear a day's demand.",
    ),
    Relic(
        id="reroll_gear",
        name="Reroll Gear",
        tier=RelicTier.COMMON,
        sword_cost=1,
        short_desc="Refresh [M] Shop/day",
        description="Unlocks 1 free daily refresh [F] in the [M] Relic Machine.",
    ),
    # 2-Sword Relics (Rare, 10)
    Relic(
        id="lucky_clover",
        name="Lucky Clover",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="+2 BIG_SUC slots",
        description="Adds +2 BIG SUCCESS slots to every strike.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 2),),
    ),
    Relic(
        id="reinforced_anvil",
        name="Reinforced Anvil",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="-1 BRK, +1 KEP slot",
        description="-1 BREAK slot and +1 KEEP slot on every strike.",
        slot_deltas=((StrikeOutcome.BREAK, -1), (StrikeOutcome.KEEP, 1)),
    ),
    Relic(
        id="tempered_steel",
        name="Tempered Steel",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="Lv 0-2: 0 BRK slots",
        description="Swords below Strike Lv 3 have 0 BREAK slots.",
    ),
    Relic(
        id="lucky_horseshoe",
        name="Lucky Horseshoe",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="Reroll 1st break/sword",
        description="Once per sword, a BREAK roll is rerolled.",
    ),
    Relic(
        id="spare_ingot",
        name="Spare Ingot",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="+1 daily sword",
        description="The Dragon adds +1 extra sword to your Sword List each day.",
    ),
    Relic(
        id="evolution_spark",
        name="Evolution Spark",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="+25% $ on evolution",
        description="Each sword evolution (Lv 10-50) grants +25% bonus $.",
    ),
    Relic(
        id="salvage_magnet",
        name="Salvage Magnet",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="50% $ on BREAK",
        description="When a sword shatters, salvage 50% of its $ value as money.",
    ),
    Relic(
        id="frost_temper",
        name="Frost Temper",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="DMG loses no $",
        description="DAMAGED strikes still drop -1 Lv, but never reduce $ value.",
    ),
    Relic(
        id="merchant_signet",
        name="Merchant Signet",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="20% off Soul Shop",
        description="All Soul Merchant swords and items cost 20% less $.",
    ),
    Relic(
        id="tribute_ledger",
        name="Tribute Ledger",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="Surplus $ carries over",
        description="Surplus Tribute above daily demand carries over to tomorrow.",
    ),
    Relic(
        id="museum_plaque",
        name="Museum Plaque",
        tier=RelicTier.RARE,
        sword_cost=2,
        short_desc="+10% $/installed swd",
        description="+10% strike $ value per sword installed in your Armory [A].",
    ),
    # 3-Sword Relics (Epic, 8)
    Relic(
        id="mithril_flux",
        name="Mithril Flux",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="+1 SUC/BIG, +15% val",
        description="+1 SUCCESS & +1 BIG SUCCESS slot, plus +15% strike value.",
        slot_deltas=((StrikeOutcome.SUCCESS, 1), (StrikeOutcome.BIG_SUCCESS, 1)),
    ),
    Relic(
        id="blood_forge",
        name="Blood Forge",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="Frenzy at 8 hits",
        description="Hit Frenzy triggers every 8 non-BREAK hits (normally 10).",
    ),
    Relic(
        id="overdrive_hammer",
        name="Overdrive Hammer",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="+2 Frenzy hits",
        description="Hit Frenzy grants 7 0%-BREAK hits instead of 5.",
    ),
    Relic(
        id="echo_anvil",
        name="Echo Anvil",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="25% bonus strike",
        description="SUCCESS/BIG_SUCCESS hits have a 25% chance to repeat free.",
    ),
    Relic(
        id="frenzy_crown",
        name="Frenzy Crown",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="1.35x after Frenzy",
        description="Finishing a blade's Frenzy multiplies its $ value by 1.35x.",
    ),
    Relic(
        id="phoenix_ash",
        name="Phoenix Ash",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="New swords +2 Lv",
        description="Every new sword starts at Strike Lv 2 (+2 free upgrades).",
    ),
    Relic(
        id="titans_hearth",
        name="Titan's Hearth",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="+2 Frenzy on BIG",
        description="BIG SUCCESS grants +2 Frenzy progress instead of +1.",
    ),
    Relic(
        id="relic_recycler",
        name="Relic Recycler",
        tier=RelicTier.EPIC,
        sword_cost=3,
        short_desc="+2 Credits Lv 10+",
        description="Feeding a Lv 10+ sword to Relic Machine grants +2 Credits.",
    ),
    # 4-Sword Relics (Legendary / Cursed, 5)
    Relic(
        id="dragonscale_tongs",
        name="Dragonscale Tongs",
        tier=RelicTier.EPIC,
        sword_cost=4,
        short_desc="-2 BRK, +2 BIG_SUC",
        description="-2 BREAK slots and +2 BIG SUCCESS slots on every strike.",
        slot_deltas=((StrikeOutcome.BREAK, -2), (StrikeOutcome.BIG_SUCCESS, 2)),
    ),
    Relic(
        id="cursed_hammer",
        name="Cursed Hammer",
        tier=RelicTier.CURSED,
        sword_cost=4,
        short_desc="+4 BIG,+60%$,+2 BRK",
        description="+4 BIG_SUC slots & +60% strike $, but +2 BREAK slots.",
        slot_deltas=((StrikeOutcome.BIG_SUCCESS, 4), (StrikeOutcome.BREAK, 2)),
    ),
    Relic(
        id="blood_tax",
        name="Blood Tax",
        tier=RelicTier.CURSED,
        sword_cost=4,
        short_desc="2x Mast+ $, -1 sword",
        description="Masterwork+ (Lv 20+) swords pay 2x $, but -1 daily sword.",
    ),
    Relic(
        id="astral_forge",
        name="Astral Forge",
        tier=RelicTier.EPIC,
        sword_cost=4,
        short_desc="BIG gives +3 Lv",
        description="BIG SUCCESS grants +3 Strike levels instead of +2.",
    ),
    Relic(
        id="greed_shackle",
        name="Greed Shackle",
        tier=RelicTier.CURSED,
        sword_cost=4,
        short_desc="+50% Tribute, +1 BRK",
        description="+50% Tribute & $ on all swords, but +1 BREAK slot.",
        slot_deltas=((StrikeOutcome.BREAK, 1),),
    ),
)

RELIC_BY_ID: dict[str, Relic] = {r.id: r for r in RELICS}


def max_relic_cost_for_day(day: int) -> int:
    """Return max Relic Sword cost offered on the given day."""
    if day <= 1:
        return 1
    if day == 2:
        return 2
    if day <= 4:
        return 3
    return 4


def roll_relic_shop(
    owned_ids: Iterable[str],
    rng: random.Random,
    day: int = 1,
    count: int = 3,
) -> list[Relic]:
    """Build a 3-relic daily shop starting with low-cost relics and expanding later."""
    owned = set(owned_ids)
    available = [r for r in RELICS if r.id not in owned]
    if not available:
        return []

    max_cost = max_relic_cost_for_day(day)
    eligible = [r for r in available if r.sword_cost <= max_cost]
    if len(eligible) < count:
        extras = sorted(
            [r for r in available if r not in eligible],
            key=lambda r: r.sword_cost,
        )
        eligible.extend(extras[: count - len(eligible)])

    if len(eligible) <= count:
        return sorted(eligible, key=lambda r: r.sword_cost)

    chosen: list[Relic] = []
    if day >= 2:
        top_tier = [r for r in eligible if r.sword_cost == max_cost]
        if top_tier:
            chosen.append(rng.choice(top_tier))

    remaining = [r for r in eligible if r not in chosen]
    while len(chosen) < count and remaining:
        pick = rng.choice(remaining)
        chosen.append(pick)
        remaining.remove(pick)

    chosen.sort(key=lambda r: r.sword_cost)
    return chosen
