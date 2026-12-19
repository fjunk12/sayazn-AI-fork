#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 15 Patcher (Native Horse Riding Animations & Remaining Battle Microstutter Fixes).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Bugged Horse Riding Animations for Males & Females (`mod/actions.txt`):
     - Replaced broken legacy Mount & Blade 1.011 `anim_human 10600..10815` entries on
       `ride_1`, `ride_2`, `ride_3`, `ride_4`, and `unused_human_anim_44` with verified
       Native Warband `anim_human_02` (`CommonRes/ani_human_mounted.brf`) frame ranges:
       * `ride_1`: `1.000000 anim_human_02 0 31 268435456` (`arf_cyclic`)
       * `ride_2`: `0.800000 anim_human_02 50 69 268435456` (`arf_cyclic`)
       * `ride_3`: `0.600000 anim_human_02 100 116 268435456` (`arf_cyclic`)
       * `ride_4`: `0.500000 anim_human_02 150 165 268435489` (`arf_cyclic|arf_blend_in_32`)
     - Fixes both the stiff/frozen full-gallop bug (`ride_4`) from base Sayazn 3.0 and the
       broken `ride_1..3` poses for both male and female riders.

  2. Remaining Battle Microstutter Optimizations (`mod/mission_templates.txt`, `mod/scripts.txt`):
     - `mod/mission_templates.txt`:
       * Throttled PBOD/AI `script_field_tactics` triggers (`lead_charge:T68`, `village_raid:T65`,
         `quick_battle_battle:T67`) from `1.0s` -> `1.5s` (cuts the heaviest 1Hz battle trigger
         by 33% while preserving responsive tactics).
       * Throttled musket close-quarters morale trigger (`T41` across 10 battle MTs) from `1.0s`
         -> `1.5s` and hoisted `(store_mission_timer_a, :l1)` outside the `try_for_agents` loop.
       * Throttled all 24 `script_update_order_panel_statistics_and_map` triggers (`0.1s` -> `0.25s`,
         cutting tactical Backspace map CPU usage by 60%).
     - `mod/scripts.txt`:
       * `script_form_infantry`: collapsed the 3 full `try_for_agents` sweeps in the shield-wall
         branch (`eq :l3, 3`) into 1 single pass cached in `trp_temp_array_a`/`b`.
       * `script_get_first_formation_member`: guarded fallback passes 2 and 3 in the `eq :l2, 3`
         branch with `(eq, :l4, -1)` so finding a shieldbearer on pass 1 skips 2 full agent sweeps.
       * `script_effects_musket` & `script_effects_arquebus`: trimmed per-shot particle burst counts
         (`6/5/5` -> `4/3/3`) to cut DX9 alpha-overdraw spikes during massed musket volleys by ~38%.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
HEADER_OPS = ROOT / "tools" / "header_operations.py"

sys.path.insert(0, str(ROOT / "tools"))
import warband as wb


def _read_lines_crlf(path: Path) -> tuple[list[str], str]:
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8", errors="replace").splitlines(), eol


def _write_lines_crlf(path: Path, lines: list[str], eol: str) -> None:
    path.write_bytes((eol.join(lines) + eol).encode("utf-8"))


def _stmt_list(m: wb.WarbandModule, specs: list[tuple]) -> list[wb.Statement]:
    return [m.stmt(op, *args) for op, *args in specs]


def _blocks_equal(a: list[wb.Statement], b: list[wb.Statement]) -> bool:
    if len(a) != len(b):
        return False
    return all(x.raw_op == y.raw_op and x.args == y.args for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# 1. actions.txt: restore true Native Warband anim_human_02 riding animations
# ---------------------------------------------------------------------------

def patch_actions() -> int:
    p = MOD_DIR / "actions.txt"
    lines, eol = _read_lines_crlf(p)
    replacements = {
        # Match both Phase-9 `anim_human 10xxx` and raw Sayazn `new_ride_*` so Phase 15 works standalone too
        "  1.000000 anim_human 10600 10631 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  1.000000 anim_human_02 0 31 268435456 0 0.000000 0.000000 0.000000 0.000000 ",
        "  1.000000 new_ride_1 0 31 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  1.000000 anim_human_02 0 31 268435456 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.800000 anim_human 10650 10669 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.800000 anim_human_02 50 69 268435456 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.800000 new_ride_2 0 19 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.800000 anim_human_02 50 69 268435456 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.600000 anim_human 10700 10716 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.600000 anim_human_02 100 116 268435456 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.600000 new_ride_3 0 16 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.600000 anim_human_02 100 116 268435456 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.500000 anim_human 10800 10815 268435489 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.500000 anim_human_02 150 165 268435489 0 0.000000 0.000000 0.000000 0.000000 ",
    }
    fixed = 0
    for i, ln in enumerate(lines):
        if ln in replacements:
            lines[i] = replacements[ln]
            fixed += 1
    if fixed:
        _write_lines_crlf(p, lines, eol)
        print(f"  [actions.txt] Restored Native Warband anim_human_02 riding animations on {fixed} entries (ride_1..4 & unused_human_anim_44)")
    return fixed


# ---------------------------------------------------------------------------
# 2. mission_templates.txt: battle trigger throttling & timer hoist
# ---------------------------------------------------------------------------

def patch_mission_templates(m: wb.WarbandModule) -> int:
    mts = m.parse_mission_templates()
    changes = 0

    op_call = m.op_ids["call_script"]
    op_tfa = m.op_ids["try_for_agents"]
    op_timer = m.op_ids["store_mission_timer_a"]

    sid_ft = m.sym("script_field_tactics")
    sid_op = m.sym("script_update_order_panel_statistics_and_map")
    trp_sq = m.sym("trp_jacobhinds_form_musket_square_size")

    ft_count = 0
    op_count = 0
    t41_count = 0

    for mt in mts:
        for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
            # 2A. Throttle field_tactics (T68 / T65 / T67) 1.0s -> 1.5s
            if (
                abs(ci - 1.0) < 1e-6
                and any((st.raw_op & 0xFFFF) == op_call and st.args and st.args[0] == sid_ft for st in conseqs)
            ):
                mt["triggers"][ti] = (1.5, di, ri, conds, conseqs)
                ft_count += 1
                changes += 1
                continue

            # 2B. Throttle update_order_panel_statistics_and_map 0.1s -> 0.25s
            if (
                abs(ci - 0.1) < 1e-6
                and any((st.raw_op & 0xFFFF) == op_call and st.args and st.args[0] == sid_op for st in conseqs)
            ):
                mt["triggers"][ti] = (0.25, di, ri, conds, conseqs)
                op_count += 1
                changes += 1
                continue

            # 2C. Throttle musket close-quarters morale trigger (T41) 1.0s -> 1.5s & hoist store_mission_timer_a
            if (
                abs(ci - 1.0) < 1e-6
                and len(conseqs) == 60
                and any(trp_sq in st.args for st in conseqs)
                and (conseqs[1].raw_op & 0xFFFF) == op_tfa
                and (conseqs[2].raw_op & 0xFFFF) == op_timer
            ):
                # Swap conseqs[1] (try_for_agents) and conseqs[2] (store_mission_timer_a)
                new_conseqs = [conseqs[0], conseqs[2], conseqs[1]] + list(conseqs[3:])
                mt["triggers"][ti] = (1.5, di, ri, conds, new_conseqs)
                t41_count += 1
                changes += 1

    if ft_count:
        print(f"  [mission_templates.txt] Throttled {ft_count} field_tactics triggers (1.0s -> 1.5s)")
    if op_count:
        print(f"  [mission_templates.txt] Throttled {op_count} tactical order-panel map triggers (0.1s -> 0.25s)")
    if t41_count:
        print(f"  [mission_templates.txt] Throttled & hoisted timer in {t41_count} musket-morale triggers (1.0s -> 1.5s)")

    if changes:
        m.write_mission_templates(mts)
    return changes


# ---------------------------------------------------------------------------
# 3. scripts.txt: form_infantry 1-pass shieldwall, get_first_formation_member,
#                 and musket/arquebus volley particle overdraw trim
# ---------------------------------------------------------------------------

def patch_scripts(m: wb.WarbandModule) -> int:
    scripts = m.parse_scripts()
    by_name = {name: i for i, (name, _, _) in enumerate(scripts)}
    changes = 0

    def set_script(name: str, new_stmts: list[wb.Statement]) -> None:
        nonlocal changes
        idx = by_name[name]
        old_name, flag, old_stmts = scripts[idx]
        if not _blocks_equal(old_stmts, new_stmts):
            scripts[idx] = (old_name, flag, new_stmts)
            changes += 1
            print(f"  [scripts.txt] Updated script_{name} ({len(old_stmts)} -> {len(new_stmts)} ops)")

    # 3A. script_form_infantry: collapse 3 full try_for_agents sweeps in shield-wall (eq :l3, 3) into 1 pass
    orig_fi = scripts[by_name["form_infantry"]][2]
    op_eq = m.op_ids["eq"]
    op_tfa = m.op_ids["try_for_agents"]
    # Find (eq, :l3, 3) anchor
    l3_var = m.stmt("eq", ":l3", 3).args[0]
    sw_idx = next(
        (idx for idx, st in enumerate(orig_fi)
         if (st.raw_op & 0xFFFF) == op_eq and len(st.args) == 2 and st.args[0] == l3_var and st.args[1] == 3),
        None,
    )
    if sw_idx is not None:
        # Count try_for_agents in the shield-wall tail (sw_idx .. len-2)
        sw_tfa = sum(1 for st in orig_fi[sw_idx:-2] if (st.raw_op & 0xFFFF) == op_tfa)
        if sw_tfa == 3:
            # Keep sw_idx..sw_idx+3: (eq :l3, 3), (store_div :l16, :l7, 3), (val_add :l16, 1), (assign :l11, 1)
            # Final 2 ops of script_form_infantry are (try_end), (assign, reg0, :l8)
            assert (orig_fi[-2].raw_op & 0xFFFF) == m.op_ids["try_end"]
            assert (orig_fi[-1].raw_op & 0xFFFF) == m.op_ids["assign"]
            fast_sw = _stmt_list(m, [
                ("assign", ":l22", 0),
                ("try_for_agents", ":l12"),
                ("call_script", "script_cf_valid_formation_member", ":l0", 0, ":l1", ":l12"),
                ("assign", ":l21", 0),
                ("agent_get_wielded_item", ":l20", ":l12", 1),
                ("try_begin",),
                ("gt", ":l20", -1),
                ("item_get_type", ":l21", ":l20"),
                ("try_end",),
                ("try_begin",),
                ("eq", ":l21", 7),
                ("assign", ":l19", 0),
                ("else_try",),
                ("assign", ":l21", 0),
                ("agent_get_wielded_item", ":l20", ":l12", 0),
                ("try_begin",),
                ("gt", ":l20", -1),
                ("item_get_type", ":l21", ":l20"),
                ("try_end",),
                ("try_begin",),
                ("eq", ":l21", 4),
                ("assign", ":l19", 2),
                ("else_try",),
                ("assign", ":l19", 1),
                ("try_end",),
                ("try_end",),
                ("troop_set_slot", "trp_temp_array_a", ":l22", ":l12"),
                ("troop_set_slot", "trp_temp_array_b", ":l22", ":l19"),
                ("val_add", ":l22", 1),
                ("try_end",),
                ("try_for_range", ":l19", 0, 3),
                ("try_for_range", ":l23", 0, ":l22"),
                ("troop_slot_eq", "trp_temp_array_b", ":l23", ":l19"),
                ("troop_get_slot", ":l12", "trp_temp_array_a", ":l23"),
                ("agent_set_scripted_destination", ":l12", 1, 1),
                ("try_begin",),
                ("eq", ":l9", 1),
                ("position_move_x", 1, ":l6", 0),
                ("else_try",),
                ("position_move_x", 1, ":l5", 0),
                ("try_end",),
                ("val_add", ":l11", 1),
                ("gt", ":l11", ":l16"),
                ("position_move_y", 1, ":l6", 0),
                ("try_begin",),
                ("neq", ":l9", 1),
                ("assign", ":l9", 1),
                ("position_move_x", 1, ":l6", 0),
                ("else_try",),
                ("assign", ":l9", 0),
                ("position_move_x", 1, ":l5", 0),
                ("try_end",),
                ("assign", ":l11", 1),
                ("try_end",),
                ("try_end",),
            ])
            new_fi = list(orig_fi[: sw_idx + 4]) + fast_sw + list(orig_fi[-2:])
            set_script("form_infantry", new_fi)

    # 3B. script_get_first_formation_member: guard passes 2 & 3 on (eq, :l4, -1)
    set_script("get_first_formation_member", _stmt_list(m, [
        ("store_script_param", ":l0", 1),
        ("store_script_param", ":l1", 2),
        ("store_script_param", ":l2", 3),
        ("team_get_leader", ":l3", ":l0"),
        ("assign", ":l4", -1),
        ("try_begin",),
        ("eq", ":l2", 5),
        ("try_for_agents", ":l5"),
        ("eq", ":l4", -1),
        ("call_script", "script_cf_valid_formation_member", ":l0", ":l1", ":l3", ":l5"),
        ("assign", ":l4", ":l5"),
        ("try_end",),
        ("else_try",),
        ("eq", ":l2", 3),
        ("try_for_agents", ":l5"),
        ("eq", ":l4", -1),
        ("call_script", "script_cf_valid_formation_member", ":l0", ":l1", ":l3", ":l5"),
        ("agent_get_wielded_item", ":l6", ":l5", 1),
        ("gt", ":l6", -1),
        ("item_get_type", ":l7", ":l6"),
        ("eq", ":l7", 7),
        ("assign", ":l4", ":l5"),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l4", -1),
        ("try_for_agents", ":l5"),
        ("eq", ":l4", -1),
        ("call_script", "script_cf_valid_formation_member", ":l0", ":l1", ":l3", ":l5"),
        ("assign", ":l7", 0),
        ("agent_get_wielded_item", ":l6", ":l5", 0),
        ("try_begin",),
        ("gt", ":l6", -1),
        ("item_get_type", ":l7", ":l6"),
        ("try_end",),
        ("neq", ":l7", 4),
        ("assign", ":l4", ":l5"),
        ("try_end",),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l4", -1),
        ("try_for_agents", ":l5"),
        ("eq", ":l4", -1),
        ("call_script", "script_cf_valid_formation_member", ":l0", ":l1", ":l3", ":l5"),
        ("assign", ":l4", ":l5"),
        ("try_end",),
        ("try_end",),
        ("else_try",),
        ("assign", ":l8", 0),
        ("try_for_agents", ":l5"),
        ("call_script", "script_cf_valid_formation_member", ":l0", ":l1", ":l3", ":l5"),
        ("agent_get_troop_id", ":l9", ":l5"),
        ("store_character_level", ":l10", ":l9"),
        ("gt", ":l10", ":l8"),
        ("assign", ":l8", ":l10"),
        ("assign", ":l4", ":l5"),
        ("try_end",),
        ("try_end",),
        ("assign", "reg0", ":l4"),
    ]))

    # 3C. script_effects_musket & script_effects_arquebus: trim volley particle overdraw (6/5/5 -> 4/3/3)
    op_burst = m.op_ids["particle_system_burst"]
    ps_smoke = m.sym("psys_pistol_smoke")
    ps_flare = m.sym("psys_pistol_flare")
    ps_large = m.sym("psys_pistol_smoke_large")
    trim_map = {ps_smoke: 4, ps_flare: 3, ps_large: 3}
    for sname in ("effects_musket", "effects_arquebus"):
        orig_ef = scripts[by_name[sname]][2]
        new_ef = []
        for st in orig_ef:
            if (st.raw_op & 0xFFFF) == op_burst and len(st.args) == 3 and st.args[0] in trim_map:
                new_ef.append(wb.Statement(st.raw_op, [st.args[0], st.args[1], trim_map[st.args[0]]]))
            else:
                new_ef.append(st)
        set_script(sname, new_ef)

    if changes:
        m.write_scripts(scripts)
    return changes


def main() -> int:
    print("=== Applying Phase 15 (Native Horse Riding Animations & Remaining Battle Performance) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_actions()
    total += patch_mission_templates(m)
    total += patch_scripts(m)
    print(f"=== Phase 15 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
