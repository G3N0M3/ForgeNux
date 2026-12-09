"""Unit tests for ForgeNux narrative beats and epilogues."""

from __future__ import annotations

from rich.cells import cell_len

from forge.engine.story import (
    AMBUSH_DEATH_BEAT,
    AMBUSH_SURVIVED_BEAT,
    DAY30_MERCHANT_WARNING_BEAT,
    DRAGON_BETRAYAL_BEAT,
    FINALE_INTRO_BEAT,
    PROLOGUE_BEAT,
    StoryBeat,
    get_day_end_beat,
    get_ending_epilogue,
)


def _assert_valid_beat(beat: StoryBeat) -> None:
    assert beat.title.strip()
    assert beat.speaker.strip()
    assert len(beat.lines) >= 2
    for line in beat.lines:
        assert line.strip()
        assert len(line) <= 68, f"Line too long ({len(line)}): {line!r}"
        assert all(cell_len(ch) <= 1 for ch in line), f"Double-width char in {line!r}"


def test_prologue_and_finale_intro_beats():
    _assert_valid_beat(PROLOGUE_BEAT)
    _assert_valid_beat(FINALE_INTRO_BEAT)
    _assert_valid_beat(DAY30_MERCHANT_WARNING_BEAT)
    _assert_valid_beat(DRAGON_BETRAYAL_BEAT)
    _assert_valid_beat(AMBUSH_SURVIVED_BEAT)
    _assert_valid_beat(AMBUSH_DEATH_BEAT)


def test_day_end_beats_and_endless():
    for day in range(1, 30):
        beat = get_day_end_beat(day, endless=False)
        _assert_valid_beat(beat)

    endless_beat = get_day_end_beat(31, endless=True)
    _assert_valid_beat(endless_beat)


def test_ending_epilogues():
    victory = get_ending_epilogue(won=True, is_finale=True)
    finale_defeat = get_ending_epilogue(won=False, is_finale=True)
    tax_defeat = get_ending_epilogue(won=False, is_finale=False)

    for beat in (victory, finale_defeat, tax_defeat):
        _assert_valid_beat(beat)

    assert victory.title != finale_defeat.title
    assert finale_defeat.title != tax_defeat.title
