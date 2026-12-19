#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 14 Patcher (Under-Statted Troop Normalization & Troop Note Equipment Grid).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Blank `Equipments:` Grid in `prsnt_troop_note` (`mod/presentations.txt`):
     - `prsnt_faction_troop_tree:T1` sets `$temp` to the clicked troop and launches
       `prsnt_troop_note` without populating `trp_temp_array_a`'s inventory, causing the
       24x4 `Equipments:` grid on the left of the troop detail screen to always render empty.
     - Rewrote `prsnt_troop_note:T0` setup to scan `$temp`'s actual inventory (`0..capacity`),
       deduplicate carried items (`> 0`), and store them in `trp_temp_array_a` slots `200..295`
       (independent of inventory-management capacity), and updated both `prsnt_troop_note:T0`
       item rendering and `prsnt_troop_note:T1` hover tooltips (`show_item_details`) to read
       from slots `200..295`.

  2. Under-Statted Regular Combat Troop Normalization (`mod/troops.txt`):
     - Raises strictly-below-floor combat skills (`Ironflesh`, `Power Strike`, `Athletics`,
       `Riding`, `Shield`, `Power Draw`, `Power Throw`, `Horse Archery`) and carried-weapon
       proficiencies (`1H`, `2H`, `Polearm`, `Archery`, `Crossbows`, `Throwing`, `Firearms`)
       on regular faction & mercenary combat troops (`level >= 12`, excluding heroes,
       multiplayer troops, guards, messengers, merchants, walkers, custom regiments, and
       musicians/standard bearers).
     - Fixes copy-paste/template oversights such as `Kasthind Lancer` (L24: `PS 0, IF 0, wp 100`),
       `Citizen Guisarmer` (L15: `PS 0, IF 0, wp 100`), Zeldansir L25 elites (`PS 0, IF 1`),
       Gashajin/Qormat cavalry (`PS 0, IF 0`), Qara-Shajan L30 elites (`PS 0, IF 0`),
       Qara-Kethem troops (`IF 0`), `Sayaznid`/`Provincial Heavy Infantry` (L24: `PS 0`),
       and Revolutionary `New Model` L25–L40 troops (`PS 0, IF 0, wp 50–100`).
     - Strictly monotonic (`max(existing, floor)`): never nerfs any existing troop stat and
       respects each troop's actual equipped weapons, shield, and mount (`tf_mounted` /
       `tf_guarantee_horse` / carried horse item).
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
# 1. presentations.txt: fix blank Equipments grid in prsnt_troop_note
# ---------------------------------------------------------------------------

def patch_presentations(m: wb.WarbandModule) -> int:
    prsnts = m.parse_presentations()
    tn = next(p for p in prsnts if p["id"] == "prsnt_troop_note")
    changes = 0

    ev0, t0 = tn["triggers"][0]
    ev1, t1 = tn["triggers"][1]

    # Check if already patched (looks for slot offset 200 in T0)
    already_t0 = any(200 in st.args for st in t0[:30])
    if not already_t0:
        # Verify anchors in original T0 (118 ops):
        # 0..1: presentation_set_duration, set_fixed_point_multiplier
        # 2..7: broken trp_temp_array_a 0..10 loop -> replace with $temp inventory scan into slots 200..295
        # 8..92: UI setup + grid overlays
        # 93: (troop_get_inventory_slot, :l9, trp_temp_array_a, :l6) -> read slot (:l6 + 190)
        # 94..117: item mesh creation & label
        assert (t0[2].raw_op & 0xFFFF) == m.op_ids["try_for_range"]
        assert (t0[8].raw_op & 0xFFFF) == m.op_ids["create_game_button_overlay"]
        assert (t0[93].raw_op & 0xFFFF) == m.op_ids["troop_get_inventory_slot"]

        # Free locals in T0: max used is :l11 -> use :l12, :l13, :l14, :l15
        load_items_block = _stmt_list(m, [
            ("try_for_range", ":l0", 200, 296),
            ("troop_set_slot", "trp_temp_array_a", ":l0", -1),
            ("try_end",),
            ("troop_get_inventory_capacity", ":l12", "$temp"),
            ("assign", ":l13", 0),
            ("try_for_range", ":l0", 0, ":l12"),
            ("lt", ":l13", 96),
            ("troop_get_inventory_slot", ":l1", "$temp", ":l0"),
            ("gt", ":l1", 0),
            # Deduplicate items in troop equipment pool
            ("assign", ":l14", 0),
            ("store_add", ":l15", 200, ":l13"),
            ("try_for_range", ":l2", 200, ":l15"),
            ("eq", ":l14", 0),
            ("troop_slot_eq", "trp_temp_array_a", ":l2", ":l1"),
            ("assign", ":l14", 1),
            ("try_end",),
            ("eq", ":l14", 0),
            ("troop_set_slot", "trp_temp_array_a", ":l15", ":l1"),
            ("val_add", ":l13", 1),
            ("try_end",),
        ])
        read_slot_block = _stmt_list(m, [
            ("store_add", ":l12", ":l6", 190),
            ("troop_get_slot", ":l9", "trp_temp_array_a", ":l12"),
        ])
        new_t0 = list(t0[:2]) + load_items_block + list(t0[8:93]) + read_slot_block + list(t0[94:])
        tn["triggers"][0] = (ev0, new_t0)
        changes += 1
        print(f"  [presentations.txt] Patched prsnt_troop_note:T0 ({len(t0)} -> {len(new_t0)} ops)")

    already_t1 = any(190 in st.args for st in t1)
    if not already_t1:
        # Original T1 line 6: (troop_get_inventory_slot, :l3, trp_temp_array_a, :l2)
        assert (t1[6].raw_op & 0xFFFF) == m.op_ids["troop_get_inventory_slot"]
        new_t1 = (
            list(t1[:6])
            + _stmt_list(m, [
                ("store_add", ":l5", ":l2", 190),
                ("troop_get_slot", ":l3", "trp_temp_array_a", ":l5"),
            ])
            + list(t1[7:])
        )
        tn["triggers"][1] = (ev1, new_t1)
        changes += 1
        print(f"  [presentations.txt] Patched prsnt_troop_note:T1 ({len(t1)} -> {len(new_t1)} ops)")

    if changes:
        m.write_presentations(prsnts)
    return changes


# ---------------------------------------------------------------------------
# 2. troops.txt: level- & role-scaled stat/proficiency floor normalization
# ---------------------------------------------------------------------------

TF_HERO = 0x00000010
TF_MOUNTED = 0x00000400
TF_GUARANTEE_HORSE = 0x01000000

EXCLUDE_SUBSTRS = (
    "multiplayer",
    "messenger",
    "prison_guard",
    "castle_guard",
    "merchant",
    "walker",
    "arena",
    "deserter",
    "pretender",
    "lord",
    "lady",
    "custom_troop",
    "bannerman",
    "drummer",
    "trumpeteer",
    "piper",
    "fifer",
    "musician",
)

# Warband skill indices inside the 6 x 32-bit skill words (4 bits per skill)
SKL_HORSE_ARCHERY = 23
SKL_RIDING = 24
SKL_ATHLETICS = 25
SKL_SHIELD = 26
SKL_POWER_DRAW = 33
SKL_POWER_THROW = 34
SKL_POWER_STRIKE = 35
SKL_IRONFLESH = 36


def _get_skill(words: list[int], idx: int) -> int:
    return (words[idx // 8] >> ((idx % 8) * 4)) & 0xF


def _set_skill(words: list[int], idx: int, val: int) -> None:
    val = max(0, min(15, val))
    w = idx // 8
    shift = (idx % 8) * 4
    words[w] = (words[w] & ~(0xF << shift)) | (val << shift)


def _load_item_types() -> dict[int, int]:
    item_types: dict[int, int] = {}
    idx = 0
    for ln in (MOD_DIR / "item_kinds1.txt").read_text(errors="replace").splitlines()[2:]:
        s = ln.strip()
        if s.startswith("itm_"):
            toks = s.split()
            nm = int(toks[3])
            props = int(toks[4 + 2 * nm])
            item_types[idx] = props & 0xFF
            idx += 1
    return item_types


def patch_troops() -> int:
    item_types = _load_item_types()
    path = MOD_DIR / "troops.txt"
    lines, eol = _read_lines_crlf(path)

    # First pass: detect mercenary factions dynamically (same as audit)
    merc_facs: set[int] = set()
    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("trp_"):
            toks = s.split()
            tid, fac = toks[0], int(toks[7])
            if "mercenary" in tid or "hired" in tid:
                merc_facs.add(fac)
            i += 6
        else:
            i += 1
    target_facs = set(range(25, 40)) | merc_facs

    troops_updated = 0
    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if not s.startswith("trp_"):
            i += 1
            continue

        toks = s.split()
        tid = toks[0]
        flags = int(toks[4])
        fac = int(toks[7])

        # Skip heroes, non-combat/excluded templates, and low-tier (<12) troops
        attr_toks = lines[i + 2].strip().split()
        lvl = int(attr_toks[4])
        if (
            (flags & TF_HERO)
            or fac not in target_facs
            or lvl < 12
            or any(sub in tid for sub in EXCLUDE_SUBSTRS)
        ):
            i += 6
            continue

        items_toks = lines[i + 1].strip().split()
        items = [int(items_toks[k]) for k in range(0, len(items_toks), 2) if int(items_toks[k]) >= 0]
        itypes = {item_types.get(x, -1) for x in items}

        # Weapon types: 1=horse, 2=1h, 3=2h, 4=polearm, 7=shield, 8=bow, 9=xbow(musket/rifle),
        # 10=thrown, 16=pistol, 17=musket
        has_melee = bool(itypes & {2, 3, 4})
        has_bow = 8 in itypes
        has_xbow = 9 in itypes
        has_gun = bool(itypes & {16, 17})
        has_throw = 10 in itypes
        has_shield = 7 in itypes
        if not (has_melee or has_bow or has_xbow or has_gun or has_throw):
            i += 6
            continue

        mounted = bool(flags & (TF_MOUNTED | TF_GUARANTEE_HORSE)) or (1 in itypes)
        is_ranged = has_bow or has_xbow or has_gun
        # Ranged foot troops (musketeers, archers, riflemen) get modest melee floors and strong ranged floors;
        # melee infantry & cavalry get full melee/ironflesh floors.
        ranged_foot = is_ranged and not mounted

        # --- Skill floors (strictly monotonic max) ---
        if lvl >= 30:
            fl_if = 2 if ranged_foot else 4
            fl_ps = 2 if ranged_foot else 5
            fl_wp_main = 200
        elif lvl >= 24:
            fl_if = 2 if ranged_foot else 3
            fl_ps = 2 if ranged_foot else 4
            fl_wp_main = 170
        elif lvl >= 18:
            fl_if = 1 if ranged_foot else 2
            fl_ps = 1 if ranged_foot else 3
            fl_wp_main = 140
        elif lvl >= 14:
            fl_if = 1
            fl_ps = 1 if ranged_foot else 2
            fl_wp_main = 120
        else:  # lvl 12..13
            fl_if = 0
            fl_ps = 0 if ranged_foot else 1
            fl_wp_main = 100

        fl_at = 0
        fl_rd = 0
        if mounted:
            fl_rd = 5 if lvl >= 24 else (4 if lvl >= 18 else 3)
        else:
            fl_at = 3 if lvl >= 24 else (2 if lvl >= 18 else (2 if lvl >= 14 else 1))
            if not ranged_foot and lvl >= 24:
                fl_at = 4

        fl_sh = (3 if lvl >= 24 else (2 if lvl >= 16 else 1)) if has_shield else 0
        fl_pd = (5 if lvl >= 24 else (4 if lvl >= 18 else (3 if lvl >= 14 else 2))) if has_bow else 0
        fl_pt = (4 if lvl >= 24 else (3 if lvl >= 18 else 2)) if has_throw else 0
        fl_ha = (4 if lvl >= 24 else (3 if lvl >= 18 else 2)) if (mounted and (has_bow or has_throw or has_gun)) else 0

        # Apply skill floors
        sk_words = [int(x) for x in lines[i + 4].strip().split()]
        old_sk = list(sk_words)
        for sk_idx, floor in (
            (SKL_IRONFLESH, fl_if),
            (SKL_POWER_STRIKE, fl_ps),
            (SKL_ATHLETICS, fl_at),
            (SKL_RIDING, fl_rd),
            (SKL_SHIELD, fl_sh),
            (SKL_POWER_DRAW, fl_pd),
            (SKL_POWER_THROW, fl_pt),
            (SKL_HORSE_ARCHERY, fl_ha),
        ):
            if floor > _get_skill(sk_words, sk_idx):
                _set_skill(sk_words, sk_idx, floor)

        # Apply weapon proficiency floors ONLY for weapons this troop actually carries
        wp = [int(x) for x in lines[i + 3].strip().split()]
        old_wp = list(wp)
        wp_backup_cap = 130 if lvl >= 24 else (115 if lvl >= 18 else 100)
        for itype, wi in (
            (2, 0),   # 1H
            (3, 1),   # 2H
            (4, 2),   # Polearm
            (8, 3),   # Archery
            (9, 4),   # Crossbows (Sayazn muskets/rifles)
            (10, 5),  # Throwing
            (16, 6),  # Pistol (Firearms)
            (17, 6),  # Musket (Firearms)
        ):
            if itype in itypes:
                is_primary_slot = (not ranged_foot) or (wi in (3, 4, 5, 6))
                target_wp = fl_wp_main if is_primary_slot else min(fl_wp_main, wp_backup_cap)
                if wp[wi] < target_wp:
                    wp[wi] = target_wp

        if sk_words != old_sk or wp != old_wp:
            # Preserve exact troops.txt formatting (leading space on wp line, trailing space on sk line)
            lines[i + 3] = " " + " ".join(str(x) for x in wp)
            lines[i + 4] = " ".join(str(x) for x in sk_words) + " "
            troops_updated += 1

        i += 6

    if troops_updated:
        _write_lines_crlf(path, lines, eol)
        print(f"  [troops.txt] Normalized under-statted skills/proficiencies on {troops_updated} regular combat troops")
    return troops_updated


def main() -> int:
    print("=== Applying Phase 14 (Under-Statted Troop Normalization & Troop Note Equipment Grid) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_presentations(m)
    total += patch_troops()
    print(f"=== Phase 14 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
