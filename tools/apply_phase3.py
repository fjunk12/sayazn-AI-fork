#!/usr/bin/env python3
"""
Phase 3 Bugfix & Polish Patcher for Sayazn 3.0 (Custom Regiments, Zero-Stat/Proficiency Troops,
Non-Retrievable Musket Bullets, and Native Leftover Strings).

Preserves every existing Warband symbol ID (100% save-game compatible). Safe to re-run (idempotent).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from warband import WarbandModule  # noqa: E402

ITP_NO_PICK_UP_FROM_GROUND = 0x0000002000000000  # header_items.py (1 << 37)

# Skill indices from mod/skills.txt (each 32-bit word stores 8 4-bit nibbles, LSB-first)
SKL = {
    "trade": 0,
    "leadership": 1,
    "prisoner_management": 2,
    "persuasion": 7,
    "engineer": 8,
    "first_aid": 9,
    "surgery": 10,
    "wound_treatment": 11,
    "inventory_management": 12,
    "spotting": 13,
    "pathfinding": 14,
    "tactics": 15,
    "tracking": 16,
    "trainer": 17,
    "looting": 22,
    "horse_archery": 23,
    "riding": 24,
    "athletics": 25,
    "shield": 26,
    "weapon_master": 27,
    "power_draw": 33,
    "power_throw": 34,
    "power_strike": 35,
    "ironflesh": 36,
}


def set_skill(words: list[int], skill_name: str, level: int) -> list[int]:
    idx = SKL[skill_name]
    w_i = idx // 8
    shift = (idx % 8) * 4
    out = list(words)
    out[w_i] = (out[w_i] & ~(0xF << shift)) | ((level & 0xF) << shift)
    return out


def encode_skills(skill_map: dict[str, int]) -> list[int]:
    words = [0, 0, 0, 0, 0, 0]
    for name, lvl in skill_map.items():
        words = set_skill(words, name, lvl)
    return words


def patch_troops(mod_dir: Path) -> list[str]:
    """
    Fix 3.1: Custom Regiments:
             - Set skl_inventory_management = 10 on all 7 trp_custom_troop_*_selection troops
               so boots, gloves, cartridges, arrows, and horses (items 43..64) appear in-game.
             - Populate Level-20 attributes, weapon proficiencies, and combat skills on all 7
               base trp_custom_troop_* troops.
    Fix 3.2: Zero-STR (18 troops) & Zero-Melee-Proficiency (27 combat troops) repair.
    """
    path = mod_dir / "troops.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()
    logs = []

    custom_selection_ids = {
        "trp_custom_troop_generic_1_selection",
        "trp_custom_troop_generic_cavalry_selection",
        "trp_custom_troop_generic_musket_selection",
        "trp_custom_troop_ishtar_1_selection",
        "trp_custom_troop_ishtar_ranged_selection",
        "trp_custom_troop_desert_1_selection",
        "trp_custom_troop_desert_cavalry_selection",
    }

    # Base custom troops (Level 20): (attr [str,agi,int,cha,lvl], prof [1h,2h,pole,arch,xbow,throw,fire], skills)
    custom_base_specs: dict[str, tuple[list[int], list[int], dict[str, int]]] = {
        "trp_custom_troop_generic_1": (
            [14, 12, 6, 6, 20],
            [150, 140, 150, 80, 120, 80, 0],
            {"ironflesh": 4, "power_strike": 4, "shield": 4, "athletics": 4, "weapon_master": 4},
        ),
        "trp_custom_troop_generic_cavalry": (
            [14, 14, 6, 6, 20],
            [150, 130, 150, 100, 140, 80, 0],
            {"ironflesh": 4, "power_strike": 4, "shield": 4, "riding": 5, "horse_archery": 4, "weapon_master": 4},
        ),
        "trp_custom_troop_generic_musket": (
            [12, 12, 6, 6, 20],
            [120, 100, 120, 100, 180, 80, 180],
            {"ironflesh": 3, "power_strike": 3, "athletics": 4, "shield": 2, "weapon_master": 4},
        ),
        "trp_custom_troop_ishtar_1": (
            [14, 12, 6, 6, 20],
            [150, 140, 150, 100, 100, 100, 0],
            {"ironflesh": 4, "power_strike": 4, "shield": 4, "athletics": 4, "power_throw": 3, "weapon_master": 4},
        ),
        "trp_custom_troop_ishtar_ranged": (
            [12, 14, 6, 6, 20],
            [120, 100, 120, 180, 160, 120, 0],
            {"ironflesh": 3, "power_strike": 3, "power_draw": 5, "athletics": 4, "weapon_master": 4},
        ),
        "trp_custom_troop_desert_1": (
            [14, 12, 6, 6, 20],
            [150, 130, 150, 100, 100, 120, 0],
            {"ironflesh": 4, "power_strike": 4, "shield": 4, "athletics": 4, "power_throw": 4, "weapon_master": 4},
        ),
        "trp_custom_troop_desert_cavalry": (
            [14, 14, 6, 6, 20],
            [150, 130, 150, 160, 120, 120, 0],
            {"ironflesh": 4, "power_strike": 4, "shield": 3, "riding": 5, "horse_archery": 5, "power_draw": 4, "weapon_master": 4},
        ),
    }

    zero_str_combat_ids = {
        "trp_vaegir_skirmisher",
        "trp_vaegir_archer",
        "trp_vaegir_heavy_infantry",
        "trp_nord_musketman_elite",
        "trp_nord_musket_raider",
        "trp_great_nord_javelin",
        "trp_great_nord_spearman",
        "trp_great_nord_spearwoman",
        "trp_great_nord_swordswoman",
        "trp_great_nord_female_archer",
        "trp_great_nord_axeman",
        "trp_great_nord_pikeman",
        "trp_great_nord_heavy_javelin",
        "trp_great_nord_cavalry",
        "trp_great_nord_horse_archer",
        "trp_great_nord_musketman",
        "trp_great_nord_longbow",
        "trp_sarranid_master_archer",
    }

    zero_melee_combat_ids = {
        "trp_mercenary_crossbowman",
        "trp_mercenary_generic_musketman",
        "trp_swadian_skirmisher",
        "trp_swadian_crossbowman",
        "trp_swadian_heavy_infantry",
        "trp_swadian_sharpshooter",
        "trp_swadian_special_yellow",
        "trp_swadian_special_gren_1",
        "trp_swadian_special_gren_2",
        "trp_swadian_special_axeman",
        "trp_swadian_special_rifle",
        "trp_swadian_special_dragoon",
        "trp_vaegir_skirmisher",
        "trp_vaegir_archer",
        "trp_vaegir_heavy_infantry",
        "trp_vaegir_marksman",
        "trp_nord_musketman_elite",
        "trp_nord_musket_raider",
        "trp_sarranid_skirmisher",
        "trp_sarranid_archer",
        "trp_khaldim_musketeer",
        "trp_nun_musketeer",
        "trp_nun_handgunner",
        "trp_nun_heavy_gunner",
        "trp_nun_lord",
        "trp_nun_high_lord",
        "trp_looter",
    }

    fixed_sel = 0
    fixed_base = 0
    fixed_str = 0
    fixed_melee = 0

    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if not s.startswith("trp_"):
            i += 1
            continue
        tid = s.split()[0]

        if tid in custom_selection_ids:
            skls = [int(x) for x in lines[i + 4].strip().split()]
            new_skls = set_skill(skls, "inventory_management", 10)
            new_line = " ".join(str(x) for x in new_skls) + " "
            if lines[i + 4] != new_line:
                lines[i + 4] = new_line
                fixed_sel += 1

        if tid in custom_base_specs:
            target_attr, target_prof, target_skl_map = custom_base_specs[tid]
            target_skls = encode_skills(target_skl_map)
            new_attr_line = "  " + " ".join(str(x) for x in target_attr)
            new_prof_line = " " + " ".join(str(x) for x in target_prof)
            new_skl_line = " ".join(str(x) for x in target_skls) + " "
            if lines[i + 2] != new_attr_line or lines[i + 3] != new_prof_line or lines[i + 4] != new_skl_line:
                lines[i + 2] = new_attr_line
                lines[i + 3] = new_prof_line
                lines[i + 4] = new_skl_line
                fixed_base += 1

        if tid in zero_str_combat_ids:
            attr = [int(x) for x in lines[i + 2].strip().split()]
            if attr[0] == 0:
                lvl = attr[4]
                if lvl < 16:
                    new_attr = [11, max(attr[1], 10), 5, 5, lvl]
                elif lvl < 22:
                    new_attr = [13, max(attr[1], 12), 6, 6, lvl]
                else:
                    new_attr = [15, max(attr[1], 14), 6, 6, lvl]
                lines[i + 2] = "  " + " ".join(str(x) for x in new_attr)
                fixed_str += 1

        if tid in zero_melee_combat_ids:
            attr = [int(x) for x in lines[i + 2].strip().split()]
            prof = [int(x) for x in lines[i + 3].strip().split()]
            if prof[0] == 0 and prof[1] == 0 and prof[2] == 0:
                lvl = attr[4]
                if tid in ("trp_nun_lord", "trp_nun_high_lord"):
                    m_profs = [180, 190, 190]
                elif tid == "trp_looter":
                    m_profs = [60, 50, 50]
                elif lvl < 16:
                    m_profs = [90, 75, 85]
                elif lvl < 22:
                    m_profs = [120, 100, 115]
                else:
                    m_profs = [150, 130, 150]
                prof[0], prof[1], prof[2] = m_profs
                lines[i + 3] = " " + " ".join(str(x) for x in prof)
                fixed_melee += 1

        i += 6

    if fixed_sel or fixed_base or fixed_str or fixed_melee:
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))

    logs.append(f"Fix 3.1a (Custom Regiment selection Inventory Management 2->10): patched {fixed_sel}/7")
    logs.append(f"Fix 3.1b (Custom Regiment base stats/profs/skills): patched {fixed_base}/7")
    logs.append(f"Fix 3.2a (Zero-STR combat troops): patched {fixed_str}/18")
    logs.append(f"Fix 3.2b (Zero-melee-proficiency combat troops): patched {fixed_melee}/27")
    return logs


def patch_bullets(mod_dir: Path) -> str:
    """Fix 3.3: Add itp_no_pick_up_from_ground to musket/cannon/rocket cartridges in item_kinds1.txt."""
    path = mod_dir / "item_kinds1.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()
    target_items = {
        "itm_cartridges",
        "itm_cartridge_scattershot",
        "itm_dummy_bullet",
        "itm_cartridges_large",
        "itm_sayazn_fire_bullets",
        "itm_lee_enfield_cartridge",
    }
    patched = 0
    found = 0
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("itm_"):
            continue
        toks = s.split()
        if toks[0] not in target_items:
            continue
        found += 1
        n_mesh = int(toks[3])
        flag_tok_idx = 4 + 2 * n_mesh
        old_flag = int(toks[flag_tok_idx])
        new_flag = old_flag | ITP_NO_PICK_UP_FROM_GROUND
        if new_flag != old_flag:
            old_str = f" {old_flag} "
            new_str = f" {new_flag} "
            assert old_str in line, f"Flag token {old_flag} not uniquely spaced in {toks[0]}"
            lines[idx] = line.replace(old_str, new_str, 1)
            patched += 1
    assert found == len(target_items), f"Expected {len(target_items)} bullet items, found {found}"
    if patched:
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
    return f"patched {patched}/{len(target_items)} cartridge items with itp_no_pick_up_from_ground"


def patch_native_strings(mod_dir: Path) -> list[str]:
    """Fix 3.4: Clean up unambiguous Native Warband faction & Calradia leftovers in text tables."""
    logs = []

    # 1. quick_strings.txt: Native faction display labels (preserve qstr_* IDs!)
    qpath = mod_dir / "quick_strings.txt"
    qraw = qpath.read_bytes().decode("utf-8", errors="replace")
    q_repls = [
        ("qstr_Swadians Swadians\r\n", "qstr_Swadians Sayaznids\r\n"),
        ("qstr_Vaegirs Vaegirs\r\n", "qstr_Vaegirs Provincials\r\n"),
        ("qstr_Khergits Khergits\r\n", "qstr_Khergits Gathans\r\n"),
        ("qstr_Nords Nords\r\n", "qstr_Nords Ishtaris\r\n"),
        ("qstr_Rhodoks Rhodoks\r\n", "qstr_Rhodoks Gashajini\r\n"),
        ("qstr_Sarranids Sarranids\r\n", "qstr_Sarranids Kasthindi\r\n"),
    ]
    q_changed = 0
    for old, new in q_repls:
        if old in qraw:
            qraw = qraw.replace(old, new, 1)
            q_changed += 1
    if q_changed:
        qpath.write_bytes(qraw.encode("utf-8"))
    logs.append(f"Fix 3.4a (quick_strings.txt Native faction labels): patched {q_changed}/6")

    # 2. strings.txt: Calradian leftovers -> Kharisiri
    spath = mod_dir / "strings.txt"
    sraw = spath.read_bytes().decode("utf-8", errors="replace")
    s_changed = 0
    for old, new in [
        ("(Calradian_average_{reg6})", "(Kharisiri_average_{reg6})"),
        ("(Calradian_average_production,", "(Kharisiri_average_production,"),
        ("(Calradian_consumption,", "(Kharisiri_consumption,"),
    ]:
        if old in sraw:
            sraw = sraw.replace(old, new)
            s_changed += 1
    if s_changed:
        spath.write_bytes(sraw.encode("utf-8"))
    logs.append(f"Fix 3.4b (strings.txt Calradian leftovers): patched {s_changed}/3")

    # 3. conversation.txt: Calradia_is_divided_into_rival_kingdoms -> Kharisir_is_divided_into_rival_kingdoms
    cpath = mod_dir / "conversation.txt"
    craw = cpath.read_bytes().decode("utf-8", errors="replace")
    c_changed = 0
    old_c = "Calradia_is_divided_into_rival_kingdoms"
    new_c = "Kharisir_is_divided_into_rival_kingdoms"
    if old_c in craw:
        craw = craw.replace(old_c, new_c, 1)
        cpath.write_bytes(craw.encode("utf-8"))
        c_changed = 1
    logs.append(f"Fix 3.4c (conversation.txt Calradia leftover): patched {c_changed}/1")

    return logs


def main() -> None:
    mod_dir = REPO_ROOT / "mod"
    header_ops = REPO_ROOT / "tools" / "header_operations.py"

    print("=== Applying Phase 3 Fixes to Sayazn 3.0 ===")
    for line in patch_troops(mod_dir):
        print(line)
    print("Fix 3.3 (Non-retrievable musket bullets):", patch_bullets(mod_dir))
    for line in patch_native_strings(mod_dir):
        print(line)

    print("\n=== Running Full Structural Validation ===")
    wb_check = WarbandModule(mod_dir, header_ops)
    errors, op_counts = wb_check.validate_all()
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} errors):")
        for e in errors[:30]:
            print("  ERROR:", e)
        sys.exit(1)
    print(f"ALL VALIDATION CHECKS PASSED (0 errors, {len(op_counts)} unique opcodes)!")


if __name__ == "__main__":
    main()
