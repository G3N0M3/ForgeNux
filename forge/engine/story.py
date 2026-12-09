"""Lightweight narrative beats and epilogues for ForgeNux (pure ASCII)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StoryBeat:
    """A compact narrative beat rendered inside a 75x35 Rich panel."""

    title: str
    speaker: str
    lines: tuple[str, ...]
    style: str = "white"


PROLOGUE_BEAT = StoryBeat(
    title="The Cinder Debt",
    speaker="Your Late Master's Ledger",
    lines=(
        "You inherited a mountain smithy -- and a 30-day blood debt to",
        "Ignis-Vael, the Cinder Dragon. Weirdly, past smiths who paid",
        "the 30th debt were never heard from again. You have 3 Lives.",
        "Each dawn brings 3 swords and a rising $ demand. Install strong",
        "blades in your Armory [A], buy Relics [M], and visit Souls [W].",
        "Survive 29 nights -- and keep sharp steel ready for Day 30!",
    ),
    style="yellow",
)

DAY_END_BEATS: dict[int, StoryBeat] = {
    1: StoryBeat(
        title="Smoke at Sundown",
        speaker="Ignis-Vael",
        lines=(
            "Ignis-Vael snorts a plume of embers over your first blades.",
            "'Adequate steel, apprentice. Tomorrow's tax will not be so mild.'",
        ),
        style="yellow",
    ),
    2: StoryBeat(
        title="Beneath the Coal Chute",
        speaker="Smithy Journal",
        lines=(
            "Clearing slag after dusk, your tongs strike iron behind a brick.",
            "You pry free Greatsword & Glass Shard molds -- ready by dawn.",
        ),
        style="cyan",
    ),
    3: StoryBeat(
        title="Talons on the Slate",
        speaker="Narrator",
        lines=(
            "Claws scrape the rafters as Ignis-Vael inspects your growing pile.",
            "Silverware scraps glitter near the hearth -- Bent Spoon awaits.",
        ),
        style="yellow",
    ),
    4: StoryBeat(
        title="Ashes of the Furnace",
        speaker="Smithy Journal",
        lines=(
            "Deep in the cold ash, you uncover a scorched Runeblade schematic.",
            "Ancient wyrm-breaking runes shimmer along its edge. Dawn awaits.",
        ),
        style="bright_magenta",
    ),
    5: StoryBeat(
        title="Scent of Rune-Steel",
        speaker="Ignis-Vael",
        lines=(
            "Ignis-Vael catches the tang of rune-iron on your anvil and squints.",
            "'No mountain smith has ever outlived the 30th dawn, apprentice...'",
        ),
        style="bright_red",
    ),
    15: StoryBeat(
        title="Whispers in the Coal",
        speaker="Wandering Soul Merchant",
        lines=(
            "Fifteen nights paid. The Soul Merchant murmurs as embers cool:",
            "'Ignis-Vael never spares smiths who rival its scales. Remember.'",
        ),
        style="bright_cyan",
    ),
    25: StoryBeat(
        title="Five Nights Remain",
        speaker="Ignis-Vael",
        lines=(
            "The furnace burns hotter than ever as the final week begins.",
            "'Your steel grows dangerously sharp, smith. Five nights remain.'",
        ),
        style="bright_red",
    ),
    29: StoryBeat(
        title="The Eve of Reckoning",
        speaker="Narrator",
        lines=(
            "Twenty-nine debts paid. Tomorrow is the final tribute --",
            "yet a cold dread hangs over why no prior smith ever walked free.",
        ),
        style="bright_yellow",
    ),
}

MID_CAMPAIGN_DAY_BEAT = StoryBeat(
    title="Embers in the Night",
    speaker="Narrator",
    lines=(
        "Another dusk passes beneath dragon-wings. Every stored blade",
        "and tempered relic brings you closer to Day 30's final reckoning.",
    ),
    style="cyan",
)

ENDLESS_DAY_END_BEAT = StoryBeat(
    title="The Ashen Court",
    speaker="Dragon Heralds",
    lines=(
        "Word of Ignis-Vael's fall echoes across the peaks. Rival wyrms",
        "of the Ashen Court descend to test the smith who broke the debt.",
    ),
    style="bright_red",
)

DAY30_MERCHANT_WARNING_BEAT = StoryBeat(
    title="A GRAVE WARNING AT DAWN",
    speaker="Wandering Soul Merchant",
    lines=(
        "'Listen closely before you face Ignis-Vael tonight, smith!'",
        "'Every smith who paid the 30th debt was murdered to hide their",
        "art. Pay today's $50,000 tribute -- BUT DO NOT GIVE ALL YOUR STEEL!'",
        "'HOLD YOUR STRONGEST SWORD (Lv 20+) OUT OF TRIBUTE FOR BATTLE!'",
    ),
    style="bold bright_yellow",
)

FINALE_INTRO_BEAT = DAY30_MERCHANT_WARNING_BEAT

DRAGON_BETRAYAL_BEAT = StoryBeat(
    title="THE DRAGON'S BETRAYAL",
    speaker="Ignis-Vael, the Cinder Dragon",
    lines=(
        "Ignis-Vael sweeps your $50,000 tribute into its hoard, then bares",
        "burning fangs: 'You have done enough, smith. Your skill to forge",
        "legendary blades makes you too dangerous to live!'",
        "The dragon lunges across the anvil to tear you apart!",
    ),
    style="bold bright_red",
)

AMBUSH_SURVIVED_BEAT = StoryBeat(
    title="STEEL AGAINST CLAW!",
    speaker="Ignis-Vael",
    lines=(
        "CLANG! Sparks erupt as you parry Ignis-Vael's lethal ambush!",
        "The wyrm recoils in shock: 'Who warned you?! I have slaughtered",
        "every master smith before you on this night! No matter -- burn!'",
        "Draw your finest blade: Attack [A], Block [B], or cast [S] Spell!",
    ),
    style="bold bright_cyan",
)

AMBUSH_DEATH_BEAT = StoryBeat(
    title="SILENCED LIKE THE OTHERS",
    speaker="Ignis-Vael",
    lines=(
        "Without a Lv 20+ sword held back to stop Ignis-Vael's surprise",
        "lunge, the dragon's jaws close cleanly over your empty hands.",
        "'Just like every fool before you,' Ignis-Vael hisses in the dark.",
    ),
    style="bold red",
)

VICTORY_EPILOGUE = StoryBeat(
    title="The Cycle Broken",
    speaker="Epilogue",
    lines=(
        "Your blade cleaves Ignis-Vael's ember-heart, avenging every smith",
        "silenced before you. Silence falls over the free mountain forge.",
    ),
    style="bright_green",
)

FINALE_DEFEAT_EPILOGUE = StoryBeat(
    title="Ashes on the Anvil",
    speaker="Epilogue",
    lines=(
        "Your strength fails beneath Ignis-Vael's inferno. Another master",
        "smith vanishes into the mountain ash, the secret safe once more.",
    ),
    style="red",
)

DEFEAT_EPILOGUE = StoryBeat(
    title="Debt Unpaid",
    speaker="Epilogue",
    lines=(
        "The tribute counter stands short as last light leaves the peaks.",
        "Ignis-Vael descends at dusk and collects the unpaid debt in fire.",
    ),
    style="red",
)


def get_day_end_beat(day: int, endless: bool) -> StoryBeat:
    """Return the narrative beat for the end of a survived day."""
    if endless:
        return ENDLESS_DAY_END_BEAT
    return DAY_END_BEATS.get(day, MID_CAMPAIGN_DAY_BEAT)


def get_ending_epilogue(won: bool, is_finale: bool) -> StoryBeat:
    """Return the victory or defeat epilogue beat."""
    if won:
        return VICTORY_EPILOGUE
    if is_finale:
        return FINALE_DEFEAT_EPILOGUE
    return DEFEAT_EPILOGUE
