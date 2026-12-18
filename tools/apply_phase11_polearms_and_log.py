#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 11 Patcher (Polearm Close-Quarters Sidearms/AI & rgl_log Warning Cleanup).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Upgraded Pikemen & Spearmen Sidearms (`mod/troops.txt`):
     - Equipped all 49 upgraded/regular polearm-only infantry troops across every faction
       (Sayazn, Provinces, Qara-Shajan, Imaz/North/Great Ishtar, Qara-Kethem, Gashajin,
       Kasthind, Khaldim, Order of Sengahid, Kharisir, Mercenaries & Revolutionaries) with
       culturally appropriate 1H sidearms (`itm_arabian_sword_a/b/d`, `itm_scimitar`,
       `itm_sayazn_tulwar`, `itm_strange_short_sword`, `itm_sashud`, `itm_sayazn_kopis`,
       `itm_sayazn_long_dagger`, `itm_falchion`, `itm_butchering_knife`).

  2. Close-Quarters Polearm-to-Sidearm Switching AI (`mod/mission_templates.txt`):
     - Appended a lightweight `1.0s` spatial-grid trigger across all 15 land, siege, and
       naval battle mission templates (`mst_lead_charge`, `mst_village_raid`,
       `mst_village_attack_bandits`, `mst_castle_attack_walls_ladder`,
       `mst_castle_attack_walls_belfry`, `mst_castle_attack_walls_defenders_sally`,
       `mst_besiege_inner_battle_castle`, `mst_besiege_inner_battle_town_center`,
       `mst_quick_battle_battle`, `mst_quick_battle_siege`, `mst_bandit_lair`,
       `mst_ship_battle`, `mst_naval_battle`, `mst_select_naval`, `mst_sea_battle`):
       * Applies only to alive, unmounted, non-player, non-routing infantry carrying BOTH a
         non-banner/non-oar polearm (`itp_type_polearm`) and a 1H/2H melee sidearm, and only
         while wielding one of those two weapons (never interrupts firearm/bow aiming).
       * Switches polearm -> sidearm (and equips shield if carried) when a foot enemy closes
         within `2.6m` and no enemy cavalry is within `6.5m`.
       * Switches sidearm -> polearm when enemy cavalry rides within `6.5m` or no foot enemy
         remains within `4.2m` (clean hysteresis prevents weapon flickering).

  3. Dual-Deathcam Conflict, Bogus "You were defeated." Message & Fixed-Point Leak (`mod/mission_templates.txt`):
     - Across all mission templates with `$deathcam_on`:
       * Removed the misleading red `"You were defeated."` message from the `$deathcam_on`
         activation trigger (which fired 1s after knockout even when the player's army was
         still fighting and winning).
       * Appended `(set_fixed_point_multiplier, 100)` to the end of all 3 `$deathcam_on`
         triggers so `set_fixed_point_multiplier, 10000` never leaks into other battle triggers.
       * Guarded Diplomacy's overlapping `$g_dplmc_cam_activated` per-frame camera trigger with
         `(eq, $deathcam_on, 0)` and removed its conflicting duplicate WASD-hint line when
         `$deathcam_on` is present so the two deathcams stop fighting over `mission_cam_set_position`.

  4. Startup `rgl_log.txt` Missing Native Materials/Textures & Scene Prop / Particle Warnings:
     - `mod/module.ini`: Added `load_resource = textures` right after `load_mod_resource = sayazn_textures`
       and `load_resource = materials` right after `load_mod_resource = sayazn_materials` so Sayazn
       keeps 100% of its custom overrides (first-loaded wins) while restoring missing Native fallback
       materials/textures (`mail_and_plate`, `light_mail_and_plate`, `mail_shirt_a`, `mail_long_surcoat`,
       `ground_rocks_a`, `prt_text`, `outer_terrain_tree`, `gray`).
     - `mod/particle_systems.txt`: Fixed `psys_fall_leafs_a` mesh `prt_mesh_yellow_leaf_a` -> `prt_mesh_leaf`.
     - `mod/scene_props.txt`: Fixed all 11 missing `bo_*` collision bodies reported in `rgl_log.txt`:
       * `spr_blossom_11_b` -> `bo_blossom_11_a`; `spr_blossom_5_a/b/c/d` -> `bo_blossom_10_c`;
       * `spr_arena_block_j_a` -> `bo_arena_block_j`; `spr_tree_a01` -> `bo_new_tree_a`;
       * `spr_pr_colour_corner_house` -> `bo_pr_house_block_a`;
       * `spr_arena_underway_a`, `spr_arena_circle_a`, `spr_rope_bridge_15m`, `spr_tree_shelter_a` -> `0`.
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


# ---------------------------------------------------------------------------
# 1. troops.txt: give upgraded/regular polearm infantry culturally matched 1H sidearms
# ---------------------------------------------------------------------------

POLEARM_TROOP_SIDEARMS: dict[str, str] = {
    # Sayazn, Mercenaries & Kharisir
    "trp_mercenary_generic_pikemen": "itm_arabian_sword_d",
    "trp_swadian_militia": "itm_falchion",
    "trp_swadian_footman": "itm_arabian_sword_a",
    "trp_swadian_infantry": "itm_arabian_sword_b",
    "trp_swadian_sergeant": "itm_arabian_sword_d",
    "trp_swadian_armoured_pikemen": "itm_arabian_sword_d",
    "trp_swadian_special_halberdier": "itm_arabian_sword_d",
    "trp_swadian_rebel_pikeman": "itm_arabian_sword_a",
    "trp_old_sayazn_footman": "itm_arabian_sword_a",
    "trp_old_sayazn_pike": "itm_arabian_sword_d",
    "trp_old_sayazn_pike_elite": "itm_arabian_sword_d",
    # Sayaznid Provinces
    "trp_vaegir_veteran": "itm_arabian_sword_b",
    "trp_vaegir_infantry": "itm_scimitar",
    "trp_vaegir_guard": "itm_scimitar",
    # Qara-Shajan
    "trp_desert_khergit_warrior": "itm_arabian_sword_a",
    "trp_desert_khergit_ghazi": "itm_sayazn_tulwar",
    "trp_desert_khergit_strong_ghazi": "itm_sayazn_tulwar",
    # Imaz Ishtar, North Ishtar, Great Ishtar, Ishtar Mercs & Female
    "trp_nord_light_spearman": "itm_strange_short_sword",
    "trp_nord_spearman": "itm_strange_short_sword",
    "trp_nord_heavy_spearman": "itm_sashud",
    "trp_nord_hero_spear": "itm_sashud",
    "trp_north_nord_footman": "itm_strange_short_sword",
    "trp_north_nord_trained_footman": "itm_strange_short_sword",
    "trp_north_nord_warrior": "itm_sashud",
    "trp_great_nord_footman": "itm_strange_short_sword",
    "trp_great_nord_trained_footman": "itm_strange_short_sword",
    "trp_great_nord_swordsman": "itm_sashud",
    "trp_great_nord_spearman": "itm_sashud",
    "trp_mercenary_swordsman": "itm_strange_short_sword",
    "trp_mercenary_swordsman_elite": "itm_sashud",
    "trp_ishtar_female_spear": "itm_strange_short_sword",
    "trp_ishtar_female_heavy_spear": "itm_sashud",
    "trp_ishtar_female_elite_spear": "itm_sashud",
    "trp_rev_ishtar_spear": "itm_strange_short_sword",
    "trp_rev_ishtar_spear_female": "itm_strange_short_sword",
    # Qara-Kethem
    "trp_desert_nord_spearman": "itm_arabian_sword_a",
    "trp_desert_nord_pikeman": "itm_sayazn_kopis",
    # Gashajin
    "trp_rhodok_trained_spearman": "itm_sayazn_kopis",
    "trp_rhodok_shield_spearmen": "itm_sayazn_kopis",
    "trp_rhodok_veteran_spearman": "itm_sayazn_kopis",
    "trp_rhodok_sergeant": "itm_sayazn_kopis",
    # Kasthind
    "trp_sarranid_veteran_footman": "itm_arabian_sword_b",
    "trp_sarranid_infantry": "itm_arabian_sword_b",
    "trp_sarranid_guard": "itm_arabian_sword_b",
    # Khaldim
    "trp_khaldim_pikeman": "itm_scimitar",
    # Order of Sengahid
    "trp_nun_pikeman": "itm_sayazn_long_dagger",
    "trp_nun_lord": "itm_sayazn_long_dagger",
    # Peasant Revolutionaries
    "trp_rev_pike": "itm_butchering_knife",
    "trp_rev_pike_female": "itm_butchering_knife",
}


def _load_item_index_and_types() -> tuple[dict[str, int], dict[int, int]]:
    ilines = (MOD_DIR / "item_kinds1.txt").read_text(errors="replace").splitlines()
    name_to_idx: dict[str, int] = {}
    idx_to_type: dict[int, int] = {}
    idx = 0
    for ln in ilines[2:]:
        if ln.startswith(" itm_") or ln.startswith("itm_"):
            toks = ln.strip().split()
            iid = toks[0]
            nmesh = int(toks[3])
            iflags = int(toks[4 + 2 * nmesh])
            name_to_idx[iid] = idx
            idx_to_type[idx] = iflags & 0xFF
            idx += 1
    return name_to_idx, idx_to_type


def patch_troops() -> list[str]:
    item_idx, item_type = _load_item_index_and_types()
    for tid, iname in POLEARM_TROOP_SIDEARMS.items():
        assert iname in item_idx, f"Unknown sidearm item {iname} for {tid}"
        assert item_type[item_idx[iname]] == 2, f"Item {iname} is not 1H weapon (type={item_type[item_idx[iname]]})"

    p = MOD_DIR / "troops.txt"
    lines, eol = _read_lines_crlf(p)
    patched = 0
    found: set[str] = set()

    for i, ln in enumerate(lines):
        if not ln.startswith("trp_"):
            continue
        tid = ln.split()[0]
        if tid not in POLEARM_TROOP_SIDEARMS:
            continue
        found.add(tid)
        target_iid = item_idx[POLEARM_TROOP_SIDEARMS[tid]]

        inv_ln = lines[i + 1]
        lead_len = len(inv_ln) - len(inv_ln.lstrip(" "))
        lead = inv_ln[:lead_len]
        trail = " " if inv_ln.endswith(" ") else ""
        toks = inv_ln.split()
        assert len(toks) == 128, f"Unexpected inventory token count {len(toks)} on {tid}"

        # Idempotent check: already has this exact sidearm (or any 1H weapon)
        existing_ids = [int(toks[k]) for k in range(0, 128, 2) if int(toks[k]) >= 0]
        if target_iid in existing_ids or any(item_type.get(x) == 2 for x in existing_ids):
            continue

        # Insert into first empty (-1, 0) slot
        slot_pos = None
        for k in range(0, 128, 2):
            if int(toks[k]) == -1:
                slot_pos = k
                break
        assert slot_pos is not None, f"No empty inventory slot on {tid}"
        toks[slot_pos] = str(target_iid)
        toks[slot_pos + 1] = "0"
        lines[i + 1] = lead + " ".join(toks) + trail
        patched += 1

    missing = set(POLEARM_TROOP_SIDEARMS) - found
    assert not missing, f"Troops not found in troops.txt: {sorted(missing)}"

    if patched:
        _write_lines_crlf(p, lines, eol)
        return [f"troops.txt: equipped {patched} upgraded polearm/spear infantry troops with culturally matched 1H sidearms"]
    return [f"troops.txt: all {len(POLEARM_TROOP_SIDEARMS)} polearm/spear infantry troops already carry 1H sidearms"]


# ---------------------------------------------------------------------------
# 2. mission_templates.txt:
#    - Close-quarters polearm -> sidearm switching AI (1.0s spatial trigger)
#    - Dual-deathcam conflict, bogus "You were defeated." message & fixed_point leak
# ---------------------------------------------------------------------------

POLEARM_SWITCH_MTS = {
    "mst_lead_charge",
    "mst_village_raid",
    "mst_village_attack_bandits",
    "mst_castle_attack_walls_ladder",
    "mst_castle_attack_walls_belfry",
    "mst_castle_attack_walls_defenders_sally",
    "mst_besiege_inner_battle_castle",
    "mst_besiege_inner_battle_town_center",
    "mst_quick_battle_battle",
    "mst_quick_battle_siege",
    "mst_bandit_lair",
    "mst_ship_battle",
    "mst_naval_battle",
    "mst_select_naval",
    "mst_sea_battle",
}


def _build_polearm_switch_trigger(st) -> tuple[float, float, float, list[wb.Statement], list[wb.Statement]]:
    """
    1.0s trigger: unmounted AI infantry carrying both a polearm and a melee sidearm
    switch to their sidearm when an enemy on foot is within 2.6m (and no enemy
    cavalry is within 6.5m), and switch back to their polearm when enemy cavalry
    approaches within 6.5m or no foot enemy remains within 4.2m.
    Uses pos51/pos52 and restores fixed_point_multiplier=100.
    """
    cons = [
        st("set_fixed_point_multiplier", 100),
        st("try_for_agents", ":l0"),
        st("agent_is_alive", ":l0"),
        st("agent_is_human", ":l0"),
        st("agent_is_non_player", ":l0"),
        st("agent_get_horse", ":l1", ":l0"),
        st("lt", ":l1", 0),
        st("neg|agent_slot_eq", ":l0", 15, 1),
        st("assign", ":l5", -1),   # polearm item
        st("assign", ":l6", -1),   # 1H/2H sidearm item
        st("assign", ":l12", -1),  # shield item
        st("try_for_range", ":l2", 0, 4),
        st("agent_get_item_slot", ":l3", ":l0", ":l2"),
        st("gt", ":l3", 0),
        st("item_get_type", ":l4", ":l3"),
        st("try_begin"),
        st("eq", ":l4", 4),
        st("neq", ":l3", "itm_banner_yari"),
        st("neq", ":l3", "itm_banner_yari_2"),
        st("neq", ":l3", "itm_banner_yari_3"),
        st("neq", ":l3", "itm_sayazn_oar"),
        st("neq", ":l3", "itm_sayazn_oar_rightfacing"),
        st("assign", ":l5", ":l3"),
        st("else_try"),
        st("eq", ":l4", 2),
        st("assign", ":l6", ":l3"),
        st("else_try"),
        st("eq", ":l4", 3),
        st("lt", ":l6", 0),
        st("assign", ":l6", ":l3"),
        st("else_try"),
        st("eq", ":l4", 7),
        st("assign", ":l12", ":l3"),
        st("try_end"),
        st("try_end"),
        st("gt", ":l5", 0),
        st("gt", ":l6", 0),
        st("agent_get_wielded_item", ":l7", ":l0", 0),
        st("this_or_next|eq", ":l7", ":l5"),
        st("eq", ":l7", ":l6"),
        st("agent_get_position", 51, ":l0"),
        st("agent_get_team", ":l8", ":l0"),
        st("assign", ":l9", 0),    # foot enemy <= 2.6m
        st("assign", ":l10", 0),   # foot enemy <= 4.2m (hysteresis)
        st("assign", ":l11", 0),   # mounted enemy <= 6.5m
        st("try_for_agents", ":l13", 51, 650),
        st("agent_is_alive", ":l13"),
        st("agent_is_human", ":l13"),
        st("agent_get_team", ":l14", ":l13"),
        st("teams_are_enemies", ":l8", ":l14"),
        st("agent_get_position", 52, ":l13"),
        st("get_distance_between_positions", ":l15", 51, 52),
        st("agent_get_horse", ":l16", ":l13"),
        st("try_begin"),
        st("ge", ":l16", 0),
        st("assign", ":l11", 1),
        st("else_try"),
        st("le", ":l15", 260),
        st("assign", ":l9", 1),
        st("assign", ":l10", 1),
        st("else_try"),
        st("le", ":l15", 420),
        st("assign", ":l10", 1),
        st("try_end"),
        st("try_end"),
        st("try_begin"),
        st("eq", ":l7", ":l5"),
        st("eq", ":l9", 1),
        st("eq", ":l11", 0),
        st("agent_set_wielded_item", ":l0", ":l6"),
        st("try_begin"),
        st("gt", ":l12", 0),
        st("agent_set_wielded_item", ":l0", ":l12"),
        st("try_end"),
        st("else_try"),
        st("eq", ":l7", ":l6"),
        st("this_or_next|eq", ":l11", 1),
        st("eq", ":l10", 0),
        st("agent_set_wielded_item", ":l0", ":l5"),
        st("try_end"),
        st("try_end"),
    ]
    return (1.0, 0.0, 0.0, [], cons)


def patch_mission_templates(mod: wb.WarbandModule) -> list[str]:
    mts = mod.parse_mission_templates()
    st = mod.stmt
    fmt = lambda b: mod.format_block(b).splitlines()
    log: list[str] = []
    dirty = False

    polearm_added = 0
    defeated_msg_removed = 0
    fp_restored = 0
    dplmc_cam_guarded = 0
    dplmc_hint_cleaned = 0

    polearm_trig = _build_polearm_switch_trigger(st)

    for mt in mts:
        mt_id = mt["id"]
        triggers = mt["triggers"]
        has_deathcam = any(
            "deathcam_on" in (mod.format_block(cond) + "\n" + mod.format_block(cons))
            for _, _, _, cond, cons in triggers
        )

        # 2a. Fix dual-deathcam conflicts, bogus "You were defeated." message, and fixed_point_multiplier=10000 leak
        for ti, (ci, di, ri, cond, cons) in enumerate(triggers):
            cond_fl = fmt(cond)
            cons_fl = fmt(cons)
            changed = False

            # Deathcam triggers setting fixed_point_multiplier to 10000
            if cons_fl and "(set_fixed_point_multiplier, 10000)" in cons_fl[0] and any("deathcam_on" in l for l in cond_fl):
                # Remove bogus red "You were defeated." message on knockout activation
                new_cons = list(cons)
                for k, l in enumerate(cons_fl):
                    if '(display_message, @"You were defeated.", 16711680)' in l:
                        del new_cons[k]
                        defeated_msg_removed += 1
                        changed = True
                        break
                # Restore fixed_point_multiplier to 100 at end so it never leaks to other triggers
                new_fl = fmt(new_cons)
                if "(set_fixed_point_multiplier, 100)" not in new_fl[-1]:
                    new_cons.append(st("set_fixed_point_multiplier", 100))
                    fp_restored += 1
                    changed = True
                cons = new_cons

            # Diplomacy camera per-frame trigger: disable when mouse $deathcam_on == 1 so the two cameras don't fight
            if (
                has_deathcam
                and ci == 0.0
                and any("(eq, $g_dplmc_cam_activated, 1)" in l for l in cond_fl)
                and not any("(eq, $deathcam_on, 0)" in l for l in cond_fl)
            ):
                cond = list(cond) + [st("eq", "$deathcam_on", 0)]
                dplmc_cam_guarded += 1
                changed = True

            # Diplomacy knockout hint: remove duplicate conflicting WASD/numpad hint line when mouse deathcam is present
            if has_deathcam and any("$g_dplmc_cam_activated, 1" in l for l in cons_fl):
                new_cons = list(cons)
                for k, l in enumerate(cons_fl):
                    if "To watch the fight you can use 'w, a, s, d, numpad" in l:
                        del new_cons[k]
                        dplmc_hint_cleaned += 1
                        changed = True
                        break
                cons = new_cons

            if changed:
                triggers[ti] = (ci, di, ri, cond, cons)
                dirty = True

        # 2b. Append close-quarters polearm -> sidearm switching trigger on all 15 battle/siege/naval MTs
        if mt_id in POLEARM_SWITCH_MTS:
            already = any(
                "itm_sayazn_oar_rightfacing" in mod.format_block(cons) and "agent_set_wielded_item" in mod.format_block(cons)
                for _, _, _, _, cons in triggers
            )
            if not already:
                triggers.append(polearm_trig)
                polearm_added += 1
                dirty = True

    if dirty:
        mod.write_mission_templates(mts)

    if polearm_added:
        log.append(f"mission_templates.txt: added close-quarters polearm->sidearm switching trigger to {polearm_added} battle/siege/naval MTs")
    else:
        log.append(f"mission_templates.txt: polearm->sidearm switching trigger already present on all {len(POLEARM_SWITCH_MTS)} MTs")

    if defeated_msg_removed or fp_restored or dplmc_cam_guarded or dplmc_hint_cleaned:
        log.append(
            f"mission_templates.txt: fixed dual-deathcam conflicts "
            f"(removed {defeated_msg_removed} bogus 'You were defeated.' msgs, restored fixed_point=100 in {fp_restored} triggers, "
            f"guarded {dplmc_cam_guarded} overlapping Diplomacy camera triggers, cleaned {dplmc_hint_cleaned} duplicate cam hints)"
        )
    else:
        log.append("mission_templates.txt: deathcam fixes already applied")

    return log


# ---------------------------------------------------------------------------
# 3. module.ini: add Native textures & materials fallbacks AFTER Sayazn's overrides
# ---------------------------------------------------------------------------

def patch_module_ini() -> list[str]:
    p = MOD_DIR / "module.ini"
    lines, eol = _read_lines_crlf(p)
    added: list[str] = []

    has_native_tex = any(ln.strip() == "load_resource = textures" for ln in lines)
    has_native_mat = any(ln.strip() == "load_resource = materials" for ln in lines)

    if not has_native_tex:
        idx = next(i for i, ln in enumerate(lines) if ln.strip() == "load_mod_resource = sayazn_textures")
        lines.insert(idx + 1, "load_resource = textures")
        added.append("load_resource = textures (after sayazn_textures)")

    if not has_native_mat:
        idx = next(i for i, ln in enumerate(lines) if ln.strip() == "load_mod_resource = sayazn_materials")
        lines.insert(idx + 1, "load_resource = materials")
        added.append("load_resource = materials (after sayazn_materials)")

    if added:
        _write_lines_crlf(p, lines, eol)
        return [f"module.ini: added Native fallback loads ({', '.join(added)}) preserving Sayazn override priority"]
    return ["module.ini: Native textures/materials fallback loads already present"]


# ---------------------------------------------------------------------------
# 4. particle_systems.txt: fix missing prt_mesh_yellow_leaf_a -> prt_mesh_leaf
# ---------------------------------------------------------------------------

def patch_particle_systems() -> list[str]:
    p = MOD_DIR / "particle_systems.txt"
    lines, eol = _read_lines_crlf(p)
    fixed = 0
    for i, ln in enumerate(lines):
        if ln.startswith("psys_fall_leafs_a ") and "prt_mesh_yellow_leaf_a" in ln:
            lines[i] = ln.replace("prt_mesh_yellow_leaf_a", "prt_mesh_leaf", 1)
            fixed += 1
    if fixed:
        _write_lines_crlf(p, lines, eol)
        return ["particle_systems.txt: fixed psys_fall_leafs_a mesh prt_mesh_yellow_leaf_a -> prt_mesh_leaf"]
    return ["particle_systems.txt: psys_fall_leafs_a mesh already fixed"]


# ---------------------------------------------------------------------------
# 5. scene_props.txt: fix 11 missing bo_* collision bodies logged in rgl_log.txt
# ---------------------------------------------------------------------------

SCENE_PROP_BODY_FIXES: dict[str, tuple[str, str]] = {
    "spr_blossom_11_b": ("bo_blossom_11_b", "bo_blossom_11_a"),
    "spr_blossom_5_b": ("bo_blossom_5_b", "bo_blossom_10_c"),
    "spr_blossom_5_a": ("bo_blossom_5_a", "bo_blossom_10_c"),
    "spr_blossom_5_d": ("bo_blossom_5_d", "bo_blossom_10_c"),
    "spr_blossom_5_c": ("bo_blossom_5_c", "bo_blossom_10_c"),
    "spr_pr_colour_corner_house": ("bo_pr_corner_house", "bo_pr_house_block_a"),
    "spr_tree_a01": ("bo_tree_a01", "bo_new_tree_a"),
    "spr_arena_block_j_a": ("bo_arena_block_j_a", "bo_arena_block_j"),
    "spr_arena_underway_a": ("bo_arena_underway_a", "0"),
    "spr_arena_circle_a": ("bo_arena_circle_a", "0"),
    "spr_rope_bridge_15m": ("bo_rope_bridge_15m", "0"),
    "spr_tree_shelter_a": ("bo_tree_shelter_a", "0"),
}


def patch_scene_props() -> list[str]:
    p = MOD_DIR / "scene_props.txt"
    lines, eol = _read_lines_crlf(p)
    fixed = 0
    for i, ln in enumerate(lines):
        if not ln.startswith("spr_"):
            continue
        toks = ln.split()
        spr = toks[0]
        if spr in SCENE_PROP_BODY_FIXES:
            old_bo, new_bo = SCENE_PROP_BODY_FIXES[spr]
            if len(toks) >= 5 and toks[4] == old_bo:
                trail = " " if ln.endswith(" ") else ""
                toks[4] = new_bo
                lines[i] = " ".join(toks) + trail
                fixed += 1
    if fixed:
        _write_lines_crlf(p, lines, eol)
        return [f"scene_props.txt: repaired {fixed} missing collision bodies reported in rgl_log.txt"]
    return [f"scene_props.txt: all {len(SCENE_PROP_BODY_FIXES)} collision body fixes already applied"]


def main() -> None:
    mod = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    logs: list[str] = []
    logs.extend(patch_troops())
    logs.extend(patch_mission_templates(mod))
    logs.extend(patch_module_ini())
    logs.extend(patch_particle_systems())
    logs.extend(patch_scene_props())

    print("=== Phase 11 Summary (Polearm Sidearms/AI & rgl_log Cleanup) ===")
    for entry in logs:
        print(f"  - {entry}")


if __name__ == "__main__":
    main()
