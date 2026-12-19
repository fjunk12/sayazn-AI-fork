#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 13 Patcher (Playtest Round 5 — Unarmored Body Clipping, Looter Dialog Error & Skin Fallback).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Unarmored Male Body Clipping Through Shirt (`mod/module.ini`):
     - Removed `load_resource = body_meshes` before `load_mod_resource = body_meshes`.
     - Sayazn's `body_meshes.brf` splits `man_body` into a multimesh (`man_body` skin +
       `man_body.1` light-blue shirt & trousers), whereas Native `CommonRes/body_meshes.brf`
       only has a wider single bare `man_body` mesh. Loading Native `body_meshes` first caused
       Warband to render Native's muscular `man_body` combined with Sayazn's narrower `man_body.1`
       shirt, making bare shoulder blades poke through unarmored characters' backs (and emitted
       40 `attempt to reregister mesh` warnings in `rgl_log.txt`).
     - Female proportions and armor clipping remain fixed via Phase 9's `mod/skins.txt`
       (`skf_use_morph_key_10 -> 0` on `woman`, `fallback_woman`, and `shastavi_woman`).

  2. `dlga_looter_leader_1:looter_leader_2` Invalid Troop ID Script Error (`mod/conversation.txt`):
     - Fixed `SCRIPT ERROR ON OPCODE 2322: Invalid Troop ID: 6474864; LINE NO: 20: At dialog
       condition: dlga_looter_leader_1:looter_leader_2.`
     - `DLG#295` mapped `$g_starting_town`'s faction to a merchant troop only for `fac_kingdom_1..6`
       with no `else_try` fallback, leaving `:l1` uninitialized whenever `$g_starting_town` belonged
       to any of Sayazn's additional kingdoms (`fac_kingdom_3a`, `4a`, `4b`, `4c`, `7`, `8`, etc.).
     - Replaced `(else_try) (eq, :l0, fac_kingdom_6)` with an unconditional `(else_try)` fallback
       (matching `script_prepare_town_to_fight`, `menu_town:mno_town_tavern`, and `menu_start_phase_4`).

  3. Missing Male Face Indices in Sleeveless Armor Skin Helper (`mod/scripts.txt`):
     - `script_cf_item_add_skin` omitted male face texture indices `16` (`manface_black2`), `17`
       (`manface_black3`), and `18` (`manface_white1`), and had an unreachable duplicate `(eq, :l5, 5)`
       in its final branch — leaving `s2` empty for those faces and causing invisible arms/legs on
       sleeveless/short-sleeved gear.
     - Added `16` and `17` to the `man body colour 2` branch (matching `15: manface_black1`) and
       replaced the dead `(eq, :l5, 5)` branch with an unconditional `(else_try)` fallback to
       `"man body colour 1"` (covering `18: manface_white1` and any other face index).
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
# 1. module.ini: remove conflicting Native `load_resource = body_meshes`
# ---------------------------------------------------------------------------

def patch_module_ini() -> int:
    p = MOD_DIR / "module.ini"
    lines, eol = _read_lines_crlf(p)
    new_lines = [ln for ln in lines if ln.strip() != "load_resource = body_meshes"]
    if len(new_lines) != len(lines):
        _write_lines_crlf(p, new_lines, eol)
        print("  [module.ini] Removed conflicting Native `load_resource = body_meshes` (fixes unarmored man_body clipping)")
        return 1
    return 0


# ---------------------------------------------------------------------------
# 2. conversation.txt: DLG#295 unconditional merchant fallback
# ---------------------------------------------------------------------------

def patch_dialogs(m: wb.WarbandModule) -> int:
    dlgs = m.parse_dialogs()
    d295 = dlgs[295]
    assert d295["id"] == "dlga_looter_leader_1:looter_leader_2", f"Unexpected DLG#295: {d295['id']}"

    new_conds = _stmt_list(m, [
        ("store_faction_of_party", ":l0", "$g_starting_town"),
        ("try_begin",),
        ("eq", ":l0", "fac_kingdom_1"),
        ("assign", ":l1", "trp_swadian_merchant"),
        ("else_try",),
        ("eq", ":l0", "fac_kingdom_2"),
        ("assign", ":l1", "trp_vaegir_merchant"),
        ("else_try",),
        ("eq", ":l0", "fac_kingdom_3"),
        ("assign", ":l1", "trp_khergit_merchant"),
        ("else_try",),
        ("eq", ":l0", "fac_kingdom_4"),
        ("assign", ":l1", "trp_nord_merchant"),
        ("else_try",),
        ("eq", ":l0", "fac_kingdom_5"),
        ("assign", ":l1", "trp_rhodok_merchant"),
        ("else_try",),
        ("assign", ":l1", "trp_sarranid_merchant"),
        ("try_end",),
        ("str_store_troop_name", 9, ":l1"),
    ])
    if not _blocks_equal(d295["conds"], new_conds):
        d295["conds"] = new_conds
        m.write_dialogs(dlgs)
        print("  [conversation.txt] Added unconditional merchant fallback to DLG#295 (dlga_looter_leader_1:looter_leader_2)")
        return 1
    return 0


# ---------------------------------------------------------------------------
# 3. scripts.txt: script_cf_item_add_skin cover male face indices 16, 17, 18+
# ---------------------------------------------------------------------------

def patch_scripts(m: wb.WarbandModule) -> int:
    scripts = m.parse_scripts()
    by_name = {name: i for i, (name, _, _) in enumerate(scripts)}
    idx = by_name["cf_item_add_skin"]
    sname, flag, orig = scripts[idx]

    # Locate the male (eq, :l2, 0) block (L20..L51 in original)
    op_eq = m.op_ids["eq"]
    op_try_end = m.op_ids["try_end"]
    op_else = m.op_ids["else_try"]
    l5_var = m.stmt("eq", ":l5", 0).args[0]

    # Check if already patched: look for (eq, :l5, 17) inside L20..L60
    already = any((st.raw_op & 0xFFFF) == op_eq and len(st.args) == 2 and st.args[0] == l5_var and st.args[1] == 17 for st in orig[20:60])
    if already:
        return 0

    # Verify anchors: orig[20] is (eq, :l2, 0), orig[21] is (try_begin), orig[51] is (try_end)
    assert (orig[20].raw_op & 0xFFFF) == op_eq and orig[20].args[1] == 0
    assert (orig[51].raw_op & 0xFFFF) == op_try_end
    assert (orig[52].raw_op & 0xFFFF) == op_else

    new_male_block = _stmt_list(m, [
        ("try_begin",),
        ("this_or_next|eq", ":l5", 0),
        ("this_or_next|eq", ":l5", 1),
        ("this_or_next|eq", ":l5", 2),
        ("this_or_next|eq", ":l5", 3),
        ("this_or_next|eq", ":l5", 4),
        ("this_or_next|eq", ":l5", 5),
        ("this_or_next|eq", ":l5", 8),
        ("eq", ":l5", 9),
        ("str_store_string", 2, "qstr_man_body_colour_1"),
        ("else_try",),
        ("this_or_next|eq", ":l5", 6),
        ("this_or_next|eq", ":l5", 10),
        ("this_or_next|eq", ":l5", 11),
        ("this_or_next|eq", ":l5", 12),
        ("this_or_next|eq", ":l5", 13),
        ("this_or_next|eq", ":l5", 14),
        ("this_or_next|eq", ":l5", 15),
        ("this_or_next|eq", ":l5", 16),
        ("eq", ":l5", 17),
        ("str_store_string", 2, "qstr_man_body_colour_2"),
        ("else_try",),
        ("eq", ":l5", 7),
        ("str_store_string", 2, "qstr_man_body_colour_3"),
        ("else_try",),
        ("this_or_next|eq", ":l5", 19),
        ("this_or_next|eq", ":l5", 20),
        ("eq", ":l5", 21),
        ("str_store_string", 2, "qstr_man_body_colour_4"),
        ("else_try",),
        ("str_store_string", 2, "qstr_man_body_colour_1"),
        ("try_end",),
    ])
    new_stmts = list(orig[:21]) + new_male_block + list(orig[52:])
    if not _blocks_equal(orig, new_stmts):
        scripts[idx] = (sname, flag, new_stmts)
        m.write_scripts(scripts)
        print(f"  [scripts.txt] Fixed script_cf_item_add_skin male face coverage 16/17/18+ ({len(orig)} -> {len(new_stmts)} ops)")
        return 1
    return 0


def main() -> int:
    print("=== Applying Phase 13 (Unarmored Body Clipping, Looter Dialog Error & Skin Fallback) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_module_ini()
    total += patch_dialogs(m)
    total += patch_scripts(m)
    print(f"=== Phase 13 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
