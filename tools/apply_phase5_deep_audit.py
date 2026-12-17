#!/usr/bin/env python3
"""
Phase 5 Deep Codebase Audit Patcher for Sayazn 3.0.

Applies all verified bugs uncovered by the 6-section full codebase audit across:
  - mod/troops.txt & mod/party_templates.txt
  - mod/item_kinds1.txt
  - mod/scripts.txt
  - mod/simple_triggers.txt
  - mod/menus.txt
  - mod/conversation.txt
  - mod/mission_templates.txt
  - mod/presentations.txt
  - mod/strings.txt & mod/quick_strings.txt

Preserves ALL Warband symbol IDs (0 ID shifts, 100% save-game compatible).
Safe to re-run (fully idempotent).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from warband import OP_THIS_OR_NEXT, Statement, WarbandModule, decode_arg  # noqa: E402

# Troop flag constants
TF_MOUNTED = 0x400
TF_GUARANTEE_BOOTS = 0x100000
TF_GUARANTEE_ARMOR = 0x200000
TF_GUARANTEE_HORSE = 0x1000000
TF_GUARANTEE_RANGED = 0x4000000

# Skill indices (from mod/skills.txt)
SKL_RIDING = 24
SKL_ATHLETICS = 25
SKL_SHIELD = 26
SKL_POWER_DRAW = 33
SKL_POWER_THROW = 34
SKL_POWER_STRIKE = 35
SKL_IRONFLESH = 36

# Item flags & capability bits
ITP_MERCHANDISE = 0x10000
ITP_NEXT_ITEM_AS_MELEE = 0x20000000
ITP_NO_PICK_UP = 0x2000000000
ITC_OVERSWING_POLEARM = 0x200


def _decode_skills(words: list[int]) -> list[int]:
    out = []
    for w in words:
        for k in range(8):
            out.append((w >> (4 * k)) & 0xF)
    return out


def _encode_skills(skills: list[int]) -> list[int]:
    words = []
    for wi in range(6):
        w = 0
        for k in range(8):
            w |= (skills[wi * 8 + k] & 0xF) << (4 * k)
        words.append(w)
    return words


def patch_troops(mod_dir: Path, wb: WarbandModule) -> list[str]:
    """
    Phase 5A.1: Repair broken troop gear, riding/ranged skills, proficiencies,
    factions, upgrade cycles/orphans, and naked NPCs/companions/ladies.
    """
    itm_idx = {name: i for i, name in enumerate(wb.symbols[4])}
    trp_idx = {name: i for i, name in enumerate(wb.symbols[5])}
    fac_idx = {name: i for i, name in enumerate(wb.symbols[6])}

    path = mod_dir / "troops.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()

    # Map troop_id -> starting line index
    trp_line = {}
    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("trp_"):
            trp_line[s.split()[0]] = i
            i += 6
        else:
            i += 1

    changed_troops: set[str] = set()
    logs: list[str] = []

    def get_parts(tid: str):
        base = trp_line[tid]
        hdr = lines[base].strip().split()
        inv_toks = lines[base + 1].strip().split()
        inv = [(int(inv_toks[k]), int(inv_toks[k + 1])) for k in range(0, len(inv_toks), 2)]
        attr = [int(x) for x in lines[base + 2].strip().split()]
        prof = [int(x) for x in lines[base + 3].strip().split()]
        skl_words = [int(x) for x in lines[base + 4].strip().split()]
        skills = _decode_skills(skl_words)
        return base, hdr, inv, attr, prof, skills

    def save_parts(tid: str, base: int, hdr: list[str], inv: list[tuple[int, int]], attr: list[int], prof: list[int], skills: list[int]):
        lines[base] = " ".join(hdr)
        lines[base + 1] = "  " + " ".join(f"{a} {b}" for a, b in inv) + " "
        lines[base + 2] = "  " + " ".join(str(x) for x in attr)
        lines[base + 3] = " " + " ".join(str(x) for x in prof)
        lines[base + 4] = " ".join(str(x) for x in _encode_skills(skills))
        changed_troops.add(tid)

    def add_items(inv: list[tuple[int, int]], item_names: list[str]) -> bool:
        existing = {iid for iid, _ in inv if iid >= 0}
        modified = False
        for iname in item_names:
            iid = itm_idx[iname]
            if iid in existing:
                continue
            # Find first -1 0 slot
            for idx, (cur_id, _) in enumerate(inv):
                if cur_id == -1:
                    inv[idx] = (iid, 0)
                    existing.add(iid)
                    modified = True
                    break
        return modified

    # 1. Upgrade fixes (self-upgrade cycle + orphaned finished troops)
    upgrade_fixes = {
        "trp_rhodok_heavy_cavalry": (0, 0),
        "trp_kutt_horseman": (trp_idx["trp_kutt_heavy_horse"], 0),
        "trp_kutt_heavy_horse": (trp_idx["trp_kutt_knight"], 0),
        "trp_kutt_knight": (trp_idx["trp_kutt_heavy_knight"], 0),
        "trp_north_nord_musketman": (trp_idx["trp_north_nord_musketman_elite"], 0),
        "trp_great_nord_axeman": (trp_idx["trp_great_nord_pikeman"], 0),
        "trp_new_model_militia": (trp_idx["trp_new_model_militia_2"], trp_idx["trp_new_model_light_infantry"]),
    }
    for tid, (u1, u2) in upgrade_fixes.items():
        base, hdr, inv, attr, prof, skills = get_parts(tid)
        if (int(hdr[8]), int(hdr[9])) != (u1, u2):
            hdr[8], hdr[9] = str(u1), str(u2)
            save_parts(tid, base, hdr, inv, attr, prof, skills)

    # 2. Faction fixes for modern troops
    fac_fixes = {
        **{t: "fac_kingdom_1" for t in (
            "trp_swadian_new_militia", "trp_swadian_new_infantry", "trp_swadian_new_davishim",
            "trp_swadian_new_riflemen", "trp_swadian_new_cavalry", "trp_swadian_new_carbine",
            "trp_swadian_new_lancer",
        )},
        **{t: "fac_kingdom_6" for t in (
            "trp_sarranid_modern_recruit", "trp_sarranid_modern_infantry", "trp_sarranid_modern_grenadiers",
            "trp_sarranid_modern_light_infantry", "trp_sarranid_modern_cavalry", "trp_sarranid_modern_carbine",
        )},
    }
    for tid, fname in fac_fixes.items():
        base, hdr, inv, attr, prof, skills = get_parts(tid)
        target_f = str(fac_idx[fname])
        if hdr[7] != target_f:
            hdr[7] = target_f
            save_parts(tid, base, hdr, inv, attr, prof, skills)

    # 3. Equipment additions (unarmed combat troops, missing horses/bullets, naked NPCs/companions/ladies, barefoot troops)
    item_additions: dict[str, list[str]] = {
        # Unarmed / missing weapons or ammo
        "trp_kutt_heavy_pikeman": ["itm_scimitar_b", "itm_arabian_sword_d"],
        "trp_sarranid_modern_grenadiers": ["itm_sayazn_kopis"],
        "trp_khaldim_bannerman_2": ["itm_scimitar_b"],
        "trp_swadian_special_carbine": ["itm_sayazn_courser", "itm_courser"],
        "trp_belligerent_drunk": ["itm_pistol_cartridges", "itm_sayazn_sandals"],
        "trp_looter_leader_troop": ["itm_pistol_cartridges"],
        "trp_knight_1_15": ["itm_pistol_cartridges", "itm_cartridges"],
        # Companions & Lords missing armor/boots
        "trp_npc6": ["itm_sayazn_kuttan_mail_desert"],
        "trp_npc7": ["itm_sarranid_cavalry_robe"],
        "trp_npc8": ["itm_leather_boots"],
        "trp_knight_4a_1": ["itm_leather_boots"],
        "trp_kingdom_6_pretender": ["itm_sarranid_boots_c"],
        # 8 Completely Naked Great Ishtar Noble Ladies
        "trp_knight_4b_2b_daughter_1": ["itm_sayazn_ishtar_dress_lady_1", "itm_sayazn_sandals"],
        "trp_knight_4b_2c_wife_1": ["itm_sayazn_ishtar_dress_lady_2", "itm_sayazn_sandals"],
        "trp_knight_4b_2c_daughter": ["itm_sayazn_ishtar_dress_lady_3", "itm_sayazn_sandals"],
        "trp_knight_4b_1b_wife": ["itm_sayazn_ishtar_dress_lady_4", "itm_sayazn_sandals"],
        "trp_knight_4b_1b_daughter": ["itm_sayazn_ishtar_dress_lady_1", "itm_sayazn_sandals"],
        "trp_knight_4b_2b_daughter_2": ["itm_sayazn_ishtar_dress_lady_2", "itm_sayazn_sandals"],
        "trp_knight_4b_2c_wife_2": ["itm_sayazn_ishtar_dress_lady_3", "itm_sayazn_sandals"],
        "trp_knight_4b_1c_daughter": ["itm_sayazn_ishtar_dress_lady_4", "itm_sayazn_sandals"],
        # Naked / barefoot town & village walkers
        "trp_town_walker_ishtar_rich_m": ["itm_sayazn_ishtar_robe_a", "itm_sayazn_ishtar_robe_b", "itm_sayazn_ishtar_turban", "itm_sayazn_sandals"],
        "trp_ishtar_village_walker_1": ["itm_sayazn_sandals"],
        "trp_ishtar_village_walker_2": ["itm_sayazn_sandals"],
        "trp_town_walker_snow_aver_f": ["itm_leather_boots"],
        "trp_village_walker_generic_aver_m": ["itm_sayazn_sandals"],
        # Barefoot combat troops
        "trp_watchman": ["itm_leather_boots"],
        "trp_swadian_recruit": ["itm_wrapping_boots"],
        "trp_desert_khergit_horse_archer": ["itm_sayazn_sandals"],
        "trp_kutt_line_infantry": ["itm_sayazn_sandals"],
        "trp_nord_musket_raider": ["itm_sayazn_sandals"],
        "trp_north_nord_recruit": ["itm_sayazn_sandals"],
        "trp_religious_warrior": ["itm_sayazn_sandals"],
        "trp_religious_warrior_female": ["itm_sayazn_sandals"],
        "trp_religious_warrior_elite": ["itm_sayazn_sandals"],
        "trp_religious_warrior_female_elite": ["itm_sayazn_sandals"],
        "trp_looter": ["itm_wrapping_boots"],
    }
    for tid, inames in item_additions.items():
        base, hdr, inv, attr, prof, skills = get_parts(tid)
        mod_inv = add_items(inv, inames)
        flags = int(hdr[4])
        new_flags = flags
        if tid in ("trp_watchman", "trp_swadian_recruit", "trp_desert_khergit_horse_archer", "trp_kutt_line_infantry",
                   "trp_nord_musket_raider", "trp_north_nord_recruit", "trp_religious_warrior",
                   "trp_religious_warrior_female", "trp_religious_warrior_elite",
                   "trp_religious_warrior_female_elite", "trp_looter", "trp_town_walker_ishtar_rich_m",
                   "trp_ishtar_village_walker_1", "trp_ishtar_village_walker_2",
                   "trp_town_walker_snow_aver_f", "trp_village_walker_generic_aver_m"):
            new_flags |= TF_GUARANTEE_BOOTS
        if tid in ("trp_looter", "trp_town_walker_ishtar_rich_m"):
            new_flags |= TF_GUARANTEE_ARMOR
        if mod_inv or new_flags != flags:
            hdr[4] = str(new_flags)
            save_parts(tid, base, hdr, inv, attr, prof, skills)

    # 4. Troop flag fixes (mounted / guarantee_horse / guarantee_ranged)
    flag_or_fixes = {
        "trp_swadian_corporal": TF_MOUNTED | TF_GUARANTEE_HORSE | TF_GUARANTEE_RANGED,
        "trp_desert_khergit_horsewoman": TF_MOUNTED | TF_GUARANTEE_HORSE,
        "trp_ishtar_bandit": TF_MOUNTED | TF_GUARANTEE_HORSE,
    }
    for tid, add_f in flag_or_fixes.items():
        base, hdr, inv, attr, prof, skills = get_parts(tid)
        flags = int(hdr[4])
        if (flags & add_f) != add_f:
            hdr[4] = str(flags | add_f)
            save_parts(tid, base, hdr, inv, attr, prof, skills)

    # Remove stray tf_mounted from foot officer trp_vaegir_corporal (no horse in inventory)
    base, hdr, inv, attr, prof, skills = get_parts("trp_vaegir_corporal")
    flags = int(hdr[4])
    if flags & TF_MOUNTED:
        hdr[4] = str(flags & ~TF_MOUNTED)
        save_parts("trp_vaegir_corporal", base, hdr, inv, attr, prof, skills)

    # 5. Skill minimums (Riding for cavalry, PD/PT for archers/throwers, baseline skills for all-zero high-level troops)
    skill_mins: dict[str, dict[int, int]] = {
        # Cavalry Riding fixes
        "trp_kutt_horseman": {SKL_RIDING: 4, SKL_POWER_THROW: 3},
        "trp_kutt_heavy_horse": {SKL_RIDING: 5},
        "trp_kutt_knight": {SKL_RIDING: 5},
        "trp_kutt_heavy_knight": {SKL_RIDING: 6},
        "trp_mercenary_kutt_cavalry": {SKL_RIDING: 4, SKL_POWER_THROW: 3},
        "trp_swadian_rebel_lord": {SKL_RIDING: 5},
        "trp_swadian_rebel_cavalry": {SKL_RIDING: 4},
        "trp_khaldim_officer": {SKL_RIDING: 4},
        "trp_khaldim_cuirassier": {SKL_RIDING: 5},
        "trp_steppe_bandit": {SKL_RIDING: 3},
        "trp_taiga_warrior": {SKL_RIDING: 3},
        "trp_spy": {SKL_RIDING: 3},
        "trp_spy_partner": {SKL_RIDING: 3},
        "trp_knight_5_6": {SKL_RIDING: 4},
        "trp_knight_5_11": {SKL_RIDING: 4},
        "trp_knight_5_16": {SKL_RIDING: 4},
        # Ranged PD/PT fixes
        "trp_old_sayazn_archers": {SKL_POWER_DRAW: 4},
        "trp_desert_nord_tribesman": {SKL_POWER_DRAW: 4},
        "trp_desert_khergit_archer": {SKL_POWER_THROW: 4},
        "trp_desert_khergit_shield": {SKL_POWER_THROW: 3},
        # Zero-skill high-level troops
        "trp_rhodok_modern_grenadiers": {SKL_IRONFLESH: 3, SKL_POWER_STRIKE: 3, SKL_ATHLETICS: 4, SKL_SHIELD: 2},
        "trp_sarranid_modern_grenadiers": {SKL_IRONFLESH: 3, SKL_POWER_STRIKE: 3, SKL_ATHLETICS: 4, SKL_SHIELD: 2},
        "trp_nord_spearman": {SKL_IRONFLESH: 2, SKL_POWER_STRIKE: 3, SKL_ATHLETICS: 3, SKL_SHIELD: 3},
    }
    for tid, sdict in skill_mins.items():
        base, hdr, inv, attr, prof, skills = get_parts(tid)
        mod = False
        for sk_i, min_v in sdict.items():
            if skills[sk_i] < min_v:
                skills[sk_i] = min_v
                mod = True
        if mod:
            save_parts(tid, base, hdr, inv, attr, prof, skills)

    # 6. Proficiency minimums (xbow=4 for muskets, firearms=6 for revolvers/pistols, archery=3, polearm=2)
    prof_mins: dict[str, dict[int, int]] = {
        "trp_khaldim_militia": {4: 80},
        "trp_nord_musketman": {4: 90, 1: 60},
        "trp_rhodok_guard": {4: 160},
        "trp_khergit_skirmisher": {3: 80, 2: 60},
        "trp_swadian_corporal": {6: 220},
        "trp_vaegir_corporal": {6: 220},
        "trp_khaldim_bannerman_2": {6: 180},
        "trp_new_model_pistol": {6: 200},
        "trp_npc4": {6: 110},
        "trp_belligerent_drunk": {6: 100},
        "trp_looter_leader_troop": {6: 100},
        "trp_fugitive": {6: 140},
        "trp_hunter_woman": {0: 80},
    }
    for tid, pdict in prof_mins.items():
        base, hdr, inv, attr, prof, skills = get_parts(tid)
        mod = False
        for pi, min_v in pdict.items():
            if prof[pi] < min_v:
                prof[pi] = min_v
                mod = True
        if mod:
            save_parts(tid, base, hdr, inv, attr, prof, skills)

    if changed_troops:
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
        logs.append(f"Phase 5A.1 (troops.txt): patched {len(changed_troops)} troops cleanly")
    else:
        logs.append("Phase 5A.1 (troops.txt): already applied")
    return logs


def patch_party_templates(mod_dir: Path, wb: WarbandModule) -> list[str]:
    """
    Phase 5A.2: Fix broken reinforcement party_templates:
      - pt_kingdom_3b_reinforcements_a/b/c: use authentic Kuttan (trp_kutt_*) troops instead of Qara-Shajan copy-paste
      - pt_kingdom_4_reinforcements_a: fix inverted min=2 > max=1 on trp_ishtar_female_spear -> (1, 2)
      - pt_kingdom_4a_reinforcements_c: replace duplicate trp_north_nord_veteran with trp_north_nord_champion
      - pt_kingdom_10_reinforcements_c: replace duplicate trp_rev_musket with trp_rev_leader(2, 4)
      - pt_kingdom_11_reinforcements_c: use Ishtari rebels (trp_rev_ishtar_spear, trp_rev_ishtar_bow) instead of duplicate Sayaznid trp_rev_musket
    """
    trp_idx = {name: i for i, name in enumerate(wb.symbols[5])}
    path = mod_dir / "party_templates.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()

    def build_stacks(stacks: list[tuple[str, int, int, int]]) -> list[str]:
        toks = []
        for tname, mn, mx, fl in stacks:
            toks.extend([str(trp_idx[tname]), str(mn), str(mx), str(fl)])
        while len(toks) < 24:  # 6 stacks * 4 tokens (remaining padded with -1)
            toks.append("-1")
            break
        # Warband party_templates pads unused stack slots with single "-1" per unused slot up to 6
        n_used = len(stacks)
        toks = []
        for tname, mn, mx, fl in stacks:
            toks.extend([str(trp_idx[tname]), str(mn), str(mx), str(fl)])
        for _ in range(6 - n_used):
            toks.append("-1")
        return toks

    replacements = {
        "pt_kingdom_3b_reinforcements_a": [
            ("trp_kutt_recruit", 6, 15, 0),
            ("trp_kutt_warrior", 4, 9, 0),
            ("trp_kutt_musket", 3, 6, 0),
        ],
        "pt_kingdom_3b_reinforcements_b": [
            ("trp_kutt_pikeman", 6, 12, 0),
            ("trp_kutt_sharpshooter", 5, 10, 0),
            ("trp_kutt_horseman", 4, 8, 0),
        ],
        "pt_kingdom_3b_reinforcements_c": [
            ("trp_kutt_heavy_pikeman", 4, 7, 0),
            ("trp_kutt_line_infantry", 4, 8, 0),
            ("trp_kutt_knight", 2, 5, 0),
        ],
        "pt_kingdom_4_reinforcements_a": [
            ("trp_nord_recruit", 2, 3, 0),
            ("trp_ishtar_female_spear", 1, 2, 0),
        ],
        "pt_kingdom_4a_reinforcements_c": [
            ("trp_north_nord_veteran", 3, 6, 0),
            ("trp_north_nord_horse_archer", 6, 10, 0),
            ("trp_north_nord_champion", 3, 7, 0),
        ],
        "pt_kingdom_10_reinforcements_c": [
            ("trp_rev_musket", 10, 20, 0),
            ("trp_rev_leader", 2, 4, 0),
        ],
        "pt_kingdom_11_reinforcements_c": [
            ("trp_rev_ishtar_spear", 8, 14, 0),
            ("trp_rev_ishtar_bow", 8, 14, 0),
        ],
    }

    patched = 0
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("pt_"):
            continue
        toks = s.split()
        pid = toks[0]
        if pid not in replacements:
            continue
        new_tail = build_stacks(replacements[pid])
        new_line = " ".join(toks[:6] + new_tail) + " "
        if line != new_line:
            lines[idx] = new_line
            patched += 1

    if patched:
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
        return [f"Phase 5A.2 (party_templates.txt): patched {patched} reinforcement templates"]
    return ["Phase 5A.2 (party_templates.txt): already applied"]


def patch_items(mod_dir: Path, wb: WarbandModule) -> list[str]:
    """
    Phase 5B: Fix broken items & stock faction armories:
      - itm_light_throwing_axes: clear broken ITP_NEXT_ITEM_AS_MELEE (was turning into itm_sayazn_sling)
      - itm_martini_henry_rifle_bayonet_melee: sw 0->18(pierce=274), th 14->20(pierce=276)
      - itm_long_bardiche: sw 0->38(cut=38)
      - itm_bamboo_spear: sw 0->16(blunt=528)
      - itm_sayazn_barred_pike_cav: clear ITC_OVERSWING_POLEARM (0x200)
      - itm_pistol_cartridges: set ITP_NO_PICK_UP (0x2000000000)
      - itm_sayazn_hussar_hat: h 0->16, b 16->0
      - itm_sayazn_straw_cape: b 12->0, l 0->12
      - itm_sayazn_desert_tunic_1/2/3: b 0->8
      - Stock missing faction armors/officer uniforms in their respective faction shops!
    """
    fac_idx = {name: i for i, name in enumerate(wb.symbols[6])}
    path = mod_dir / "item_kinds1.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()
    n_items = int(lines[1].strip())

    # Faction attire to mark as itp_merchandise with proper faction availability
    shop_additions: dict[str, list[str]] = {
        # Sayazn & Provinces
        "itm_sayazn_uniform": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_uniform_sash": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_uniform_dark": ["fac_kingdom_1"],
        "itm_sayazn_uniform_rifle": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_uniform_carbine": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_uniform_grenadier": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_uniform_mail": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_uniform_lord": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_davishim": ["fac_kingdom_1"],
        "itm_sayazn_breastplate_black": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_tarbush_new_1": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_tarbush_new_2": ["fac_kingdom_1", "fac_kingdom_2"],
        "itm_sayazn_lancer_cap": ["fac_kingdom_1", "fac_kingdom_2"],
        # Gashajin (had ZERO faction body armor in shops!)
        "itm_sayazn_gashajin_mail": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_mail_a": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_mail_b": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_mail_light": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_mail_light_a": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_mail_light_b": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_mail_lighter": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_plate_h": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_plate_g": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_plate_gh": ["fac_kingdom_5"],
        "itm_sayazn_gashajin_plate_l": ["fac_kingdom_5"],
        # Kasthind (had only 2 body armors, 1 hat!)
        "itm_sayazn_hussar_coat_kasthind": ["fac_kingdom_6"],
        "itm_sayazn_hussar_coat_red": ["fac_kingdom_6", "fac_kingdom_1"],
        "itm_sayazn_shako_blacko_plume": ["fac_kingdom_6", "fac_kingdom_7"],
        # Khaldim (had only 3 body armors, 2 hats!)
        "itm_sayazn_khaldim_helmet_short": ["fac_kingdom_7"],
        "itm_sayazn_khaldim_helmet_tall": ["fac_kingdom_7"],
        "itm_sayazn_shako_blacko_tall": ["fac_kingdom_7"],
        "itm_sayazn_shako_blacko_tall_red": ["fac_kingdom_7"],
        # Desert / Qara-Kuttan / Qara-Shajan
        "itm_sayazn_dome_helmet_black": ["fac_kingdom_3a", "fac_kingdom_3b", "fac_kingdom_5"],
        "itm_sayazn_dome_helmet_brass_1": ["fac_kingdom_3a", "fac_kingdom_3b"],
        "itm_sayazn_dome_helmet_brass_2": ["fac_kingdom_3a", "fac_kingdom_3b"],
        "itm_sayazn_scale_armour_sleeveless_1": ["fac_kingdom_3b", "fac_kingdom_3a"],
        "itm_sayazn_nomadic_scale_1": ["fac_kingdom_3", "fac_kingdom_3a"],
        "itm_sayazn_nomadic_scale_2": ["fac_kingdom_3", "fac_kingdom_3a"],
        # Ishtar
        "itm_sayazn_ishtar_robe_uniform": ["fac_kingdom_4", "fac_kingdom_4a", "fac_kingdom_4b"],
        "itm_sayazn_ishtar_robe_uniform_2": ["fac_kingdom_4", "fac_kingdom_4a", "fac_kingdom_4b"],
        "itm_sayazn_ishtar_rebel_armour_1": ["fac_kingdom_11", "fac_kingdom_4b"],
        "itm_sayazn_ishtar_rebel_armour_2": ["fac_kingdom_11", "fac_kingdom_4b"],
    }

    patched = 0
    out_lines: list[str] = lines[:2]
    i = 2
    parsed = 0
    while i < len(lines) and parsed < n_items:
        s = lines[i].strip()
        if not s.startswith("itm_"):
            out_lines.append(lines[i])
            i += 1
            continue
        parsed += 1
        toks = s.split()
        tid = toks[0]
        nm = int(toks[3])
        b = 4 + 2 * nm
        flags = int(toks[b])
        caps = int(toks[b + 1])
        head_a = int(toks[b + 6])
        body_a = int(toks[b + 7])
        leg_a = int(toks[b + 8])
        thrust = int(toks[b + 15])
        swing = int(toks[b + 16])

        # Read faction block & trigger block
        nf_line_idx = i + 1
        nf = int(lines[nf_line_idx].strip())
        cur_facs: list[int] = []
        if nf > 0:
            cur_facs = [int(x) for x in lines[nf_line_idx + 1].strip().split()]
            nt_line_idx = nf_line_idx + 2
        else:
            nt_line_idx = nf_line_idx + 1
        nt = int(lines[nt_line_idx].strip())
        trig_lines = lines[nt_line_idx + 1 : nt_line_idx + 1 + nt]
        next_i = nt_line_idx + 1 + nt
        # Preserve trailing blank line if present
        trailing_blanks = []
        while next_i < len(lines) and not lines[next_i].strip():
            trailing_blanks.append(lines[next_i])
            next_i += 1

        mod_item = False
        new_facs = cur_facs

        if tid == "itm_light_throwing_axes" and (flags & ITP_NEXT_ITEM_AS_MELEE):
            flags &= ~ITP_NEXT_ITEM_AS_MELEE
            mod_item = True
        elif tid == "itm_martini_henry_rifle_bayonet_melee" and (swing != 274 or thrust != 276):
            swing = 274   # 18 pierce (256 + 18)
            thrust = 276  # 20 pierce (256 + 20)
            mod_item = True
        elif tid == "itm_long_bardiche" and swing == 0:
            swing = 38    # 38 cut
            mod_item = True
        elif tid == "itm_bamboo_spear" and swing == 0:
            swing = 528   # 16 blunt (512 + 16)
            mod_item = True
        elif tid == "itm_sayazn_barred_pike_cav" and (caps & ITC_OVERSWING_POLEARM):
            caps &= ~ITC_OVERSWING_POLEARM
            mod_item = True
        elif tid == "itm_pistol_cartridges" and not (flags & ITP_NO_PICK_UP):
            flags |= ITP_NO_PICK_UP
            mod_item = True
        elif tid == "itm_sayazn_hussar_hat" and head_a == 0 and body_a == 16:
            head_a, body_a = 16, 0
            mod_item = True
        elif tid == "itm_sayazn_straw_cape" and body_a == 12 and leg_a == 0:
            body_a, leg_a = 0, 12
            mod_item = True
        elif tid in ("itm_sayazn_desert_tunic_1", "itm_sayazn_desert_tunic_2", "itm_sayazn_desert_tunic_3") and body_a == 0:
            body_a = 8
            mod_item = True

        if tid in shop_additions:
            want_facs = [fac_idx[f] for f in shop_additions[tid]]
            if not (flags & ITP_MERCHANDISE) or cur_facs != want_facs:
                flags |= ITP_MERCHANDISE
                new_facs = want_facs
                mod_item = True

        if mod_item:
            toks[b] = str(flags)
            toks[b + 1] = str(caps)
            toks[b + 6] = str(head_a)
            toks[b + 7] = str(body_a)
            toks[b + 8] = str(leg_a)
            toks[b + 15] = str(thrust)
            toks[b + 16] = str(swing)
            mesh_part = "  ".join(f"{toks[4 + 2*k]} {toks[5 + 2*k]}" for k in range(nm))
            new_hdr = f" {toks[0]} {toks[1]} {toks[2]} {toks[3]}  {mesh_part}  " + " ".join(toks[b:])
            out_lines.append(new_hdr)
            out_lines.append(f" {len(new_facs)}")
            if new_facs:
                out_lines.append(" " + " ".join(str(x) for x in new_facs) + " ")
            out_lines.append(lines[nt_line_idx])
            out_lines.extend(trig_lines)
            out_lines.extend(trailing_blanks)
            patched += 1
        else:
            out_lines.extend(lines[i:next_i])

        i = next_i

    out_lines.extend(lines[i:])
    if patched:
        path.write_bytes(("\r\n".join(out_lines) + "\r\n").encode("utf-8"))
        return [f"Phase 5B (item_kinds1.txt): patched {patched} items (weapon/armor fixes + faction shop stocking)"]
    return ["Phase 5B (item_kinds1.txt): already applied"]


def patch_scripts(wb: WarbandModule) -> list[str]:
    """Phase 5C.1: Fix all verified script bugs in mod/scripts.txt."""
    scripts = wb.parse_scripts()
    idx_map = {n: i for i, (n, _, _) in enumerate(scripts)}
    s = wb.stmt
    logs: list[str] = []
    dirty = False

    def get_st(name: str) -> list[Statement]:
        return scripts[idx_map[name]][2]

    def set_st(name: str, new_st: list[Statement]) -> None:
        nonlocal dirty
        n, fl, _ = scripts[idx_map[name]]
        scripts[idx_map[name]] = (n, fl, new_st)
        dirty = True

    # 1. refresh_center_weaponsmiths:16 -> type 17 (musket, 0 merch) -> type 16 (pistol)
    st = get_st("refresh_center_weaponsmiths")
    if st[16] == s("troop_add_merchandise_with_faction", ":l0", ":l2", 17, 4):
        st[16] = s("troop_add_merchandise_with_faction", ":l0", ":l2", 16, 4)
        dirty = True
        logs.append("refresh_center_weaponsmiths: fixed pistol stocking (type 17 -> 16)")
    else:
        assert st[16] == s("troop_add_merchandise_with_faction", ":l0", ":l2", 16, 4)
        logs.append("refresh_center_weaponsmiths: already applied")

    # 2. faction_set_modern: wire Revolutionaries (fac_kingdom_10) to pt_kingdom_10a_reinforcements_a/b/c
    st = get_st("faction_set_modern")
    if s("faction_set_slot", ":l0", 77, "pt_kingdom_10a_reinforcements_a") in st:
        logs.append("faction_set_modern (fac_kingdom_10 New Model reinforcements): already applied")
    else:
        pos10 = st.index(s("eq", ":l0", "fac_kingdom_10"))
        assert st[pos10 + 1] == s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_generic_reinforcements")
        st[pos10 + 1] = s("faction_set_slot", ":l0", 77, "pt_kingdom_10a_reinforcements_a")
        st[pos10 + 2] = s("faction_set_slot", ":l0", 78, "pt_kingdom_10a_reinforcements_b")
        st[pos10 + 3] = s("faction_set_slot", ":l0", 79, "pt_kingdom_10a_reinforcements_c")
        dirty = True
        logs.append("faction_set_modern: wired Revolutionaries (fac_kingdom_10) to pt_kingdom_10a_reinforcements_a/b/c")

    # 3. Arity fixes in scripts.txt
    single_stmt_fixes = [
        ("activate_player_faction", 19,
         s("store_troop_faction", ":l2"),
         s("store_troop_faction", ":l2", ":l0")),
        ("dplmc_print_commoner_at_arg1_says_sir_madame_to_s0", 3,
         s("store_faction_of_party", ":l2"),
         s("store_faction_of_party", ":l2", ":l0")),
        ("dplmc_remove_gold_from_lord_and_holdings", 102,
         s("troop_remove_gold", ":l3"),
         s("troop_remove_gold", ":l1", ":l3")),
        ("cf_dplmc_faction_has_bias_against_gender", 11,
         Statement(wb.op_ids["eq"] | 0x80000000, [wb.sym(":l0"), 30, 27]),
         s("neg|is_between", ":l0", "fac_kingdom_1", "fac_kingdom_custom_religious")),
        ("generate_extended_troop_relation_information_string", 33,
         s("store_add", "reg45", "$players_kingdom"),
         s("assign", "reg45", "$players_kingdom")),
        ("generate_knonwn_poems_string", 27,
         s("try_for_range", ":l0", 5),
         s("try_for_range", ":l1", ":l0", 5)),
        ("determine_prisoner_agreed", 8,
         s("troop_get_slot", ":l6", 7),
         s("troop_get_slot", ":l6", "trp_player", 7)),
        # Dangling this_or_next fixes
        ("start_wedding_cutscene", 94,
         s("this_or_next|troop_slot_ge", ":l8", 52, 21),
         s("troop_slot_ge", ":l8", 52, 21)),
        ("troop_does_business_in_center", 126,
         s("this_or_next|ge", ":l2", 1),
         s("ge", ":l2", 1)),
        ("center_remove_walker_type_from_walkers", 9,
         s("this_or_next|eq", ":l1", 2),
         s("eq", ":l1", 2)),
        ("dplmc_print_cultural_word_to_sreg", 211,
         s("this_or_next|eq", ":l1", 10),
         s("eq", ":l1", 10)),
        ("dplmc_print_player_spouse_says_my_husband_wife_to_s0", 50,
         s("this_or_next|eq", "reg6", 3),
         s("eq", "reg6", 3)),
    ]
    for sname, lno, old_st, new_st in single_stmt_fixes:
        st = get_st(sname)
        if st[lno] == new_st:
            continue
        assert st[lno] == old_st, f"Mismatch at {sname}:{lno}: got {st[lno]}"
        st[lno] = new_st
        dirty = True
        logs.append(f"{sname}:{lno}: fixed opcode/arity/this_or_next")

    # 4. game_event_simulate_battle:461-462 swap this_or_next onto line 461
    st = get_st("game_event_simulate_battle")
    if st[461] == s("eq", ":l49", "fac_kingdom_3") and st[462] == s("this_or_next|eq", ":l49", "fac_kingdom_3a"):
        st[461] = s("this_or_next|eq", ":l49", "fac_kingdom_3")
        st[462] = s("eq", ":l49", "fac_kingdom_3a")
        dirty = True
        logs.append("game_event_simulate_battle:461-462: moved this_or_next onto fac_kingdom_3 check")

    # 5. game_event_party_encounter:20 -> move broken 2-arg is_between inside resting try_begin as neq
    st = get_st("game_event_party_encounter")
    bad_20 = s("neg|is_between", "$g_encountered_party", "p_camp_bandits")
    if len(st) > 20 and st[20] == bad_20:
        assert st[15] == s("try_begin") and st[19] == s("try_end")
        new_st = [
            *st[:17],
            s("neq", "$g_encountered_party", "p_camp_bandits"),
            *st[17:20],
            *st[21:],
        ]
        set_st("game_event_party_encounter", new_st)
        logs.append("game_event_party_encounter: moved p_camp_bandits neq check inside resting try_begin")

    # 6. cf_change_player_banditry: clamp to >= 0 first and never fail callers
    st = get_st("cf_change_player_banditry")
    if st[2] == s("gt", "$player_banditry", 1):
        new_st = [
            s("store_script_param_1", ":l0"),
            s("val_add", "$player_banditry", ":l0"),
            s("val_max", "$player_banditry", 0),
            s("try_begin"),
            s("gt", "$player_banditry", 1),
            *st[3:10],
            s("try_end"),
        ]
        set_st("cf_change_player_banditry", new_st)
        logs.append("cf_change_player_banditry: clamp >= 0 before notification & prevent script failure")

    # 7. start_instant_modernise:85 -> upgrade lord's actual party (:l16) instead of $pout_party
    st = get_st("start_instant_modernise")
    if len(st) == 88 and st[85] == s("call_script", "script_upgrade_hero_party", "$pout_party", 4000):
        new_st = [
            *st[:84],
            s("troop_get_slot", ":l16", ":l0", 10),
            s("try_begin"),
            s("party_is_active", ":l16"),
            s("try_for_range", ":l5", 0, ":l6"),
            s("call_script", "script_upgrade_hero_party", ":l16", 4000),
            s("try_end"),
            s("try_end"),
            *st[87:],
        ]
        set_st("start_instant_modernise", new_st)
        logs.append("start_instant_modernise: upgrade each lord's own active party instead of $pout_party")

    # 8. custom_join_faction: init :l3 = -1, fall back to towns/castles if faction has no villages, guard relocate
    st = get_st("custom_join_faction")
    if len(st) == 22 and st[10] == s("try_for_range", ":l1", "p_village_1", "p_salt_mine"):
        new_st = [
            *st[:10],
            s("assign", ":l3", -1),
            *st[10:15],
            s("try_begin"),
            s("eq", ":l3", -1),
            s("try_for_range", ":l1", "p_town_1", "p_village_1"),
            s("store_faction_of_party", ":l2", ":l1"),
            s("eq", ":l2", ":l0"),
            s("assign", ":l3", ":l1"),
            s("try_end"),
            s("try_end"),
            s("try_begin"),
            s("is_between", ":l3", "p_town_1", "p_salt_mine"),
            s("call_script", "script_give_center_to_lord", ":l3", "trp_player", 1),
            s("party_relocate_near_party", "p_main_party", ":l3", 3),
            s("try_end"),
            *st[20:],
        ]
        set_st("custom_join_faction", new_st)
        logs.append("custom_join_faction: init :l3=-1, fallback to towns/castles, guard relocate")

    # 9. cf_faction_can_volley_fire: include Gashajin (fac_kingdom_5) and any modernized faction (slot 101 == 1)
    st = get_st("cf_faction_can_volley_fire")
    if s("this_or_next|eq", ":l0", "fac_kingdom_5") not in st:
        assert st[13] == s("eq", ":l0", "fac_kingdom_custom_10")
        new_st = [
            *st[:13],
            s("this_or_next|eq", ":l0", "fac_kingdom_custom_10"),
            s("this_or_next|eq", ":l0", "fac_kingdom_5"),
            s("faction_slot_eq", ":l0", 101, 1),
            *st[14:],
        ]
        set_st("cf_faction_can_volley_fire", new_st)
        logs.append("cf_faction_can_volley_fire: enabled volley fire for Gashajin & all modernized factions")

    # 10. cf_village_recruit_volunteers_recruit: clamp to free party capacity AND subtract hired count instead of wiping slot 93
    st = get_st("cf_village_recruit_volunteers_recruit")
    if len(st) == 46 and st[33] == s("val_min", ":l0", ":l4") and st[35] == s("party_set_slot", "$current_town", 93, -1):
        new_st = [
            *st[:33],
            s("party_get_free_companions_capacity", ":l6", "p_main_party"),
            s("val_min", ":l0", ":l6"),
            s("val_min", ":l0", ":l4"),
            s("val_max", ":l0", 0),
            s("gt", ":l0", 0),
            s("call_script", "script_cf_population_party_add_members", "p_main_party", ":l2", ":l0"),
            s("party_get_slot", ":l7", "$current_town", 93),
            s("val_sub", ":l7", ":l0"),
            s("try_begin"),
            s("le", ":l7", 0),
            s("assign", ":l7", -1),
            s("try_end"),
            s("party_set_slot", "$current_town", 93, ":l7"),
            *st[36:],
        ]
        set_st("cf_village_recruit_volunteers_recruit", new_st)
        logs.append("cf_village_recruit_volunteers_recruit: clamped to free capacity & preserved un-hired recruits")

    if dirty:
        wb.write_scripts(scripts)
    return logs


def patch_simple_triggers(wb: WarbandModule) -> list[str]:
    """Phase 5C.2: Fix simple_triggers #149, #151, #152, #157."""
    sts = wb.parse_simple_triggers()
    s = wb.stmt
    logs: list[str] = []
    dirty = False

    # ST #149: move store_add + faction_set_slot (not party_set_slot!) inside :l2 loop
    iv, st = sts[149]
    if st[33] == s("party_set_slot", ":l0", ":l7", ":l1"):
        assert st[31] == s("try_end") and st[32] == s("store_add", ":l7", ":l2", 160)
        new_st = [
            *st[:31],
            s("store_add", ":l7", ":l2", 160),
            s("faction_set_slot", ":l0", ":l7", ":l1"),
            s("try_end"),
            *st[34:],
        ]
        sts[149] = (iv, new_st)
        dirty = True
        logs.append("simple_trigger #149: moved attitude write inside :l2 loop & fixed party_set_slot -> faction_set_slot")

    # ST #151: clamp :l4 >= 1 before store_random_in_range(0, :l4)
    iv, st = sts[151]
    if len(st) == 19 and st[6] == s("store_mul", ":l4", ":l3", 2) and st[7] == s("store_random_in_range", ":l5", 0, ":l4"):
        new_st = [*st[:7], s("val_max", ":l4", 1), *st[7:]]
        sts[151] = (iv, new_st)
        dirty = True
        logs.append("simple_trigger #151: clamped :l4 >= 1 before store_random_in_range")

    # ST #152: Shastavi Part 5 (eq, :l2, 150) -> (ge, :l2, 150)
    iv, st = sts[152]
    if st[28] == s("eq", ":l2", 150):
        st[28] = s("ge", ":l2", 150)
        dirty = True
        logs.append("simple_trigger #152: Shastavi Part 5 day check eq 150 -> ge 150")

    # ST #157: guard Freelancer $enlisted_party with party_is_active
    iv, st = sts[157]
    if len(st) == 15 and st[0] == s("eq", "$freelancer_state", 1) and st[1] == s("set_camera_follow_party", "$enlisted_party"):
        new_st = [
            st[0],
            s("gt", "$enlisted_party", 0),
            s("party_is_active", "$enlisted_party"),
            *st[1:],
        ]
        sts[157] = (iv, new_st)
        dirty = True
        logs.append("simple_trigger #157: added party_is_active($enlisted_party) guard")

    if dirty:
        wb.write_simple_triggers(sts)
    else:
        logs.append("simple_triggers.txt: already applied")
    return logs


def patch_menus(wb: WarbandModule) -> list[str]:
    """Phase 5C.3: Fix verified menu bugs in mod/menus.txt."""
    menus = wb.parse_menus()
    m_map = {m["id"]: m for m in menus}
    s = wb.stmt
    logs: list[str] = []
    dirty = False

    # 1. menu_total_victory:272 -> missing :l40 arg
    ops = m_map["menu_total_victory"]["ops"]
    if ops[272] == s("this_or_next|troop_slot_eq", 30, "trp_player"):
        ops[272] = s("this_or_next|troop_slot_eq", ":l40", 30, "trp_player")
        dirty = True
        logs.append("menu_total_victory:272: fixed missing :l40 arg in spouse check")

    # 2. menu_castle_taken:mno_exterminate_populace:cons -> line 9 faction check & remove 0-arg (eq)
    for o in m_map["menu_castle_taken"]["options"]:
        if o["id"] == "mno_exterminate_populace":
            c = o["conseqs"]
            if c[9] == s("eq", "$g_encountered_party", "fac_kingdom_10"):
                c[9] = s("eq", "$g_encountered_party_faction", "fac_kingdom_10")
                dirty = True
                logs.append("menu_castle_taken:mno_exterminate_populace: fixed faction comparison")
            zero_eq = Statement(wb.op_ids["eq"], [])
            if zero_eq in c:
                c.remove(zero_eq)
                dirty = True
                logs.append("menu_castle_taken:mno_exterminate_populace: removed 0-arg (eq)")

    # 3. menu_enemy_offer_ransom_for_prisoner:mno_ransom_reject:cons:36 -> eq -> troop_slot_eq
    for o in m_map["menu_enemy_offer_ransom_for_prisoner"]["options"]:
        if o["id"] == "mno_ransom_reject":
            c = o["conseqs"]
            bad = Statement(wb.op_ids["eq"], [wb.sym(":l3"), 34, wb.sym("$g_ransom_offer_troop")])
            if c[36] == bad:
                c[36] = s("troop_slot_eq", ":l3", 34, "$g_ransom_offer_troop")
                dirty = True
                logs.append("menu_enemy_offer_ransom_for_prisoner: fixed troop_slot_eq(34)")

    # 4. menu_recruit_volunteers: clamp :l2 even when free capacity == 0, pass reg5 in mno_recruit_them, fix mno_recruit_them_3 > 3
    mrv = m_map["menu_recruit_volunteers"]
    ops = mrv["ops"]
    if len(ops) > 42 and ops[39] == s("try_begin") and ops[40] == s("gt", ":l6", 0) and ops[41] == s("val_min", ":l2", ":l6"):
        # Replace `if :l6 > 0: :l2 = min(:l2, :l6)` with `:l2 = min(:l2, :l3)` then if :l5 > 0: :l2 = min(:l2, :l5)
        # Wait: keep exact reg7 ("not enough gold") logic intact!
        # If :l3 (free capacity) == 0 -> :l2 = 0 (shows "No one here seems willing..." / can't recruit over capacity!)
        # If :l3 > 0 and :l5 > 0 -> :l2 = min(:l2, min(:l3, :l5))
        # If :l3 > 0 and :l5 == 0 -> :l2 stays > 0 so line 46 (gt, :l2, :l5) sets reg7=1 ("I don't have enough money...")!
        mrv["ops"] = [
            *ops[:39],
            s("val_min", ":l2", ":l3"),
            s("try_begin"),
            s("gt", ":l5", 0),
            s("val_min", ":l2", ":l5"),
            s("try_end"),
            *ops[43:],
        ]
        dirty = True
        logs.append("menu_recruit_volunteers: clamp recruits to free capacity even when party is full")
    for o in mrv["options"]:
        if o["id"] == "mno_recruit_them":
            if o["conseqs"][0] == s("party_get_slot", ":l0", "$current_town", 93):
                o["conseqs"][0] = s("assign", ":l0", "reg5")
                dirty = True
                logs.append("menu_recruit_volunteers:mno_recruit_them: pass clamped reg5 instead of raw slot 93")
        elif o["id"] == "mno_recruit_them_3":
            if len(o["conds"]) >= 2 and o["conds"][1] == s("gt", "reg5", 5):
                o["conds"][1] = s("gt", "reg5", 3)
                dirty = True
                logs.append("menu_recruit_volunteers:mno_recruit_them_3: fixed threshold > 5 -> > 3")

    # 5. menu_recruit_nobles: sync price 200 -> 100 (matching script) and clamp to free capacity when full
    mrn = m_map["menu_recruit_nobles"]
    ops = mrn["ops"]
    if ops[5] == s("store_div", ":l5", ":l4", 200):
        ops[5] = s("store_div", ":l5", ":l4", 100)
        ops[22] = s("store_mul", "reg6", ":l2", 100)
        mrn["ops"] = [
            *ops[:8],
            s("val_min", ":l2", ":l3"),
            s("try_begin"),
            s("gt", ":l5", 0),
            s("val_min", ":l2", ":l5"),
            s("try_end"),
            *ops[12:],
        ]
        dirty = True
        logs.append("menu_recruit_nobles: synced price 200 -> 100 & clamped to free capacity when full")

    # 6. menu_executions_complete: zero sentiment when <= 20 on threaten option
    mec = m_map["menu_executions_complete"]["ops"]
    if mec[4] == s("gt", ":l0", 20) and mec[5] == s("val_sub", ":l0", 20) and mec[6] == s("try_end"):
        m_map["menu_executions_complete"]["ops"] = [
            *mec[:6],
            s("else_try"),
            s("assign", ":l0", 0),
            *mec[6:],
        ]
        dirty = True
        logs.append("menu_executions_complete: clamp revolutionary sentiment to 0 when <= 20")

    if dirty:
        wb.write_menus(menus)
    else:
        logs.append("menus.txt: already applied")
    return logs


def patch_dialogs(wb: WarbandModule) -> list[str]:
    """Phase 5C.4: Fix verified dialog arity & this_or_next bugs in mod/conversation.txt."""
    dialogs = wb.parse_dialogs()
    s = wb.stmt
    logs: list[str] = []
    dirty = False

    # 1. dlg:1605:cond:6 & dlg:1606:cond:3 -> store_random_in_range(:l0, 0, 3)
    if dialogs[1605]["conds"][6] == s("store_random_in_range", ":l0", 3):
        dialogs[1605]["conds"][6] = s("store_random_in_range", ":l0", 0, 3)
        dirty = True
        logs.append("dlg:1605: fixed store_random_in_range(:l0, 0, 3)")
    if dialogs[1606]["conds"][3] == s("store_random_in_range", ":l0", 3):
        dialogs[1606]["conds"][3] = s("store_random_in_range", ":l0", 0, 3)
        dirty = True
        logs.append("dlg:1606: fixed store_random_in_range(:l0, 0, 3)")

    # 2. dlg:2161:cond:3 -> store_faction_of_party(:l1, :l0)
    if dialogs[2161]["conds"][3] == s("store_faction_of_party", ":l1"):
        dialogs[2161]["conds"][3] = s("store_faction_of_party", ":l1", ":l0")
        dirty = True
        logs.append("dlg:2161: fixed missing :l0 in store_faction_of_party")

    # 3. dlg:1093:cons:2 -> remove stray this_or_next
    if dialogs[1093]["conseqs"][2] == s("this_or_next|troop_slot_eq", "$map_talk_troop", 82, 7):
        dialogs[1093]["conseqs"][2] = s("troop_slot_eq", "$map_talk_troop", 82, 7)
        dirty = True
        logs.append("dlg:1093: removed stray this_or_next on companion dismissal")

    # 4. dlg:626:cond -> call_script BEFORE this_or_next|party_slot_eq so player-owned centers pass
    c626 = dialogs[626]["conds"]
    if len(c626) == 7 and c626[3] == s("this_or_next|party_slot_eq", ":l0", 7, "trp_player"):
        dialogs[626]["conds"] = [
            c626[0], c626[1], c626[2],
            c626[4],  # call_script, script_dplmc_get_troop_standing_in_faction
            c626[3],  # this_or_next|party_slot_eq, :l0, 7, trp_player
            c626[5],  # ge, reg0, 50
            c626[6],  # str_store_party_name
        ]
        dirty = True
        logs.append("dlg:626: reordered call_script before this_or_next|party_slot_eq")

    if dirty:
        wb.write_dialogs(dialogs)
    else:
        logs.append("conversation.txt: already applied")
    return logs


def patch_presentations(wb: WarbandModule) -> list[str]:
    """Phase 5C.5: Fix dangling this_or_next in prsnt_budget_report."""
    prsnts = wb.parse_presentations()
    s = wb.stmt
    logs: list[str] = []
    dirty = False

    for p in prsnts:
        if p["id"] == "prsnt_budget_report":
            ti, stmts = p["triggers"][0]
            if (
                stmts[114] == s("this_or_next|eq", ":l15", "p_main_party")
                and stmts[115] == s("this_or_next|party_slot_eq", ":l15", 0, 33)
                and stmts[116] == s("assign", ":l18", 0)
            ):
                new_stmts = [
                    *stmts[:114],
                    *stmts[116:122],  # assign :l18 = 0; try_begin ... try_end
                    stmts[114],       # this_or_next|eq, :l15, p_main_party
                    stmts[115],       # this_or_next|party_slot_eq, :l15, 0, 33
                    *stmts[122:],     # this_or_next|eq, :l18, 1; eq, :l16, 1; val_add :l4, 1
                ]
                p["triggers"][0] = (ti, new_stmts)
                dirty = True
                logs.append("prsnt_budget_report: fixed mis-ordered this_or_next chain (scroll height under-allocation)")

    if dirty:
        wb.write_presentations(prsnts)
    else:
        logs.append("presentations.txt: already applied")
    return logs


def patch_mission_templates(wb: WarbandModule) -> list[str]:
    """
    Phase 5C.6: Fix mission_templates bugs:
      - mst_jacobhinds_arena_melee_fight:T10 -> fix 10000->24 loop, 1200->600 dist, 32..40->0..4 entry points
      - Ambient sound triggers across all MTs -> add this_or_next on (ge, :l2, 19) before (le, :l2, 6),
        and remove the shadowing always-true cicada else_try so snow/rainforest/desert ambiences actually play!
    """
    mts = wb.parse_mission_templates()
    s = wb.stmt
    logs: list[str] = []
    dirty = False

    # 1. mst_jacobhinds_arena_melee_fight:T10
    for mt in mts:
        if mt["id"] == "mst_jacobhinds_arena_melee_fight":
            ci, di, ri, conds, cons = mt["triggers"][10]
            if cons[7] == s("assign", ":l2", 10000):
                cons[7] = s("assign", ":l2", 24)
                cons[11] = s("store_random_in_range", ":l5", 0, 4)
                cons[15] = s("gt", ":l6", 600)
                dirty = True
                logs.append("mst_jacobhinds_arena_melee_fight:T10: fixed 10000-iter stutter & invalid entry points 32..40 -> 0..4")

    # 2. Ambient sound trigger fix across all MTs
    amb_fixed = 0
    for mt in mts:
        for t_idx, (ci, di, ri, conds, cons) in enumerate(mt["triggers"]):
            if (
                len(conds) == 1
                and conds[0] == s("eq", "$option_ambient_noise", 1)
                and len(cons) == 32
                and cons[5] == s("ge", ":l2", 19)
                and cons[6] == s("le", ":l2", 6)
                and cons[12] == s("play_sound", "snd_amb_cicada", 3)
            ):
                # Fix night check (add this_or_next to ge 19) AND remove the shadowing cicada branch (lines 8..12)
                # since the final fallback else_try (lines 29..30) already plays snd_amb_cicada!
                new_cons = [
                    *cons[:5],
                    s("this_or_next|ge", ":l2", 19),
                    cons[6],
                    cons[7],
                    *cons[13:],
                ]
                mt["triggers"][t_idx] = (ci, di, ri, conds, new_cons)
                amb_fixed += 1
                dirty = True
    if amb_fixed:
        logs.append(f"mission_templates.txt: fixed night & biome ambient sound triggers across {amb_fixed} mission templates")

    if dirty:
        wb.write_mission_templates(mts)
    else:
        logs.append("mission_templates.txt: already applied")
    return logs


def patch_strings(mod_dir: Path) -> list[str]:
    """Phase 5C.7: Fix malformed brace format tokens in strings.txt and quick_strings.txt."""
    logs: list[str] = []

    # strings.txt
    sp = mod_dir / "strings.txt"
    sdata = sp.read_bytes().decode("utf-8", errors="replace")
    old_s = "_(reg4?She:He}_"
    new_s = "_{reg4?She:He}_"
    if old_s in sdata:
        sdata = sdata.replace(old_s, new_s, 1)
        sp.write_bytes(sdata.encode("utf-8"))
        logs.append("strings.txt: fixed malformed (reg4?She:He} brace")
    else:
        logs.append("strings.txt: already applied")

    # quick_strings.txt
    qp = mod_dir / "quick_strings.txt"
    qdata = qp.read_bytes().decode("utf-8", errors="replace")
    q_reps = [
        ("((s5},_{s7})", "({s5},_{s7})"),
        ("{s9}{reg5?_and_the_lord_of_{s8}.:.\r\n", "{s9}{reg5?_and_the_lord_of_{s8}.:.}\r\n"),
        ("to_{reg65?her:him.\r\n", "to_{reg65?her:him}.\r\n"),
    ]
    q_cnt = 0
    for old_q, new_q in q_reps:
        if old_q in qdata:
            qdata = qdata.replace(old_q, new_q, 1)
            q_cnt += 1
    if q_cnt:
        qp.write_bytes(qdata.encode("utf-8"))
        logs.append(f"quick_strings.txt: fixed {q_cnt} malformed brace tokens")
    else:
        logs.append("quick_strings.txt: already applied")

    return logs


def main() -> None:
    mod_dir = REPO_ROOT / "mod"
    header_ops = REPO_ROOT / "tools" / "header_operations.py"
    wb = WarbandModule(mod_dir, header_ops)

    print("=== Applying Phase 5 Deep Codebase Audit Patches ===")
    for fn in (
        lambda: patch_troops(mod_dir, wb),
        lambda: patch_party_templates(mod_dir, wb),
        lambda: patch_items(mod_dir, wb),
        lambda: patch_scripts(wb),
        lambda: patch_simple_triggers(wb),
        lambda: patch_menus(wb),
        lambda: patch_dialogs(wb),
        lambda: patch_presentations(wb),
        lambda: patch_mission_templates(wb),
        lambda: patch_strings(mod_dir),
    ):
        for line in fn():
            print(" ", line)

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
