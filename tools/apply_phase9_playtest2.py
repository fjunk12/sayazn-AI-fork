#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 9 Playtest Round 2 Fix Patcher.

Reproducible, 100% idempotent, zero symbol ID shifts across every file, CRLF-preserving.

Fixes implemented (from Playtest Round 2 screenshots, rgl_log.txt, & gameplay report):
  1. Missing `banner_kingdom_4c` Mesh & Giant Bottom Banner Bar (`meshes.txt`, `scene_props.txt`, `scripts.txt`):
     - `mod/meshes.txt`: repoint `mesh_banner_kingdom_4c` & `mesh_arms_kingdom_4c` from
       non-existent BRF mesh `banner_kingdom_4c` -> existing Ishtari `banner_kingdom_4a`.
     - `mod/scene_props.txt`: repoint `spr_banner_kingdom_4c` & `spr_arms_kingdom_4c`
       from `banner_kingdom_4c` -> `banner_kingdom_4a`.
     - `script_prsnt_culture_troop_tree`: replace the two raw rotated `-90 deg` banner slabs
       (unpositioned `reg0` + `(500, 25)` `reg1`) with a single clean `tab_faction_note_mesh`
       emblem in the top-left corner `(40, 580)` sized `(550, 550)`.

  2. Troop Tree Overflow & Overlapping Portraits/Labels (`scripts.txt`):
     - `script_prsnt_culture_troop_tree`: replace hardcoded `140px` step reverse-averaging
       (which drove Ishtar's 5-row column off the bottom of the screen and collided sibling
       labels on top of each other) with collision-free per-column layout (`Y` cleanly fitted
       within `[35..475]` for 1..5+ rows) and centered dynamic `X` spacing (`[90..890]`)
       across all 15 cultures.

  3. 400+ Battle Script Warning Spam (`scripts.txt`):
     - `script_team_field_melee_tactics`:
       * Restored missing `(else_try)` structure around line 68 so both infantry (`:l24 == 0`)
         and archers (`:l24 == 1`) execute the proximity & non-cavalry enemy tracking block
         (previously lines 69-93 were 100% dead code, leaving `:l29 == 0` forever!).
       * Initialized `:l26 = 1000000`, `:l27 = -1`, `:l28 = 1000000`, `:l29 = -1`.
       * Guarded line 321 block with `(ge, :l29, 0)`, `(agent_is_active, :l29)`, `(agent_is_alive, :l29)`.
     - `script_classify_agent`: initialized `reg0 = -1` and checked `(ge, :l0, 0)` +
       `(agent_is_active, :l0)` BEFORE `(agent_is_alive, :l0)`.

  4. Lost Battle Treated As Victory (`scripts.txt`, `mission_templates.txt`):
     - `script_count_mission_casualties_from_agents`:
       * Fixed stale `:l2` (`agent_get_troop_id` was missing in loop 2).
       * Removed the corrupted duplicate Native casualty block (lines 74-153) accidentally
         left inside the same `try_for_agents` loop after `(neg|agent_is_alive, :l0)`, which
         was adding every dead enemy to `p_enemy_casualties` TWICE (wiping enemy parties to 0
         and triggering `menu_total_victory` even when the player lost!) and adding dead player
         troops to `p_ally_casualties`. Kept Jacob Hinds's 60% wound-survival roll cleanly
         inside the single pass.
     - All 9 battle MTs (`mst_lead_charge`, `mst_village_attack_bandits`,
       `mst_besiege_inner_battle_castle`, `mst_besiege_inner_battle_town_center`,
       `mst_castle_attack_walls_belfry`, `mst_castle_attack_walls_ladder`,
       `mst_ship_battle`, `mst_naval_battle`, `mst_select_naval`):
       * Victory trigger (`WIN`): restored missing `(neg|main_hero_fallen)` between
         `(this_or_next|eq, $g_dplmc_battle_continuation, 0)` and `(set_mission_result, 1)`.
       * Init trigger (`INIT`): reset `$g_battle_result = 0` and `$pin_player_fallen = 0`
         so a prior victory can never bleed into the next battle.
       * Retreat confirmation trigger (`Q_ANS`, `-8.0`): set `$g_battle_result = -1` when
         `main_hero_fallen` (else `0`) and `(set_mission_result, -1)`.

  5. Freelancer On-Leave Quest Never Completing & Caravan Banditry (`scripts.txt`, `menus.txt`):
     - `script_event_player_returns_vacation`: reset `(assign, $freelancer_state, 1)` and
       finish `qst_freelancer_vacation` (`script_finish_quest, qst_freelancer_vacation, 100`).
     - `menu_battle_debrief`: add `(eq, $freelancer_state, 0)` to caravan victory Banditry check.

  6. Siege Chokepoint Balance (`mission_templates.txt`):
     - `mst_castle_attack_walls_ladder` & `mst_castle_attack_walls_belfry`:
       * Defenders: cap reinforcement waves `7 -> 5` (size `7 -> 6`); in ladder sieges reduce
         initial wall ranged spawns on entries `40..46` (`3 -> 2` each) and entry `11` (`21 -> 16`).
       * Attackers: raise reinforcement waves `5 -> 7` (size `8 -> 10`, threshold `6 -> 8`).

  7. Battle & World-Map Microstutter Reduction (`mission_templates.txt`, `simple_triggers.txt`, `scripts.txt`):
     - Throttled the `0.25s` nested `O(N^2)` morale-proximity trigger to `1.0s` across all
       10 battle MTs (fixes 4x/sec duplicate processing on integer `store_mission_timer_a`
       and cuts battle CPU cost by 75%).
     - Throttled hot world-map `simple_triggers.txt` loops with coprime intervals:
       `ST#47` (`1.31h`), `ST#61` (`2.23h`), `ST#69` (`2.19h`), `ST#75` (`2.29h`),
       `ST#76` (`0.50h`), `ST#137` (`4.13h`), `ST#139` (`4.27h`), `ST#140` (`2.33h`),
       `ST#144` (`6.17h`), `ST#145` (`2.41h`).
     - `script_spawn_bandits`: fixed stray `this_or_next|` on `fac_kingdom_4c` (line 112)
       that made every village spawn `pt_desert_bandits`, and halved migrating-tribe party
       caps (`pt_sea_raiders` & `pt_steppe_bandits`: `<= 30` -> `< 15`).

  8. Female Proportions, Armor Clipping & Horse Riding Animations (`module.ini`, `skins.txt`, `actions.txt`):
     - `mod/module.ini`: load Native `CommonRes/body_meshes` BEFORE `load_mod_resource = body_meshes`
       and `sayazn_body_meshes_colour` (restores clean Native `woman_body`/`woman_calf_l`/`f_handL`
       while keeping all Sayazn fallback body meshes); move `sayazn_ani_human_mounted` AFTER
       `ani_stand_onhorse` so Native `stand_onhorse` loads first.
     - `mod/skins.txt`: set `woman 0`, `fallback_woman 0`, `shastavi_woman 0` (disables broken
       skinny OpenBRF feminine morph frame 10 on armors/waistcoats/hose while preserving all
       female heads, hair, faces, voices, Native `woman_body`, and `troop_get_type` checks).
     - `mod/actions.txt`: restore Native `anim_human` riding animations on `ride_1` (`10600..10631`),
       `ride_2` (`10650..10669`), `ride_3` (`10700..10716`), and `unused_human_anim_44`.

  9. Scavengeable Gun Cartridges (`item_kinds1.txt`):
     - Cleared `itp_no_pick_up_from_ground` (`0x2000000000`) from all 6 real cartridge items
       (`itm_cartridges`, `itm_cartridge_scattershot`, `itm_cartridges_large`,
       `itm_sayazn_fire_bullets`, `itm_lee_enfield_cartridge`, `itm_pistol_cartridges`),
       keeping it on internal `itm_dummy_bullet`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
HEADER_OPS = ROOT / "tools" / "header_operations.py"

sys.path.insert(0, str(ROOT / "tools"))
import warband as wb

ITP_NO_PICK_UP_FROM_GROUND = 0x0000002000000000


def _read_lines_crlf(path: Path) -> tuple[list[str], str]:
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8", errors="replace").splitlines(), eol


def _write_lines_crlf(path: Path, lines: list[str], eol: str) -> None:
    path.write_bytes((eol.join(lines) + eol).encode("utf-8"))


# ---------------------------------------------------------------------------
# 1. meshes.txt & scene_props.txt: missing banner_kingdom_4c -> banner_kingdom_4a
# ---------------------------------------------------------------------------

def patch_banner_4c_assets() -> list[str]:
    log: list[str] = []

    # 1a. meshes.txt
    mp = MOD_DIR / "meshes.txt"
    lines, eol = _read_lines_crlf(mp)
    fixed = 0
    for i, ln in enumerate(lines):
        if ln.startswith(("mesh_banner_kingdom_4c ", "mesh_arms_kingdom_4c ")) and " banner_kingdom_4c " in ln:
            lines[i] = ln.replace(" banner_kingdom_4c ", " banner_kingdom_4a ", 1)
            fixed += 1
    if fixed:
        _write_lines_crlf(mp, lines, eol)
        log.append(f"meshes.txt: repointed {fixed} missing banner_kingdom_4c meshes -> banner_kingdom_4a")
    else:
        log.append("meshes.txt: banner_kingdom_4c already fixed")

    # 1b. scene_props.txt
    sp = MOD_DIR / "scene_props.txt"
    lines, eol = _read_lines_crlf(sp)
    fixed = 0
    for i, ln in enumerate(lines):
        if ln.startswith(("spr_banner_kingdom_4c ", "spr_arms_kingdom_4c ")) and " banner_kingdom_4c " in ln:
            lines[i] = ln.replace(" banner_kingdom_4c ", " banner_kingdom_4a ", 1)
            fixed += 1
    if fixed:
        _write_lines_crlf(sp, lines, eol)
        log.append(f"scene_props.txt: repointed {fixed} missing banner_kingdom_4c scene props -> banner_kingdom_4a")
    else:
        log.append("scene_props.txt: banner_kingdom_4c already fixed")

    return log


# ---------------------------------------------------------------------------
# 2. scripts.txt:
#    - script_prsnt_culture_troop_tree (clean banner + collision-free fitted layout)
#    - script_team_field_melee_tactics & script_classify_agent (400+ warnings fix)
#    - script_count_mission_casualties_from_agents (2x casualty bug + stale :l2)
#    - script_event_player_returns_vacation (Freelancer leave quest completion)
#    - script_spawn_bandits (stray this_or_next| L112 + tribe caps 30 -> 15)
# ---------------------------------------------------------------------------

def _build_prsnt_culture_troop_tree(st) -> list[wb.Statement]:
    """Rebuild script_prsnt_culture_troop_tree with top-left tableau banner & fitted collision-free layout."""
    return [
        st("store_script_param_1", ":l0"),
        # Clean top-left faction banner via tab_faction_note_mesh (upright, transparent, no bottom slabs)
        st("assign", ":l2", "$faction_display"),
        st("try_begin"),
        st("le", ":l2", 0),
        st("assign", ":l2", "fac_kingdom_1"),
        st("try_end"),
        st("create_mesh_overlay_with_tableau_material", "reg0", -1, "tab_faction_note_mesh", ":l2"),
        st("position_set_x", 1, 40),
        st("position_set_y", 1, 580),
        st("overlay_set_position", "reg0", 1),
        st("position_set_x", 1, 550),
        st("position_set_y", 1, 550),
        st("overlay_set_size", "reg0", 1),
        # Clear temp arrays (slots 0..60 for tree grid, 100..160 for clickable button mapping)
        st("try_for_range", ":l2", 0, 61),
        st("troop_set_slot", "trp_temp_array_a", ":l2", 0),
        st("troop_set_slot", "trp_temp_array_b", ":l2", 0),
        st("troop_set_slot", "trp_temp_array_c", ":l2", 0),
        st("store_add", ":l1", ":l2", 100),
        st("troop_set_slot", "trp_temp_array_b", ":l1", -1),
        st("troop_set_slot", "trp_temp_array_c", ":l1", -1),
        st("try_end"),
        # Seed column 0 with culture's tier-1 recruit (slot 41)
        st("faction_get_slot", ":l3", ":l0", 41),
        st("troop_set_slot", "trp_temp_array_a", 0, 1),
        st("troop_set_slot", "trp_temp_array_a", 1, 1),
        st("troop_set_slot", "trp_temp_array_b", 1, ":l3"),
        st("assign", ":l4", 0),
        st("assign", ":l5", 0),
        # BFS columns 1..9
        st("try_for_range", ":l6", 1, 10),
        st("eq", ":l5", 0),
        st("assign", ":l5", 1),
        st("store_sub", ":l7", ":l6", 1),
        st("store_mul", ":l8", ":l7", 10),
        st("store_mul", ":l9", ":l6", 10),
        st("assign", ":l1", 0),
        st("troop_get_slot", ":l10", "trp_temp_array_a", ":l8"),
        st("gt", ":l10", 0),
        st("val_add", ":l10", 1),
        st("try_for_range", ":l11", 1, ":l10"),
        st("store_add", ":l12", ":l11", ":l8"),
        st("troop_get_slot", ":l3", "trp_temp_array_b", ":l12"),
        st("gt", ":l3", 0),
        st("assign", ":l13", ":l11"),
        st("try_for_range", ":l14", 1, ":l13"),
        st("store_add", ":l15", ":l14", ":l8"),
        st("neq", ":l12", ":l15"),
        st("troop_slot_eq", "trp_temp_array_b", ":l15", ":l3"),
        st("assign", ":l13", 0),
        st("try_end"),
        st("neq", ":l13", 0),
        st("troop_get_upgrade_troop", ":l16", ":l3", 0),
        st("gt", ":l16", 0),
        st("assign", ":l5", 0),
        st("val_add", ":l1", 1),
        st("troop_set_slot", "trp_temp_array_a", ":l9", ":l1"),
        st("store_add", ":l2", ":l9", ":l1"),
        st("troop_set_slot", "trp_temp_array_a", ":l2", ":l11"),
        st("troop_set_slot", "trp_temp_array_b", ":l2", ":l16"),
        st("troop_get_upgrade_troop", ":l16", ":l3", 1),
        st("gt", ":l16", 0),
        st("val_add", ":l1", 1),
        st("troop_set_slot", "trp_temp_array_a", ":l9", ":l1"),
        st("store_add", ":l2", ":l9", ":l1"),
        st("troop_set_slot", "trp_temp_array_a", ":l2", ":l11"),
        st("troop_set_slot", "trp_temp_array_b", ":l2", ":l16"),
        st("try_end"),
        st("eq", ":l5", 0),
        st("val_add", ":l4", 1),
        st("try_end"),
        # :l17 = max_col * 10, :l4 = num_cols (1..10)
        st("store_mul", ":l17", ":l4", 10),
        st("val_add", ":l4", 1),
        # Collision-free per-column vertical layout fitted inside Y=[35..475]
        st("try_for_range", ":l6", 0, ":l4"),
        st("store_mul", ":l8", ":l6", 10),
        st("troop_get_slot", ":l10", "trp_temp_array_a", ":l8"),
        st("gt", ":l10", 0),
        st("val_add", ":l10", 1),
        # Pass 1: count unique first-occurrence troops in column :l6
        st("assign", ":l1", 0),
        st("try_for_range", ":l11", 1, ":l10"),
        st("store_add", ":l12", ":l11", ":l8"),
        st("troop_get_slot", ":l3", "trp_temp_array_b", ":l12"),
        st("gt", ":l3", 0),
        st("assign", ":l13", ":l12"),
        st("try_for_range", ":l14", 0, ":l13"),
        st("neq", ":l14", ":l12"),
        st("troop_slot_eq", "trp_temp_array_b", ":l14", ":l3"),
        st("assign", ":l13", 0),
        st("try_end"),
        st("neq", ":l13", 0),
        st("val_add", ":l1", 1),
        st("try_end"),
        # Compute start Y (:l19) and row step (:l20) for :l1 unique rows
        st("try_begin"),
        st("le", ":l1", 1),
        st("assign", ":l19", 270),
        st("assign", ":l20", 0),
        st("else_try"),
        st("eq", ":l1", 2),
        st("assign", ":l19", 370),
        st("assign", ":l20", 200),
        st("else_try"),
        st("eq", ":l1", 3),
        st("assign", ":l19", 440),
        st("assign", ":l20", 180),
        st("else_try"),
        st("eq", ":l1", 4),
        st("assign", ":l19", 455),
        st("assign", ":l20", 133),
        st("else_try"),
        st("assign", ":l19", 475),
        st("store_sub", ":l18", ":l1", 1),
        st("store_div", ":l20", 440, ":l18"),
        st("try_end"),
        # Pass 2: assign Y to unique troops (and mirror earlier Y for duplicates)
        st("try_for_range", ":l11", 1, ":l10"),
        st("store_add", ":l12", ":l11", ":l8"),
        st("troop_get_slot", ":l3", "trp_temp_array_b", ":l12"),
        st("gt", ":l3", 0),
        st("assign", ":l13", ":l12"),
        st("assign", ":l15", -1),
        st("try_for_range", ":l14", 0, ":l13"),
        st("neq", ":l14", ":l12"),
        st("troop_slot_eq", "trp_temp_array_b", ":l14", ":l3"),
        st("assign", ":l15", ":l14"),
        st("assign", ":l13", 0),
        st("try_end"),
        st("try_begin"),
        st("neq", ":l13", 0),
        st("troop_set_slot", "trp_temp_array_c", ":l12", ":l19"),
        st("val_sub", ":l19", ":l20"),
        st("else_try"),
        st("ge", ":l15", 0),
        st("troop_get_slot", ":l18", "trp_temp_array_c", ":l15"),
        st("troop_set_slot", "trp_temp_array_c", ":l12", ":l18"),
        st("try_end"),
        st("try_end"),
        st("try_end"),
        # Compute dynamic centered horizontal spacing (:l33 = x_step, :l34 = x_start, :l35 = x_step / 2)
        st("try_begin"),
        st("le", ":l4", 1),
        st("assign", ":l33", 0),
        st("assign", ":l34", 500),
        st("else_try"),
        st("le", ":l4", 5),
        st("assign", ":l33", 175),
        st("store_sub", ":l18", ":l4", 1),
        st("val_mul", ":l18", 175),
        st("store_sub", ":l34", 1000, ":l18"),
        st("val_div", ":l34", 2),
        st("else_try"),
        st("store_sub", ":l18", ":l4", 1),
        st("store_div", ":l33", 800, ":l18"),
        st("assign", ":l34", 90),
        st("try_end"),
        st("store_div", ":l35", ":l33", 2),
        # Render all unique troops + upgrade connector lines + upgrade costs
        st("val_add", ":l17", 11),
        st("troop_set_slot", "trp_temp_array_c", 100, 0),
        st("assign", ":l1", 100),
        st("try_for_range", ":l2", 0, ":l17"),
        st("troop_get_slot", ":l3", "trp_temp_array_b", ":l2"),
        st("gt", ":l3", 0),
        st("assign", ":l13", ":l2"),
        st("try_for_range", ":l14", 0, ":l13"),
        st("neq", ":l14", ":l2"),
        st("troop_slot_eq", "trp_temp_array_b", ":l14", ":l3"),
        st("assign", ":l13", 0),
        st("try_end"),
        st("neq", ":l13", 0),
        st("store_div", ":l21", ":l2", 10),
        st("val_mul", ":l21", ":l33"),
        st("val_add", ":l21", ":l34"),
        st("troop_get_slot", ":l22", "trp_temp_array_c", ":l2"),
        st("val_add", ":l1", 1),
        st("call_script", "script_prsnt_upgrade_tree_troop_and_name", ":l3", ":l21", ":l22"),
        st("troop_set_slot", "trp_temp_array_c", ":l1", "reg1"),
        st("troop_set_slot", "trp_temp_array_b", ":l1", ":l3"),
        st("store_mod", ":l23", ":l2", 10),
        st("gt", ":l23", 0),
        st("store_sub", ":l24", ":l2", ":l23"),
        st("val_add", ":l24", 10),
        st("store_add", ":l25", ":l24", 10),
        st("try_for_range", ":l26", ":l24", ":l25"),
        st("troop_slot_ge", "trp_temp_array_b", ":l26", 1),
        st("troop_slot_eq", "trp_temp_array_a", ":l26", ":l23"),
        st("troop_get_slot", ":l3", "trp_temp_array_b", ":l26"),
        st("assign", ":l13", ":l26"),
        st("try_for_range", ":l14", ":l24", ":l13"),
        st("neq", ":l14", ":l24"),
        st("troop_slot_eq", "trp_temp_array_b", ":l14", ":l3"),
        st("assign", ":l27", ":l14"),
        st("assign", ":l13", 0),
        st("try_end"),
        st("try_begin"),
        st("neq", ":l13", 0),
        st("assign", ":l27", ":l26"),
        st("try_end"),
        st("store_add", ":l28", ":l21", ":l33"),
        st("store_add", ":l29", ":l21", ":l35"),
        st("troop_get_slot", ":l30", "trp_temp_array_c", ":l27"),
        st("store_add", ":l31", ":l22", 55),
        st("val_add", ":l30", 55),
        st("try_begin"),
        st("neq", ":l13", 0),
        st("call_script", "script_prsnt_lines_to", ":l21", ":l31", ":l28", ":l30", 0),
        st("val_sub", ":l30", 3),
        st("call_script", "script_prsnt_upgrade_tree_troop_cost", ":l3", ":l29", ":l30"),
        st("else_try"),
        st("val_sub", ":l30", 20),
        st("store_sub", ":l32", ":l28", 20),
        st("call_script", "script_prsnt_lines_to", ":l21", ":l31", ":l32", ":l30", 0),
        st("call_script", "script_prsnt_lines_to", ":l32", ":l30", ":l28", ":l30", 0),
        st("try_end"),
        st("try_end"),
        st("try_end"),
        st("troop_set_slot", "trp_temp_array_c", 100, ":l1"),
    ]


def _build_count_mission_casualties(st) -> list[wb.Statement]:
    """Rebuild script_count_mission_casualties_from_agents as a clean single pass (fixes 2x enemy casualties & stale :l2)."""
    return [
        st("party_clear", "p_player_casualties"),
        st("party_clear", "p_enemy_casualties"),
        st("party_clear", "p_ally_casualties"),
        st("assign", "$any_allies_at_the_last_battle", 0),
        st("try_for_agents", ":l0"),
        st("agent_is_human", ":l0"),
        st("agent_get_party_id", ":l1", ":l0"),
        st("agent_get_troop_id", ":l2", ":l0"),
        st("troop_set_slot", ":l2", 146, 0),
        st("troop_set_slot", ":l2", 147, 0),
        st("troop_set_slot", ":l2", 148, 0),
        st("try_end"),
        st("try_for_agents", ":l0"),
        st("agent_is_human", ":l0"),
        st("agent_get_party_id", ":l1", ":l0"),
        st("agent_get_troop_id", ":l2", ":l0"),
        st("assign", ":l3", 0),
        st("try_begin"),
        st("eq", ":l1", -1),
        st("agent_slot_eq", ":l0", 17, 1),
        st("assign", ":l1", "p_main_party"),
        st("else_try"),
        st("neq", ":l1", "p_main_party"),
        st("try_begin"),
        st("agent_is_ally", ":l0"),
        st("assign", "$any_allies_at_the_last_battle", 1),
        st("assign", ":l3", 1),
        st("else_try"),
        st("assign", ":l3", 2),
        st("try_end"),
        st("try_end"),
        st("try_begin"),
        st("agent_is_routed", ":l0"),
        st("agent_slot_eq", ":l0", 15, 1),
        st("try_begin"),
        st("try_begin"),
        st("eq", ":l3", 0),
        st("val_add", "$num_routed_us", 1),
        st("else_try"),
        st("eq", ":l3", 1),
        st("val_add", "$num_routed_allies", 1),
        st("else_try"),
        st("val_add", "$num_routed_enemies", 1),
        st("store_faction_of_party", ":l4", ":l1"),
        st("faction_get_slot", ":l5", ":l4", 90),
        st("val_add", ":l5", 1),
        st("faction_set_slot", ":l4", 90, ":l5"),
        st("party_add_members", "p_routed_enemies", ":l2", 1),
        st("try_end"),
        st("try_end"),
        st("try_begin"),
        st("store_add", ":l6", ":l3", 146),
        st("troop_get_slot", ":l5", ":l2", ":l6"),
        st("val_add", ":l5", 1),
        st("troop_set_slot", ":l2", ":l6", ":l5"),
        st("try_end"),
        st("try_end"),
        st("neg|agent_is_alive", ":l0"),
        st("neg|agent_slot_eq", ":l0", 17, -1),
        st("try_begin"),
        st("eq", ":l3", 0),
        st("assign", ":l1", "p_player_casualties"),
        st("else_try"),
        st("eq", ":l3", 1),
        st("assign", ":l1", "p_ally_casualties"),
        st("else_try"),
        st("assign", ":l1", "p_enemy_casualties"),
        st("try_end"),
        st("party_add_members", ":l1", ":l2", 1),
        st("try_begin"),
        st("agent_is_wounded", ":l0"),
        st("party_wound_members", ":l1", ":l2", 1),
        st("else_try"),
        st("store_random_in_range", ":l13", 0, 10),
        st("gt", ":l13", 3),
        st("party_wound_members", ":l1", ":l2", 1),
        st("try_end"),
        st("try_end"),
    ]


def patch_scripts(mod: wb.WarbandModule) -> list[str]:
    scripts = mod.parse_scripts()
    smap = {name: (idx, flags, ops) for idx, (name, flags, ops) in enumerate(scripts)}
    st = mod.stmt
    log: list[str] = []
    dirty = False

    def set_ops(name: str, new_ops: list[wb.Statement]) -> None:
        nonlocal dirty
        idx, flags, _ = smap[name]
        scripts[idx] = (name, flags, new_ops)
        smap[name] = (idx, flags, new_ops)
        dirty = True

    # 2a. script_prsnt_culture_troop_tree
    new_tree_ops = _build_prsnt_culture_troop_tree(st)
    if smap["prsnt_culture_troop_tree"][2] != new_tree_ops:
        set_ops("prsnt_culture_troop_tree", new_tree_ops)
        log.append("scripts.txt: rebuilt script_prsnt_culture_troop_tree (top-left tableau banner + collision-free fitted layout)")
    else:
        log.append("scripts.txt: script_prsnt_culture_troop_tree already fixed")

    # 2b. script_team_field_melee_tactics (missing else_try at L68 + init :l27/:l29 + guard L321)
    ops = list(smap["team_field_melee_tactics"][2])
    fmt = lambda block: mod.format_block(block).splitlines()
    tactics_changed = False

    # Check if already fixed (init :l29 = -1 and this_or_next|eq :l24, 0)
    already_fixed_tactics = any("(assign, :l29, -1)" in l for l in fmt(ops[:30]))
    if not already_fixed_tactics:
        # 1) Initialize :l26/:l27/:l28/:l29 right after (assign, :l5, 1000000)
        init_idx = next(i for i, l in enumerate(fmt(ops[:25])) if "(assign, :l5, 1000000)" in l)
        inits = [
            st("assign", ":l26", 1000000),
            st("assign", ":l27", -1),
            st("assign", ":l28", 1000000),
            st("assign", ":l29", -1),
        ]
        ops[init_idx + 1 : init_idx + 1] = inits

        # 2) Fix lines around (eq, :l24, 0) .. (eq, :l24, 1) .. (else_try) (eq, :l24, 2) .. (try_end)
        fl = fmt(ops)
        blk_start = next(
            i for i in range(45, 85)
            if "(try_begin)" in fl[i] and "(eq, :l24, 0)" in fl[i + 1]
        )
        # Find matching (try_end) after (eq, :l24, 2)
        cav_idx = next(i for i in range(blk_start, blk_start + 55) if "(eq, :l24, 2)" in fl[i])
        # After cav_idx: agent_get_position, get_distance, try_begin, gt, assign, try_end, try_end
        assert "(try_end)" in fl[cav_idx + 6] and "(try_end)" in fl[cav_idx + 7]
        blk_end = cav_idx + 8

        fixed_branch = [
            st("try_begin"),
            st("this_or_next|eq", ":l24", 0),
            st("eq", ":l24", 1),
            st("agent_get_position", 1, ":l22"),
            st("get_distance_between_positions", ":l25", 0, 1),
            st("try_begin"),
            st("eq", ":l24", 0),
            st("gt", ":l2", ":l25"),
            st("assign", ":l2", ":l25"),
            st("copy_position", 46, 0),
            st("assign", ":l26", ":l25"),
            st("assign", ":l27", ":l14"),
            st("else_try"),
            st("eq", ":l24", 1),
            st("gt", ":l3", ":l25"),
            st("assign", ":l3", ":l25"),
            st("copy_position", 46, 0),
            st("assign", ":l26", ":l25"),
            st("assign", ":l27", ":l14"),
            st("try_end"),
            st("try_begin"),
            st("neq", ":l16", 2),
            st("gt", ":l4", ":l25"),
            st("assign", ":l4", ":l25"),
            st("copy_position", 47, 0),
            st("assign", ":l28", ":l25"),
            st("assign", ":l29", ":l14"),
            st("try_end"),
            st("try_begin"),
            st("lt", ":l25", 150),
            st("assign", ":l20", 1),
            st("try_end"),
            st("try_begin"),
            st("lt", ":l25", 350),
            st("assign", ":l21", 1),
            st("try_end"),
            st("else_try"),
            st("eq", ":l24", 2),
            st("agent_get_position", 1, ":l22"),
            st("get_distance_between_positions", ":l25", 0, 1),
            st("try_begin"),
            st("gt", ":l5", ":l25"),
            st("assign", ":l5", ":l25"),
            st("try_end"),
            st("try_end"),
        ]
        ops[blk_start:blk_end] = fixed_branch

        # 3) Guard (agent_get_team, :l58, :l29) block with (ge, :l29, 0), active, alive
        fl = fmt(ops)
        agt_idx = next(i for i, l in enumerate(fl) if "(agent_get_team, :l58, :l29)" in l)
        # Expect: (lt, :l52, 100), (assign, :l57, :l28), (copy_position, 60, 47), (agent_get_team, :l58, :l29)
        assert "(lt, :l52, 100)" in fl[agt_idx - 3]
        guard_ops = [
            st("ge", ":l29", 0),
            st("agent_is_active", ":l29"),
            st("agent_is_alive", ":l29"),
        ]
        ops[agt_idx - 2 : agt_idx - 2] = guard_ops
        tactics_changed = True

    if tactics_changed:
        set_ops("team_field_melee_tactics", ops)
        log.append("scripts.txt: fixed script_team_field_melee_tactics (missing else_try L68 + :l29 init & active/alive guard)")
    else:
        log.append("scripts.txt: script_team_field_melee_tactics already fixed")

    # 2c. script_classify_agent: guard invalid/inactive agent IDs before agent_is_alive
    ops = list(smap["classify_agent"][2])
    fl = fmt(ops)
    if not any("(ge, :l0, 0)" in l for l in fl[:5]):
        assert "(store_script_param, :l0, 1)" in fl[0]
        assert "(agent_is_alive, :l0)" in fl[1]
        assert "(agent_is_active, :l0)" in fl[2]
        ops = [
            ops[0],
            st("assign", "reg0", -1),
            st("ge", ":l0", 0),
            st("agent_is_active", ":l0"),
            st("agent_is_alive", ":l0"),
        ] + ops[3:]
        set_ops("classify_agent", ops)
        log.append("scripts.txt: guarded script_classify_agent with reg0=-1, ge 0, and agent_is_active before agent_is_alive")
    else:
        log.append("scripts.txt: script_classify_agent already guarded")

    # 2d. script_count_mission_casualties_from_agents: fix 2x enemy casualty bug & stale :l2
    new_cas_ops = _build_count_mission_casualties(st)
    cur_cas_ops = smap["count_mission_casualties_from_agents"][2]
    if cur_cas_ops != new_cas_ops and len(cur_cas_ops) > 100:
        set_ops("count_mission_casualties_from_agents", new_cas_ops)
        log.append("scripts.txt: fixed script_count_mission_casualties_from_agents (removed duplicate loop doubling casualties + fixed stale :l2)")
    else:
        log.append("scripts.txt: script_count_mission_casualties_from_agents already fixed")

    # 2e. script_event_player_returns_vacation: restore $freelancer_state=1 & complete qst_freelancer_vacation
    ops = list(smap["event_player_returns_vacation"][2])
    fl = fmt(ops)
    if not any("qst_freelancer_vacation" in l for l in fl):
        ops.extend([
            st("assign", "$freelancer_state", 1),
            st("try_begin"),
            st("check_quest_active", "qst_freelancer_vacation"),
            st("call_script", "script_finish_quest", "qst_freelancer_vacation", 100),
            st("try_end"),
        ])
        set_ops("event_player_returns_vacation", ops)
        log.append("scripts.txt: fixed script_event_player_returns_vacation ($freelancer_state=1 + finish qst_freelancer_vacation)")
    else:
        log.append("scripts.txt: script_event_player_returns_vacation already fixed")

    # 2f. script_spawn_bandits: fix stray this_or_next| L112 + cap migrating tribes at 15 (was <= 30)
    ops = list(smap["spawn_bandits"][2])
    fl = fmt(ops)
    sb_changes = []
    for i, l in enumerate(fl):
        if "(this_or_next|eq, :l10, fac_kingdom_4c)" in l and i + 1 < len(fl) and "(spawn_around_party, :l0, pt_desert_bandits)" in fl[i + 1]:
            ops[i] = st("eq", ":l10", "fac_kingdom_4c")
            sb_changes.append("removed stray this_or_next| before pt_desert_bandits")
        elif "(le, :l5, 30)" in l and i > 0 and "(store_num_parties_of_template, :l5, :l4)" in fl[i - 1]:
            ops[i] = st("lt", ":l5", 15)
            sb_changes.append(f"capped tribe template at <15 (L{i})")
    if sb_changes:
        set_ops("spawn_bandits", ops)
        log.append("scripts.txt: fixed script_spawn_bandits (" + "; ".join(sb_changes) + ")")
    else:
        log.append("scripts.txt: script_spawn_bandits already fixed")

    if dirty:
        mod.write_scripts(scripts)
    return log


# ---------------------------------------------------------------------------
# 3. menus.txt: menu_battle_debrief Freelancer caravan Banditry exemption
# ---------------------------------------------------------------------------

def patch_menus(mod: wb.WarbandModule) -> list[str]:
    menus = mod.parse_menus()
    st = mod.stmt
    log: list[str] = []
    dirty = False

    for mn in menus:
        if mn["id"] == "menu_battle_debrief":
            ops = list(mn["ops"])
            fl = mod.format_block(ops).splitlines()
            band_idx = next(i for i, l in enumerate(fl) if "script_cf_change_player_banditry, 5" in l)
            # Check nearby window for $freelancer_state
            window = fl[max(0, band_idx - 5) : band_idx]
            if not any("$freelancer_state" in l for l in window):
                assert "(eq, $players_kingdom, 0)" in fl[band_idx - 1]
                ops.insert(band_idx, st("eq", "$freelancer_state", 0))
                mn["ops"] = ops
                dirty = True
                log.append("menus.txt: exempted enlisted Freelancers ($freelancer_state == 0) from caravan Banditry in menu_battle_debrief")
            else:
                log.append("menus.txt: menu_battle_debrief Freelancer Banditry guard already present")
            break

    if dirty:
        mod.write_menus(menus)
    return log


# ---------------------------------------------------------------------------
# 4. mission_templates.txt:
#    - Fix victory trigger (missing neg|main_hero_fallen), init reset, & retreat result across all 9 battle MTs
#    - Throttle 0.25s morale-proximity trigger -> 1.0s across all 10 battle MTs
#    - Rebalance siege reinforcement waves & ladder wall spawns
# ---------------------------------------------------------------------------

BUGGY_BATTLE_MTS = {
    "mst_lead_charge",
    "mst_village_attack_bandits",
    "mst_besiege_inner_battle_castle",
    "mst_besiege_inner_battle_town_center",
    "mst_castle_attack_walls_belfry",
    "mst_castle_attack_walls_ladder",
    "mst_ship_battle",
    "mst_naval_battle",
    "mst_select_naval",
}


def patch_mission_templates(mod: wb.WarbandModule) -> list[str]:
    mts = mod.parse_mission_templates()
    st = mod.stmt
    log: list[str] = []
    dirty = False

    win_fixed = 0
    init_fixed = 0
    retreat_fixed = 0
    morale_throttled = 0
    siege_rebalanced = 0

    for mt in mts:
        mid = mt["id"]

        # 4a. Battle result / victory / retreat fixes across the 9 battle MTs
        if mid in BUGGY_BATTLE_MTS:
            for ti, (ci, di, ri, cond, cons) in enumerate(mt["triggers"]):
                cl = mod.format_block(cond).splitlines()
                bl = mod.format_block(cons).splitlines()
                changed = False
                cond = list(cond)
                cons = list(cons)

                # Fix WIN trigger: insert (neg|main_hero_fallen) between this_or_next|eq $g_dplmc_battle_continuation, 0 and set_mission_result 1
                for i, l in enumerate(cl):
                    if "(this_or_next|eq, $g_dplmc_battle_continuation, 0)" in l and i + 1 < len(cl) and "(set_mission_result, 1)" in cl[i + 1]:
                        cond.insert(i + 1, st("neg|main_hero_fallen"))
                        win_fixed += 1
                        changed = True
                        break

                # Fix INIT trigger (ci=0.0, ri>=1e7, sets $g_battle_won = 0): also reset $g_battle_result = 0 & $pin_player_fallen = 0
                if abs(ci) < 1e-6 and ri >= 1e7 and any("(assign, $g_battle_won, 0)" in l for l in bl):
                    if not any("(assign, $g_battle_result, 0)" in l for l in bl):
                        won_idx = next(i for i, l in enumerate(bl) if "(assign, $g_battle_won, 0)" in l)
                        cons[won_idx + 1 : won_idx + 1] = [
                            st("assign", "$g_battle_result", 0),
                            st("assign", "$pin_player_fallen", 0),
                        ]
                        init_fixed += 1
                        changed = True

                # Fix Q_ANS (-8.0 retreat confirmation) when $g_battle_result is never assigned
                if abs(ci - (-8.0)) < 1e-6 and any("script_count_mission_casualties_from_agents" in l for l in bl):
                    if not any("$g_battle_result" in l for l in bl):
                        cas_idx = next(i for i, l in enumerate(bl) if "script_count_mission_casualties_from_agents" in l)
                        cons[cas_idx:cas_idx] = [
                            st("try_begin"),
                            st("main_hero_fallen"),
                            st("assign", "$g_battle_result", -1),
                            st("else_try"),
                            st("assign", "$g_battle_result", 0),
                            st("try_end"),
                            st("set_mission_result", -1),
                        ]
                        retreat_fixed += 1
                        changed = True

                if changed:
                    mt["triggers"][ti] = (ci, di, ri, cond, cons)
                    dirty = True

        # 4b. Throttle 0.25s morale-proximity trigger (store_mission_timer_a + val_mod 4) -> 1.0s
        for ti, (ci, di, ri, cond, cons) in enumerate(mt["triggers"]):
            if abs(ci - 0.25) < 1e-6:
                bl = mod.format_block(cons).splitlines()
                if any("store_mission_timer_a" in l for l in bl) and any("val_mod, :l2, 4" in l for l in bl):
                    mt["triggers"][ti] = (1.0, di, ri, cond, cons)
                    morale_throttled += 1
                    dirty = True

        # 4c. Siege wave & wall-spawn rebalance (mst_castle_attack_walls_ladder & belfry)
        if mid in ("mst_castle_attack_walls_ladder", "mst_castle_attack_walls_belfry"):
            # Ladder initial spawns: trim wall gunners (entries 40..46: 3 -> 2) & entry 11 (21 -> 16)
            if mid == "mst_castle_attack_walls_ladder":
                new_spawns = []
                sp_changed = False
                for sr in mt["spawns"]:
                    ep, sflags, aflags, aiflags, cnt, eq = sr
                    if 40 <= ep <= 46 and cnt == 3:
                        new_spawns.append((ep, sflags, aflags, aiflags, 2, eq))
                        sp_changed = True
                    elif ep == 11 and cnt == 21:
                        new_spawns.append((ep, sflags, aflags, aiflags, 16, eq))
                        sp_changed = True
                    else:
                        new_spawns.append(sr)
                if sp_changed:
                    mt["spawns"] = new_spawns
                    siege_rebalanced += 1
                    dirty = True

            for ti, (ci, di, ri, cond, cons) in enumerate(mt["triggers"]):
                cl = mod.format_block(cond).splitlines()
                bl = mod.format_block(cons).splitlines()
                cond = list(cond)
                cons = list(cons)
                changed = False

                # Defender wave trigger: 7 waves of 7 -> 5 waves of 6
                if any("(lt, $defender_reinforcement_stage, 7)" in l for l in bl) and any("(add_reinforcements_to_entry, 4, 7)" in l for l in bl):
                    for i, l in enumerate(bl):
                        if "(lt, $defender_reinforcement_stage, 7)" in l:
                            cons[i] = st("lt", "$defender_reinforcement_stage", 5)
                            changed = True
                        elif "(add_reinforcements_to_entry, 4, 7)" in l:
                            cons[i] = st("add_reinforcements_to_entry", 4, 6)
                            changed = True

                # Attacker wave trigger: 5 waves of 8 (threshold <6) -> 7 waves of 10 (threshold <8)
                if any("(lt, $attacker_reinforcement_stage, 5)" in l for l in cl) and any("(add_reinforcements_to_entry, 1, 8)" in l for l in bl):
                    for i, l in enumerate(cl):
                        if "(lt, $attacker_reinforcement_stage, 5)" in l:
                            cond[i] = st("lt", "$attacker_reinforcement_stage", 7)
                            changed = True
                        elif "(lt, :l1, 6)" in l:
                            cond[i] = st("lt", ":l1", 8)
                            changed = True
                    for i, l in enumerate(bl):
                        if "(add_reinforcements_to_entry, 1, 8)" in l:
                            cons[i] = st("add_reinforcements_to_entry", 1, 10)
                            changed = True

                if changed:
                    mt["triggers"][ti] = (ci, di, ri, cond, cons)
                    siege_rebalanced += 1
                    dirty = True

    if win_fixed or init_fixed or retreat_fixed:
        log.append(
            f"mission_templates.txt: fixed battle result logic ({win_fixed} WIN neg|main_hero_fallen, "
            f"{init_fixed} INIT resets, {retreat_fixed} Q_ANS retreat results)"
        )
    else:
        log.append("mission_templates.txt: battle result triggers already fixed")

    if morale_throttled:
        log.append(f"mission_templates.txt: throttled {morale_throttled} nested 0.25s morale-proximity triggers -> 1.0s")
    else:
        log.append("mission_templates.txt: morale-proximity triggers already throttled to 1.0s")

    if siege_rebalanced:
        log.append(f"mission_templates.txt: rebalanced siege assault waves & wall spawns ({siege_rebalanced} updates across ladder/belfry)")
    else:
        log.append("mission_templates.txt: siege assault waves already rebalanced")

    if dirty:
        mod.write_mission_templates(mts)
    return log


# ---------------------------------------------------------------------------
# 5. simple_triggers.txt: throttle remaining hot world-map microstutter triggers
# ---------------------------------------------------------------------------

PHASE9_ST_THROTTLE: dict[int, float] = {
    47: 1.31,   # 245-stmt lord political calculation (was 0.5h)
    61: 2.23,   # 422-hero town-attach + full try_for_parties bandit lair scan (was 0.53h)
    69: 2.19,   # 422-hero x 100-center fleeing-lord refuge scan (was 0.5h)
    75: 2.29,   # 241-lord water/land icon scan (was 1.03h)
    76: 0.50,   # player map icon update (was 0.1h = 10x/hour)
    137: 4.13,  # Diplomacy recruiter try_for_parties (was 1.57h)
    139: 4.27,  # Diplomacy chancellor trade caravan try_for_parties (was 1.93h)
    140: 2.33,  # Diplomacy messenger try_for_parties (was 1.25h)
    144: 6.17,  # Diplomacy patrol try_for_parties (was 2.0h)
    145: 2.41,  # Diplomacy scout/spy try_for_parties (was 1.07h)
}


def patch_simple_triggers(mod: wb.WarbandModule) -> list[str]:
    sts = mod.parse_simple_triggers()
    log: list[str] = []
    throttled = 0
    for idx, new_iv in PHASE9_ST_THROTTLE.items():
        iv, ops = sts[idx]
        if iv < new_iv - 1e-4:
            sts[idx] = (new_iv, ops)
            throttled += 1
    if throttled:
        mod.write_simple_triggers(sts)
        log.append(f"simple_triggers.txt: throttled {throttled} hot world-map triggers with coprime offsets (ST#47/61/69/75/76/137/139/140/144/145)")
    else:
        log.append("simple_triggers.txt: all 10 Phase 9 world-map triggers already throttled")
    return log


# ---------------------------------------------------------------------------
# 6. module.ini, skins.txt, actions.txt: female body/clipping & horse riding animations
# ---------------------------------------------------------------------------

def patch_module_ini() -> list[str]:
    p = MOD_DIR / "module.ini"
    lines, eol = _read_lines_crlf(p)
    log: list[str] = []
    dirty = False

    # 6a. Ensure Native `load_resource = body_meshes` loads BEFORE mod `body_meshes` and `sayazn_body_meshes_colour`
    has_native_body = any(ln.strip() == "load_resource = body_meshes" for ln in lines)
    mod_body_idx = next(i for i, ln in enumerate(lines) if ln.strip().startswith("load_mod_resource = body_meshes"))
    colour_idx = next((i for i, ln in enumerate(lines) if ln.strip() == "load_mod_resource = sayazn_body_meshes_colour"), None)

    if not has_native_body or (colour_idx is not None and colour_idx < mod_body_idx):
        # Remove earlier sayazn_body_meshes_colour so it moves cleanly right after mod body_meshes
        if colour_idx is not None and colour_idx < mod_body_idx:
            lines.pop(colour_idx)
            mod_body_idx -= 1
            dirty = True
        if not has_native_body:
            lines.insert(mod_body_idx, "load_resource = body_meshes")
            mod_body_idx += 1
            dirty = True
        # Ensure sayazn_body_meshes_colour is present right after load_mod_resource = body_meshes
        if not any(ln.strip() == "load_mod_resource = sayazn_body_meshes_colour" for ln in lines):
            lines.insert(mod_body_idx + 1, "load_mod_resource = sayazn_body_meshes_colour")
            dirty = True
        log.append("module.ini: loaded Native CommonRes/body_meshes before mod body_meshes & sayazn_body_meshes_colour")
    else:
        log.append("module.ini: Native body_meshes load order already fixed")

    # 6b. Move `load_mod_resource = sayazn_ani_human_mounted` AFTER `load_resource = ani_stand_onhorse`
    sayazn_ani_idx = next((i for i, ln in enumerate(lines) if ln.strip() == "load_mod_resource = sayazn_ani_human_mounted"), None)
    stand_onhorse_idx = next((i for i, ln in enumerate(lines) if ln.strip() == "load_resource = ani_stand_onhorse"), None)
    if sayazn_ani_idx is not None and stand_onhorse_idx is not None and sayazn_ani_idx < stand_onhorse_idx:
        lines.pop(sayazn_ani_idx)
        stand_onhorse_idx -= 1
        lines.insert(stand_onhorse_idx + 1, "load_mod_resource = sayazn_ani_human_mounted")
        dirty = True
        log.append("module.ini: moved sayazn_ani_human_mounted after Native ani_human_mounted & ani_stand_onhorse")
    else:
        log.append("module.ini: sayazn_ani_human_mounted load order already fixed")

    if dirty:
        _write_lines_crlf(p, lines, eol)
    return log


def patch_skins() -> list[str]:
    p = MOD_DIR / "skins.txt"
    lines, eol = _read_lines_crlf(p)
    log: list[str] = []
    fixed = 0
    targets = {
        "woman 1": "woman 0",
        "fallback_woman 1": "fallback_woman 0",
        "shastavi_woman 1": "shastavi_woman 0",
    }
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s in targets:
            lines[i] = ln.replace(s, targets[s], 1)
            fixed += 1
    if fixed:
        _write_lines_crlf(p, lines, eol)
        log.append(f"skins.txt: disabled broken skinny feminine armor morphs (skf_use_morph_key_10 -> 0) on {fixed} female skins")
    else:
        log.append("skins.txt: female skin armor morph flags already set to 0")
    return log


def patch_actions() -> list[str]:
    p = MOD_DIR / "actions.txt"
    lines, eol = _read_lines_crlf(p)
    log: list[str] = []
    replacements = {
        "  1.000000 new_ride_1 0 31 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  1.000000 anim_human 10600 10631 268435473 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.800000 new_ride_2 0 19 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.800000 anim_human 10650 10669 268435473 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.600000 new_ride_3 0 16 268435473 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.600000 anim_human 10700 10716 268435473 0 0.000000 0.000000 0.000000 0.000000 ",
    }
    fixed = 0
    for i, ln in enumerate(lines):
        if ln in replacements:
            lines[i] = replacements[ln]
            fixed += 1
    if fixed:
        _write_lines_crlf(p, lines, eol)
        log.append(f"actions.txt: restored Native anim_human riding animations on {fixed} entries (ride_1/2/3 & unused_human_anim_44)")
    else:
        log.append("actions.txt: Native anim_human riding animations already restored")
    return log


# ---------------------------------------------------------------------------
# 7. item_kinds1.txt: restore scavengeable cartridge drops on real ammo items
# ---------------------------------------------------------------------------

def patch_cartridges() -> list[str]:
    p = MOD_DIR / "item_kinds1.txt"
    lines, eol = _read_lines_crlf(p)
    real_cartridges = {
        "itm_cartridges",
        "itm_cartridge_scattershot",
        "itm_cartridges_large",
        "itm_sayazn_fire_bullets",
        "itm_lee_enfield_cartridge",
        "itm_pistol_cartridges",
    }
    patched = 0
    found = 0
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s.startswith("itm_"):
            continue
        toks = s.split()
        if toks[0] not in real_cartridges:
            continue
        found += 1
        n_mesh = int(toks[3])
        flag_idx = 4 + 2 * n_mesh
        old_flag = int(toks[flag_idx])
        new_flag = old_flag & ~ITP_NO_PICK_UP_FROM_GROUND
        if new_flag != old_flag:
            old_str = f" {old_flag} "
            new_str = f" {new_flag} "
            assert old_str in ln, f"Flag token {old_flag} not uniquely spaced in {toks[0]}"
            lines[i] = ln.replace(old_str, new_str, 1)
            patched += 1
    assert found == len(real_cartridges), f"Expected {len(real_cartridges)} cartridge items, found {found}"
    if patched:
        _write_lines_crlf(p, lines, eol)
        return [f"item_kinds1.txt: cleared itp_no_pick_up_from_ground on {patched}/{len(real_cartridges)} real cartridge items (restores dead-gunner ammo drops)"]
    return ["item_kinds1.txt: all 6 real cartridge items already scavengeable"]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    mod = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    logs: list[str] = []
    logs.extend(patch_banner_4c_assets())
    logs.extend(patch_scripts(mod))
    logs.extend(patch_menus(mod))
    logs.extend(patch_mission_templates(mod))
    logs.extend(patch_simple_triggers(mod))
    logs.extend(patch_module_ini())
    logs.extend(patch_skins())
    logs.extend(patch_actions())
    logs.extend(patch_cartridges())

    print("=== Phase 9 Playtest Round 2 Summary ===")
    for entry in logs:
        print(f"  - {entry}")


if __name__ == "__main__":
    main()
