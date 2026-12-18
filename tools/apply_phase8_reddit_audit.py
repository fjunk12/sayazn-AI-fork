#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 8 Reddit Deep-Audit & Core Mechanics Fix Patcher.

Reproducible, 100% idempotent, zero symbol ID shifts across every file.

Fixes implemented (cross-referenced from Reddit reports & verified in compiled .txt):
  1. Revolution System & Town/Castle Garrison Caps (`scripts.txt`, `simple_triggers.txt`,
     `menus.txt`, `conversation.txt`):
     - `script_cf_max_garrison_size`: lines 4 & 7 checked `(is_between, :l2, ...)` where
       `:l2` had just been initialized to `0`, capping every town & castle garrison at
       ~50-100 troops instead of 200+/100+ (`+ 50*fort + prosperity`). Fixed `:l2` -> `:l0`.
     - `ST#92` (garrison revolutionary sentiment): had inverted subtraction
       `(store_sub, :l3, :l1, :l2)` (`actual - ideal`, daily!), punishing well-garrisoned
       towns with +4..+6 unrest/day while empty 0-man towns *lost* unrest (-2/day).
       Flipped to `ideal - actual`, divided by 25, clamped to `[-4, 4]`, and scheduled
       weekly (`168.35h`) alongside `ST#88`/`89`/`90`/`94`.
     - `ST#93` (town rebellion trigger): removed broken lines 24-27 that unconditionally
       aborted whenever `$rebel_town == $current_town` (making `menu_rebellion_in_cur_town`
       and `$rebellion_here` dead code); now jumps to `menu_rebellion_in_cur_town` only
       when inside the town (`neg|map_free` or `$rebellion_here == 1`), otherwise rebels
       normally. Added `fac_kingdom_4c` (Qara-Kethem) to Ishtari rebel checks (`ST#93`
       and `menu_rebellion_in_cur_town:mno_defeat_rebel`).
     - `dlg#3658` (`dlga_ishtar_settlers_accept`): settling peaceful refugees in a town
       added their full headcount (+50..250) to `party slot 300` (revolutionary sentiment)
       in addition to `slot 301` (population). Removed the bogus `slot 300` bump.
     - `script_refresh_village_defenders`: divided bound center `slot 300` (0..300) by 6
       with floor 10 instead of subtracting raw unrest from 50/90 (which wiped village
       defenders to 0 whenever town unrest >= 50).
     - `script_troop_does_business_in_center`: debauched/sadistic lords (`slot 52 == 7/10`)
       had a copy-paste `val_sub :l20, 1` identical to upstanding lords -> `val_add :l20, 1`.

  2. Kasthind Republic Elections Complete Repair (`scripts.txt`, `simple_triggers.txt`, `menus.txt`):
     - `script_call_election`:
       * Included `trp_player` in both the vote-tallying and `$total_vote` loops (previously
         skipped because `store_troop_faction(trp_player)` is `fac_player_faction`, never
         `fac_kingdom_6`, making it impossible for the player to ever win an election!).
       * Fixed AI voting tie-break (`score = relation * 10 + candidate_renown / 50`) so
         0-relation ties go to respected high-renown candidates instead of always picking
         the lowest troop ID (`trp_knight_6_1`).
       * Supported re-elections when the player is already incumbent (`$player_won_election == 1`),
         prevented clobbering `trp_player` occupation slot 2, avoided re-granting +20 RtR on
         re-election, and kept both `fac_kingdom_6` & `fac_player_supporters_faction` leader
         slots synchronized.
     - `script_set_player_kingdom_6` & `script_election_depose_player`:
       * Synchronized `fac_kingdom_6` leader slot 11 on player victory and transferred any
         remaining faction centers (including `trp_player`'s own fiefs) cleanly between
         `fac_kingdom_6` and `fac_player_supporters_faction` without losing lord ownership.
     - `script_create_election_string_s0_and_s2` & `menu_previous_election_results`:
       * Guarded `$total_vote >= 1` (preventing division by zero), fixed `(gt, :l5, 0)` ->
         `(ge, :l5, 0)` so votes for `trp_player` (ID 0) display, fixed vote weight lookup
         to read voter `:l3` slot 7 instead of candidate `:l5` slot 7, included `trp_player`
         as voter, and passed active Kasthind faction from `menu_previous_election_results`.
     - `ST#2`: opened `prsnt_player_ballot` both when `$players_kingdom == fac_kingdom_6`
       and when `$player_won_election == 1` (`$players_kingdom == fac_player_supporters_faction`).

  3. Tournament Menu Fixes (`menus.txt`):
     - `menu_tournament_participants`: switched Native `script_sort_tournament_participant_troops`
       / `script_get_num_tournament_participants` to `script_jacobhinds_*` so "View participants"
       lists the real 1v1 tournament roster instead of an empty screen.
     - `menu_town_tournament_won_by_another`: switched `script_sort_tournament_participant_troops`
       to `script_jacobhinds_sort_tournament_participant_troops`.

  4. Sitting NPC Dialogue Camera Fix (`mission_templates.txt`):
     - Added a lightweight `0.25s` proximity trigger to `mst_town_default` (taverns,
       `$talk_context == 14`) and `mst_castle_visit` (`scn_acastle_interior_generic`):
       seated tavern patrons/musicians and floor-seated castle lords/ladies politely stand
       up when the player steps within 3.0m (so the Warband conversation camera frames
       their face instead of empty air above their head) and sit back down once the player
       walks >4.0m away. Uses unused agent slot 45.

  5. Player Map Icon Vassal/Sea Fix (`simple_triggers.txt`):
     - `ST#76`: checked sea terrain (`:l0 == 7`) before `$player_has_homage == 1` so vassals
       at sea show their ship/airship icon, and stopped lines 49-51 from immediately
       overwriting `script_cf_init_party_icons`'s vassal land icon back to `icon_player`.

  6. Weapon Effects & Party Ammo Clamp (`scripts.txt`):
     - `script_effects_shotgun` & `script_effects_nun_gun`: replaced line 1
       `(store_trigger_param, :l0, 1)` with `(store_script_param_1, :l0)` and moved the
       party ammunition call outside the 8x/10x pellet loop.
     - `script_cf_party_add_ammunition`: fixed line 8 `(val_clamp, :l4, 0, :l2)` -> `:l3`
       (clamping to computed max capacity instead of the negative delta).

  7. Combat Troops with 0 Equipped-Weapon Proficiency (`troops.txt`):
     - Populated Throwing proficiency on 5 troops (`trp_mercenary_kutt_cavalry`,
       `trp_swadian_special_gren_2`, `trp_khergit_skirmisher`, `trp_nun_recruit`,
       `trp_nun_musketeer`) and Firearms proficiency on 3 pistol-armed troops
       (`trp_swadian_messenger`, `trp_sarranid_officer`, `trp_ishtar_bandit_female`).

  8. Skins Fixes (`skins.txt`):
     - Set `shastavi_woman` flag `0` -> `1` (`skf_use_morph_key_10`) so Queen Shastavi
       renders feminine armor vertex morphs like `woman` and `fallback_woman`.
     - Replaced 39 occurrences of the 36-bit overflowed hair color `68451502092`
       (`0xff007080c` typo, overflowing 32-bit uint to white `0xFFFFFFFF`) with
       `4278650892` (`0xff07080c`, black hair).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
HEADER_OPS = ROOT / "tools" / "header_operations.py"

sys.path.insert(0, str(ROOT / "tools"))
import warband as wb


def _build_proximity_standup_trigger(mod: wb.WarbandModule, is_tavern: bool):
    """Build a 0.25s mission trigger that stands seated NPCs up when player is within 3.0m."""
    st = mod.stmt
    cond = (
        [
            st("neg|conversation_screen_is_active"),
            st("eq", "$talk_context", 14),
        ]
        if is_tavern
        else [
            st("neg|conversation_screen_is_active"),
            st("store_current_scene", ":l0"),
            st("eq", ":l0", "scn_acastle_interior_generic"),
        ]
    )
    body = [
        st("get_player_agent_no", ":l0"),
        st("ge", ":l0", 0),
        st("agent_is_active", ":l0"),
        st("agent_get_position", 1, ":l0"),
        st("try_for_agents", ":l1"),
        st("neq", ":l1", ":l0"),
        st("agent_is_alive", ":l1"),
        st("agent_is_human", ":l1"),
        st("agent_get_slot", ":l2", ":l1", 45),
        st("agent_get_animation", ":l3", ":l1", 0),
        st("agent_get_position", 2, ":l1"),
        st("get_distance_between_positions", ":l4", 1, 2),
        st("try_begin"),
        st("eq", ":l2", 0),
        st("le", ":l4", 300),
        st("this_or_next|eq", ":l3", "anim_sitting_low"),
        st("this_or_next|eq", ":l3", "anim_sitting_drinking_low"),
        st("this_or_next|eq", ":l3", "anim_lute_sitting"),
        st("eq", ":l3", "anim_lyre_sitting"),
        st("agent_set_slot", ":l1", 45, ":l3"),
        st("try_begin"),
        st("eq", ":l3", "anim_lute_sitting"),
        st("assign", ":l5", "anim_lute_standing"),
        st("else_try"),
        st("eq", ":l3", "anim_lyre_sitting"),
        st("assign", ":l5", "anim_lyre_standing"),
        st("else_try"),
        st("agent_get_troop_id", ":l6", ":l1"),
        st("call_script", "script_dplmc_store_troop_is_female", ":l6"),
        st("eq", "reg0", 1),
        st("assign", ":l5", "anim_stand_lady"),
        st("else_try"),
        st("assign", ":l5", "anim_stand_man"),
        st("try_end"),
        st("agent_set_stand_animation", ":l1", ":l5"),
        st("agent_set_animation", ":l1", ":l5"),
        st("else_try"),
        st("gt", ":l2", 0),
        st("gt", ":l4", 400),
        st("agent_set_stand_animation", ":l1", ":l2"),
        st("agent_set_animation", ":l1", ":l2"),
        st("agent_set_slot", ":l1", 45, 0),
        st("try_end"),
        st("try_end"),
    ]
    return (0.25, 0.0, 0.0, cond, body)


# ---------------------------------------------------------------------------
# 1. scripts.txt
# ---------------------------------------------------------------------------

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

    # 1a. script_cf_max_garrison_size: fix :l2 -> :l0 on town/castle range checks
    ops = list(smap["cf_max_garrison_size"][2])
    txt = mod.format_block(ops)
    if "(is_between, :l2, p_town_1, p_castle_1)" in txt:
        new_ops = []
        for x in ops:
            f = mod.format_block([x])
            if "(is_between, :l2, p_town_1, p_castle_1)" in f:
                new_ops.append(st("is_between", ":l0", "p_town_1", "p_castle_1"))
            elif "(is_between, :l2, p_castle_1, p_village_1)" in f:
                new_ops.append(st("is_between", ":l0", "p_castle_1", "p_village_1"))
            else:
                new_ops.append(x)
        set_ops("cf_max_garrison_size", new_ops)
        log.append("scripts.txt: fixed script_cf_max_garrison_size (:l2 -> :l0; restores 200+/100+ town/castle garrison caps)")
    else:
        log.append("scripts.txt: script_cf_max_garrison_size already patched")

    # 1b. script_refresh_village_defenders: scale bound center unrest (slot 300) by /6 with floor 10
    ops = list(smap["refresh_village_defenders"][2])
    txt = mod.format_block(ops)
    if "(party_get_slot, :l4, :l3, 300)" in txt and "(val_div, :l4, 6)" not in txt:
        idx_300 = next(i for i, x in enumerate(ops) if "(party_get_slot, :l4, :l3, 300)" in mod.format_block([x]))
        assert "(val_sub, :l2, :l4)" in mod.format_block([ops[idx_300 + 1]])
        ops[idx_300 : idx_300 + 2] = [
            ops[idx_300],
            st("val_div", ":l4", 6),
            st("val_sub", ":l2", ":l4"),
            st("val_max", ":l2", 10),
        ]
        set_ops("refresh_village_defenders", ops)
        log.append("scripts.txt: scaled unrest penalty in script_refresh_village_defenders (/6, floor 10)")
    else:
        log.append("scripts.txt: script_refresh_village_defenders already patched")

    # 1c. script_troop_does_business_in_center: debauched/sadistic lords raise unrest (+1), not -1
    ops = list(smap["troop_does_business_in_center"][2])
    changed_biz = False
    for i in range(len(ops) - 4):
        if "(troop_slot_eq, :l0, 52, 10)" in mod.format_block([ops[i]]):
            if "(val_sub, :l20, 1)" in mod.format_block([ops[i + 2]]):
                ops[i + 2] = st("val_add", ":l20", 1)
                changed_biz = True
                break
    if changed_biz:
        set_ops("troop_does_business_in_center", ops)
        log.append("scripts.txt: fixed copy-paste unrest sign for debauched/sadistic lords in script_troop_does_business_in_center")
    else:
        log.append("scripts.txt: script_troop_does_business_in_center already patched")

    # 1d. script_call_election: include trp_player in vote tally + total_vote, fix AI tie-break & re-election
    ops = list(smap["call_election"][2])
    txt = mod.format_block(ops)
    if "(val_max, $total_vote, 1)" not in txt:
        orig_msg = next(x for x in ops if x.base_op == mod.op("display_message"))
        new_ops = [
            st("store_script_param_1", ":l0"),
            st("assign", ":l1", -1),
            st("assign", ":l2", -1),
            st("assign", "$total_vote", 0),
            # Reset votes (preserve trp_player slot 156 from prsnt_player_ballot!)
            st("try_for_range", ":l3", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
            st("troop_set_slot", ":l3", 155, 0),
            st("try_begin"),
            st("neq", ":l3", "trp_player"),
            st("troop_set_slot", ":l3", 156, 0),
            st("try_end"),
            st("try_end"),
            # Cast votes
            st("try_for_range", ":l3", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
            st("assign", ":l4", 0),
            st("assign", ":l5", 0),
            st("try_begin"),
            st("troop_slot_eq", ":l3", 2, 2),
            st("store_troop_faction", ":l6", ":l3"),
            st("eq", ":l6", ":l0"),
            st("assign", ":l4", 1),
            st("else_try"),
            st("eq", ":l3", "trp_player"),
            st("eq", "$players_kingdom", ":l0"),
            st("assign", ":l4", 1),
            st("assign", ":l5", 1),
            st("try_end"),
            st("eq", ":l4", 1),
            st("assign", ":l7", -100000),
            st("assign", ":l8", -1),
            st("try_for_range", ":l9", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
            st("neq", ":l5", 1),
            st("neq", ":l3", ":l9"),
            st("assign", ":l4", 0),
            st("try_begin"),
            st("troop_slot_eq", ":l9", 2, 2),
            st("store_troop_faction", ":l10", ":l9"),
            st("eq", ":l10", ":l0"),
            st("assign", ":l4", 1),
            st("else_try"),
            st("eq", ":l9", "trp_player"),
            st("eq", "$players_kingdom", ":l0"),
            st("assign", ":l4", 1),
            st("try_end"),
            st("eq", ":l4", 1),
            st("call_script", "script_troop_get_relation_with_troop", ":l3", ":l9"),
            st("store_mul", ":l8", "reg0", 10),
            st("troop_get_slot", ":l18", ":l9", 7),
            st("val_div", ":l18", 50),
            st("val_add", ":l8", ":l18"),
            st("gt", ":l8", ":l7"),
            st("assign", ":l7", ":l8"),
            st("troop_set_slot", ":l3", 156, ":l9"),
            st("try_end"),
            st("troop_get_slot", ":l11", ":l3", 156),
            st("troop_get_slot", ":l12", ":l3", 7),
            st("try_begin"),
            st("ge", ":l11", 0),
            st("troop_get_slot", ":l13", ":l11", 155),
            st("val_add", ":l13", ":l12"),
            st("troop_set_slot", ":l11", 155, ":l13"),
            st("try_end"),
            st("try_end"),
            # Find winner (including trp_player when in Kasthind!)
            st("try_for_range", ":l3", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
            st("neg|troop_slot_eq", ":l3", 2, 15),
            st("assign", ":l4", 0),
            st("try_begin"),
            st("troop_slot_eq", ":l3", 2, 2),
            st("store_troop_faction", ":l14", ":l3"),
            st("eq", ":l14", ":l0"),
            st("assign", ":l4", 1),
            st("else_try"),
            st("eq", ":l3", "trp_player"),
            st("eq", "$players_kingdom", ":l0"),
            st("assign", ":l4", 1),
            st("try_end"),
            st("eq", ":l4", 1),
            st("troop_get_slot", ":l15", ":l3", 155),
            st("gt", ":l15", ":l2"),
            st("assign", ":l2", ":l15"),
            st("assign", ":l1", ":l3"),
            st("try_end"),
            # Sum total votes cast (including trp_player when in Kasthind!)
            st("try_for_range", ":l3", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
            st("neg|troop_slot_eq", ":l3", 2, 15),
            st("assign", ":l4", 0),
            st("try_begin"),
            st("troop_slot_eq", ":l3", 2, 2),
            st("store_troop_faction", ":l14", ":l3"),
            st("eq", ":l14", ":l0"),
            st("assign", ":l4", 1),
            st("else_try"),
            st("eq", ":l3", "trp_player"),
            st("eq", "$players_kingdom", ":l0"),
            st("assign", ":l4", 1),
            st("try_end"),
            st("eq", ":l4", 1),
            st("troop_get_slot", ":l16", ":l3", 7),
            st("val_add", "$total_vote", ":l16"),
            st("try_end"),
            st("val_max", "$total_vote", 1),
            # Apply leadership transition
            st("faction_get_slot", ":l17", ":l0", 11),
            st("try_begin"),
            st("gt", ":l17", 0),
            st("troop_set_slot", ":l17", 2, 2),
            st("try_end"),
            st("try_begin"),
            st("eq", ":l17", "trp_player"),
            st("neq", ":l1", "trp_player"),
            st("ge", ":l1", 0),
            st("call_script", "script_election_depose_player"),
            st("faction_set_slot", "fac_kingdom_6", 11, ":l1"),
            st("else_try"),
            st("eq", ":l1", "trp_player"),
            st("try_begin"),
            st("neq", ":l17", "trp_player"),
            st("call_script", "script_set_player_kingdom_6"),
            st("try_end"),
            st("faction_set_slot", "fac_kingdom_6", 11, "trp_player"),
            st("faction_set_slot", "fac_player_supporters_faction", 11, "trp_player"),
            st("else_try"),
            st("ge", ":l1", 0),
            st("faction_set_slot", ":l0", 11, ":l1"),
            st("try_end"),
            st("store_current_day", "$date_of_last_election"),
            st("try_begin"),
            st("ge", ":l1", 0),
            st("ge", ":l17", 0),
            st("str_store_troop_name", 1, ":l1"),
            st("str_store_troop_name", 2, ":l17"),
            st("assign", "reg21", ":l2"),
            st("assign", "reg22", "$total_vote"),
            orig_msg,
            st("try_end"),
        ]
        set_ops("call_election", new_ops)
        log.append("scripts.txt: fixed script_call_election (player eligible to win, renown tie-break, clean re-election/deposition, $total_vote >= 1)")
    else:
        log.append("scripts.txt: script_call_election already patched")

    # 1e. script_set_player_kingdom_6: sync fac_kingdom_6 leader slot 11 & transfer remaining centers (incl. player's fiefs)
    ops = list(smap["set_player_kingdom_6"][2])
    txt = mod.format_block(ops)
    if "(faction_set_slot, fac_kingdom_6, 11, trp_player)" not in txt:
        # Insert after lord transfer loop (before faction_set_note_available)
        note_idx = next(i for i, x in enumerate(ops) if "faction_set_note_available" in mod.format_block([x]))
        extra = [
            st("faction_set_slot", "fac_kingdom_6", 11, "trp_player"),
            st("try_for_range", ":l3", "p_town_1", "p_village_1"),
            st("store_faction_of_party", ":l4", ":l3"),
            st("eq", ":l4", "fac_kingdom_6"),
            st("party_get_slot", ":l5", ":l3", 7),
            st("call_script", "script_give_center_to_faction_aux", ":l3", "fac_player_supporters_faction"),
            st("try_begin"),
            st("ge", ":l5", 0),
            st("call_script", "script_give_center_to_lord", ":l3", ":l5", 0),
            st("try_end"),
            st("try_end"),
            st("try_for_range", ":l3", "p_village_1", "p_salt_mine"),
            st("store_faction_of_party", ":l4", ":l3"),
            st("eq", ":l4", "fac_kingdom_6"),
            st("party_set_faction", ":l3", "fac_player_supporters_faction"),
            st("try_end"),
        ]
        ops[note_idx:note_idx] = extra
        set_ops("set_player_kingdom_6", ops)
        log.append("scripts.txt: fixed script_set_player_kingdom_6 to sync leader slot 11 & transfer remaining Kasthind fiefs (incl. player's)")
    else:
        log.append("scripts.txt: script_set_player_kingdom_6 already patched")

    # 1f. script_election_depose_player: transfer remaining player-faction centers back to fac_kingdom_6
    ops = list(smap["election_depose_player"][2])
    txt = mod.format_block(ops)
    if "script_give_center_to_faction_aux" not in txt:
        note_idx = next(i for i, x in enumerate(ops) if "faction_set_note_available" in mod.format_block([x]))
        extra = [
            st("try_for_range", ":l2", "p_town_1", "p_village_1"),
            st("store_faction_of_party", ":l3", ":l2"),
            st("eq", ":l3", "fac_player_supporters_faction"),
            st("party_get_slot", ":l4", ":l2", 7),
            st("call_script", "script_give_center_to_faction_aux", ":l2", "fac_kingdom_6"),
            st("try_begin"),
            st("ge", ":l4", 0),
            st("call_script", "script_give_center_to_lord", ":l2", ":l4", 0),
            st("try_end"),
            st("try_end"),
            st("try_for_range", ":l2", "p_village_1", "p_salt_mine"),
            st("store_faction_of_party", ":l3", ":l2"),
            st("eq", ":l3", "fac_player_supporters_faction"),
            st("party_set_faction", ":l2", "fac_kingdom_6"),
            st("try_end"),
        ]
        ops[note_idx:note_idx] = extra
        set_ops("election_depose_player", ops)
        log.append("scripts.txt: fixed script_election_depose_player to transfer remaining fiefs back to fac_kingdom_6")
    else:
        log.append("scripts.txt: script_election_depose_player already patched")

    # 1g. script_create_election_string_s0_and_s2: guard div-by-0, show votes for trp_player (0), show voter weight (:l3)
    ops = list(smap["create_election_string_s0_and_s2"][2])
    txt = mod.format_block(ops)
    if "(val_max, $total_vote, 1)" not in txt:
        orig_s0 = next(x for x in ops if x.base_op == mod.op("str_store_string") and x.args[0] == 0)
        orig_s2 = next(x for x in ops if x.base_op == mod.op("str_store_string") and x.args[0] == 2)
        new_ops = [
            st("store_script_param_1", ":l0"),
            st("val_max", "$total_vote", 1),
            st("str_clear", 2),
            st("try_begin"),
            st("faction_get_slot", ":l1", ":l0", 11),
            st("ge", ":l1", 0),
            st("troop_get_slot", ":l2", ":l1", 155),
            st("str_store_troop_name", 4, ":l1"),
            st("assign", "reg11", "$total_vote"),
            st("assign", "reg12", ":l2"),
            st("val_mul", ":l2", 100),
            st("store_div", "reg13", ":l2", "$total_vote"),
            orig_s0,
            st("try_end"),
            st("try_for_range", ":l3", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
            st("neg|troop_slot_eq", ":l3", 2, 15),
            st("assign", ":l6", 0),
            st("try_begin"),
            st("troop_slot_eq", ":l3", 2, 2),
            st("store_troop_faction", ":l4", ":l3"),
            st("eq", ":l4", ":l0"),
            st("assign", ":l6", 1),
            st("else_try"),
            st("eq", ":l3", "trp_player"),
            st("eq", "$players_kingdom", ":l0"),
            st("assign", ":l6", 1),
            st("try_end"),
            st("eq", ":l6", 1),
            st("troop_get_slot", ":l5", ":l3", 156),
            st("ge", ":l5", 0),
            st("troop_get_slot", ":l2", ":l3", 7),
            st("assign", "reg14", ":l2"),
            st("str_store_troop_name", 4, ":l3"),
            st("str_store_troop_name", 5, ":l5"),
            orig_s2,
            st("try_end"),
        ]
        set_ops("create_election_string_s0_and_s2", new_ops)
        log.append("scripts.txt: fixed script_create_election_string_s0_and_s2 (div-by-0 guard, voter weight :l3, display trp_player votes)")
    else:
        log.append("scripts.txt: script_create_election_string_s0_and_s2 already patched")

    # 1h. script_effects_shotgun & script_effects_nun_gun: store_script_param_1 + move ammo deduction outside pellet loop
    for sname in ("effects_shotgun", "effects_nun_gun"):
        ops = list(smap[sname][2])
        txt = mod.format_block(ops)
        if "(store_trigger_param, :l0, 1)" in txt:
            assert "(try_for_range, :l2, 0," in mod.format_block([ops[13]])
            assert "(store_script_param_1, :l0)" in mod.format_block([ops[27]])
            new_ops = [
                ops[0],
                st("store_script_param_1", ":l0"),
                *ops[2:27],
                ops[33],       # close try_for_range :l2
                *ops[28:33],   # single party ammo deduction outside pellet loop
            ]
            set_ops(sname, new_ops)
            log.append(f"scripts.txt: fixed script_{sname} (store_script_param_1 & moved ammo deduction outside pellet loop)")
        else:
            log.append(f"scripts.txt: script_{sname} already patched")

    # 1i. script_cf_party_add_ammunition: fix val_clamp :l4, 0, :l2 -> :l3
    ops = list(smap["cf_party_add_ammunition"][2])
    if "(val_clamp, :l4, 0, :l2)" in mod.format_block([ops[8]]):
        ops[8] = st("val_clamp", ":l4", 0, ":l3")
        set_ops("cf_party_add_ammunition", ops)
        log.append("scripts.txt: fixed script_cf_party_add_ammunition clamp bound (:l2 -> :l3)")
    else:
        log.append("scripts.txt: script_cf_party_add_ammunition already patched")

    if dirty:
        mod.write_scripts(scripts)
    return log


# ---------------------------------------------------------------------------
# 2. simple_triggers.txt
# ---------------------------------------------------------------------------

def patch_simple_triggers(mod: wb.WarbandModule) -> list[str]:
    sts = mod.parse_simple_triggers()
    st = mod.stmt
    log: list[str] = []
    dirty = False

    # 2a. ST#2: support re-election ballot when $player_won_election == 1
    iv2, ops2 = sts[2]
    txt2 = mod.format_block(ops2)
    if "$player_won_election" not in txt2:
        new_ops2 = [
            st("try_begin"),
            st("lt", "$days_since_last_election", 40),
            st("val_add", "$days_since_last_election", 1),
            st("else_try"),
            st("assign", "$days_since_last_election", 0),
            st("try_begin"),
            st("eq", "$players_kingdom", "fac_kingdom_6"),
            st("start_presentation", "prsnt_player_ballot"),
            st("else_try"),
            st("eq", "$player_won_election", 1),
            st("eq", "$players_kingdom", "fac_player_supporters_faction"),
            st("start_presentation", "prsnt_player_ballot"),
            st("else_try"),
            st("call_script", "script_call_election", "fac_kingdom_6"),
            st("try_end"),
            st("try_end"),
        ]
        sts[2] = (iv2, new_ops2)
        dirty = True
        log.append("simple_triggers.txt: fixed ST#2 so Kasthind re-elections trigger ballot when player is incumbent")
    else:
        log.append("simple_triggers.txt: ST#2 already patched")

    # 2b. ST#76: check sea terrain before $player_has_homage, and stop overwriting vassal icon with icon_player
    iv76, ops76 = sts[76]
    txt76 = mod.format_block(ops76)
    if "(ge, :l1, 0)" not in txt76:
        new_ops76 = [
            st("party_get_current_terrain", ":l0", "p_main_party"),
            st("assign", ":l1", "icon_player"),
            st("try_begin"),
            st("eq", "$g_player_icon_state", 0),
            st("try_begin"),
            st("eq", ":l0", 7),
            st("party_get_slot", ":l2", "p_main_party", 74),
            st("try_begin"),
            st("eq", ":l2", 70),
            st("assign", ":l1", "icon_sayazn_map_icon_ship_steam"),
            st("else_try"),
            st("eq", ":l2", 60),
            st("assign", ":l1", "icon_sayazn_map_icon_ship_sail"),
            st("else_try"),
            st("eq", ":l2", 80),
            st("assign", ":l1", "icon_sayazn_map_icon_ship_ishtar"),
            st("else_try"),
            st("eq", ":l2", 20),
            st("assign", ":l1", "icon_sayazn_map_icon_ship_airship"),
            st("else_try"),
            st("assign", ":l1", "icon_sayazn_map_icon_ship_rowing"),
            st("try_end"),
            st("else_try"),
            st("eq", "$player_has_homage", 1),
            st("call_script", "script_cf_init_party_icons", "p_main_party"),
            st("assign", ":l1", -1),
            st("assign", "$g_player_party_icon", -1),
            st("else_try"),
            st("eq", "$campaign_type", 2),
            st("assign", ":l1", "icon_shastavi"),
            st("else_try"),
            st("eq", "$character_gender", 0),
            st("assign", ":l1", "icon_sayazn_map_icon_generic_man"),
            st("else_try"),
            st("eq", "$character_gender", 2),
            st("assign", ":l1", "icon_sayazn_map_icon_ishtar_man"),
            st("else_try"),
            st("eq", "$character_gender", 1),
            st("assign", ":l1", "icon_sayazn_map_icon_generic_woman"),
            st("else_try"),
            st("eq", "$character_gender", 3),
            st("assign", ":l1", "icon_sayazn_map_icon_ishtar_woman"),
            st("else_try"),
            st("try_end"),
            st("else_try"),
            st("eq", "$g_player_icon_state", 1),
            st("assign", ":l1", "icon_camp"),
            st("else_try"),
            st("eq", "$g_player_icon_state", 2),
            st("assign", ":l1", "icon_ship"),
            st("try_end"),
            st("ge", ":l1", 0),
            st("neq", ":l1", "$g_player_party_icon"),
            st("assign", "$g_player_party_icon", ":l1"),
            st("party_set_icon", "p_main_party", ":l1"),
        ]
        sts[76] = (iv76, new_ops76)
        dirty = True
        log.append("simple_triggers.txt: fixed ST#76 player map icon (vassals at sea show ships; land vassal icon no longer overwritten with icon_player)")
    else:
        log.append("simple_triggers.txt: ST#76 already patched")

    # 2c. ST#92: flip inverted garrison unrest (actual-ideal -> ideal-actual), clamp [-4, 4], weekly (168.35h)
    iv92, ops92 = sts[92]
    txt92 = mod.format_block(ops92)
    if "(store_sub, :l3, :l1, :l2)" in txt92 or abs(iv92 - 168.35) > 1e-4:
        new_ops92 = [
            st("try_for_range", ":l0", "p_town_1", "p_village_1"),
            st("call_script", "script_party_count_fit_for_battle", ":l0"),
            st("assign", ":l1", "reg0"),
            st("call_script", "script_party_get_ideal_size", ":l0"),
            st("assign", ":l2", "reg0"),
            st("store_sub", ":l3", ":l2", ":l1"),
            st("val_div", ":l3", 25),
            st("val_clamp", ":l3", -4, 4),
            st("party_get_slot", ":l4", ":l0", 300),
            st("val_add", ":l4", ":l3"),
            st("party_set_slot", ":l0", 300, ":l4"),
            st("call_script", "script_center_clamp_revolutionary_sentiment", ":l0"),
            st("try_end"),
        ]
        sts[92] = (168.35, new_ops92)
        dirty = True
        log.append("simple_triggers.txt: fixed ST#92 inverted garrison unrest (ideal - actual, /25, clamped [-4..+4], weekly 168.35h)")
    else:
        log.append("simple_triggers.txt: ST#92 already patched")

    # 2d. ST#93: un-kill menu_rebellion_in_cur_town & add fac_kingdom_4c to Ishtari rebels
    iv93, ops93 = sts[93]
    txt93 = mod.format_block(ops93)
    if "fac_kingdom_4c" not in txt93:
        new_ops93 = []
        i = 0
        while i < len(ops93):
            # Remove lines 24-27: (try_begin) (eq, $rebel_town, $current_town) (assign, :l2, 0) (try_end)
            if (
                i + 3 < len(ops93)
                and "(try_begin)" in mod.format_block([ops93[i]])
                and "(eq, $rebel_town, $current_town)" in mod.format_block([ops93[i + 1]])
                and "(assign, :l2, 0)" in mod.format_block([ops93[i + 2]])
                and "(try_end)" in mod.format_block([ops93[i + 3]])
            ):
                i += 4
                continue
            # Guard jump_to_menu menu_rebellion_in_cur_town with (this_or_next|eq, $rebellion_here, 1) (neg|map_free)
            if (
                i + 2 < len(ops93)
                and "(eq, $rebel_town, $current_town)" in mod.format_block([ops93[i]])
                and "(ge, $rebel_town, 1)" in mod.format_block([ops93[i + 1]])
                and "(jump_to_menu, menu_rebellion_in_cur_town)" in mod.format_block([ops93[i + 2]])
            ):
                new_ops93.extend([
                    ops93[i],
                    ops93[i + 1],
                    st("this_or_next|eq", "$rebellion_here", 1),
                    st("neg|map_free"),
                    ops93[i + 2],
                ])
                i += 3
                continue
            # Add fac_kingdom_4c alongside fac_kingdom_4b for Ishtari rebels (fac_kingdom_11)
            if "(eq, $rebel_town_faction, fac_kingdom_4b)" in mod.format_block([ops93[i]]):
                new_ops93.append(st("this_or_next|eq", "$rebel_town_faction", "fac_kingdom_4b"))
                new_ops93.append(st("eq", "$rebel_town_faction", "fac_kingdom_4c"))
                i += 1
                continue
            new_ops93.append(ops93[i])
            i += 1
        sts[93] = (iv93, new_ops93)
        dirty = True
        log.append("simple_triggers.txt: fixed ST#93 dead menu_rebellion_in_cur_town guard & added fac_kingdom_4c to Ishtari rebels")
    else:
        log.append("simple_triggers.txt: ST#93 already patched")

    if dirty:
        mod.write_simple_triggers(sts)
    return log


# ---------------------------------------------------------------------------
# 3. menus.txt
# ---------------------------------------------------------------------------

def patch_menus(mod: wb.WarbandModule) -> list[str]:
    menus = mod.parse_menus()
    mmap = {m["id"]: m for m in menus}
    st = mod.stmt
    log: list[str] = []
    dirty = False

    # 3a. menu_tournament_participants: use jacobhinds tournament scripts
    m_part = mmap["menu_tournament_participants"]
    txt_part = mod.format_block(m_part["ops"])
    if "script_sort_tournament_participant_troops" in txt_part:
        new_ops = []
        for x in m_part["ops"]:
            f = mod.format_block([x])
            if "script_sort_tournament_participant_troops" in f:
                new_ops.append(st("call_script", "script_jacobhinds_sort_tournament_participant_troops"))
            elif "script_get_num_tournament_participants" in f:
                new_ops.append(st("call_script", "script_jacobhinds_get_num_tournament_participants"))
            else:
                new_ops.append(x)
        m_part["ops"] = new_ops
        dirty = True
        log.append("menus.txt: fixed menu_tournament_participants to call script_jacobhinds_* (fixes blank participant list)")
    else:
        log.append("menus.txt: menu_tournament_participants already patched")

    # 3b. menu_town_tournament_won_by_another: use jacobhinds sort script
    m_won = mmap["menu_town_tournament_won_by_another"]
    if "script_sort_tournament_participant_troops" in mod.format_block(m_won["ops"]):
        m_won["ops"] = [
            st("call_script", "script_jacobhinds_sort_tournament_participant_troops")
            if "script_sort_tournament_participant_troops" in mod.format_block([x])
            else x
            for x in m_won["ops"]
        ]
        dirty = True
        log.append("menus.txt: fixed menu_town_tournament_won_by_another to call script_jacobhinds_sort_tournament_participant_troops")
    else:
        log.append("menus.txt: menu_town_tournament_won_by_another already patched")

    # 3c. menu_previous_election_results: pass active Kasthind faction (fac_player_supporters_faction if player won)
    m_elec = mmap["menu_previous_election_results"]
    if "$player_won_election" not in mod.format_block(m_elec["ops"]):
        m_elec["ops"] = [
            st("assign", ":l0", "fac_kingdom_6"),
            st("try_begin"),
            st("eq", "$player_won_election", 1),
            st("eq", "$players_kingdom", "fac_player_supporters_faction"),
            st("assign", ":l0", "fac_player_supporters_faction"),
            st("try_end"),
            st("call_script", "script_create_election_string_s0_and_s2", ":l0"),
            st("call_script", "script_game_get_date_text", 0, "$date_of_last_election"),
        ]
        dirty = True
        log.append("menus.txt: fixed menu_previous_election_results to query active Kasthind faction when player wins")
    else:
        log.append("menus.txt: menu_previous_election_results already patched")

    # 3d. menu_rebellion_in_cur_town:mno_defeat_rebel: include fac_kingdom_4c for Ishtari rebels
    m_reb = mmap["menu_rebellion_in_cur_town"]
    opt_def = next(o for o in m_reb["options"] if o["id"] == "mno_defeat_rebel")
    if "fac_kingdom_4c" not in mod.format_block(opt_def["conseqs"]):
        new_cons = []
        for x in opt_def["conseqs"]:
            if "(eq, $rebel_town_faction, fac_kingdom_4b)" in mod.format_block([x]):
                new_cons.append(st("this_or_next|eq", "$rebel_town_faction", "fac_kingdom_4b"))
                new_cons.append(st("eq", "$rebel_town_faction", "fac_kingdom_4c"))
            else:
                new_cons.append(x)
        opt_def["conseqs"] = new_cons
        dirty = True
        log.append("menus.txt: added fac_kingdom_4c to menu_rebellion_in_cur_town:mno_defeat_rebel")
    else:
        log.append("menus.txt: menu_rebellion_in_cur_town already patched")

    if dirty:
        mod.write_menus(menus)
    return log


# ---------------------------------------------------------------------------
# 4. conversation.txt
# ---------------------------------------------------------------------------

def patch_dialogs(mod: wb.WarbandModule) -> list[str]:
    dialogs = mod.parse_dialogs()
    log: list[str] = []
    dirty = False

    # dlg#3658 (dlga_ishtar_settlers_accept:close_window): stop adding settler count to slot 300 (unrest)
    dlg = next(d for d in dialogs if d["id"] == "dlga_ishtar_settlers_accept:close_window")
    txt = mod.format_block(dlg["conseqs"])
    if "(party_set_slot, $temp, 300, :l1)" in txt:
        new_cons = []
        i = 0
        cons = dlg["conseqs"]
        while i < len(cons):
            if (
                i + 2 < len(cons)
                and "(party_get_slot, :l1, $temp, 300)" in mod.format_block([cons[i]])
                and "(val_add, :l1, :l0)" in mod.format_block([cons[i + 1]])
                and "(party_set_slot, $temp, 300, :l1)" in mod.format_block([cons[i + 2]])
            ):
                i += 3
                continue
            new_cons.append(cons[i])
            i += 1
        dlg["conseqs"] = new_cons
        dirty = True
        log.append("conversation.txt: removed bogus revolutionary sentiment (+unrest) bump when settling refugees in dlg#3658")
    else:
        log.append("conversation.txt: dlg#3658 already patched")

    if dirty:
        mod.write_dialogs(dialogs)
    return log


# ---------------------------------------------------------------------------
# 5. mission_templates.txt (Sitting NPC Dialogue Camera Fix)
# ---------------------------------------------------------------------------

def patch_mission_templates(mod: wb.WarbandModule) -> list[str]:
    mts = mod.parse_mission_templates()
    mtmap = {mt["id"]: mt for mt in mts}
    log: list[str] = []
    dirty = False

    for mt_id, is_tavern in (("mst_town_default", True), ("mst_castle_visit", False)):
        mt = mtmap[mt_id]
        already = any(
            "(agent_get_slot, :l2, :l1, 45)" in mod.format_block(tr[4])
            for tr in mt["triggers"]
        )
        if not already:
            mt["triggers"].append(_build_proximity_standup_trigger(mod, is_tavern=is_tavern))
            dirty = True
            log.append(f"mission_templates.txt: added 3.0m proximity stand-up trigger to {mt_id} (fixes sitting NPC dialogue camera)")
        else:
            log.append(f"mission_templates.txt: {mt_id} proximity stand-up trigger already present")

    if dirty:
        mod.write_mission_templates(mts)
    return log


# ---------------------------------------------------------------------------
# 6. troops.txt (8 combat troops with 0 proficiency for equipped weapons)
# ---------------------------------------------------------------------------

TROOP_PROF_FIXES: dict[str, tuple[int, int]] = {
    # troop_id: (prof_index, min_value)  [5=throwing, 6=firearms]
    "trp_mercenary_kutt_cavalry": (5, 200),
    "trp_swadian_special_gren_2": (5, 200),
    "trp_khergit_skirmisher": (5, 80),
    "trp_nun_recruit": (5, 90),
    "trp_nun_musketeer": (5, 160),
    "trp_swadian_messenger": (6, 130),
    "trp_sarranid_officer": (6, 220),
    "trp_ishtar_bandit_female": (6, 180),
}


def patch_troops() -> list[str]:
    path = MOD_DIR / "troops.txt"
    raw_bytes = path.read_bytes()
    crlf = "\r\n" if b"\r\n" in raw_bytes else "\n"
    lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
    log: list[str] = []
    fixed = 0

    i = 2
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        tid = lines[i].split()[0]
        if tid in TROOP_PROF_FIXES:
            pidx, min_val = TROOP_PROF_FIXES[tid]
            profs = [int(x) for x in lines[i + 3].split()]
            if profs[pidx] < min_val:
                profs[pidx] = min_val
                lines[i + 3] = " " + " ".join(str(x) for x in profs) + " "
                fixed += 1
        i += 6

    if fixed:
        path.write_bytes((crlf.join(lines) + crlf).encode("utf-8"))
        log.append(f"troops.txt: populated missing Throwing/Firearms proficiencies on {fixed} combat troops")
    else:
        log.append("troops.txt: all 8 Throwing/Firearms proficiencies already patched")
    return log


# ---------------------------------------------------------------------------
# 7. skins.txt (shastavi_woman morph flag + 36-bit hair color overflow)
# ---------------------------------------------------------------------------

def patch_skins() -> list[str]:
    path = MOD_DIR / "skins.txt"
    raw_bytes = path.read_bytes()
    crlf = "\r\n" if b"\r\n" in raw_bytes else "\n"
    lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
    log: list[str] = []
    dirty = False

    morph_fixed = False
    color_fixes = 0
    for idx, line in enumerate(lines):
        if line.strip() == "shastavi_woman 0":
            lines[idx] = line.replace("shastavi_woman 0", "shastavi_woman 1")
            morph_fixed = True
            dirty = True
        if "68451502092" in lines[idx]:
            cnt = lines[idx].count("68451502092")
            lines[idx] = lines[idx].replace("68451502092", "4278650892")
            color_fixes += cnt
            dirty = True

    if morph_fixed:
        log.append("skins.txt: set shastavi_woman flag 0 -> 1 (enables skf_use_morph_key_10 feminine armor morphs)")
    else:
        log.append("skins.txt: shastavi_woman morph flag already set")
    if color_fixes:
        log.append(f"skins.txt: fixed {color_fixes} 36-bit overflowed hair color entries (0xff007080c -> 0xff07080c black hair)")
    else:
        log.append("skins.txt: hair color entries already clean")

    if dirty:
        path.write_bytes((crlf.join(lines) + crlf).encode("utf-8"))
    return log


def main() -> None:
    mod = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    print("=== Applying Phase 8 Reddit Deep-Audit & Mechanics Fixes ===")
    for fn in (patch_scripts, patch_simple_triggers, patch_menus, patch_dialogs, patch_mission_templates):
        for msg in fn(mod):
            print(" ", msg)
    for msg in patch_troops():
        print(" ", msg)
    for msg in patch_skins():
        print(" ", msg)
    print("=== Phase 8 Complete ===")


if __name__ == "__main__":
    main()
