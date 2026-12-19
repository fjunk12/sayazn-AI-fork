#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 12 Patcher (Looter Retreat Exploit, Freelancer Defeat Re-Enlist & Microstutter Fixes).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Looter Early-Escape Free-Victory Exploit & Riderless-Horse Defeat Bug:
     - `mod/scripts.txt` (`script_party_count_members_with_full_health`):
       * Fixed Warband engine bug where `(party_is_active, :l0)` returns FALSE for static
         `pf_disabled` scratch parties (`p_temp_party`..`p_freelancer_party_backup`, including
         `p_collective_enemy`, `p_collective_ally`, `p_collective_friends`) and left `reg0`
         stale from the previous call (causing solo player retreat from looters to read
         `p_collective_enemy` fit count = 0 and jump straight to `menu_total_victory`).
       * Moved `(assign, reg0, 0)` before `(try_begin)` and accepted either `(party_is_active, :l0)`
         or `(is_between, :l0, p_temp_party, p_zendar)`.
     - `mod/mission_templates.txt` (all 12 battle MTs with `main_hero_fallen` living-ally loops):
       * Inserted `(agent_is_human, :l1)` inside the `try_for_agents` ally loop so a solo
         mounted player's riderless horse no longer counts as a living ally blocking defeat.

  2. Freelancer Defeated Commander Re-Enlist Quest, XP Preservation & Leave Countdown Fixes:
     - `mod/triggers.txt` (`T#36` — enlisted party defeated):
       * Changed `$freelancer_state` transition from `0` (wiped enlistment) to `2` (detached/rejoin),
         preserving `$player_cur_troop` rank and promotion XP baseline (`trp_player` slot `110`).
       * Starts the existing unused `qst_freelancer_captured` quest ("Enlisted: Captured") with a
         30-day rejoin timer (`trp_player` slot `150` = 30, slot `151` = 1) and calls
         `(rest_for_hours, 0, 0, 0)`.
       * Guards the jump to `menu_captivity_start_wilderness` on `$g_enemy_party > 0` and
         `(party_is_active, $g_enemy_party)` so auto-resolve defeats never jump into an invalid
         captivity menu.
     - `mod/triggers.txt` (`T#40` — `$freelancer_state == 2` daily countdown):
       * Fixed off-by-one `(is_between, :l0, 1, 5)` -> `(is_between, :l0, 1, 6)` and `eq 0` -> `le 0`
         (previously skipped day 5 and froze the timer forever).
       * Pauses countdown while player is captive (`$g_player_is_captive == 1`), while commander is
         captive (`troop_slot_ge, $enlisted_lord, 8, 0`), or while commander has no active field
         party yet (`slot 10 <= 0` or inactive).
       * Cleanly discharges without desertion penalty if commander is exiled/no longer a kingdom hero.
     - `mod/scripts.txt` (`script_event_player_returns_vacation`, `script_event_player_discharge`,
       `script_event_player_deserts`):
       * `event_player_returns_vacation`: updates `qst_freelancer_enlisted` slot `8` to the
         commander's newly respawned `$enlisted_party` and completes `qst_freelancer_captured`
         when active.
       * `event_player_discharge` / `event_player_deserts`: properly finish/fail
         `qst_freelancer_vacation` and `qst_freelancer_captured` if active.
     - `mod/conversation.txt`:
       * `dlg:2237` (`ask_return_from_leave`): requires commander to have an active field party
         (`slot 10 > 0` and `party_is_active`) before re-attaching.
       * `dlg:3761`: clears `p_freelancer_party_backup` before copying, sets `$g_infinite_camping = 1`,
         calls `(rest_for_hours_interactive, 8760, 5, 1)`, and sets `$g_leave_encounter = 1` on
         field encounters (`$talk_context == 2`).
       * `dlg:2234` & `dlg:2235`: fixes `"like_to_like_to"` typo.

  3. Battle & World-Map Microstutter Elimination (Single-Thread Engine Hitch Fixes):
     - Battle scripts (`mod/scripts.txt`):
       * `script_team_field_melee_tactics`: eliminated `O(N^2)` nested `try_for_agents` (175k+ inner
         iterations/sec in large battles) by using freshly computed battlegroup centers (`pos54..56`)
         for mid/far range plus a `5.0m` spatial `(try_for_agents, :l22, 0, 500)` for exact close-range
         distances and melee contact counts (`<1.5m`, `<3.5m`).
       * `script_form_infantry` & `script_form_cavalry`: eliminated 35x full-battlefield agent sweeps
         by caching valid formation member agent IDs and levels in `trp_temp_array_a` / `trp_temp_array_b`
         during the single initial pass.
       * `script_apply_death_effect_on_courage_scores`: initialized `pos0` to the fallen agent's
         position, used `100m` spatial `(try_for_agents, :l3, 0, 10000)`, hoisted base courage delta
         out of the loop, and skipped opposite-side agents before position/distance math.
     - Battle triggers (`mod/mission_templates.txt`):
       * PBOD player-formation triggers (`lead_charge:T85`, `village_raid:T82`,
         `quick_battle_battle:T84`): gated `script_store_battlegroup_data` on at least one active
         player formation (`$infantry_formation_type` / `$cavalry_formation_type` /
         `$archer_formation_type != 0`), eliminating redundant 1Hz full-battlefield scans.
       * Musket-square cavalry slowdown triggers (10 battle MTs, `ci=1.1s`): pre-scanned
         `trp_jacobhinds_form_musket_square_size[1..50]` once per tick before looping agents so
         mounted units skip 50×4 troop slot reads whenever no squares exist, and throttled `1.1s -> 1.5s`.
       * Phase 11 polearm sidearm-switcher triggers (15 battle MTs): fast-filtered wielded weapon
         type `{2, 3, 4}` before scanning inventory slots `0..4`, and throttled `1.0s -> 1.5s`.
     - World-map scripts & triggers (`mod/scripts.txt`, `mod/simple_triggers.txt`, `mod/triggers.txt`):
       * `script_process_alarms`: expanded `$g_alarm_modula` buckets `3 -> 12` (4x smaller per-tick
         spike across 268 centers) and guarded `try_for_parties` with `(party_is_active, :l5)`.
       * `script_process_hero_ai`: hoisted lord strength (`script_party_count_fit_for_battle(:l1)`)
         out of the 170-village raid loop and reordered cheap checks (`party_slot_eq`, distance `< 15`,
         faction hostility) ahead of village strength calculation.
       * `script_init_ai_calculation` & `script_party_calculate_and_set_nearby_friend_enemy_follower_strengths`:
         tightened hero upper bound `trp_heroes_end` -> `trp_knight_1_1_wife`, skipping 181 non-lord
         ladies/wives on every AI evaluation.
       * `ST#43` (periodic world AI recalc): staggered from 1 giant frame every `7.0h` (98 centers +
         205 lords all at once) into 4 rolling slices at `1.79h` using `p_temp_party` slot `499`.
       * Coprime throttling on heavy periodic map triggers (`ST#47`, `ST#49`, `ST#50`, `ST#69`,
         `ST#137`, `ST#139`, `ST#140`, `T#2`) to prevent simultaneous frame-spike collisions.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
HEADER_OPS = ROOT / "tools" / "header_operations.py"

sys.path.insert(0, str(ROOT / "tools"))
import warband as wb


def _stmt_list(m: wb.WarbandModule, specs: list[tuple]) -> list[wb.Statement]:
    return [m.stmt(op, *args) for op, *args in specs]


def _blocks_equal(a: list[wb.Statement], b: list[wb.Statement]) -> bool:
    if len(a) != len(b):
        return False
    return all(x.raw_op == y.raw_op and x.args == y.args for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# 1. scripts.txt patches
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

    # 1A. script_party_count_members_with_full_health
    set_script("party_count_members_with_full_health", _stmt_list(m, [
        ("store_script_param_1", ":l0"),
        ("assign", "reg0", 0),
        ("try_begin",),
        ("this_or_next|party_is_active", ":l0"),
        ("is_between", ":l0", "p_temp_party", "p_zendar"),
        ("party_get_num_companion_stacks", ":l1", ":l0"),
        ("try_for_range", ":l2", 0, ":l1"),
        ("party_stack_get_troop_id", ":l3", ":l0", ":l2"),
        ("neq", ":l3", "trp_player"),
        ("assign", ":l4", 0),
        ("try_begin",),
        ("troop_is_hero", ":l3"),
        ("store_troop_health", ":l5", ":l3"),
        ("try_begin",),
        ("ge", ":l5", 80),
        ("assign", ":l4", 1),
        ("try_end",),
        ("else_try",),
        ("party_stack_get_size", ":l4", ":l0", ":l2"),
        ("party_stack_get_num_wounded", ":l6", ":l0", ":l2"),
        ("val_sub", ":l4", ":l6"),
        ("val_max", ":l4", 0),
        ("try_end",),
        ("val_add", "reg0", ":l4"),
        ("try_end",),
        ("try_end",),
    ]))

    # 1B. script_event_player_returns_vacation
    # Keep existing logic intact, add quest_set_slot qst_freelancer_enlisted 8 $enlisted_party
    # and complete qst_freelancer_captured if active.
    orig_ret = scripts[by_name["event_player_returns_vacation"]][2]
    qst_cap = m.sym("qst_freelancer_captured")
    if not any(qst_cap in st.args for st in orig_ret):
        # Verify expected anchor: (troop_get_slot, $enlisted_party, $enlisted_lord, 10) at index 9
        new_ret = list(orig_ret[:10])
        new_ret.append(m.stmt("quest_set_slot", "qst_freelancer_enlisted", 8, "$enlisted_party"))
        new_ret.extend(orig_ret[10:])
        new_ret.extend(_stmt_list(m, [
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_captured"),
            ("call_script", "script_finish_quest", "qst_freelancer_captured", 100),
            ("try_end",),
        ]))
        set_script("event_player_returns_vacation", new_ret)

    # 1C. script_event_player_discharge
    orig_dis = scripts[by_name["event_player_discharge"]][2]
    if not any(qst_cap in st.args for st in orig_dis):
        # Replace final (call_script, script_finish_quest, qst_freelancer_enlisted, 100)
        # with guarded cleanup of all 3 freelancer quests.
        new_dis = list(orig_dis[:-1])
        new_dis.extend(_stmt_list(m, [
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_enlisted"),
            ("call_script", "script_finish_quest", "qst_freelancer_enlisted", 100),
            ("try_end",),
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_vacation"),
            ("call_script", "script_finish_quest", "qst_freelancer_vacation", 100),
            ("try_end",),
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_captured"),
            ("call_script", "script_finish_quest", "qst_freelancer_captured", 100),
            ("try_end",),
        ]))
        set_script("event_player_discharge", new_dis)

    # 1D. script_event_player_deserts
    orig_des = scripts[by_name["event_player_deserts"]][2]
    if not any(qst_cap in st.args for st in orig_des):
        new_des = list(orig_des[:-1])
        new_des.extend(_stmt_list(m, [
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_enlisted"),
            ("call_script", "script_fail_quest", "qst_freelancer_enlisted"),
            ("try_end",),
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_vacation"),
            ("call_script", "script_fail_quest", "qst_freelancer_vacation"),
            ("try_end",),
            ("try_begin",),
            ("check_quest_active", "qst_freelancer_captured"),
            ("call_script", "script_fail_quest", "qst_freelancer_captured"),
            ("try_end",),
        ]))
        set_script("event_player_deserts", new_des)

    # 1E. script_team_field_melee_tactics: eliminate O(N^2) nested try_for_agents (L26..L115)
    # Replace L26..L115 with O(N) battlegroup-center checks + 5.0m spatial try_for_agents.
    orig_melee = scripts[by_name["team_field_melee_tactics"]][2]
    # Check if already patched (looks for spatial try_for_agents with 3 args inside L10..L160)
    already_melee = any(
        (st.raw_op & 0xFFFF) == m.op_ids["try_for_agents"] and len(st.args) == 3
        for st in orig_melee[:180]
    )
    if not already_melee:
        # Verify anchors: L25 is (assign, :l13, 0), L26 is (try_for_agents, :l14), L116 is (store_add, :l30, :l8, :l9)
        assert (orig_melee[26].raw_op & 0xFFFF) == m.op_ids["try_for_agents"], "Unexpected melee tactics L26"
        assert (orig_melee[116].raw_op & 0xFFFF) == m.op_ids["store_add"], "Unexpected melee tactics L116"
        # Use free locals :l81 (inf size), :l82 (arch size), :l83 (cav size) and free pos regs 54, 55, 56.
        fast_melee_mid = _stmt_list(m, [
            ("set_fixed_point_multiplier", 100),
            ("call_script", "script_battlegroup_get_size", ":l0", 0),
            ("assign", ":l81", "reg0"),
            ("try_begin",),
            ("gt", ":l81", 0),
            ("call_script", "script_battlegroup_get_position", 54, ":l0", 0),
            ("try_end",),
            ("call_script", "script_battlegroup_get_size", ":l0", 1),
            ("assign", ":l82", "reg0"),
            ("try_begin",),
            ("gt", ":l82", 0),
            ("call_script", "script_battlegroup_get_position", 55, ":l0", 1),
            ("try_end",),
            ("call_script", "script_battlegroup_get_size", ":l0", 2),
            ("assign", ":l83", "reg0"),
            ("try_begin",),
            ("gt", ":l83", 0),
            ("call_script", "script_battlegroup_get_position", 56, ":l0", 2),
            ("try_end",),
            ("try_for_agents", ":l14"),
            ("gt", ":l14", 0),
            ("agent_is_alive", ":l14"),
            ("agent_is_human", ":l14"),
            ("agent_get_team", ":l15", ":l14"),
            ("teams_are_enemies", ":l15", ":l0"),
            ("agent_slot_eq", ":l14", 15, 0),
            ("agent_get_class", ":l16", ":l14"),
            ("try_begin",),
            ("eq", ":l16", 0),
            ("val_add", ":l8", 1),
            ("agent_get_troop_id", ":l17", ":l14"),
            ("store_character_level", ":l18", ":l17"),
            ("val_add", ":l11", ":l18"),
            ("else_try",),
            ("eq", ":l16", 2),
            ("val_add", ":l9", 1),
            ("else_try",),
            ("val_add", ":l10", 1),
            ("try_end",),
            ("agent_get_position", 0, ":l14"),
            ("position_get_x", ":l19", 0),
            ("val_add", ":l12", ":l19"),
            ("position_get_y", ":l19", 0),
            ("val_add", ":l13", ":l19"),
            # O(1) mid/far-range distance estimate against team :l0's 3 battlegroup centers
            ("try_begin",),
            ("gt", ":l81", 0),
            ("get_distance_between_positions", ":l25", 0, 54),
            ("try_begin",),
            ("gt", ":l2", ":l25"),
            ("assign", ":l2", ":l25"),
            ("copy_position", 46, 0),
            ("assign", ":l26", ":l25"),
            ("assign", ":l27", ":l14"),
            ("try_end",),
            ("try_begin",),
            ("neq", ":l16", 2),
            ("gt", ":l4", ":l25"),
            ("assign", ":l4", ":l25"),
            ("copy_position", 47, 0),
            ("assign", ":l28", ":l25"),
            ("assign", ":l29", ":l14"),
            ("try_end",),
            ("try_end",),
            ("try_begin",),
            ("gt", ":l82", 0),
            ("get_distance_between_positions", ":l25", 0, 55),
            ("try_begin",),
            ("gt", ":l3", ":l25"),
            ("assign", ":l3", ":l25"),
            ("copy_position", 46, 0),
            ("assign", ":l26", ":l25"),
            ("assign", ":l27", ":l14"),
            ("try_end",),
            ("try_begin",),
            ("neq", ":l16", 2),
            ("gt", ":l4", ":l25"),
            ("assign", ":l4", ":l25"),
            ("copy_position", 47, 0),
            ("assign", ":l28", ":l25"),
            ("assign", ":l29", ":l14"),
            ("try_end",),
            ("try_end",),
            ("try_begin",),
            ("gt", ":l83", 0),
            ("get_distance_between_positions", ":l25", 0, 56),
            ("try_begin",),
            ("gt", ":l5", ":l25"),
            ("assign", ":l5", ":l25"),
            ("try_end",),
            ("try_end",),
            # Exact close-range check via 5.0m spatial grid around enemy :l14
            ("assign", ":l20", 0),
            ("assign", ":l21", 0),
            ("try_for_agents", ":l22", 0, 500),
            ("agent_is_alive", ":l22"),
            ("agent_is_human", ":l22"),
            ("agent_get_team", ":l23", ":l22"),
            ("eq", ":l23", ":l0"),
            ("agent_slot_eq", ":l22", 15, 0),
            ("agent_get_class", ":l24", ":l22"),
            ("try_begin",),
            ("this_or_next|eq", ":l24", 0),
            ("eq", ":l24", 1),
            ("agent_get_position", 1, ":l22"),
            ("get_distance_between_positions", ":l25", 0, 1),
            ("try_begin",),
            ("eq", ":l24", 0),
            ("gt", ":l2", ":l25"),
            ("assign", ":l2", ":l25"),
            ("copy_position", 46, 0),
            ("assign", ":l26", ":l25"),
            ("assign", ":l27", ":l14"),
            ("else_try",),
            ("eq", ":l24", 1),
            ("gt", ":l3", ":l25"),
            ("assign", ":l3", ":l25"),
            ("copy_position", 46, 0),
            ("assign", ":l26", ":l25"),
            ("assign", ":l27", ":l14"),
            ("try_end",),
            ("try_begin",),
            ("neq", ":l16", 2),
            ("gt", ":l4", ":l25"),
            ("assign", ":l4", ":l25"),
            ("copy_position", 47, 0),
            ("assign", ":l28", ":l25"),
            ("assign", ":l29", ":l14"),
            ("try_end",),
            ("try_begin",),
            ("lt", ":l25", 150),
            ("assign", ":l20", 1),
            ("try_end",),
            ("try_begin",),
            ("lt", ":l25", 350),
            ("assign", ":l21", 1),
            ("try_end",),
            ("else_try",),
            ("eq", ":l24", 2),
            ("agent_get_position", 1, ":l22"),
            ("get_distance_between_positions", ":l25", 0, 1),
            ("try_begin",),
            ("gt", ":l5", ":l25"),
            ("assign", ":l5", ":l25"),
            ("try_end",),
            ("try_end",),
            ("try_end",),
            ("try_begin",),
            ("eq", ":l20", 1),
            ("val_add", ":l6", 1),
            ("try_end",),
            ("try_begin",),
            ("eq", ":l21", 1),
            ("val_add", ":l7", 1),
            ("try_end",),
            ("try_end",),
        ])
        new_melee = list(orig_melee[:26]) + fast_melee_mid + list(orig_melee[116:])
        set_script("team_field_melee_tactics", new_melee)

    # 1F. script_form_infantry: cache valid members + levels into trp_temp_array_a/b
    # Replaces L47..L87 (wedge, eq :l3, 4) and L92..L128 (ranks, eq :l3, 2)
    orig_fi = scripts[by_name["form_infantry"]][2]
    ta_sym = m.sym("trp_temp_array_a")
    if not any(ta_sym in st.args for st in orig_fi):
        # Verify anchors
        assert (orig_fi[46].raw_op & 0xFFFF) == m.op_ids["eq"] and orig_fi[46].args[1] == 4
        assert (orig_fi[88].raw_op & 0xFFFF) == m.op_ids["else_try"]
        assert (orig_fi[89].raw_op & 0xFFFF) == m.op_ids["eq"] and orig_fi[89].args[1] == 2
        assert (orig_fi[129].raw_op & 0xFFFF) == m.op_ids["else_try"]
        # Free locals in form_infantry: max used is :l21 -> use :l22 (count), :l23 (idx)
        wedge_block = _stmt_list(m, [
            ("assign", ":l13", 0),
            ("assign", ":l22", 0),
            ("try_for_agents", ":l12"),
            ("call_script", "script_cf_valid_formation_member", ":l0", 0, ":l1", ":l12"),
            ("agent_get_troop_id", ":l14", ":l12"),
            ("store_character_level", ":l15", ":l14"),
            ("troop_set_slot", "trp_temp_array_a", ":l22", ":l12"),
            ("troop_set_slot", "trp_temp_array_b", ":l22", ":l15"),
            ("val_add", ":l22", 1),
            ("gt", ":l15", ":l13"),
            ("assign", ":l13", ":l15"),
            ("try_end",),
            ("assign", ":l11", 1),
            ("assign", ":l16", 1),
            ("store_div", ":l17", ":l5", 2),
            ("store_div", ":l18", ":l6", 2),
            ("val_add", ":l13", 1),
            ("try_for_range_backwards", ":l19", 0, ":l13"),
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
            ("position_move_x", 1, ":l18", 0),
            ("else_try",),
            ("assign", ":l9", 0),
            ("position_move_x", 1, ":l17", 0),
            ("try_end",),
            ("assign", ":l11", 1),
            ("val_add", ":l16", 1),
            ("try_end",),
            ("try_end",),
        ])
        ranks_block = _stmt_list(m, [
            ("assign", ":l13", 0),
            ("assign", ":l22", 0),
            ("try_for_agents", ":l12"),
            ("call_script", "script_cf_valid_formation_member", ":l0", 0, ":l1", ":l12"),
            ("agent_get_troop_id", ":l14", ":l12"),
            ("store_character_level", ":l15", ":l14"),
            ("troop_set_slot", "trp_temp_array_a", ":l22", ":l12"),
            ("troop_set_slot", "trp_temp_array_b", ":l22", ":l15"),
            ("val_add", ":l22", 1),
            ("gt", ":l15", ":l13"),
            ("assign", ":l13", ":l15"),
            ("try_end",),
            ("assign", ":l11", 1),
            ("val_add", ":l13", 1),
            ("try_for_range_backwards", ":l19", 0, ":l13"),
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
        new_fi = (
            list(orig_fi[:47])
            + wedge_block
            + list(orig_fi[88:92])
            + ranks_block
            + list(orig_fi[129:])
        )
        set_script("form_infantry", new_fi)

    # 1G. script_form_cavalry: cache valid members + levels into trp_temp_array_a/b
    orig_fc = scripts[by_name["form_cavalry"]][2]
    if not any(ta_sym in st.args for st in orig_fc):
        # Free locals in form_cavalry: max used is :l18 -> use :l19 (count), :l20 (idx)
        new_fc = _stmt_list(m, [
            ("store_script_param", ":l0", 1),
            ("store_script_param", ":l1", 2),
            ("store_script_param", ":l2", 3),
            ("store_mul", ":l3", ":l2", 50),
            ("store_add", ":l4", 250, ":l3"),
            ("store_add", ":l5", 350, ":l3"),
            ("assign", ":l6", 0),
            ("assign", ":l19", 0),
            ("try_for_agents", ":l7"),
            ("call_script", "script_cf_valid_formation_member", ":l0", 2, ":l1", ":l7"),
            ("agent_get_troop_id", ":l8", ":l7"),
            ("store_character_level", ":l9", ":l8"),
            ("troop_set_slot", "trp_temp_array_a", ":l19", ":l7"),
            ("troop_set_slot", "trp_temp_array_b", ":l19", ":l9"),
            ("val_add", ":l19", 1),
            ("gt", ":l9", ":l6"),
            ("assign", ":l6", ":l9"),
            ("try_end",),
            ("assign", ":l10", 1),
            ("assign", ":l11", 1),
            ("store_mul", ":l12", ":l5", -1),
            ("store_mul", ":l13", ":l4", -1),
            ("store_div", ":l14", ":l4", 2),
            ("store_div", ":l15", ":l13", 2),
            ("assign", ":l16", 0),
            ("val_add", ":l6", 1),
            ("assign", ":l17", 1),
            ("try_for_range_backwards", ":l18", 0, ":l6"),
            ("try_for_range", ":l20", 0, ":l19"),
            ("troop_slot_eq", "trp_temp_array_b", ":l20", ":l18"),
            ("troop_get_slot", ":l7", "trp_temp_array_a", ":l20"),
            ("val_add", ":l16", 1),
            ("agent_set_scripted_destination", ":l7", 1, 1),
            ("try_begin",),
            ("eq", ":l17", 1),
            ("position_move_x", 1, ":l13", 0),
            ("else_try",),
            ("position_move_x", 1, ":l4", 0),
            ("try_end",),
            ("val_add", ":l10", 1),
            ("gt", ":l10", ":l11"),
            ("position_move_y", 1, ":l12", 0),
            ("try_begin",),
            ("neq", ":l17", 1),
            ("assign", ":l17", 1),
            ("position_move_x", 1, ":l15", 0),
            ("else_try",),
            ("assign", ":l17", 0),
            ("position_move_x", 1, ":l14", 0),
            ("try_end",),
            ("assign", ":l10", 1),
            ("val_add", ":l11", 1),
            ("try_end",),
            ("try_end",),
            ("assign", "reg0", ":l16"),
        ])
        set_script("form_cavalry", new_fc)

    # 1H. script_apply_death_effect_on_courage_scores:
    # Fix missing pos0 init, use 100m spatial try_for_agents, hoist base delta, skip enemies early.
    set_script("apply_death_effect_on_courage_scores", _stmt_list(m, [
        ("store_script_param", ":l0", 1),
        ("store_script_param", ":l1", 2),
        ("try_begin",),
        ("agent_is_human", ":l0"),
        ("set_fixed_point_multiplier", 100),
        ("agent_get_position", 0, ":l0"),
        ("try_begin",),
        ("agent_is_ally", ":l0"),
        ("assign", ":l2", 1),
        ("else_try",),
        ("assign", ":l2", 0),
        ("try_end",),
        ("assign", ":l15", -4),
        ("agent_get_slot", ":l6", ":l0", 15),
        ("try_begin",),
        ("eq", ":l6", 1),
        ("val_div", ":l15", 3),
        ("try_end",),
        ("try_for_agents", ":l3", 0, 10000),
        ("agent_is_human", ":l3"),
        ("agent_is_alive", ":l3"),
        ("try_begin",),
        ("agent_is_ally", ":l3"),
        ("assign", ":l4", 1),
        ("else_try",),
        ("assign", ":l4", 0),
        ("try_end",),
        ("eq", ":l2", ":l4"),
        ("assign", ":l5", ":l15"),
        ("agent_get_position", 1, ":l3"),
        ("get_distance_between_positions", ":l7", 0, 1),
        ("try_begin",),
        ("eq", ":l1", ":l3"),
        ("agent_get_slot", ":l8", ":l3", 16),
        ("val_mul", ":l5", 20),
        ("val_add", ":l8", ":l5"),
        ("agent_set_slot", ":l3", 16, ":l8"),
        ("try_end",),
        ("agent_get_slot", ":l8", ":l3", 16),
        ("try_begin",),
        ("ge", ":l8", 35000),
        ("assign", ":l8", 35000),
        ("agent_set_slot", ":l3", 16, 35000),
        ("try_end",),
        ("try_begin",),
        ("lt", ":l7", 300),
        ("val_mul", ":l5", 100),
        ("else_try",),
        ("lt", ":l7", 400),
        ("val_mul", ":l5", 90),
        ("else_try",),
        ("lt", ":l7", 600),
        ("val_mul", ":l5", 80),
        ("else_try",),
        ("lt", ":l7", 800),
        ("val_mul", ":l5", 70),
        ("else_try",),
        ("lt", ":l7", 1000),
        ("val_mul", ":l5", 60),
        ("else_try",),
        ("lt", ":l7", 1500),
        ("val_mul", ":l5", 50),
        ("else_try",),
        ("lt", ":l7", 2500),
        ("val_mul", ":l5", 40),
        ("else_try",),
        ("lt", ":l7", 4000),
        ("val_mul", ":l5", 30),
        ("else_try",),
        ("lt", ":l7", 6500),
        ("val_mul", ":l5", 20),
        ("else_try",),
        ("lt", ":l7", 10000),
        ("val_mul", ":l5", 10),
        ("else_try",),
        ("assign", ":l5", 0),
        ("try_end",),
        ("neq", ":l5", 0),
        ("agent_get_team", ":l9", ":l3"),
        ("agent_get_division", ":l10", ":l3"),
        ("team_get_movement_order", ":l11", ":l9", ":l10"),
        ("agent_get_slot", ":l12", ":l3", 29),
        ("agent_get_slot", ":l13", ":l3", 28),
        ("store_add", ":l14", ":l12", ":l13"),
        ("val_add", ":l14", 7),
        ("try_begin",),
        ("eq", ":l11", 2),
        ("assign", ":l14", 11),
        ("try_end",),
        ("val_mul", ":l5", 7),
        ("val_div", ":l5", ":l14"),
        ("val_add", ":l8", ":l5"),
        ("agent_set_slot", ":l3", 16, ":l8"),
        ("try_end",),
        ("try_end",),
    ]))

    # 1I. script_process_alarms: 3 buckets -> 12 buckets + party_is_active guard on try_for_parties
    orig_alarms = scripts[by_name["process_alarms"]][2]
    new_alarms = []
    op_eq = m.op_ids["eq"]
    op_ge = m.op_ids["ge"]
    op_mod = m.op_ids["store_mod"]
    op_tparties = m.op_ids["try_for_parties"]
    op_active = m.op_ids["party_is_active"]
    g_am = m.sym("$g_alarm_modula")
    i = 0
    while i < len(orig_alarms):
        st = orig_alarms[i]
        op = st.raw_op & 0xFFFF
        if (op == op_eq or op == op_ge) and len(st.args) == 2 and st.args[0] == g_am and st.args[1] == 3:
            new_alarms.append(m.stmt("ge", "$g_alarm_modula", 12))
        elif op == op_mod and len(st.args) == 3 and st.args[2] == 3:
            new_alarms.append(wb.Statement(st.raw_op, [st.args[0], st.args[1], 12]))
        elif op == op_tparties and len(st.args) == 1:
            new_alarms.append(st)
            # Check if next stmt is already party_is_active on same var
            nxt = orig_alarms[i + 1] if i + 1 < len(orig_alarms) else None
            if not (nxt and (nxt.raw_op & 0xFFFF) == op_active and nxt.args == [st.args[0]]):
                new_alarms.append(wb.Statement(op_active, [st.args[0]]))
        else:
            new_alarms.append(st)
        i += 1
    set_script("process_alarms", new_alarms)

    # 1J. script_process_hero_ai: hoist lord fit count out of 170-village loop + cheap filters first
    orig_hai = scripts[by_name["process_hero_ai"]][2]
    # Check if already hoisted: in original, L48 is (try_for_range, :l11, p_village_1, p_salt_mine)
    # and L50 is (call_script, script_party_count_fit_for_battle, :l1)
    sid_fit = m.sym("script_party_count_fit_for_battle")
    op_tfr = m.op_ids["try_for_range"]
    op_call = m.op_ids["call_script"]
    v1_sym = m.sym("p_village_1")
    sm_sym = m.sym("p_salt_mine")
    tfr_idx = next(
        (idx for idx, st in enumerate(orig_hai)
         if (st.raw_op & 0xFFFF) == op_tfr and len(st.args) == 3
         and st.args[1] == v1_sym and st.args[2] == sm_sym),
        None,
    )
    if tfr_idx is not None:
        # Check if script_party_count_fit_for_battle(:l1) is still inside the loop right after tfr_idx
        if (
            tfr_idx + 2 < len(orig_hai)
            and (orig_hai[tfr_idx + 2].raw_op & 0xFFFF) == op_call
            and orig_hai[tfr_idx + 2].args[0] == sid_fit
        ):
            # Find matching try_end for this loop (L67)
            depth = 1
            end_idx = tfr_idx + 1
            while end_idx < len(orig_hai) and depth > 0:
                oop = orig_hai[end_idx].raw_op & 0xFFFF
                if oop in (m.op_ids["try_begin"], m.op_ids["try_for_range"], m.op_ids["try_for_range_backwards"],
                           m.op_ids["try_for_parties"], m.op_ids["try_for_agents"]):
                    depth += 1
                elif oop == m.op_ids["try_end"]:
                    depth -= 1
                end_idx += 1
            # Replace tfr_idx..end_idx with hoisted + reordered block
            fast_raid_loop = _stmt_list(m, [
                ("call_script", "script_party_count_fit_for_battle", ":l1"),
                ("assign", ":l12", "reg0"),
                ("try_for_range", ":l11", "p_village_1", "p_salt_mine"),
                ("eq", ":l10", 0),
                ("party_slot_eq", ":l11", 35, 0),
                ("store_distance_to_party_from_party", ":l16", ":l11", ":l1"),
                ("lt", ":l16", 15),
                ("store_faction_of_party", ":l14", ":l11"),
                ("try_begin",),
                ("party_slot_eq", ":l11", 7, "trp_player"),
                ("store_relation", ":l15", "fac_player_supporters_faction", ":l2"),
                ("else_try",),
                ("store_relation", ":l15", ":l14", ":l2"),
                ("try_end",),
                ("lt", ":l15", 0),
                ("call_script", "script_party_count_fit_for_battle", ":l11"),
                ("assign", ":l13", "reg0"),
                ("lt", ":l13", ":l12"),
                ("assign", ":l10", ":l11"),
                ("try_end",),
            ])
            new_hai = list(orig_hai[:tfr_idx]) + fast_raid_loop + list(orig_hai[end_idx:])
            set_script("process_hero_ai", new_hai)

    # 1K. Tighten trp_heroes_end -> trp_knight_1_1_wife in init_ai_calculation &
    #     party_calculate_and_set_nearby_friend_enemy_follower_strengths (skips 181 non-lord wives)
    heroes_end = m.sym("trp_heroes_end")
    wife_begin = m.sym("trp_knight_1_1_wife")
    for sname in ("init_ai_calculation", "party_calculate_and_set_nearby_friend_enemy_follower_strengths"):
        orig_s = scripts[by_name[sname]][2]
        new_s = [
            wb.Statement(st.raw_op, [wife_begin if a == heroes_end else a for a in st.args])
            for st in orig_s
        ]
        set_script(sname, new_s)

    if changes:
        m.write_scripts(scripts)
    return changes


# ---------------------------------------------------------------------------
# 2. triggers.txt patches
# ---------------------------------------------------------------------------

def patch_triggers(m: wb.WarbandModule) -> int:
    trigs = m.parse_triggers()
    changes = 0

    # 2A. T#2: throttle map party-icon updater 4.0h -> 6.0h
    ci, di, ri, conds, conseqs = trigs[2]
    if abs(ci - 6.0) > 1e-6:
        trigs[2] = (6.0, di, ri, conds, conseqs)
        changes += 1
        print(f"  [triggers.txt] Throttled T#2 ({ci} -> 6.0)")

    # 2B. T#36: Freelancer enlisted party defeated -> start qst_freelancer_captured, preserve XP/rank
    ci36, di36, ri36, conds36, conseqs36 = trigs[36]
    new_conseqs36 = _stmt_list(m, [
        ("assign", "$freelancer_state", 2),
        ("troop_set_slot", "trp_player", 151, 1),
        ("troop_set_slot", "trp_player", 150, 30),
        ("call_script", "script_freelancer_detach_party"),
        ("rest_for_hours", 0, 0, 0),
        ("call_script", "script_party_restore"),
        ("party_get_num_companion_stacks", ":l0", "p_main_party"),
        ("try_for_range_backwards", ":l1", 0, ":l0"),
        ("party_stack_get_troop_id", ":l2", "p_main_party", ":l1"),
        ("neg|troop_is_hero", ":l2"),
        ("party_stack_get_size", ":l3", "p_main_party", ":l1"),
        ("party_remove_members", "p_main_party", ":l2", ":l3"),
        ("try_end",),
        ("store_troop_faction", ":l4", "$enlisted_lord"),
        ("try_for_range", ":l5", "fac_player_supporters_faction", "fac_kingdom_custom_religious"),
        ("neq", ":l4", ":l5"),
        ("faction_slot_eq", ":l5", 21, 0),
        ("call_script", "script_set_player_relation_with_faction", ":l5", 0),
        ("try_end",),
        ("str_store_troop_name_link", 13, "$enlisted_lord"),
        ("str_store_faction_name_link", 14, ":l4"),
        ("quest_set_slot", "qst_freelancer_captured", 8, "$enlisted_party"),
        ("quest_set_slot", "qst_freelancer_captured", 20, 0),
        ("quest_set_slot", "qst_freelancer_captured", 21, 50),
        ("quest_set_slot", "qst_freelancer_captured", 23, 30),
        ("setup_quest_text", "qst_freelancer_captured"),
        ("str_clear", 2),
        ("call_script", "script_start_quest", "qst_freelancer_captured", "$enlisted_lord"),
        ("try_begin",),
        ("gt", "$g_enemy_party", 0),
        ("party_is_active", "$g_enemy_party"),
        ("assign", "$g_encountered_party", "$g_enemy_party"),
        ("jump_to_menu", "menu_captivity_start_wilderness"),
        ("try_end",),
    ])
    if not _blocks_equal(conseqs36, new_conseqs36):
        trigs[36] = (ci36, di36, ri36, conds36, new_conseqs36)
        changes += 1
        print(f"  [triggers.txt] Updated T#36 Freelancer defeat -> qst_freelancer_captured ({len(conseqs36)} -> {len(new_conseqs36)} ops)")

    # 2C. T#40: Freelancer leave/captured daily countdown
    ci40, di40, ri40, conds40, conseqs40 = trigs[40]
    new_conseqs40 = _stmt_list(m, [
        ("try_begin",),
        ("neg|troop_slot_eq", "$enlisted_lord", 2, 2),
        ("call_script", "script_event_player_discharge"),
        ("else_try",),
        ("eq", "$g_player_is_captive", 1),
        ("else_try",),
        ("troop_slot_ge", "$enlisted_lord", 8, 0),
        ("else_try",),
        ("troop_get_slot", ":l1", "$enlisted_lord", 10),
        ("this_or_next|le", ":l1", 0),
        ("neg|party_is_active", ":l1"),
        ("else_try",),
        ("troop_get_slot", ":l0", "trp_player", 150),
        ("try_begin",),
        ("gt", ":l0", 5),
        ("val_sub", ":l0", 1),
        ("troop_set_slot", "trp_player", 150, ":l0"),
        ("else_try",),
        ("is_between", ":l0", 1, 6),
        ("assign", "reg0", ":l0"),
        ("display_message", "qstr_You_have_{reg0}_days_"),
        ("val_sub", ":l0", 1),
        ("troop_set_slot", "trp_player", 150, ":l0"),
        ("else_try",),
        ("le", ":l0", 0),
        ("call_script", "script_event_player_deserts"),
        ("display_message", "qstr_You_have_now_been_de"),
        ("try_end",),
        ("try_end",),
    ])
    if not _blocks_equal(conseqs40, new_conseqs40):
        trigs[40] = (ci40, di40, ri40, conds40, new_conseqs40)
        changes += 1
        print(f"  [triggers.txt] Updated T#40 Freelancer countdown ({len(conseqs40)} -> {len(new_conseqs40)} ops)")

    if changes:
        m.write_triggers(trigs)
    return changes


# ---------------------------------------------------------------------------
# 3. conversation.txt patches
# ---------------------------------------------------------------------------

def patch_dialogs(m: wb.WarbandModule) -> int:
    dlgs = m.parse_dialogs()
    changes = 0

    # 3A. Fix "like_to_like_to" typo in dlg:2234 & dlg:2235
    for idx in (2234, 2235):
        if "like_to_like_to" in dlgs[idx]["text"]:
            dlgs[idx]["text"] = dlgs[idx]["text"].replace("like_to_like_to", "like_to")
            changes += 1
            print(f"  [conversation.txt] Fixed typo in dlg:{idx}")

    # 3B. dlg:2237 (ask_return_from_leave): require commander to have an active field party
    d2237 = dlgs[2237]
    new_conds2237 = _stmt_list(m, [
        ("eq", "$g_talk_troop", "$enlisted_lord"),
        ("eq", "$freelancer_state", 2),
        ("ge", "$g_talk_troop_faction_relation", 0),
        ("neq", "$players_kingdom", "$g_talk_troop_faction"),
        ("eq", "$players_kingdom", 0),
        ("troop_get_slot", ":l0", "$enlisted_lord", 10),
        ("gt", ":l0", 0),
        ("party_is_active", ":l0"),
    ])
    if not _blocks_equal(d2237["conds"], new_conds2237):
        d2237["conds"] = new_conds2237
        changes += 1
        print(f"  [conversation.txt] Updated dlg:2237 conds (active commander party guard)")

    # 3C. dlg:3761 (dlga_ask_return_from_leave:lord_pretalk): clean backup copy + resume camping/following
    d3761 = dlgs[3761]
    new_conseqs3761 = _stmt_list(m, [
        ("party_clear", "p_freelancer_party_backup"),
        ("call_script", "script_party_copy", "p_freelancer_party_backup", "p_main_party"),
        ("remove_member_from_party", "trp_player", "p_freelancer_party_backup"),
        ("call_script", "script_event_player_returns_vacation"),
        ("assign", "$g_infinite_camping", 1),
        ("rest_for_hours_interactive", 8760, 5, 1),
        ("try_begin",),
        ("eq", "$talk_context", 2),
        ("assign", "$g_leave_encounter", 1),
        ("try_end",),
        ("change_screen_map",),
    ])
    if not _blocks_equal(d3761["conseqs"], new_conseqs3761):
        d3761["conseqs"] = new_conseqs3761
        changes += 1
        print(f"  [conversation.txt] Updated dlg:3761 conseqs (clean re-enlist follow)")

    if changes:
        m.write_dialogs(dlgs)
    return changes


# ---------------------------------------------------------------------------
# 4. mission_templates.txt patches
# ---------------------------------------------------------------------------

def patch_mission_templates(m: wb.WarbandModule) -> int:
    mts = m.parse_mission_templates()
    changes = 0

    op_mhf = m.op_ids["main_hero_fallen"]
    op_tfa = m.op_ids["try_for_agents"]
    op_ally = m.op_ids["agent_is_ally"]
    op_alive = m.op_ids["agent_is_alive"]
    op_human = m.op_ids["agent_is_human"]
    op_call = m.op_ids["call_script"]
    op_wield = m.op_ids["agent_set_wielded_item"]

    sid_store_bg = m.sym("script_store_battlegroup_data")
    trp_sq_size = m.sym("trp_jacobhinds_form_musket_square_size")
    g_inf_ft = m.sym("$infantry_formation_type")

    # 4A. Add (agent_is_human, :l1) to main_hero_fallen living-ally loops (12 MTs)
    mhf_patched = 0
    for mt in mts:
        for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
            if not any((st.raw_op & 0xFFFF) == op_mhf for st in conds):
                continue
            ops_c = [st.raw_op & 0xFFFF for st in conseqs]
            if op_tfa in ops_c and op_ally in ops_c and op_alive in ops_c and op_human not in ops_c:
                # Insert (agent_is_human, <var>) right after (agent_is_ally, <var>)
                new_conseqs = []
                inserted = False
                for st in conseqs:
                    new_conseqs.append(st)
                    if not inserted and (st.raw_op & 0xFFFF) == op_ally and len(st.args) == 1:
                        new_conseqs.append(wb.Statement(op_human, [st.args[0]]))
                        inserted = True
                if inserted:
                    mt["triggers"][ti] = (ci, di, ri, conds, new_conseqs)
                    mhf_patched += 1
                    changes += 1
    if mhf_patched:
        print(f"  [mission_templates.txt] Added agent_is_human to {mhf_patched} main_hero_fallen triggers")

    # 4B. Gate PBOD T85 script_store_battlegroup_data on active player formation (3 MTs)
    pbod_patched = 0
    pbod_guard = _stmt_list(m, [
        ("this_or_next|neq", "$infantry_formation_type", 0),
        ("this_or_next|neq", "$cavalry_formation_type", 0),
        ("neq", "$archer_formation_type", 0),
    ])
    for mt in mts:
        for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
            if (
                conds
                and (conds[0].raw_op & 0xFFFF) == op_call
                and conds[0].args
                and conds[0].args[0] == sid_store_bg
                and not any(g_inf_ft in st.args for st in conds)
            ):
                new_conds = pbod_guard + list(conds)
                mt["triggers"][ti] = (ci, di, ri, new_conds, conseqs)
                pbod_patched += 1
                changes += 1
    if pbod_patched:
        print(f"  [mission_templates.txt] Gated {pbod_patched} PBOD player-formation triggers")

    # 4C. Pre-check active musket squares before 50-slot inner loop per horseman (10 MTs) & throttle 1.1s -> 1.5s
    sq_patched = 0
    new_sq_conseqs = _stmt_list(m, [
        ("assign", ":l18", 0),
        ("try_for_range", ":l5", 1, 51),
        ("eq", ":l18", 0),
        ("troop_slot_ge", "trp_jacobhinds_form_musket_square_size", ":l5", 1),
        ("assign", ":l18", 1),
        ("try_end",),
        ("try_for_agents", ":l0"),
        ("agent_is_alive", ":l0"),
        ("agent_is_human", ":l0"),
        ("agent_get_horse", ":l1", ":l0"),
        ("ge", ":l1", 0),
        ("store_agent_hit_points", ":l2", ":l1"),
        ("store_sub", ":l3", 100, ":l2"),
        ("try_begin",),
        ("le", ":l3", 15),
        ("val_div", ":l3", 2),
        ("store_add", ":l4", 100, ":l3"),
        ("else_try",),
        ("val_mul", ":l3", 2),
        ("val_div", ":l3", 3),
        ("store_sub", ":l4", 115, ":l3"),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l18", 1),
        ("agent_get_position", 2, ":l0"),
        ("try_for_range", ":l5", 1, 51),
        ("troop_get_slot", ":l8", "trp_jacobhinds_form_musket_square_size", ":l5"),
        ("gt", ":l8", 0),
        ("troop_get_slot", ":l9", "trp_jacobhinds_form_musket_square_is_ally", ":l5"),
        ("assign", ":l10", 0),
        ("try_begin",),
        ("agent_is_ally", ":l0", 1),
        ("eq", ":l9", 1),
        ("assign", ":l10", 1),
        ("else_try",),
        ("agent_is_ally", ":l0", 0),
        ("eq", ":l9", 0),
        ("assign", ":l10", 1),
        ("try_end",),
        ("eq", ":l10", 0),
        ("troop_get_slot", ":l6", "trp_jacobhinds_form_musket_square_pos_x", ":l5"),
        ("troop_get_slot", ":l7", "trp_jacobhinds_form_musket_square_pos_y", ":l5"),
        ("position_set_x", 1, ":l6"),
        ("position_set_y", 1, ":l7"),
        ("position_set_z_to_ground_level", 1),
        ("store_add", ":l11", ":l8", 32),
        ("val_div", ":l11", 24),
        ("assign", ":l12", ":l11"),
        ("store_div", ":l13", ":l12", 2),
        ("val_mul", ":l13", 1200),
        ("position_move_x", 1, ":l13", 1),
        ("position_move_y", 1, ":l13", 1),
        ("get_distance_between_positions_in_meters", ":l14", 1, 2),
        ("val_add", ":l11", 10),
        ("lt", ":l14", ":l11"),
        ("agent_set_speed_limit", ":l1", 10),
        ("val_sub", ":l4", 80),
        ("val_max", ":l4", 0),
        ("try_end",),
        ("try_end",),
        ("agent_get_troop_id", ":l15", ":l0"),
        ("store_skill_level", ":l16", 24, ":l15"),
        ("store_mul", ":l17", ":l16", 2),
        ("val_add", ":l17", 100),
        ("val_mul", ":l4", ":l17"),
        ("val_div", ":l4", 100),
        ("agent_set_horse_speed_factor", ":l0", ":l4"),
        ("try_end",),
    ])
    for mt in mts:
        for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
            if (
                abs(ci - 1.1) < 1e-6
                and len(conseqs) == 61
                and any(trp_sq_size in st.args for st in conseqs)
            ):
                mt["triggers"][ti] = (1.5, di, ri, conds, new_sq_conseqs)
                sq_patched += 1
                changes += 1
    if sq_patched:
        print(f"  [mission_templates.txt] Optimized {sq_patched} musket-square cavalry triggers (1.1s -> 1.5s)")

    # 4D. Phase 11 polearm sidearm-switcher (15 MTs): fast-filter wielded item type {2, 3, 4} & throttle 1.0s -> 1.5s
    pole_patched = 0
    fast_pole_conseqs = _stmt_list(m, [
        ("set_fixed_point_multiplier", 100),
        ("try_for_agents", ":l0"),
        ("agent_is_alive", ":l0"),
        ("agent_is_human", ":l0"),
        ("agent_is_non_player", ":l0"),
        ("agent_get_horse", ":l1", ":l0"),
        ("lt", ":l1", 0),
        ("neg|agent_slot_eq", ":l0", 15, 1),
        ("agent_get_wielded_item", ":l7", ":l0", 0),
        ("gt", ":l7", 0),
        ("item_get_type", ":l4", ":l7"),
        ("this_or_next|eq", ":l4", 4),
        ("this_or_next|eq", ":l4", 2),
        ("eq", ":l4", 3),
        ("assign", ":l5", -1),
        ("assign", ":l6", -1),
        ("assign", ":l12", -1),
        ("try_for_range", ":l2", 0, 4),
        ("agent_get_item_slot", ":l3", ":l0", ":l2"),
        ("gt", ":l3", 0),
        ("item_get_type", ":l4", ":l3"),
        ("try_begin",),
        ("eq", ":l4", 4),
        ("neq", ":l3", "itm_banner_yari"),
        ("neq", ":l3", "itm_banner_yari_2"),
        ("neq", ":l3", "itm_banner_yari_3"),
        ("neq", ":l3", "itm_sayazn_oar"),
        ("neq", ":l3", "itm_sayazn_oar_rightfacing"),
        ("assign", ":l5", ":l3"),
        ("else_try",),
        ("eq", ":l4", 2),
        ("assign", ":l6", ":l3"),
        ("else_try",),
        ("eq", ":l4", 3),
        ("lt", ":l6", 0),
        ("assign", ":l6", ":l3"),
        ("else_try",),
        ("eq", ":l4", 7),
        ("assign", ":l12", ":l3"),
        ("try_end",),
        ("try_end",),
        ("gt", ":l5", 0),
        ("gt", ":l6", 0),
        ("this_or_next|eq", ":l7", ":l5"),
        ("eq", ":l7", ":l6"),
        ("agent_get_position", 51, ":l0"),
        ("agent_get_team", ":l8", ":l0"),
        ("assign", ":l9", 0),
        ("assign", ":l10", 0),
        ("assign", ":l11", 0),
        ("try_for_agents", ":l13", 51, 650),
        ("agent_is_alive", ":l13"),
        ("agent_is_human", ":l13"),
        ("agent_get_team", ":l14", ":l13"),
        ("teams_are_enemies", ":l8", ":l14"),
        ("agent_get_position", 52, ":l13"),
        ("get_distance_between_positions", ":l15", 51, 52),
        ("agent_get_horse", ":l16", ":l13"),
        ("try_begin",),
        ("ge", ":l16", 0),
        ("assign", ":l11", 1),
        ("else_try",),
        ("le", ":l15", 260),
        ("assign", ":l9", 1),
        ("assign", ":l10", 1),
        ("else_try",),
        ("le", ":l15", 420),
        ("assign", ":l10", 1),
        ("try_end",),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l7", ":l5"),
        ("eq", ":l9", 1),
        ("eq", ":l11", 0),
        ("agent_set_wielded_item", ":l0", ":l6"),
        ("try_begin",),
        ("gt", ":l12", 0),
        ("agent_set_wielded_item", ":l0", ":l12"),
        ("try_end",),
        ("else_try",),
        ("eq", ":l7", ":l6"),
        ("this_or_next|eq", ":l11", 1),
        ("eq", ":l10", 0),
        ("agent_set_wielded_item", ":l0", ":l5"),
        ("try_end",),
        ("try_end",),
    ])
    for mt in mts:
        for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
            if (
                abs(ci - 1.0) < 1e-6
                and len(conseqs) == 81
                and any((st.raw_op & 0xFFFF) == op_wield for st in conseqs)
                and any(650 in st.args for st in conseqs)
            ):
                mt["triggers"][ti] = (1.5, di, ri, conds, fast_pole_conseqs)
                pole_patched += 1
                changes += 1
    if pole_patched:
        print(f"  [mission_templates.txt] Fast-filtered {pole_patched} polearm switcher triggers (1.0s -> 1.5s)")

    if changes:
        m.write_mission_templates(mts)
    return changes


# ---------------------------------------------------------------------------
# 5. simple_triggers.txt patches
# ---------------------------------------------------------------------------

def patch_simple_triggers(m: wb.WarbandModule) -> int:
    strigs = m.parse_simple_triggers()
    changes = 0

    # 5A. ST#43: stagger 7.0h full world AI recalc into 4 rolling slices at 1.79h
    # Uses unused p_temp_party slot 499 as slice index (0..3) and skips 181 wives via trp_knight_1_1_wife.
    iv43, stmts43 = strigs[43]
    new_stmts43 = _stmt_list(m, [
        ("party_get_slot", ":l0", "p_temp_party", 499),
        ("store_mod", ":l0", ":l0", 4),
        ("store_add", ":l1", ":l0", 1),
        ("store_mod", ":l1", ":l1", 4),
        ("party_set_slot", "p_temp_party", 499, ":l1"),
        # 1) Update party strengths for 1/4 of lords and 1/4 of walled centers (+ player on slice 0)
        ("try_begin",),
        ("eq", "$g_dplmc_terrain_advantage", 0),
        ("try_for_range", ":l2", "trp_npc1", "trp_knight_1_1_wife"),
        ("store_mod", ":l3", ":l2", 4),
        ("eq", ":l3", ":l0"),
        ("troop_slot_eq", ":l2", 2, 2),
        ("troop_get_slot", ":l4", ":l2", 10),
        ("gt", ":l4", 0),
        ("party_is_active", ":l4"),
        ("party_get_current_terrain", ":l5", ":l4"),
        ("party_get_attached_to", ":l6", ":l4"),
        ("try_begin",),
        ("ge", ":l6", 0),
        ("is_between", ":l6", "p_town_1", "p_salt_mine"),
        ("assign", ":l5", -2),
        ("try_end",),
        ("call_script", "script_dplmc_party_calculate_strength_in_terrain", ":l4", ":l5", 0, 1),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l0", 0),
        ("party_get_current_terrain", ":l5", "p_main_party"),
        ("party_get_attached_to", ":l6", "p_main_party"),
        ("try_begin",),
        ("ge", ":l6", 0),
        ("is_between", ":l6", "p_town_1", "p_salt_mine"),
        ("assign", ":l5", -2),
        ("try_end",),
        ("call_script", "script_dplmc_party_calculate_strength_in_terrain", "p_main_party", ":l5", 0, 1),
        ("try_end",),
        ("try_for_range", ":l7", "p_town_1", "p_village_1"),
        ("store_mod", ":l3", ":l7", 4),
        ("eq", ":l3", ":l0"),
        ("call_script", "script_dplmc_party_calculate_strength_in_terrain", ":l7", -2, 0, 1),
        ("try_end",),
        ("else_try",),
        ("try_for_range", ":l2", "trp_npc1", "trp_knight_1_1_wife"),
        ("store_mod", ":l3", ":l2", 4),
        ("eq", ":l3", ":l0"),
        ("troop_slot_eq", ":l2", 2, 2),
        ("troop_get_slot", ":l4", ":l2", 10),
        ("gt", ":l4", 0),
        ("party_is_active", ":l4"),
        ("call_script", "script_party_calculate_strength", ":l4", 0),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l0", 0),
        ("call_script", "script_party_calculate_strength", "p_main_party", 0),
        ("try_end",),
        ("try_for_range", ":l7", "p_town_1", "p_village_1"),
        ("store_mod", ":l3", ":l7", 4),
        ("eq", ":l3", ":l0"),
        ("call_script", "script_party_calculate_strength", ":l7", 0),
        ("try_end",),
        ("try_end",),
        # 2) Update nearby friend/enemy/follower strengths for 1/4 of centers & lords (+ player on slice 0)
        ("try_for_range", ":l7", "p_town_1", "p_village_1"),
        ("store_mod", ":l3", ":l7", 4),
        ("eq", ":l3", ":l0"),
        ("call_script", "script_party_calculate_and_set_nearby_friend_enemy_follower_strengths", ":l7"),
        ("try_end",),
        ("try_for_range", ":l2", "trp_npc1", "trp_knight_1_1_wife"),
        ("store_mod", ":l3", ":l2", 4),
        ("eq", ":l3", ":l0"),
        ("troop_slot_eq", ":l2", 2, 2),
        ("troop_get_slot", ":l4", ":l2", 10),
        ("gt", ":l4", 0),
        ("party_is_active", ":l4"),
        ("call_script", "script_party_calculate_and_set_nearby_friend_enemy_follower_strengths", ":l4"),
        ("try_end",),
        ("try_begin",),
        ("eq", ":l0", 0),
        ("call_script", "script_party_calculate_and_set_nearby_friend_enemy_follower_strengths", "p_main_party"),
        ("try_end",),
        # 3) Recalculate troop AI decisions for this 1/4 slice of lords
        ("try_for_range", ":l2", "trp_npc1", "trp_knight_1_1_wife"),
        ("store_mod", ":l3", ":l2", 4),
        ("eq", ":l3", ":l0"),
        ("troop_slot_eq", ":l2", 2, 2),
        ("call_script", "script_calculate_troop_ai", ":l2"),
        ("try_end",),
    ])
    if abs(iv43 - 1.79) > 1e-6 or not _blocks_equal(stmts43, new_stmts43):
        strigs[43] = (1.79, new_stmts43)
        changes += 1
        print(f"  [simple_triggers.txt] Staggered ST#43 into 4 rolling slices ({iv43}h -> 1.79h)")

    # 5B. Coprime throttling of heavy world-map triggers to prevent simultaneous frame stalls
    throttle_targets = {
        47: 2.71,   # political calculations (was 1.31h)
        49: 2.03,   # process_alarms + process_kingdom_parties_ai (was 1.01h)
        50: 4.31,   # siege strength evaluation (was 3.0h)
        69: 4.19,   # fleeing lords retreat to walled center (was 2.19h)
        137: 6.13,  # diplomacy recruiters scan (was 4.13h)
        139: 6.31,  # diplomacy gift caravans scan (was 4.27h)
        140: 4.37,  # diplomacy messengers scan (was 2.33h)
    }
    for idx, new_iv in throttle_targets.items():
        old_iv, stmts = strigs[idx]
        if abs(old_iv - new_iv) > 1e-6:
            strigs[idx] = (new_iv, stmts)
            changes += 1
            print(f"  [simple_triggers.txt] Throttled ST#{idx} ({old_iv}h -> {new_iv}h)")

    if changes:
        m.write_simple_triggers(strigs)
    return changes


def main() -> int:
    print("=== Applying Phase 12 (Looter Exploit, Freelancer Re-Enlist & Microstutter Fixes) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_scripts(m)
    total += patch_triggers(m)
    total += patch_dialogs(m)
    total += patch_mission_templates(m)
    total += patch_simple_triggers(m)
    print(f"=== Phase 12 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
