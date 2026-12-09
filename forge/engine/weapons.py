"""Weapon blueprints, 6-stage evolutions (10/20/30/40/50), and grades for ForgeNux."""

from __future__ import annotations

from dataclasses import dataclass

EVOLUTION_THRESHOLDS: tuple[int, int, int, int, int] = (10, 20, 30, 40, 50)


@dataclass(frozen=True)
class WeaponBlueprint:
    """Static definition of a weapon blank and its 6 evolution forms."""

    id: str
    key: str
    name: str
    unlock_day: int
    base_value: int
    strike_mult: float
    break_rate_mult: float
    trait: str
    evolutions: tuple[str, str, str, str, str, str]
    frenzy_value_mult: float = 1.0
    tribute_mult: float = 1.0
    base_atk: int = 15
    atk_per_lv: float = 1.0
    base_blk: int = 10
    blk_per_lv: float = 0.5
    spell_name: str = ""
    spell_cooldown: int = 2
    spell_desc: str = ""


@dataclass(frozen=True)
class SwordPassive:
    """Unique passive granted only while a sword of exact `(weapon_id, stage)` is installed."""

    weapon_id: str
    stage: int
    name: str
    short_desc: str
    description: str
    slot_deltas: tuple[tuple[str, int], ...] = ()
    frenzy_threshold_delta: int = 0
    frenzy_strikes_delta: int = 0
    strike_value_pct: int = 0
    frenzy_value_pct: int = 0
    tribute_pct: int = 0
    merchant_discount_pct: int = 0


@dataclass(frozen=True)
class GradeInfo:
    """Visual and mechanical tier for a blade based on strike level."""

    name: str
    style: str
    rank: int
    min_strikes: int


GRADES: tuple[GradeInfo, ...] = (
    GradeInfo("Crude", "dim white", 0, 0),
    GradeInfo("Tempered", "cyan", 1, 5),
    GradeInfo("Fine", "bright_green", 2, 10),
    GradeInfo("Masterwork", "bright_yellow", 3, 20),
    GradeInfo("Mythic", "bright_magenta", 4, 30),
    GradeInfo("Dragonbane", "bold bright_red", 5, 40),
)


def grade_for_strikes(strikes: int) -> GradeInfo:
    """Return the GradeInfo corresponding to a blade's strike level."""
    current = GRADES[0]
    for grade in GRADES:
        if strikes >= grade.min_strikes:
            current = grade
    return current


def evolution_stage_for_strikes(strikes: int) -> int:
    """Return evolution stage index (0..5) at strike levels 10/20/30/40/50."""
    for idx in range(len(EVOLUTION_THRESHOLDS) - 1, -1, -1):
        if strikes >= EVOLUTION_THRESHOLDS[idx]:
            return idx + 1
    return 0


def next_evolution_strikes(strikes: int) -> int | None:
    """Return the strike level for the next evolution, or None if maxed."""
    for threshold in EVOLUTION_THRESHOLDS:
        if strikes < threshold:
            return threshold
    return None


WEAPONS: tuple[WeaponBlueprint, ...] = (
    WeaponBlueprint(
        id="dagger",
        key="1",
        name="Dagger",
        unlock_day=1,
        base_value=15,
        strike_mult=1.22,
        break_rate_mult=0.85,
        trait="Low break rate; steady climber",
        evolutions=(
            "Iron Dagger",
            "Dirk",
            "Stiletto",
            "Shadowfang",
            "Nightrender",
            "Void Whisper",
        ),
        base_atk=14,
        atk_per_lv=1.0,
        base_blk=10,
        blk_per_lv=0.55,
        spell_name="Phantom Sever",
        spell_cooldown=2,
        spell_desc="Deal 1.8x ATK and Blind Ignis-Vael (-50% next attack).",
    ),
    WeaponBlueprint(
        id="longsword",
        key="2",
        name="Longsword",
        unlock_day=1,
        base_value=25,
        strike_mult=1.25,
        break_rate_mult=1.00,
        trait="Balanced workhorse for Dragon Tribute",
        evolutions=(
            "Iron Longsword",
            "Bastard Sword",
            "Claymore",
            "Sunblade",
            "Dawnbreaker",
            "Excalibur",
        ),
        base_atk=16,
        atk_per_lv=1.05,
        base_blk=14,
        blk_per_lv=0.70,
        spell_name="Solar Aegis",
        spell_cooldown=3,
        spell_desc="Deal 1.4x ATK, heal +25% HP, and gain full Block this turn.",
    ),
    WeaponBlueprint(
        id="branch",
        key="3",
        name="Twig",
        unlock_day=1,
        base_value=14,
        strike_mult=1.21,
        break_rate_mult=0.80,
        trait="Lowest break rate; living wood",
        evolutions=(
            "Dry Twig",
            "Living Branch",
            "Elder Staff",
            "Yggdrasil Bough",
            "World Tree",
            "Cosmic Grove",
        ),
        base_atk=12,
        atk_per_lv=0.90,
        base_blk=16,
        blk_per_lv=0.80,
        spell_name="World Tree Bloom",
        spell_cooldown=3,
        spell_desc="Heal +35% HP, deal 1.0x ATK, and cut next Dragon dmg 40%.",
    ),
    WeaponBlueprint(
        id="nail",
        key="4",
        name="Rusty Nail",
        unlock_day=2,
        base_value=12,
        strike_mult=1.28,
        break_rate_mult=1.10,
        trait="Steep value growth; deadly apex",
        evolutions=(
            "Rusty Nail",
            "Iron Spike",
            "Bone Sickle",
            "Soul Harvester",
            "Grim Reaper's Scythe",
            "Eclipse of Death",
        ),
        base_atk=18,
        atk_per_lv=1.20,
        base_blk=8,
        blk_per_lv=0.45,
        spell_name="Soul Reap",
        spell_cooldown=2,
        spell_desc="Deal 1.7x ATK and drain 40% of damage dealt as HP.",
    ),
    WeaponBlueprint(
        id="greatsword",
        key="5",
        name="Greatsword",
        unlock_day=3,
        base_value=45,
        strike_mult=1.30,
        break_rate_mult=1.15,
        trait="High value; higher break scaling",
        evolutions=(
            "Heavy Greatsword",
            "Zweihander",
            "Titan Cleaver",
            "Worldsplitter",
            "Cataclysm",
            "Realmshatter",
        ),
        base_atk=22,
        atk_per_lv=1.30,
        base_blk=12,
        blk_per_lv=0.60,
        spell_name="Cataclysm Cleave",
        spell_cooldown=2,
        spell_desc="Unleash a massive 2.3x ATK armor-shattering blow.",
    ),
    WeaponBlueprint(
        id="shard",
        key="6",
        name="Glass Shard",
        unlock_day=3,
        base_value=20,
        strike_mult=1.32,
        break_rate_mult=1.20,
        trait="Fragile glass; explosive scaling",
        evolutions=(
            "Glass Shard",
            "Crystal Shiv",
            "Prism Rapier",
            "Starlight Lance",
            "Supernova Edge",
            "Astral Singularity",
        ),
        base_atk=20,
        atk_per_lv=1.25,
        base_blk=7,
        blk_per_lv=0.40,
        spell_name="Supernova Prism",
        spell_cooldown=3,
        spell_desc="Deal 2.0x ATK and reflect 50% of Dragon's attack this turn.",
    ),
    WeaponBlueprint(
        id="spoon",
        key="7",
        name="Bent Spoon",
        unlock_day=4,
        base_value=18,
        strike_mult=1.27,
        break_rate_mult=0.90,
        trait="+25% Dragon Tribute $ value",
        evolutions=(
            "Bent Spoon",
            "Copper Ladle",
            "Gilded Mace",
            "Royal Scepter",
            "Crownbreaker",
            "Sovereign's Decree",
        ),
        tribute_mult=1.25,
        base_atk=14,
        atk_per_lv=0.95,
        base_blk=15,
        blk_per_lv=0.75,
        spell_name="Gilded Edict",
        spell_cooldown=2,
        spell_desc="Deal 1.5x ATK + bonus damage from remaining $ money.",
    ),
    WeaponBlueprint(
        id="runeblade",
        key="8",
        name="Runeblade",
        unlock_day=5,
        base_value=35,
        strike_mult=1.35,
        break_rate_mult=1.25,
        trait="Doubles Frenzy gains; Dragon-Slayer edge",
        evolutions=(
            "Etched Runeblade",
            "Spellbreaker",
            "Astral Edge",
            "Wyrmbane",
            "Godslayer",
            "Eternity's Edge",
        ),
        frenzy_value_mult=2.0,
        base_atk=21,
        atk_per_lv=1.35,
        base_blk=13,
        blk_per_lv=0.65,
        spell_name="Wyrmbane Nova",
        spell_cooldown=3,
        spell_desc="Deal 2.1x ATK true rune damage and Stun Ignis-Vael.",
    ),
)

STAGE_PASSIVES: dict[tuple[str, int], SwordPassive] = {
    ("dagger", 1): SwordPassive(
        weapon_id="dagger",
        stage=1,
        name="Nimble Grip",
        short_desc="-1 Frenzy thresh",
        description="Hit Frenzy triggers 1 hit sooner (min 6) while installed.",
        frenzy_threshold_delta=-1,
    ),
    ("dagger", 4): SwordPassive(
        weapon_id="dagger",
        stage=4,
        name="Shadow Edge",
        short_desc="+2 BIG_SUC slots",
        description="Adds +2 BIG SUCCESS slots while installed.",
        slot_deltas=(("BIG_SUCCESS", 2),),
    ),
    ("longsword", 1): SwordPassive(
        weapon_id="longsword",
        stage=1,
        name="Knight's Discipline",
        short_desc="+1 SUCCESS slot",
        description="Adds +1 SUCCESS slot while installed.",
        slot_deltas=(("SUCCESS", 1),),
    ),
    ("longsword", 3): SwordPassive(
        weapon_id="longsword",
        stage=3,
        name="Radiant Temper",
        short_desc="-1 BRK, +1 SUC",
        description="Removes 1 BREAK slot and adds +1 SUCCESS slot while installed.",
        slot_deltas=(("BREAK", -1), ("SUCCESS", 1)),
    ),
    ("branch", 1): SwordPassive(
        weapon_id="branch",
        stage=1,
        name="Living Roots",
        short_desc="-1 BRK, +1 KEP",
        description="Removes 1 BREAK slot and adds +1 KEEP slot while installed.",
        slot_deltas=(("BREAK", -1), ("KEEP", 1)),
    ),
    ("branch", 4): SwordPassive(
        weapon_id="branch",
        stage=4,
        name="Canopy Shelter",
        short_desc="-2 BREAK slots",
        description="Removes 2 BREAK slots while installed.",
        slot_deltas=(("BREAK", -2),),
    ),
    ("nail", 2): SwordPassive(
        weapon_id="nail",
        stage=2,
        name="Reaper's Toll",
        short_desc="+15% strike $",
        description="All swords gain +15% more $ per strike while installed.",
        strike_value_pct=15,
    ),
    ("nail", 4): SwordPassive(
        weapon_id="nail",
        stage=4,
        name="Death's Harvest",
        short_desc="+30% $, +1 BRK",
        description="All swords gain +30% strike $, but +1 BREAK slot.",
        strike_value_pct=30,
        slot_deltas=(("BREAK", 1),),
    ),
    ("greatsword", 2): SwordPassive(
        weapon_id="greatsword",
        stage=2,
        name="Heavy Momentum",
        short_desc="+1 BIG_SUC slot",
        description="Adds +1 BIG SUCCESS slot while installed.",
        slot_deltas=(("BIG_SUCCESS", 1),),
    ),
    ("greatsword", 4): SwordPassive(
        weapon_id="greatsword",
        stage=4,
        name="Quake Forging",
        short_desc="+2 BIG, +15% $",
        description="Adds +2 BIG SUCCESS slots and +15% strike $ while installed.",
        slot_deltas=(("BIG_SUCCESS", 2),),
        strike_value_pct=15,
    ),
    ("shard", 2): SwordPassive(
        weapon_id="shard",
        stage=2,
        name="Prismatic Glint",
        short_desc="10% off Soul Shop",
        description="All Soul Merchant wares cost 10% less $ while installed.",
        merchant_discount_pct=10,
    ),
    ("shard", 4): SwordPassive(
        weapon_id="shard",
        stage=4,
        name="Stellar Flare",
        short_desc="+20% Frenzy $",
        description="Value gained during Hit Frenzy is increased by 20%.",
        frenzy_value_pct=20,
    ),
    ("spoon", 1): SwordPassive(
        weapon_id="spoon",
        stage=1,
        name="Royal Taxman",
        short_desc="+15% Tribute $",
        description="All Tribute swords grant +15% extra Tribute & $.",
        tribute_pct=15,
    ),
    ("spoon", 4): SwordPassive(
        weapon_id="spoon",
        stage=4,
        name="Sovereign Vault",
        short_desc="+30% Tribute $",
        description="All Tribute swords grant +30% extra Tribute & $.",
        tribute_pct=30,
    ),
    ("runeblade", 2): SwordPassive(
        weapon_id="runeblade",
        stage=2,
        name="Runic Resonance",
        short_desc="+1 Frenzy hit",
        description="Hit Frenzy grants +1 extra 0%-BREAK hit while installed.",
        frenzy_strikes_delta=1,
    ),
    ("runeblade", 4): SwordPassive(
        weapon_id="runeblade",
        stage=4,
        name="Wyrmkiller Aura",
        short_desc="+1 Frz, +1 BIG",
        description="Hit Frenzy grants +1 extra hit and +1 BIG SUCCESS slot.",
        frenzy_strikes_delta=1,
        slot_deltas=(("BIG_SUCCESS", 1),),
    ),
}


def passive_for_form(weapon_id: str, stage: int) -> SwordPassive | None:
    """Return the stage-exact installed passive for `(weapon_id, stage)`, if any."""
    return STAGE_PASSIVES.get((weapon_id, stage))

WEAPONS_BY_ID: dict[str, WeaponBlueprint] = {w.id: w for w in WEAPONS}
WEAPONS_BY_KEY: dict[str, WeaponBlueprint] = {w.key: w for w in WEAPONS}


def unlocked_weapons(day: int) -> list[WeaponBlueprint]:
    """Return all weapon blueprints unlocked by the given day."""
    return [w for w in WEAPONS if w.unlock_day <= day]
