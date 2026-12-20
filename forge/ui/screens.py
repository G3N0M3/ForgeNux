"""Pure Rich renderable builders for ForgeNux (all screens <= 75x33)."""

from __future__ import annotations

import textwrap
from collections.abc import Sequence

from rich import box
from rich.align import Align
from rich.console import RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from forge import __version__
from forge.engine.combat import AMBUSH_MIN_STRIKES, DragonBattle, compute_combat_stats
from forge.engine.engine import (
    FINALE_DAY,
    FINALE_QUOTA,
    MAX_INSTALLED_SWORDS,
    MAX_RELICS,
    DayReport,
    ForgeEngine,
)
from forge.engine.items import OUTCOME_ORDER, ItemKind, StrikeOutcome
from forge.engine.relics import Relic, max_relic_cost_for_day
from forge.engine.story import (
    DAY30_MERCHANT_WARNING_BEAT,
    StoryBeat,
    get_day_end_beat,
    get_ending_epilogue,
)
from forge.engine.weapons import (
    EVOLUTION_THRESHOLDS,
    WEAPONS,
    next_evolution_strikes,
    passive_for_form,
)
from forge.storage import EncyclopediaManager, HistoryData, SaveSlot
from forge.ui.art import render_blade_art, render_dragon_banner, render_weapon_stage_art
from forge.ui.viewport import VIEWPORT_WIDTH, progress_bar


DRAGON_TUTORIAL_STEPS: tuple[tuple[str, str, str, str], ...] = (
    (
        "header",
        "Ignis-Vael (1/4): Lives, Coin & Swords",
        "'Look up, smith. You get 3 Lives and 3 swords each dawn.'",
        "'Miss my tax and a life burns. Sell forged steel for $.'",
    ),
    (
        "gauges",
        "Ignis-Vael (2/4): Demand & Relic Swords",
        "'Select Tribute [T] to fill my daily $ DEMAND bar.'",
        "'Feed spare swords [R] to gain Relic Swords for [M] Relics.'",
    ),
    (
        "workspace",
        "Ignis-Vael (3/4): Anvil & 5 Consequence Slots",
        "'Hammer swords here. Your 5 SLOTS set the exact odds for'",
        "'Break (!), Damaged (v), Keep (=), Success (+), and Big (*).'",
    ),
    (
        "controls",
        "Ignis-Vael (4/4): Your Commands",
        "'Pick [N], strike [S], toggle tribute [T], buy relics [M],'",
        "'or view slot counts [V]. Survive 29 days, then face me!'",
    ),
)

_OUTCOME_META: dict[StrikeOutcome, tuple[str, str, str]] = {
    StrikeOutcome.BREAK: ("!", "BRK", "red"),
    StrikeOutcome.DAMAGED: ("v", "DMG", "dark_orange"),
    StrikeOutcome.KEEP: ("=", "KEP", "yellow"),
    StrikeOutcome.SUCCESS: ("+", "SUC", "bright_green"),
    StrikeOutcome.BIG_SUCCESS: ("*", "BIG", "bold bright_cyan"),
}


def _render_slot_strip(
    slots: dict[StrikeOutcome, int],
    max_cells: int = 34,
    dimmed: bool = False,
) -> Text:
    """Render a compact color-coded visual strip representing slot proportions."""
    total = max(1, sum(slots.values()))
    bar = Text()
    bar.append("[", style="dim bright_black" if dimmed else "dim white")
    if total <= max_cells:
        counts = {o: slots[o] for o in OUTCOME_ORDER}
    else:
        counts = {}
        remaining = max_cells
        for o in OUTCOME_ORDER[:-1]:
            c = int(round((slots[o] / total) * max_cells)) if slots[o] > 0 else 0
            c = min(c, remaining)
            counts[o] = c
            remaining -= c
        counts[OUTCOME_ORDER[-1]] = max(0, remaining)

    for outcome in OUTCOME_ORDER:
        glyph, _, color = _OUTCOME_META[outcome]
        c = counts[outcome]
        if c > 0:
            bar.append(glyph * c, style="dim bright_black" if dimmed else color)
    bar.append("]", style="dim bright_black" if dimmed else "dim white")
    return bar


def _clip(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    if max_len <= 3:
        return text[:max_len]
    return text[: max_len - 3] + "..."


def _pack_tagged_lines(
    prefix: str,
    prefix_style: str,
    items: list[tuple[str, str]],
    max_width: int,
    max_lines: int,
    overflow_hint: str,
    dim_style: str = "dim",
    indent: str = "  ",
) -> list[Text]:
    """Pack unclipped `(label, style)` tokens across up to `max_lines` of width `<= max_width`."""
    lines: list[Text] = []
    idx = 0
    for line_idx in range(max_lines):
        row = Text()
        start_str = prefix if line_idx == 0 else indent
        row.append(start_str, style=prefix_style if line_idx == 0 else dim_style)
        cur_len = len(start_str)
        placed = 0
        while idx < len(items):
            label, style = items[idx]
            sep = ", " if placed > 0 else ""
            has_more_after = idx + 1 < len(items)
            tail = (
                f" (+{len(items) - (idx + 1)} {overflow_hint})"
                if (line_idx == max_lines - 1 and has_more_after)
                else ""
            )
            if cur_len + len(sep) + len(label) + len(tail) <= max_width:
                if sep:
                    row.append(sep, style=dim_style)
                    cur_len += len(sep)
                row.append(label, style=style)
                cur_len += len(label)
                placed += 1
                idx += 1
            elif placed == 0:
                clipped = _clip(label, max(1, max_width - cur_len))
                row.append(clipped, style=style)
                idx += 1
                break
            else:
                if line_idx == max_lines - 1:
                    row.append(f" (+{len(items) - idx} {overflow_hint})", style=dim_style)
                break
        lines.append(row)
        if idx >= len(items):
            break
    return lines


def _header_panel(title_right: str, subtitle: str = "") -> Panel:
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1, no_wrap=True)
    grid.add_column(justify="right", no_wrap=True)

    left = Text()
    left.append("FORGENUX", style="bold bright_red")
    if subtitle:
        left.append(" | ", style="dim")
        left.append(subtitle, style="bold white")

    right = Text(title_right, style="bold bright_yellow")
    grid.add_row(left, right)
    return Panel(
        grid,
        box=box.ROUNDED,
        border_style="red",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )


def build_title_screen(save_slots: Sequence[SaveSlot | None] | None = None) -> list[RenderableType]:
    """Build the main title screen with Save Slot status (<= 75x33)."""
    banner = Panel(
        Align.center(render_dragon_banner("bold bright_red")),
        box=box.DOUBLE,
        border_style="bright_red",
        width=VIEWPORT_WIDTH,
        subtitle=f"[bold yellow]v{__version__} -- Pay the Dragon. Push Your Luck.[/bold yellow]",
        padding=(1, 1),
    )

    rules = Table.grid(padding=(0, 1))
    rules.add_column(no_wrap=True)
    rules.add_row("[bold yellow]CORE LOOP[/bold yellow]")
    rules.add_row(" - Dragon adds 3 swords/day to your Sword List & sets a $ demand.")
    rules.add_row(" - Strikes roll 5 slot outcomes: Break, Damaged, Keep, Success, Big.")
    rules.add_row(" - 8 weapons x 6 evolutions (Lv 10-50); 10 non-BREAK hits = Frenzy!")
    rules.add_row(" - Store swords [K], toggle Tribute [T], feed Relics [R] (1-4 swords).")
    rules.add_row(f" - Visit Soul Merchants [W] every 3rd day; survive Day {FINALE_DAY} betrayal!")

    slots = list(save_slots) if save_slots is not None else [None, None, None]
    used = [s for s in slots if s is not None]
    if used:
        first = used[0]
        slots_line = _clip(
            f"Save Slots: {len(used)}/{len(slots)} used  |  "
            f"Slot {first.slot_id}: Day {first.day}, ${first.money:,}, HP {first.lives}/{first.max_lives}",
            71,
        )
    else:
        slots_line = f"Save Slots: All {len(slots)} empty  |  Press [N] to begin a new run"

    body = Panel(
        rules,
        box=box.ROUNDED,
        border_style="yellow",
        width=VIEWPORT_WIDTH,
        title="[bold white]Blacksmith's Contract[/bold white]",
        padding=(0, 1),
    )
    slots_panel = Panel(
        Align.center(Text(slots_line, style="cyan")),
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    controls = Align.center(
        Text("[N] New Run   [C] Save Slots   [E] Encyclopedia   [Q] Quit", style="bold white")
    )
    return [banner, body, slots_panel, controls]


def build_save_slots_screen(
    save_slots: Sequence[SaveSlot | None],
    mode: str = "load",
    current_slot: int | None = None,
    confirm_slot: int | None = None,
    notice: str = "",
    notice_style: str = "white",
) -> list[RenderableType]:
    """Build the 3-slot Save / Continue selection screen (<= 75x33)."""
    used_count = sum(1 for s in save_slots if s is not None)
    subtitle = "Save Slots" if mode == "load" else "Save & Quit"
    header = _header_panel(f"Used: {used_count}/{len(save_slots)}", subtitle)

    panels: list[RenderableType] = [header]
    for slot_num, slot in enumerate(save_slots, start=1):
        grid = Table.grid(expand=True)
        grid.add_column(no_wrap=True)
        is_current = mode == "save" and current_slot == slot_num
        is_confirm_delete = mode == "load" and confirm_slot == slot_num

        if slot is None:
            head = Text()
            head.append(f"[{slot_num}] ", style="bold yellow")
            head.append("Empty Slot", style="dim white")
            if is_current:
                head.append("  [CURRENT]", style="bold bright_cyan")
            grid.add_row(head)
            grid.add_row(Text("    No saved run in this slot.", style="dim"))
            border = "bright_black"
        else:
            mode_tag = " (Endless)" if slot.endless else ""
            head = Text()
            head.append(f"[{slot_num}] ", style="bold red" if is_confirm_delete else "bold cyan")
            head.append(f"Day {slot.day}{mode_tag}", style="bold yellow")
            head.append(f"  |  HP {slot.lives}/{slot.max_lives}", style="green" if slot.lives > 1 else "red")
            head.append(f"  |  ${slot.money:,}", style="bold bright_green")
            if is_confirm_delete:
                head.append("  [DELETE?]", style="bold red")
            elif is_current:
                head.append("  [CURRENT]", style="bold bright_cyan")
            grid.add_row(head)
            detail = _clip(
                f"Swords: {slot.sword_count} | Relics: {slot.relic_count} | "
                f"{slot.active_blade_name} ({slot.saved_at})",
                67,
            )
            grid.add_row(Text(f"    {detail}", style="white"))
            if is_confirm_delete:
                border = "bold red"
            elif is_current:
                border = "bright_cyan"
            else:
                border = "cyan"

        panels.append(
            Panel(
                grid,
                box=box.ROUNDED,
                border_style=border,
                width=VIEWPORT_WIDTH,
                padding=(0, 1),
            )
        )

    default_msg = (
        "Pick a slot to resume your run, or delete an old save."
        if mode == "load"
        else "Pick Slot [1-3] to save & exit, or [X] to exit without saving."
    )
    panels.append(Align.center(Text(_clip(notice or default_msg, 71), style=notice_style)))
    if mode == "load" and confirm_slot is not None:
        hint = f"[Y] Permanently Delete Slot {confirm_slot}   [N] Cancel"
        hint_style = "bold red"
    else:
        hint = (
            "[1-3] Load Slot   [D] Delete Slot   [B] Back to Title"
            if mode == "load"
            else "[1-3] Save & Exit   [X] Exit (No Save)   [B] Back to Forge"
        )
        hint_style = "bold cyan"
    panels.append(Align.center(Text(hint, style=hint_style)))
    return panels


def build_history_screen(history: HistoryData) -> list[RenderableType]:
    """Build the lifetime stats and recent runs screen (<= 75x33)."""
    header = _header_panel(
        f"Victories: {history.victories}/{history.runs_played}",
        "Run History",
    )

    summary = Text()
    summary.append(f"Best Day: {history.best_day}   ", style="bold yellow")
    summary.append(f"Best Blade: ${history.highest_blade_value:,}   ", style="bold green")
    summary.append(f"Forged: {history.total_swords_forged}   ", style="cyan")
    summary.append(f"Broken: {history.total_shattered}", style="red")

    table = Table(
        box=box.SIMPLE,
        expand=True,
        show_edge=False,
        pad_edge=False,
    )
    table.add_column("Date", width=16, no_wrap=True)
    table.add_column("Day", width=5, justify="right", no_wrap=True)
    table.add_column("Result", width=9, no_wrap=True)
    table.add_column("Best Blade", width=10, justify="right", no_wrap=True)
    table.add_column("Tribute", width=10, justify="right", no_wrap=True)
    table.add_column("Relics", width=6, justify="right", no_wrap=True)

    if not history.recent_runs:
        table.add_row("No runs yet", "-", "-", "-", "-", "-")
    else:
        for run in history.recent_runs[:10]:
            result = "[green]SLAIN[/green]" if run.dragon_slain else "[red]FAILED[/red]"
            table.add_row(
                _clip(run.timestamp, 16),
                str(run.day_reached),
                result,
                f"${run.highest_blade_value:,}",
                f"${run.total_tribute_paid:,}",
                str(run.relic_count),
            )

    panel = Panel(
        table,
        title=summary,
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    hint = Align.center(Text("[Enter] Back to Title", style="dim"))
    return [header, panel, hint]


def build_forge_screen(
    engine: ForgeEngine,
    notice: str = "",
    notice_style: str = "white",
    highlight_zone: str | None = None,
    dragon_tip: tuple[str, str, str] | None = None,
) -> list[RenderableType]:
    """Build the main 75x33 forging workspace (supports Dragon spotlight dimming)."""
    def _is_dim(zone: str) -> bool:
        return highlight_zone is not None and highlight_zone != zone

    def _is_focus(zone: str) -> bool:
        return highlight_zone is not None and highlight_zone == zone

    def _style(zone: str, normal: str) -> str:
        return "dim bright_black" if _is_dim(zone) else normal

    day_label = (
        f"Day {engine.day} (END)"
        if engine.endless
        else (
            f"Day {engine.day}/{FINALE_DAY} FINALE"
            if engine.is_finale_day
            else f"Day {engine.day}/{FINALE_DAY}"
        )
    )

    h_grid = Table.grid(expand=True)
    h_grid.add_column(ratio=1, no_wrap=True)
    h_grid.add_column(justify="right", no_wrap=True)
    h_left = Text()
    h_left.append("FORGENUX", style=_style("header", "bold bright_red"))
    h_left.append(" | ", style=_style("header", "dim"))
    h_left.append(day_label, style=_style("header", "bold white"))
    h_right = Text(
        f"HP:{engine.lives}/{engine.max_lives}  ${engine.money:,}  Swords:{len(engine.swords)}",
        style=_style("header", "bold bright_yellow"),
    )
    h_grid.add_row(h_left, h_right)
    header = Panel(
        h_grid,
        box=box.ROUNDED,
        border_style=(
            "bold bright_yellow"
            if _is_focus("header")
            else ("bright_black" if _is_dim("header") else "red")
        ),
        title="[bold bright_yellow]* FOCUS *[/bold bright_yellow]" if _is_focus("header") else None,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    quota = engine.current_quota
    tribute_label = "FINALE" if engine.is_finale_day else "DEMAND"
    t_bar = progress_bar(engine.tribute_today, quota, width=12)

    gauge_line = Text()
    gauge_line.append(f"{tribute_label}: ", style=_style("gauges", "bold yellow"))
    gauge_line.append(t_bar, style=_style("gauges", "bright_yellow"))
    sel_cnt = len(engine.selected_tribute_blades())
    gauge_line.append(
        f" ${engine.tribute_today:,}/${quota:,} ({sel_cnt})  ",
        style=_style("gauges", "white"),
    )
    gauge_line.append("RELIC SWORDS: ", style=_style("gauges", "bold magenta"))
    gauge_line.append(f"{engine.relic_swords}", style=_style("gauges", "bold bright_magenta"))

    gauges = Panel(
        gauge_line,
        box=box.ROUNDED,
        border_style=(
            "bold bright_yellow"
            if _is_focus("gauges")
            else (
                "bright_black"
                if _is_dim("gauges")
                else ("yellow" if not engine.is_finale_day else "bright_red")
            )
        ),
        title="[bold bright_yellow]* FOCUS *[/bold bright_yellow]" if _is_focus("gauges") else None,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    # Anvil Section (full 71 inner chars; art beside unclipped stats, strip + values below)
    blade = engine.blade
    art_text = render_blade_art(blade)
    if _is_dim("workspace"):
        art_text.stylize("dim bright_black")

    info = Table.grid(expand=True)
    info.add_column(no_wrap=True)

    if blade is None:
        info.add_row(
            Text(
                f"Swords in List: {len(engine.swords)}  (Tribute: {sel_cnt})",
                style=_style("workspace", "bold cyan"),
            )
        )
        sym_legend = Text()
        sym_legend.append("! BRK ", style=_style("workspace", "red"))
        sym_legend.append("v DMG ", style=_style("workspace", "dark_orange"))
        sym_legend.append("= KEP ", style=_style("workspace", "yellow"))
        sym_legend.append("+ SUC ", style=_style("workspace", "bright_green"))
        sym_legend.append("* BIG", style=_style("workspace", "bold bright_cyan"))
        info.add_row(sym_legend)
        info.add_row(Text("Press [N] Swords, [T] Tribute", style=_style("workspace", "cyan")))
        info.add_row(Text("Press [V] Slots, [E] End Day", style=_style("workspace", "dim white")))
        info.add_row(
            Text(
                "Soul Merchant [W] OPEN TODAY!" if engine.soul_merchant_here else "Forge Base Slot Pool:",
                style=_style("workspace", "bold bright_cyan" if engine.soul_merchant_here else "dim"),
            )
        )
        art_width, info_width = 33, 36
    else:
        name_line = Text()
        name_line.append(f"{blade.grade.name} ", style=_style("workspace", blade.grade.style))
        name_line.append(blade.name, style=_style("workspace", "bold white"))
        info.add_row(name_line)

        val_line = Text()
        val_line.append(f"Value: ${blade.value:,}", style=_style("workspace", "bold bright_green"))
        if blade.selected_for_tribute:
            val_line.append("  [TRIBUTE]", style=_style("workspace", "bold yellow"))
        if blade.equipped_for_battle:
            val_line.append("  [EQUIPPED]", style=_style("workspace", "bold bright_cyan"))
        if blade.blessed_tribute:
            val_line.append("  [BLESSED]", style=_style("workspace", "bold bright_yellow"))
        info.add_row(val_line)

        lv_line = Text()
        lv_line.append(f"Lv {blade.strikes}  ", style=_style("workspace", "white"))
        if blade.in_frenzy:
            lv_line.append(
                f"[FRENZY {blade.frenzy_remaining} left! 0% BRK]",
                style=_style("workspace", "bold bright_red"),
            )
        else:
            lv_line.append(
                f"Frenzy: {blade.frenzy_hits}/{engine.frenzy_threshold}",
                style=_style("workspace", "dim"),
            )
        info.add_row(lv_line)

        next_evo = next_evolution_strikes(blade.strikes)
        if next_evo is not None:
            next_form = blade.blueprint.evolutions[blade.evolution_stage + 1]
            info.add_row(
                Text(
                    f"Next Evo: Lv {next_evo} -> {next_form}",
                    style=_style("workspace", "bright_cyan"),
                )
            )
        else:
            info.add_row(Text("Evolution: APEX (6/6)", style=_style("workspace", "bold bright_yellow")))

        p = engine.preview_strike().probabilities  # type: ignore[union-attr]
        prob_line = Text()
        prob_line.append(
            f"BRK:{round(p[StrikeOutcome.BREAK]*100)}% ",
            style=_style("workspace", "red" if p[StrikeOutcome.BREAK] > 0 else "dim green"),
        )
        prob_line.append(f"DMG:{round(p[StrikeOutcome.DAMAGED]*100)}% ", style=_style("workspace", "dark_orange"))
        prob_line.append(f"KEP:{round(p[StrikeOutcome.KEEP]*100)}% ", style=_style("workspace", "yellow"))
        prob_line.append(f"SUC:{round(p[StrikeOutcome.SUCCESS]*100)}% ", style=_style("workspace", "bright_green"))
        prob_line.append(f"BIG:{round(p[StrikeOutcome.BIG_SUCCESS]*100)}%", style=_style("workspace", "bold bright_cyan"))
        info.add_row(prob_line)
        art_width, info_width = 25, 44

    top_grid = Table.grid(expand=True)
    top_grid.add_column(width=art_width, no_wrap=True)
    top_grid.add_column(width=2, no_wrap=True)
    top_grid.add_column(width=info_width, no_wrap=True)
    top_grid.add_row(art_text, Text(" "), info)

    # Full-width (71 chars) bottom strip + badges + strike/revive line
    if blade is None:
        strip_slots = engine.compute_forge_base_slots()
    else:
        strip_slots = engine.compute_effective_slots(blade)
    badges: list[tuple[str, str]] = []
    if engine.has_relic("quench_oil"):
        badges.append(
            (" [OIL:USED]" if engine.quench_used_today else " [OIL:RDY]",
             "dim" if engine.quench_used_today else "bold bright_green")
        )
    if blade is not None and engine.has_relic("lucky_horseshoe"):
        badges.append(
            (" [SHOE:USED]" if blade.horseshoe_used else " [SHOE:RDY]",
             "dim" if blade.horseshoe_used else "bold bright_cyan")
        )
    if blade is not None and blade.phoenix_ward:
        badges.append((" [WARD]", "bold bright_magenta"))
    if engine.has_active_strike_buff:
        badges.append((" [BUFF]", "bold bright_yellow"))
    strip_cells = 30 if len(badges) >= 3 else 36
    strip_line = _render_slot_strip(strip_slots, max_cells=strip_cells, dimmed=_is_dim("workspace"))
    if badges:
        strip_line.append(" ", style=_style("workspace", "dim"))
        for b_text, b_style in badges:
            strip_line.append(b_text, style=_style("workspace", b_style))

    if blade is not None:
        preview = engine.preview_strike()
        assert preview is not None
        bottom_line = Text()
        bottom_line.append(f"SUC: ${preview.success_value:,}", style=_style("workspace", "bright_green"))
        bottom_line.append("  |  ", style=_style("workspace", "dim"))
        bottom_line.append(f"BIG: ${preview.big_success_value:,}", style=_style("workspace", "bold bright_cyan"))
        bottom_line.append("  |  ", style=_style("workspace", "dim"))
        bottom_line.append(f"Tribute [T]: +${engine.preview_tribute_value():,}", style=_style("workspace", "yellow"))
    elif engine.last_broken_blade is not None and any(
        i.kind == ItemKind.REVIVE_BLADE for i in engine.items
    ):
        bottom_line = Text(
            f"[U] Use Soul Mender to revive {engine.last_broken_blade.name}!",
            style=_style("workspace", "bold bright_magenta"),
        )
    elif engine.swords:
        names = ", ".join(b.name for b in engine.swords[:4])
        extra = f" (+{len(engine.swords) - 4} more)" if len(engine.swords) > 4 else ""
        bottom_line = Text(_clip(f"Sword List: {names}{extra}", 71), style=_style("workspace", "white"))
    else:
        bottom_line = Text("Sword list is empty! Press [E] to face Ignis-Vael.", style=_style("workspace", "bold yellow"))

    anvil_body = Table.grid(expand=True)
    anvil_body.add_column(no_wrap=True)
    anvil_body.add_row(top_grid)
    anvil_body.add_row(strip_line)
    anvil_body.add_row(bottom_line)

    anvil_panel = Panel(
        anvil_body,
        box=box.ROUNDED,
        border_style=("bold bright_yellow" if _is_focus("workspace") else "bright_black"),
        title="[bold bright_yellow]* FOCUS *[/bold bright_yellow]" if _is_focus("workspace") else None,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    # Loadout & Log Panel (full 71-char rows so relics, items & log aren't truncated)
    loadout = Table.grid(expand=True)
    loadout.add_column(no_wrap=True)

    dim_ws = "bright_black" if _is_dim("workspace") else "dim"
    rel_prefix = f"RELICS ({len(engine.relics)}/{MAX_RELICS}): "
    rel_prefix_style = _style("workspace", "bold magenta")
    if not engine.relics:
        loadout.add_row(
            Text.assemble(
                (rel_prefix, rel_prefix_style),
                ("(none - feed [R], buy in [M] Relic Machine)", _style("workspace", "dim")),
            )
        )
        loadout.add_row(Text(" "))
    else:
        rel_tokens: list[tuple[str, str]] = []
        for rel in engine.relics:
            label = rel.name
            if rel.id == "quench_oil":
                label = f"Quench Oil [{'USED' if engine.quench_used_today else 'RDY'}]"
            elif rel.id == "lucky_horseshoe" and blade is not None:
                label = f"Horseshoe [{'USED' if blade.horseshoe_used else 'RDY'}]"
            if len(engine.relics) <= 2:
                label = f"{label} ({rel.short_desc})"
            rel_tokens.append((label, _style("workspace", rel.tier.style)))
        rel_lines = _pack_tagged_lines(
            prefix=rel_prefix,
            prefix_style=rel_prefix_style,
            items=rel_tokens,
            max_width=71,
            max_lines=2,
            overflow_hint="[I]",
            dim_style=_style("workspace", dim_ws),
            indent="  ",
        )
        for line in rel_lines:
            loadout.add_row(line)
        for _ in range(max(0, 2 - len(rel_lines))):
            loadout.add_row(Text(" "))

    grouped = engine.grouped_items()
    item_prefix = f"ITEMS ({len(engine.items)}) [U]: "
    item_prefix_style = _style("workspace", "bold cyan")
    if not grouped:
        loadout.add_row(
            Text.assemble(
                (item_prefix, item_prefix_style),
                ("(none - visit [W] Soul Merchant every 3rd day)", _style("workspace", "dim")),
            )
        )
    else:
        item_tokens: list[tuple[str, str]] = []
        for item, count in grouped:
            qty = f" x{count}" if count > 1 else ""
            st = (
                "bold bright_green"
                if (item.kind == ItemKind.REVIVE_BLADE and engine.last_broken_blade is not None)
                else "white"
            )
            item_tokens.append((f"{item.name}{qty}", _style("workspace", st)))
        item_lines = _pack_tagged_lines(
            prefix=item_prefix,
            prefix_style=item_prefix_style,
            items=item_tokens,
            max_width=71,
            max_lines=1,
            overflow_hint="[U]",
            dim_style=_style("workspace", dim_ws),
        )
        loadout.add_row(item_lines[0])

    if engine.installed_swords:
        arm_prefix = f"ARMORY ({len(engine.installed_swords)}/{MAX_INSTALLED_SWORDS}) [A]: "
        arm_tokens: list[tuple[str, str]] = []
        for inst in engine.installed_swords:
            p = passive_for_form(inst.weapon_id, inst.evolution_stage)
            if p is not None:
                arm_tokens.append((f"{inst.name} ({p.short_desc})", _style("workspace", "bright_cyan")))
            else:
                arm_tokens.append((f"{inst.name} (No passive)", _style("workspace", "dim")))
        arm_lines = _pack_tagged_lines(
            prefix=arm_prefix,
            prefix_style=_style("workspace", "bold bright_cyan"),
            items=arm_tokens,
            max_width=71,
            max_lines=1,
            overflow_hint="[A]",
            dim_style=_style("workspace", dim_ws),
        )
        loadout.add_row(arm_lines[0])

    if engine.can_equip_blade:
        eq = engine.equipped_blade
        eq_line = Text()
        eq_line.append("EQUIPPED [H]: ", style=_style("workspace", "bold bright_cyan"))
        if eq is not None:
            eq_stats = compute_combat_stats(eq)
            spell_tag = " [APEX]" if eq_stats.has_spell else ""
            warn_tag = (
                f" (<Lv{AMBUSH_MIN_STRIKES}!)"
                if (engine.is_finale_day and eq.strikes < AMBUSH_MIN_STRIKES)
                else ""
            )
            eq_style = (
                "bold yellow"
                if (engine.is_finale_day and eq.strikes < AMBUSH_MIN_STRIKES)
                else "bold bright_green"
            )
            extra = (
                f" | [C] {engine.next_endless_dragon()[0]}"
                if engine.endless
                else ""
            )
            eq_line.append(
                _clip(
                    f"{eq.name} (Lv {eq.strikes}, {eq_stats.atk}/{eq_stats.blk}{spell_tag}){warn_tag}{extra}",
                    57,
                ),
                style=_style("workspace", eq_style),
            )
        elif engine.endless:
            d_name, d_hp, _ = engine.next_endless_dragon()
            eq_line.append(
                _clip(f"(none - [H] Equip, [C] Fight {d_name} {d_hp}HP)", 57),
                style=_style("workspace", "bold yellow"),
            )
        else:
            eq_line.append(
                f"(none - press [H] to equip a Lv {AMBUSH_MIN_STRIKES}+ sword before Tribute!)",
                style=_style("workspace", "bold red"),
            )
        loadout.add_row(eq_line)

    logs = engine.log[-2:]
    for i in range(2):
        log_line = Text()
        if i == 0:
            log_line.append("LOG: ", style=_style("workspace", "bold yellow"))
        else:
            log_line.append("     ", style=_style("workspace", "dim"))
        if i < len(logs):
            log_line.append(_clip(logs[i], 66), style=_style("workspace", "dim white"))
        loadout.add_row(log_line)

    loadout_panel = Panel(
        loadout,
        box=box.ROUNDED,
        border_style=("bold bright_yellow" if _is_focus("workspace") else "bright_black"),
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    status_text = Text(
        _clip(notice or "Choose your next forging action.", 71),
        style=_style("controls", notice_style),
    )
    if engine.endless:
        controls_top = Text(
            "[N] Sword [S] Strike [K] Store [T] Trib [H] Equip [C] Dragon [A] Armory",
            style=_style("controls", "bold white"),
        )
        if _is_dim("controls"):
            controls_bot: Text = Text(
                "[R]Feed [M]Relic [I]Own [U]Item [V]Slot [W]Soul [D]Dex [E]End [Q]Save",
                style="bright_black",
            )
        else:
            controls_bot = Text()
            controls_bot.append("[R]Feed [M]Relic [I]Own [U]Item [V]Slot ", style="dim white")
            controls_bot.append(
                "[W]Soul!" if engine.soul_merchant_here else "[W]Soul",
                style="bold bright_cyan" if engine.soul_merchant_here else "dim white",
            )
            controls_bot.append(" [D]Dex [E]End [Q]Save", style="dim white")
    elif engine.is_finale_day:
        controls_top = Text(
            "[N] Sword [S] Strike [K] Store [T] Trib [H] Equip [R] Feed [A] Armory",
            style=_style("controls", "bold white"),
        )
        if _is_dim("controls"):
            controls_bot: Text = Text(
                "[M] Relic [I] Own [U] Item [V] Slot [W] Soul [D] Dex [E] End [Q] Save",
                style="bright_black",
            )
        else:
            controls_bot = Text()
            controls_bot.append("[M] Relic [I] Own [U] Item [V] Slot ", style="dim white")
            controls_bot.append(
                "[W] Soul!" if engine.soul_merchant_here else "[W] Soul",
                style="bold bright_cyan" if engine.soul_merchant_here else "dim white",
            )
            controls_bot.append(" [D] Dex [E] End [Q] Save", style="dim white")
    else:
        controls_top = Text(
            "[N] Swords [S] Strike [K] Store [T] Trib [R] Feed [A] Armory [D] Dex",
            style=_style("controls", "bold white"),
        )
        if _is_dim("controls"):
            controls_bot = Text(
                "[M] Relics [I] Owned [U] Item [V] Slots [W] Soul [E] End [Q] Save",
                style="bright_black",
            )
        else:
            controls_bot = Text()
            controls_bot.append("[M] Relics [I] Owned [U] Item [V] Slots ", style="dim white")
            controls_bot.append(
                "[W] Soul!" if engine.soul_merchant_here else "[W] Soul",
                style="bold bright_cyan" if engine.soul_merchant_here else "dim white",
            )
            controls_bot.append(" [E] End [Q] Save", style="dim white")
    footer_grid = Table.grid(expand=True)
    footer_grid.add_column(no_wrap=True)
    footer_grid.add_row(status_text)
    footer_grid.add_row(controls_top)
    footer_grid.add_row(controls_bot)
    footer = Panel(
        footer_grid,
        box=box.ROUNDED,
        border_style=(
            "bold bright_yellow"
            if _is_focus("controls")
            else ("bright_black" if _is_dim("controls") else "cyan")
        ),
        title="[bold bright_yellow]* FOCUS *[/bold bright_yellow]" if _is_focus("controls") else None,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    renderables: list[RenderableType] = [header, gauges, anvil_panel, loadout_panel, footer]
    if dragon_tip is not None:
        tip_title, tip_l1, tip_l2 = dragon_tip
        tip_grid = Table.grid(expand=True)
        tip_grid.add_column(no_wrap=True)
        tip_grid.add_row(Text(_clip(tip_l1, 70), style="white"))
        tip_grid.add_row(Text(_clip(tip_l2, 70), style="white"))
        tip_grid.add_row(Text("[Enter] Next   [S] Skip Tour", style="bold cyan"))
        renderables.append(
            Panel(
                tip_grid,
                box=box.DOUBLE,
                border_style="bright_red",
                title=f"[bold bright_red]{tip_title}[/bold bright_red]",
                width=VIEWPORT_WIDTH,
                padding=(0, 1),
            )
        )
    return renderables


def build_slots_screen(engine: ForgeEngine) -> list[RenderableType]:
    """Build the dedicated 5-consequence Forging Slots breakdown screen (<= 75x33)."""
    rows = engine.slot_breakdown()
    total_slots = sum(count for _, count, _, _ in rows)
    subject = f"{engine.blade.name} (Lv {engine.blade.strikes})" if engine.blade else "Forge Base (No Sword)"
    header = _header_panel(f"Total: {total_slots} slots", f"Slots: {subject}")

    table = Table(box=box.ROUNDED, width=VIEWPORT_WIDTH, padding=(0, 1))
    table.add_column("Outcome", width=11, no_wrap=True)
    table.add_column("Slot Pool", width=16, no_wrap=True)
    table.add_column("Cnt", width=4, justify="right", no_wrap=True)
    table.add_column("Prob", width=6, justify="right", no_wrap=True)
    table.add_column("Sources", width=26, no_wrap=True)

    for outcome, count, prob, sources in rows:
        glyph, _, style = _OUTCOME_META[outcome]
        bar_len = min(14, count) if total_slots <= 28 else min(14, max(1 if count > 0 else 0, int(round(prob * 14))))
        bar_str = glyph * bar_len
        table.add_row(
            f"[{style}]{outcome.value}[/{style}]",
            f"[{style}]{bar_str}[/{style}]",
            str(count),
            f"{prob * 100:4.1f}%",
            _clip(sources, 26),
        )

    legend = Panel(
        Text(
            "BRK: Shatters | DMG: -1 Lv,-10%$ | KEP: Same | SUC: +1 Lv | BIG: +2 Lv",
            style="dim white",
        ),
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    return [header, table, legend, Align.center(Text("[Enter/B] Back to Forge", style="bold cyan"))]


def build_weapon_select_screen(
    engine: ForgeEngine,
    page: int = 0,
    per_page: int = 8,
) -> list[RenderableType]:
    """Build the unified Sword List selection screen (<= 75x33)."""
    total = len(engine.swords)
    total_pages = max(1, (total + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * per_page
    sword_slice = engine.swords[start : start + per_page]

    header = _header_panel(
        f"Swords: {total}  |  Pg {safe_page + 1}/{total_pages}",
        "Sword List",
    )

    table = Table(box=box.ROUNDED, width=VIEWPORT_WIDTH, padding=(0, 1))
    table.add_column("#", width=4, justify="center", no_wrap=True)
    table.add_column("Sword", width=22, no_wrap=True)
    table.add_column("Lv", width=4, justify="right", no_wrap=True)
    table.add_column("Val", width=7, justify="right", no_wrap=True)
    table.add_column("Frenzy", width=11, no_wrap=True)
    table.add_column("Trib", width=6, justify="center", no_wrap=True)

    if not sword_slice:
        table.add_row("-", "[dim]No swords[/dim]", "-", "-", "-", "-")
    else:
        for idx, blade in enumerate(sword_slice, start=1):
            frz_str = (
                f"FRZ {blade.frenzy_remaining}!"
                if blade.in_frenzy
                else f"Hits {blade.frenzy_hits}/{engine.frenzy_threshold}"
            )
            if blade.equipped_for_battle:
                trib_tag = "[bold bright_cyan][EQP][/bold bright_cyan]"
            elif blade.selected_for_tribute:
                trib_tag = "[bold yellow][TRIB][/bold yellow]"
            else:
                trib_tag = "[dim]-[/dim]"
            table.add_row(
                f"[bold cyan][{idx}][/bold cyan]",
                f"[{blade.grade.style}]{_clip(blade.name, 22)}[/{blade.grade.style}]",
                str(blade.strikes),
                f"${blade.value:,}",
                frz_str,
                trib_tag,
            )

    locked = [w for w in WEAPONS if w.unlock_day > engine.day]
    unlock_note = (
        "Unlocks: " + ", ".join(f"{w.name}(D{w.unlock_day})" for w in locked)
        if locked
        else "All 8 weapon families unlocked!"
    )
    if sword_slice:
        page_hint = "  [P] Prev  [X] Next" if total_pages > 1 else ""
        hint_msg = f"Pick [1-{len(sword_slice)}] to forge{page_hint}  [B] Back"
    else:
        hint_msg = "No swords in list. Press [B] Back and [E] End Day."

    return [
        header,
        table,
        Align.center(Text(_clip(unlock_note, 73), style="dim")),
        Align.center(Text(hint_msg, style="cyan")),
    ]


def build_tribute_screen(
    engine: ForgeEngine,
    page: int = 0,
    per_page: int = 8,
) -> list[RenderableType]:
    """Build the dynamic Dragon Tribute selection screen (<= 75x33)."""
    owned = engine.all_owned_blades()
    total = len(owned)
    total_pages = max(1, (total + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * per_page
    blade_slice = owned[start : start + per_page]

    quota = engine.current_quota
    met = engine.tribute_today >= quota
    demand_style = "bold bright_green" if met else "bold yellow"
    header = _header_panel(
        f"Selected: ${engine.tribute_today:,}/${quota:,}",
        "Select Dragon Tribute",
    )

    table = Table(box=box.ROUNDED, width=VIEWPORT_WIDTH, padding=(0, 1))
    table.add_column("#", width=4, justify="center", no_wrap=True)
    table.add_column("Sel", width=5, justify="center", no_wrap=True)
    table.add_column("Sword", width=27, no_wrap=True)
    table.add_column("Lv", width=4, justify="right", no_wrap=True)
    table.add_column("Tribute $", width=11, justify="right", no_wrap=True)

    if not blade_slice:
        table.add_row("-", "-", "[dim]No swords owned[/dim]", "-", "-")
    else:
        for idx, blade in enumerate(blade_slice, start=1):
            if blade.equipped_for_battle:
                sel_mark = "[bold bright_cyan][EQP][/bold bright_cyan]"
            elif blade.selected_for_tribute:
                sel_mark = "[bold bright_green][X][/bold bright_green]"
            else:
                sel_mark = "[dim][ ][/dim]"
            tag = " (Anvil)" if blade is engine.blade else ""
            name_str = _clip(f"{blade.name}{tag}", 27)
            trib_val = engine.preview_tribute_value(blade)
            table.add_row(
                f"[bold cyan][{idx}][/bold cyan]",
                sel_mark,
                f"[{blade.grade.style}]{name_str}[/{blade.grade.style}]",
                str(blade.strikes),
                f"${trib_val:,}",
            )

    summary = Text(
        f"Demand {'MET!' if met else 'SHORT'}: ${engine.tribute_today:,} / ${quota:,}  "
        f"({len(engine.selected_tribute_blades())} sword(s) handed over at [E] End Day)",
        style=demand_style,
    )
    if blade_slice:
        equip_hint = "  [H] Equip" if engine.can_equip_blade else ""
        page_hint = "  [P] Prev [X] Next" if total_pages > 1 else ""
        hint_msg = f"Toggle [1-{len(blade_slice)}]{equip_hint}{page_hint}  [B] Back"
    else:
        hint_msg = "Press [B] Back to Forge."

    return [
        header,
        table,
        Align.center(summary),
        Align.center(Text(hint_msg, style="cyan")),
    ]


def build_equip_sword_screen(
    engine: ForgeEngine,
    pre_tribute: bool = False,
    confront: bool = False,
    page: int = 0,
    per_page: int = 8,
    notice: str = "",
    notice_style: str = "white",
) -> list[RenderableType]:
    """Build the Day 30 / Endless combat-sword equip screen (<= 75x33)."""
    owned = engine.all_owned_blades()
    total = len(owned)
    total_pages = max(1, (total + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * per_page
    blade_slice = owned[start : start + per_page]

    quota = engine.current_quota
    met = engine.tribute_today >= quota
    eq = engine.equipped_blade
    pg_tag = f" | Pg {safe_page + 1}/{total_pages}" if total_pages > 1 else ""
    if confront:
        d_name, d_hp, _ = engine.next_endless_dragon()
        title = f"Confront {d_name}"
        right_badge = f"Dragon HP {d_hp}{pg_tag}"
    elif engine.endless:
        d_name, d_hp, _ = engine.next_endless_dragon()
        title = "Equip Combat Sword"
        right_badge = f"Next: {d_name} ({d_hp}HP){pg_tag}"
    else:
        title = "Equip Sword Before Tribute" if pre_tribute else "Equip Combat Sword"
        right_badge = f"Min Lv {AMBUSH_MIN_STRIKES}{pg_tag}"
    header = _header_panel(right_badge, title)

    table = Table(box=box.ROUNDED, width=VIEWPORT_WIDTH, padding=(0, 1))
    table.add_column("#", width=4, justify="center", no_wrap=True)
    table.add_column("State", width=6, justify="center", no_wrap=True)
    table.add_column("Sword", width=23, no_wrap=True)
    table.add_column("Lv", width=4, justify="right", no_wrap=True)
    table.add_column("ATK/BLK", width=9, justify="right", no_wrap=True)
    table.add_column("Spell", width=7, justify="center", no_wrap=True)

    if not blade_slice:
        table.add_row("-", "-", "[dim]No swords owned[/dim]", "-", "-", "-")
    else:
        for idx, blade in enumerate(blade_slice, start=1):
            if blade.equipped_for_battle:
                state_mark = "[bold bright_cyan][EQP][/bold bright_cyan]"
            elif blade.selected_for_tribute:
                state_mark = "[bold yellow][TRIB][/bold yellow]"
            else:
                state_mark = "[dim]-[/dim]"
            tag = " (Anvil)" if blade is engine.blade else ""
            name_str = _clip(f"{blade.name}{tag}", 23)
            lv_style = "bright_green" if blade.strikes >= AMBUSH_MIN_STRIKES else "dim white"
            cstats = compute_combat_stats(blade)
            spell_str = "[bold bright_magenta]APEX![/bold bright_magenta]" if cstats.has_spell else "[dim]-[/dim]"
            table.add_row(
                f"[bold cyan][{idx}][/bold cyan]",
                state_mark,
                f"[{blade.grade.style}]{name_str}[/{blade.grade.style}]",
                f"[{lv_style}]{blade.strikes}[/{lv_style}]",
                f"{cstats.atk}/{cstats.blk}",
                spell_str,
            )

    if eq is not None:
        eq_stats = compute_combat_stats(eq)
        eq_str = f"Equipped: {eq.name} Lv {eq.strikes} ({eq_stats.atk}/{eq_stats.blk})"
    else:
        eq_str = "Equipped: NONE (uses strongest spare if any)"
    trib_tag = "MET!" if met else "SHORT"
    status_line = Text(
        _clip(f"{eq_str}  |  Trib: ${engine.tribute_today:,}/${quota:,} ({trib_tag})", 73),
        style="bold bright_green"
        if (eq is not None and (engine.endless or (eq.strikes >= AMBUSH_MIN_STRIKES and met)))
        else "bold yellow",
    )

    if confront:
        default_notice = "Equip/confirm your blade, then [C] to battle (win refreshes HP!)."
    elif pre_tribute:
        default_notice = "Confirm your equipped sword before paying Tribute."
    else:
        default_notice = "Equipping protects a sword from Tribute for dragon battle."
    notice_line = Text(_clip(notice or default_notice, 73), style=notice_style)

    parts: list[str] = []
    if blade_slice:
        parts.append(f"[1-{len(blade_slice)}] Equip")
    if eq is not None:
        parts.append("[0] Unequip")
    if total_pages > 1:
        parts.append("[P]/[X] Pg")
    if confront:
        if eq is not None or engine.remaining_combat_swords():
            parts.append("[C] Fight Dragon")
        parts.append("[B] Cancel")
    elif pre_tribute:
        parts.append("[E] Pay Tribute")
        parts.append("[B] Cancel")
    else:
        parts.append("[B] Back")
    hint_msg = "  ".join(parts)

    return [
        header,
        table,
        Align.center(status_line),
        Align.center(notice_line),
        Align.center(Text(hint_msg, style="bold cyan")),
    ]


def build_relic_machine_screen(engine: ForgeEngine) -> list[RenderableType]:
    """Build the Sword-Cost Relic Machine shop screen (1/2/3/4 swords, max 8)."""
    header = _header_panel(
        f"Relic Swords: {engine.relic_swords}  |  Owned: {len(engine.relics)}/{MAX_RELICS}",
        "Relic Machine",
    )
    panels: list[RenderableType] = [header]
    if len(engine.relics) >= MAX_RELICS:
        panels.append(
            Align.center(
                Text(
                    f"Relic slots full ({MAX_RELICS}/{MAX_RELICS})! Remove one in [I] first.",
                    style="bold red",
                )
            )
        )
    else:
        max_c = max_relic_cost_for_day(engine.day)
        panels.append(
            Align.center(
                Text(
                    f"3 daily relics (up to {max_c}-Sword tier unlocked today):",
                    style="bold magenta",
                )
            )
        )

    if not engine.relic_shop:
        panels.append(
            Panel(
                Align.center(Text("No more relics in stock today.", style="dim")),
                box=box.ROUNDED,
                border_style="magenta",
                width=VIEWPORT_WIDTH,
                padding=(1, 1),
            )
        )
    else:
        for idx, relic in enumerate(engine.relic_shop, start=1):
            can_buy = engine.relic_swords >= relic.sword_cost and len(engine.relics) < MAX_RELICS
            cost_style = "bold bright_green" if can_buy else "red"
            body = Table.grid(expand=True)
            body.add_column(no_wrap=True)
            title_row = Text()
            title_row.append(f"[{idx}] ", style="bold yellow")
            title_row.append(relic.name, style="bold white")
            title_row.append(f"  {relic.tier.badge}", style=relic.tier.style)
            title_row.append(
                f"  (Cost: {relic.sword_cost} Sword{'s' if relic.sword_cost > 1 else ''})",
                style=cost_style,
            )
            body.add_row(title_row)
            body.add_row(Text(f"    {_clip(relic.description, 65)}", style="white"))
            panels.append(
                Panel(
                    body,
                    box=box.ROUNDED,
                    border_style="magenta" if can_buy else "bright_black",
                    width=VIEWPORT_WIDTH,
                    padding=(0, 1),
                )
            )

    max_idx = len(engine.relic_shop)
    buy_part = f"Buy [1-{max_idx}]" if max_idx > 0 else ""
    reroll_part = (
        "[F] Refresh Stock"
        if (engine.has_relic("reroll_gear") and not engine.relic_reroll_used_today)
        else ""
    )
    parts = [p for p in (buy_part, reroll_part, "[B] Back to Forge") if p]
    hint = "   ".join(parts)
    panels.append(Align.center(Text(hint, style="cyan")))
    return panels


def build_relic_inspect_screen(engine: ForgeEngine) -> list[RenderableType]:
    """Build the owned relic inspection and removal screen (max 8 relics, unclipped)."""
    total = len(engine.relics)
    header = _header_panel(
        f"Slots: {total}/{MAX_RELICS}",
        "Equipped Relics",
    )
    grid = Table.grid(expand=True)
    grid.add_column(no_wrap=True)

    if total == 0:
        grid.add_row(Text("No relics equipped yet.", style="dim"))
        grid.add_row(Text("Feed swords [R] and buy relics in [M] Relic Machine!", style="white"))
    else:
        for idx, rel in enumerate(engine.relics, start=1):
            head = Text()
            head.append(f"[{idx}] ", style="bold yellow")
            head.append(rel.name, style="bold white")
            head.append(f"  [{rel.tier.value}]", style=rel.tier.style)
            if rel.id == "quench_oil":
                if engine.quench_used_today:
                    head.append("  (USED TODAY)", style="dim")
                else:
                    head.append("  (READY)", style="bold bright_green")
            elif rel.id == "lucky_horseshoe" and engine.blade is not None:
                if engine.blade.horseshoe_used:
                    head.append("  (USED ON BLADE)", style="dim")
                else:
                    head.append("  (READY)", style="bold bright_cyan")
            grid.add_row(head)
            grid.add_row(Text(f"    {rel.description}", style="white"))

    panel = Panel(
        grid,
        title="[bold magenta]Owned Relics[/bold magenta]",
        box=box.ROUNDED,
        border_style="magenta",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    nav = "[1-8] Remove Relic   [B] Back to Forge" if total > 0 else "[Enter/B] Back to Forge"
    return [header, panel, Align.center(Text(nav, style="cyan"))]


def build_item_use_screen(
    engine: ForgeEngine,
    page: int = 0,
    per_page: int = 8,
) -> list[RenderableType]:
    """Build the paginated consumable item inventory screen ([U], unclipped, stacked)."""
    grouped = engine.grouped_items()
    total_pages = max(1, (len(grouped) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    shown = grouped[start : start + per_page]

    right_title = f"Items: {len(engine.items)}"
    if total_pages > 1:
        right_title += f"  Pg {page + 1}/{total_pages}"
    header = _header_panel(right_title, "Use Consumable Item")
    grid = Table.grid(expand=True)
    grid.add_column(no_wrap=True)

    if not shown:
        grid.add_row(Text("Empty inventory.", style="dim"))
        grid.add_row(Text("Buy items from Soul Merchants ([W] every 3rd day)!", style="white"))
    else:
        for idx, (item, count) in enumerate(shown, start=1):
            head = Text()
            head.append(f"[{idx}] ", style="bold cyan")
            head.append(item.name, style="bold white")
            if count > 1:
                head.append(f"  x{count}", style="bold bright_yellow")
            grid.add_row(head)
            grid.add_row(Text(f"    {item.description}", style="white"))

    panel = Panel(
        grid,
        title="[bold cyan]Consumable Items[/bold cyan]",
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    status = (
        f"Broken blade ready to revive: {engine.last_broken_blade.name}"
        if engine.last_broken_blade is not None
        else (f"Active blade: {engine.blade.name}" if engine.blade else "No active blade on anvil.")
    )
    if shown:
        hint = (
            f"Use [1-{len(shown)}]   [P] Prev   [X] Next   [B] Back"
            if total_pages > 1
            else f"Use [1-{len(shown)}] or [B] Back."
        )
    else:
        hint = "Press [B] Back to Forge."
    return [header, panel, Align.center(Text(status, style="dim")), Align.center(Text(hint, style="cyan"))]


def build_soul_merchant_screen(
    engine: ForgeEngine,
    notice: str = "",
    notice_style: str = "white",
) -> list[RenderableType]:
    """Build the Wandering Soul Merchant shop screen ([W] every 3rd day, unclipped)."""
    header = _header_panel(
        f"Day {engine.day} | ${engine.money:,} | HP {engine.lives}/{engine.max_lives}",
        "Wandering Soul Merchant",
    )

    grid = Table.grid(expand=True)
    grid.add_column(no_wrap=True)

    slot = 1
    for bp, raw_price in engine.soul_swords:
        price = engine.merchant_price(raw_price)
        p_style = "bright_green" if engine.money >= price else "red"
        head = Text()
        head.append(f"[{slot}] ", style="bold cyan")
        head.append(f"{bp.name} (Sword)", style="bold yellow")
        head.append(f"  ${price}", style=p_style)
        grid.add_row(head)
        grid.add_row(
            Text(
                f"    Add to Sword List | Base ${bp.base_value} | x{bp.strike_mult:.2f} | {bp.trait}",
                style="white",
            )
        )
        slot += 1

    for item in engine.soul_items:
        price = engine.merchant_price(item.cost)
        p_style = "bright_green" if engine.money >= price else "red"
        head = Text()
        head.append(f"[{slot}] ", style="bold cyan")
        head.append(item.name, style="bold white")
        head.append(f"  ${price}", style=p_style)
        grid.add_row(head)
        grid.add_row(Text(f"    {item.description}", style="white"))
        slot += 1

    if slot == 1:
        grid.add_row(Text("Sold out! Come back on Day " + str(engine.day + 3) + ".", style="dim"))

    panel = Panel(
        grid,
        title="[bold cyan]Open All Day -- Pick a Ware[/bold cyan]",
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    msg = Text(
        _clip(notice or "'I linger all day every 3rd dawn. Trade coin for steel or fate!'", 71),
        style=notice_style,
    )
    max_choice = slot - 1
    hint = (
        f"Buy [1-{max_choice}]   [B] Back to Forge"
        if max_choice > 0
        else "[B] Back to Forge"
    )
    return [header, panel, Align.center(msg), Align.center(Text(hint, style="bold cyan"))]


def build_story_screen(
    beat: StoryBeat,
    subtitle: str,
    prompt_hint: str = "[Enter] Continue",
) -> list[RenderableType]:
    """Build a dedicated narrative beat screen (<= 75x33)."""
    header = _header_panel(beat.title, subtitle)
    banner = Panel(
        Align.center(render_dragon_banner("bold bright_red")),
        box=box.DOUBLE,
        border_style=beat.style,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    story_grid = Table.grid(padding=(0, 0))
    story_grid.add_column(no_wrap=True)
    for line in beat.lines:
        story_grid.add_row(Text(line, style="white"))

    story_panel = Panel(
        story_grid,
        title=f"[bold yellow]{beat.speaker}[/bold yellow]",
        box=box.ROUNDED,
        border_style=beat.style,
        width=VIEWPORT_WIDTH,
        padding=(1, 2),
    )
    return [header, banner, story_panel, Align.center(Text(prompt_hint, style="bold cyan"))]


def build_day_summary_screen(engine: ForgeEngine, report: DayReport) -> list[RenderableType]:
    """Build the end-of-day survival, lives, and story summary screen (<= 75x33)."""
    status_title = f"Day {report.day} Missed (-1 Life!)" if report.life_lost else f"Day {report.day} Survived!"
    header = _header_panel(
        f"HP:{report.lives_remaining}/{engine.max_lives}  ${engine.money:,}",
        status_title,
    )
    beat = get_day_end_beat(report.day, engine.endless)

    story_grid = Table.grid(padding=(0, 0))
    story_grid.add_column(no_wrap=True)
    for line in beat.lines:
        story_grid.add_row(Text(line, style="white"))

    story_panel = Panel(
        story_grid,
        title=f"[bold yellow]{beat.title}[/bold yellow] [dim]({beat.speaker})[/dim]",
        box=box.ROUNDED,
        border_style=beat.style,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    grid = Table.grid(padding=(0, 1))
    grid.add_column(no_wrap=True)
    t_style = "bold red" if report.life_lost else "bold green"
    grid.add_row(f"[{t_style}]Dragon Demand:[/{t_style}] ${report.tribute_paid:,} / ${report.quota:,}")
    if report.life_lost:
        grid.add_row(
            f"[bold red]-1 LIFE LOST![/bold red] Lives remaining: {report.lives_remaining}/{engine.max_lives}"
        )
    grid.add_row(f"Money: ${engine.money:,}   |   Relic Swords: {engine.relic_swords}")
    if report.new_weapons:
        names = ", ".join(w.name for w in report.new_weapons)
        grid.add_row(f"[bold yellow]NEW WEAPON UNLOCKED:[/bold yellow] {names}!")
    if report.soul_merchant_arrived:
        grid.add_row("[bold cyan]Soul Merchant arrives at dawn! Visit [W] anytime tomorrow.[/bold cyan]")
    if report.day + 1 == FINALE_DAY and not engine.endless:
        grid.add_row(
            f"[bold red]FINAL DAY NEXT:[/bold red] Pay ${FINALE_QUOTA:,} & keep a Lv 20+ sword!"
        )

    panel = Panel(
        grid,
        title="[bold yellow]End of Day Report[/bold yellow]",
        box=box.ROUNDED,
        border_style="red" if report.life_lost else "green",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    hint = "[Enter] Begin Next Day"
    return [header, story_panel, panel, Align.center(Text(hint, style="bold cyan"))]


def build_end_screen(engine: ForgeEngine, won: bool) -> list[RenderableType]:
    """Build the Day 30 Victory or Game Over screen (<= 75x33)."""
    title = "DRAGON SLAIN!" if won else "THE DRAGON CLAIMS YOUR FORGE"
    border = "bright_green" if won else "bright_red"
    header = _header_panel(f"Day {engine.day}", title)

    banner = Panel(
        Align.center(render_dragon_banner("bold bright_green" if won else "bold red")),
        box=box.DOUBLE,
        border_style=border,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    epilogue = get_ending_epilogue(won=won, is_finale=engine.is_finale_day)
    epilogue_grid = Table.grid(padding=(0, 0))
    epilogue_grid.add_column(no_wrap=True)
    for line in epilogue.lines:
        epilogue_grid.add_row(Text(line, style="white"))

    epilogue_panel = Panel(
        epilogue_grid,
        title=f"[bold white]{epilogue.title}[/bold white]",
        box=box.ROUNDED,
        border_style=epilogue.style,
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    stats = Table.grid(padding=(0, 2))
    stats.add_column(no_wrap=True)
    stats.add_column(justify="right", no_wrap=True)
    stats.add_row("Day Reached:", str(engine.day))
    stats.add_row("Highest Blade Value:", f"${engine.highest_blade_value:,}")
    stats.add_row("Total Tribute Paid:", f"${engine.total_tribute_paid:,}")
    stats.add_row("Swords Forged / Broken:", f"{engine.swords_forged} / {engine.swords_shattered}")
    stats.add_row("Relics Equipped:", f"{len(engine.relics)}/{MAX_RELICS}")

    stats_panel = Panel(
        stats,
        title="[bold white]Run Summary[/bold white]",
        box=box.ROUNDED,
        border_style="yellow",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    prompt_hint = (
        "[E] Continue into Endless Mode    [M] Main Menu"
        if won
        else "[Enter] Return to Main Menu"
    )
    return [header, banner, epilogue_panel, stats_panel, Align.center(Text(prompt_hint, style="bold cyan"))]


def build_encyclopedia_screen(
    encyclopedia: EncyclopediaManager,
    family_idx: int = 0,
    stage_idx: int = 0,
) -> list[RenderableType]:
    """Build the 8-family, 48-form interactive Sword Encyclopedia (<= 75x33)."""
    family_idx = max(0, min(family_idx, len(WEAPONS) - 1))
    stage_idx = max(0, min(stage_idx, 5))
    bp = WEAPONS[family_idx]

    header = _header_panel(
        f"Seen: {encyclopedia.discovered_count()}/{encyclopedia.total_forms()}  Pg {family_idx + 1}/{len(WEAPONS)}",
        f"Sword Encyclopedia: {bp.name}",
    )

    lv_ranges = ("Lv 0-9", "Lv 10-19", "Lv 20-29", "Lv 30-39", "Lv 40-49", "Lv 50+")
    forms_grid = Table.grid(expand=True)
    forms_grid.add_column(no_wrap=True)
    for st in range(6):
        seen = encyclopedia.is_seen(bp.id, st)
        sel = ">" if st == stage_idx else " "
        row = Text()
        row.append(f"{sel}[{st + 1}] ", style="bold bright_yellow" if st == stage_idx else "dim cyan")
        if seen:
            row.append(f"{bp.evolutions[st]} ", style="bold white")
            row.append(f"({lv_ranges[st]})", style="dim")
            passive = passive_for_form(bp.id, st)
            if passive is not None:
                row.append(f"  [{passive.name}: {passive.short_desc}]", style="bright_magenta")
            elif st == 5:
                row.append(f"  [Spell: {bp.spell_name}]", style="bold bright_cyan")
        else:
            row.append(f"??? ({lv_ranges[st]} - Undiscovered)", style="dim bright_black")
        forms_grid.add_row(row)

    forms_panel = Panel(
        forms_grid,
        title=f"[bold yellow]{bp.name} Evolutions (Unlocked Day {bp.unlock_day})[/bold yellow]",
        box=box.ROUNDED,
        border_style="yellow",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    stage_seen = encyclopedia.is_seen(bp.id, stage_idx)
    art_text = render_weapon_stage_art(bp.id, stage_idx, seen=stage_seen)
    detail_info = Table.grid(expand=True)
    detail_info.add_column(no_wrap=True)

    if not stage_seen:
        detail_info.add_row(Text(f"Form {stage_idx + 1}/6: ??? (Undiscovered)", style="bold red"))
        detail_info.add_row(Text("Forge and evolve this sword during runs", style="white"))
        detail_info.add_row(Text("to reveal its sprite, stats, and effects.", style="white"))
        detail_info.add_row(Text(" ", style="dim"))
        detail_info.add_row(Text(f"Family: {bp.name}  |  Unlock: Day {bp.unlock_day}", style="dim cyan"))
        effect_footer = Text("Effect: Locked until seen in battle or forge.", style="dim")
    else:
        passive = passive_for_form(bp.id, stage_idx)
        detail_info.add_row(
            Text(f"{bp.evolutions[stage_idx]} (Form {stage_idx + 1}/6, {lv_ranges[stage_idx]})", style="bold white")
        )
        detail_info.add_row(Text(_clip(f"Trait: {bp.trait}", 45), style="cyan"))
        if passive is not None:
            detail_info.add_row(Text(f"Armory Effect: {passive.name}", style="bold magenta"))
            effect_footer = Text(f"Effect: {passive.description}", style="bright_magenta")
        elif stage_idx == 5:
            detail_info.add_row(Text(f"Apex Spell: {bp.spell_name} (CD {bp.spell_cooldown})", style="bold bright_cyan"))
            effect_footer = Text(f"Spell: {bp.spell_desc}", style="bright_cyan")
        else:
            detail_info.add_row(Text("Armory Effect: None at this stage", style="dim"))
            effect_footer = Text(
                f"Combat Scaling: Base ATK {bp.base_atk} (+{bp.atk_per_lv:.2f}/Lv), BLK {bp.base_blk} (+{bp.blk_per_lv:.2f}/Lv)",
                style="white",
            )
        min_lv = EVOLUTION_THRESHOLDS[stage_idx - 1] if stage_idx > 0 else 0
        sample_atk = int(round(bp.base_atk + min_lv * bp.atk_per_lv))
        sample_blk = int(round(bp.base_blk + min_lv * bp.blk_per_lv))
        detail_info.add_row(Text(f"Combat @ Lv {min_lv}: ATK {sample_atk} | BLK {sample_blk}", style="bright_green"))
        detail_info.add_row(Text(f"Base ${bp.base_value} | Mult x{bp.strike_mult:.2f} | Break x{bp.break_rate_mult:.2f}", style="dim white"))

    top_row = Table.grid(expand=True)
    top_row.add_column(width=24, no_wrap=True)
    top_row.add_column(width=2, no_wrap=True)
    top_row.add_column(width=45, no_wrap=True)
    top_row.add_row(art_text, Text(" "), detail_info)

    detail_body = Table.grid(expand=True)
    detail_body.add_column(no_wrap=True)
    detail_body.add_row(top_row)
    detail_body.add_row(effect_footer)

    detail_panel = Panel(
        detail_body,
        title=f"[bold cyan]Form {stage_idx + 1}/6 Inspection[/bold cyan]",
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    hint = "[1-6] Inspect Stage   [P] Prev Family   [X] Next Family   [B] Back"
    return [header, forms_panel, detail_panel, Align.center(Text(hint, style="bold cyan"))]


def build_armory_screen(
    engine: ForgeEngine,
    notice: str = "",
    notice_style: str = "white",
) -> list[RenderableType]:
    """Build the 3-slot Installed Swords Armory screen ([A], <= 75x33)."""
    header = _header_panel(
        f"Installed: {len(engine.installed_swords)}/{MAX_INSTALLED_SWORDS}",
        "Forge Armory (Installed Passives)",
    )

    inst_grid = Table.grid(expand=True)
    inst_grid.add_column(no_wrap=True)
    for idx in range(MAX_INSTALLED_SWORDS):
        if idx < len(engine.installed_swords):
            blade = engine.installed_swords[idx]
            p = passive_for_form(blade.weapon_id, blade.evolution_stage)
            head = Text()
            head.append(f"[R{idx + 1}] ", style="bold yellow")
            head.append(f"{blade.name} ", style="bold white")
            head.append(f"(Form {blade.evolution_stage + 1}/6, Lv {blade.strikes})", style="cyan")
            inst_grid.add_row(head)
            if p is not None:
                inst_grid.add_row(Text(f"     {p.name}: {p.description}", style="bright_magenta"))
            else:
                inst_grid.add_row(Text("     No passive at current stage.", style="dim"))
        else:
            inst_grid.add_row(Text(f"[R{idx + 1}] Empty Armory Slot", style="dim white"))
            inst_grid.add_row(Text("     Install a sword with a stage passive below.", style="dim"))

    installed_panel = Panel(
        inst_grid,
        title="[bold magenta]Installed Swords (Retrieve Anytime)[/bold magenta]",
        box=box.ROUNDED,
        border_style="magenta",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    candidates = [
        (i, b, passive_for_form(b.weapon_id, b.evolution_stage))
        for i, b in enumerate(engine.swords)
        if passive_for_form(b.weapon_id, b.evolution_stage) is not None
    ]
    cand_grid = Table.grid(expand=True)
    cand_grid.add_column(no_wrap=True)
    if not candidates:
        cand_grid.add_row(Text("No swords with stage-exact passives in Sword List.", style="dim"))
        cand_grid.add_row(Text("Check Encyclopedia [D] to see which stages hold passives!", style="white"))
    else:
        for slot_i, (_, blade, passive) in enumerate(candidates[:6], start=1):
            assert passive is not None
            row = Text()
            row.append(f"[{slot_i}] ", style="bold cyan")
            row.append(f"{blade.name} (Lv {blade.strikes}) ", style="bold white")
            row.append(f"-> {passive.name}: {passive.short_desc}", style="bright_magenta")
            cand_grid.add_row(row)

    cand_panel = Panel(
        cand_grid,
        title="[bold cyan]Eligible Swords in List (Install)[/bold cyan]",
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )
    msg = Text(_clip(notice or "Stage effects vanish if you later evolve a sword past that stage.", 71), style=notice_style)
    inst_hint = f"[1-{min(6, len(candidates))}] Install   " if candidates else ""
    ret_hint = f"[R1-R{len(engine.installed_swords)}] Retrieve   " if engine.installed_swords else ""
    hint = f"{inst_hint}{ret_hint}[B] Back to Forge"
    return [header, installed_panel, cand_panel, Align.center(msg), Align.center(Text(hint, style="bold cyan"))]


def build_day30_merchant_warning_screen() -> list[RenderableType]:
    """Build the unmissable Day 30 dawn Soul Merchant betrayal warning screen (<= 75x33)."""
    header = _header_panel("DAY 30 DAWN", "URGENT WARNING")
    alert_banner = Panel(
        Align.center(
            Text(
                "!!!  WANDERING SOUL MERCHANT  --  URGENT WARNING  !!!\n"
                "     READ CAREFULLY BEFORE HANDING OVER DAY 30 TRIBUTE     ",
                style="bold bright_yellow",
            )
        ),
        box=box.DOUBLE,
        border_style="bright_yellow",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    beat = DAY30_MERCHANT_WARNING_BEAT
    body_grid = Table.grid(padding=(0, 0))
    body_grid.add_column(no_wrap=True)
    for line in beat.lines:
        body_grid.add_row(Text(line, style="bold white"))
    body_grid.add_row(Text(" "))
    body_grid.add_row(Text("RULE: Pay $50,000 Tribute [T], AND Equip [H] a Lv 20+ sword!", style="bold bright_cyan"))

    story_panel = Panel(
        body_grid,
        title=f"[bold bright_yellow]{beat.title}[/bold bright_yellow] [dim]({beat.speaker})[/dim]",
        box=box.DOUBLE,
        border_style="bright_red",
        width=VIEWPORT_WIDTH,
        padding=(1, 1),
    )
    return [header, alert_banner, story_panel, Align.center(Text("[Enter] I Understand -- Enter Day 30", style="bold cyan"))]


def build_boss_battle_screen(
    battle: DragonBattle,
    notice: str = "",
    notice_style: str = "white",
) -> list[RenderableType]:
    """Build the Attack / Block / Spell boss fight screen (<= 75x33)."""
    subtitle = (
        "Final Battle: Ignis-Vael"
        if battle.dragon_name == "Ignis-Vael"
        else f"Endless Battle: {battle.dragon_name}"
    )
    header = _header_panel(f"Turn {battle.turn}", subtitle)

    dragon_grid = Table.grid(expand=True)
    dragon_grid.add_column(no_wrap=True)
    dragon_grid.add_row(Align.center(render_dragon_banner("bold bright_red")))
    d_bar = progress_bar(battle.dragon_hp, battle.dragon_max_hp, width=22)
    dragon_grid.add_row(
        Text.assemble(
            (f"{battle.dragon_name.upper()} HP: ", "bold red"),
            (d_bar, "bright_red"),
            (f"  {battle.dragon_hp}/{battle.dragon_max_hp}", "bold white"),
        )
    )
    intent_text = (
        f"Next Attack: {battle.next_intent.value} ({battle.next_intent_dmg} raw dmg)"
        if not battle.dragon_stunned
        else "Next Attack: STUNNED (skips turn!)"
    )
    dragon_grid.add_row(Text(intent_text, style="bold bright_yellow"))
    dragon_panel = Panel(
        dragon_grid,
        box=box.ROUNDED,
        border_style="bright_red",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    stats = battle.stats
    p_bar = progress_bar(battle.player_hp, battle.player_max_hp, width=18)
    player_grid = Table.grid(expand=True)
    player_grid.add_column(no_wrap=True)
    player_grid.add_row(
        Text.assemble(
            ("SMITH HP: ", "bold green"),
            (p_bar, "bright_green"),
            (f"  {battle.player_hp}/{battle.player_max_hp}", "bold white"),
            (f"   ATK:{stats.atk}  BLK:{stats.blk}", "bold cyan"),
        )
    )
    player_grid.add_row(
        Text(
            f"Blade: {battle.blade.name} (Form {battle.blade.evolution_stage + 1}/6, Lv {battle.blade.strikes})",
            style="bold white",
        )
    )
    if not stats.has_spell:
        player_grid.add_row(
            Text("Spell [S]: Locked (Requires Form 6/6, Lv 50+ sword)", style="dim")
        )
    else:
        if battle.spell_cd > 0:
            spell_head = Text(
                f"Spell [S]: {stats.spell_name}  (Cooldown: {battle.spell_cd} turn(s))",
                style="yellow",
            )
        else:
            spell_head = Text(
                f"Spell [S]: {stats.spell_name}  --  READY! (CD {stats.spell_cooldown}t)",
                style="bold bright_magenta",
            )
        player_grid.add_row(spell_head)
        wrapped_desc = textwrap.wrap(stats.spell_desc, width=61) or [stats.spell_desc]
        for line_idx, chunk in enumerate(wrapped_desc):
            prefix = "  Effect: " if line_idx == 0 else "          "
            desc_style = "white" if battle.spell_cd > 0 else "bright_cyan"
            player_grid.add_row(Text(f"{prefix}{chunk}", style=desc_style))
    player_panel = Panel(
        player_grid,
        box=box.ROUNDED,
        border_style="cyan",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    log_grid = Table.grid(expand=True)
    log_grid.add_column(no_wrap=True)
    for entry in battle.log[-2:]:
        log_grid.add_row(Text(_clip(entry, 71), style="white"))
    log_panel = Panel(
        log_grid,
        title="[bold yellow]Combat Log[/bold yellow]",
        box=box.ROUNDED,
        border_style="yellow",
        width=VIEWPORT_WIDTH,
        padding=(0, 1),
    )

    msg = Text(_clip(notice or "Choose Attack [A], Block [B], or Spell [S]!", 71), style=notice_style)
    spell_tag = "[S] Spell (READY)" if (stats.has_spell and battle.spell_cd == 0) else "[S] Spell"
    hint = f"[A] Attack ({stats.atk})   [B] Block (-{stats.blk} dmg)   {spell_tag}"
    return [header, dragon_panel, player_panel, log_panel, Align.center(msg), Align.center(Text(hint, style="bold cyan"))]
