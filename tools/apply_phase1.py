#!/usr/bin/env python3
"""
Phase 1 Bugfix Patcher for Sayazn 3.0 (Game-Breaking Crashes, Softlocks & Red Script/Mesh Errors).

Applies all 17 surgical fixes to mod/ without shifting any Warband symbol IDs
(preserves maximum save-game compatibility). Safe to re-run (idempotent).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from warband import Statement, WarbandModule  # noqa: E402


def patch_module_ini(mod_dir: Path) -> str:
    """Fix 1: Clean up module.ini (VC serial prompt, corrupted 0x1F byte in BRF name, duplicate BRF load)."""
    path = mod_dir / "module.ini"
    raw_bytes = path.read_bytes()
    changes = []

    # 1a. Comment out operation_set_version = 1166 (removes VC CD-key prompt)
    old_vc = b"operation_set_version = 1166"
    new_vc = b"#operation_set_version = 1166 # Disabled: Sayazn 3.0 uses zero VC-only opcodes"
    if new_vc in raw_bytes:
        changes.append("operation_set_version (already applied)")
    else:
        assert old_vc in raw_bytes, "operation_set_version = 1166 not found in module.ini"
        raw_bytes = raw_bytes.replace(old_vc, new_vc, 1)
        changes.append("commented out operation_set_version = 1166")

    # 1b. Fix hidden 0x1F control character in load_mod_resource = sayazn_ishtar\x1f_desert_light
    bad_brf = b"load_mod_resource = sayazn_ishtar\x1f_desert_light"
    good_brf = b"load_mod_resource = sayazn_ishtar_desert_light"
    if bad_brf in raw_bytes:
        raw_bytes = raw_bytes.replace(bad_brf, good_brf, 1)
        changes.append("fixed hidden 0x1F byte in sayazn_ishtar_desert_light")
    else:
        assert good_brf in raw_bytes, "sayazn_ishtar_desert_light not found in module.ini"
        changes.append("sayazn_ishtar_desert_light (already applied)")

    # 1c. Remove duplicate load_mod_resource = sayazn_new_dome_helmet (keep first occurrence)
    dup_line = b"load_mod_resource = sayazn_new_dome_helmet"
    dup_commented = b"#load_mod_resource = sayazn_new_dome_helmet # duplicate removed"
    if dup_commented in raw_bytes:
        changes.append("duplicate sayazn_new_dome_helmet (already applied)")
    elif raw_bytes.count(dup_line) == 2:
        first_idx = raw_bytes.index(dup_line)
        second_idx = raw_bytes.index(dup_line, first_idx + len(dup_line))
        raw_bytes = (
            raw_bytes[:second_idx]
            + dup_commented
            + raw_bytes[second_idx + len(dup_line) :]
        )
        changes.append("commented out duplicate sayazn_new_dome_helmet")
    else:
        assert raw_bytes.count(dup_line) == 1
        changes.append("duplicate sayazn_new_dome_helmet (already applied)")

    path.write_bytes(raw_bytes)
    return "; ".join(changes)


def patch_missing_meshes(mod_dir: Path) -> str:
    """Fix 16: Repair missing mesh references in item_kinds1.txt and meshes.txt."""
    changes = []

    items_path = mod_dir / "item_kinds1.txt"
    items_raw = items_path.read_bytes().decode("utf-8", errors="replace")
    item_fixes = [
        (
            " itm_sayazn_banner Banner Banner 1  banner_yari 0 ",
            " itm_sayazn_banner Banner Banner 1  banner_1 0 ",
            "itm_sayazn_banner: banner_yari -> banner_1",
        ),
        (
            " itm_sayazn_ishtar_boots_black Ishtari_Boots Ishtari_Boots 1  sayazn_ishtar_new_armour_black 0 ",
            " itm_sayazn_ishtar_boots_black Ishtari_Boots Ishtari_Boots 1  sayazn_ishtar_new_armour_brown 0 ",
            "itm_sayazn_ishtar_boots_black: sayazn_ishtar_new_armour_black -> sayazn_ishtar_new_armour_brown",
        ),
    ]
    items_changed = False
    for old, new, label in item_fixes:
        if new in items_raw:
            changes.append(f"{label} (already applied)")
        else:
            assert old in items_raw, f"Expected line not found in item_kinds1.txt: {old}"
            items_raw = items_raw.replace(old, new, 1)
            items_changed = True
            changes.append(label)
    if items_changed:
        items_path.write_bytes(items_raw.encode("utf-8"))

    meshes_path = mod_dir / "meshes.txt"
    meshes_raw = meshes_path.read_bytes().decode("utf-8", errors="replace")
    old_mesh = "mesh_banner_kingdom_3b 0 banner_kingdom_3b "
    new_mesh = "mesh_banner_kingdom_3b 0 banner_kingdom_3a "
    if new_mesh in meshes_raw:
        changes.append("mesh_banner_kingdom_3b -> banner_kingdom_3a (already applied)")
    else:
        assert old_mesh in meshes_raw, "mesh_banner_kingdom_3b not found in meshes.txt"
        meshes_raw = meshes_raw.replace(old_mesh, new_mesh, 1)
        meshes_path.write_bytes(meshes_raw.encode("utf-8"))
        changes.append("mesh_banner_kingdom_3b -> banner_kingdom_3a")

    return "; ".join(changes)


def patch_mission_templates(wb: WarbandModule) -> list[str]:
    """
    Fix 2: Battle corner teleport on foot (3 battle mission templates).
    Fix 14: Uninitialized :l3 cheer trigger & swapped victory sounds (10 mission templates).
    """
    mts = wb.parse_mission_templates()
    mt_map = {m["id"]: m for m in mts}
    s = wb.stmt
    logs = []

    # --- Fix 2: Battle corner teleport on foot ---
    corner_targets = [
        ("mst_lead_charge", 70),
        ("mst_village_raid", 67),
        ("mst_quick_battle_battle", 69),
    ]
    corner_fixed = 0
    for mt_id, tid in corner_targets:
        ci, di, ri, conds, conseqs = mt_map[mt_id]["triggers"][tid]
        if len(conseqs) == 118 and conseqs[95] == s("set_show_messages", 0):
            continue
        assert len(conseqs) == 137, f"{mt_id}:trig{tid} unexpected len {len(conseqs)}"
        assert conseqs[95] == s("try_begin")
        assert conseqs[102] == s("agent_set_position", "$fplayer_agent_no", 2)
        assert conseqs[106] == s("call_script", "script_cf_player_attempt_formation", 0, "reg0")
        assert conseqs[112] == s("agent_set_position", "$fplayer_agent_no", 49)
        assert conseqs[113] == s("try_end")
        assert conseqs[114] == s("set_show_messages", 0)
        # Remove lines 95..113 (teleport + disabled cf_player_attempt_formation calls + restore)
        new_conseqs = conseqs[:95] + conseqs[114:]
        mt_map[mt_id]["triggers"][tid] = (ci, di, ri, conds, new_conseqs)
        corner_fixed += 1
    logs.append(f"Fix 2 (Battle corner teleport on foot): patched {corner_fixed}/3 MTs")

    # --- Fix 14: Cheer trigger missing try_for_agents + swapped victory sounds ---
    cheer_targets = [
        ("mst_lead_charge", 44),
        ("mst_village_attack_bandits", 39),
        ("mst_village_raid", 41),
        ("mst_sea_battle", 41),
        ("mst_besiege_inner_battle_castle", 40),
        ("mst_besiege_inner_battle_town_center", 40),
        ("mst_castle_attack_walls_defenders_sally", 42),
        ("mst_castle_attack_walls_belfry", 54),
        ("mst_castle_attack_walls_ladder", 49),
        ("mst_quick_battle_battle", 43),
    ]
    cheer_fixed = 0
    for mt_id, tid in cheer_targets:
        ci, di, ri, conds, conseqs = mt_map[mt_id]["triggers"][tid]
        if len(conseqs) == 120 and conseqs[100] == s("try_for_agents", ":l3"):
            continue
        assert len(conseqs) == 118, f"{mt_id}:trig{tid} unexpected len {len(conseqs)}"
        assert conseqs[99] == s("else_try")
        assert conseqs[100] == s("gt", ":l3", 0)
        assert conseqs[112] == s("agent_play_sound", ":l3", "snd_man_victory")
        assert conseqs[115] == s("agent_play_sound", ":l3", "snd_woman_victory")
        assert conseqs[117] == s("try_end")
        fixed_tail = [
            s("else_try"),
            s("try_for_agents", ":l3"),
            *conseqs[100:112],
            s("agent_play_sound", ":l3", "snd_woman_victory"),
            *conseqs[113:115],
            s("agent_play_sound", ":l3", "snd_man_victory"),
            s("try_end"),
            s("try_end"),
            s("try_end"),
        ]
        new_conseqs = conseqs[:99] + fixed_tail
        mt_map[mt_id]["triggers"][tid] = (ci, di, ri, conds, new_conseqs)
        cheer_fixed += 1
    logs.append(f"Fix 14 (Cheer trigger uninitialized :l3 + swapped sounds): patched {cheer_fixed}/10 MTs")

    wb.write_mission_templates(mts)
    return logs


def patch_scripts(wb: WarbandModule) -> list[str]:
    """
    Fixes 3a-c (walkers/sandals), 4b (call_election), 6b-f (population/simulate_battle),
    7a (AI lord improvement overflow), 8 (tournament loop), 12-13 (invalid troop/party guards).
    """
    scripts = wb.parse_scripts()
    idx_map = {name: i for i, (name, _, _) in enumerate(scripts)}
    s = wb.stmt
    logs = []

    def get_stmts(name: str) -> list[Statement]:
        return scripts[idx_map[name]][2]

    def set_stmts(name: str, new_stmts: list[Statement]) -> None:
        n, flag, _ = scripts[idx_map[name]]
        scripts[idx_map[name]] = (n, flag, new_stmts)

    # --- Fix 3a: script_init_town_walkers (64-clone explosion) ---
    st = get_stmts("init_town_walkers")
    old_sv = s("set_visitors", ":l19", ":l17", "$num_town_walkers")
    new_sv = s("set_visitor", ":l19", ":l17", ":l18")
    if st[120] == new_sv:
        logs.append("Fix 3a (init_town_walkers): already applied")
    else:
        assert st[120] == old_sv, f"Unexpected init_town_walkers:120: {st[120]}"
        st[120] = new_sv
        logs.append("Fix 3a (init_town_walkers): set_visitors -> set_visitor")

    # --- Fix 3b: script_set_town_walker_destination (remove debug spam) ---
    st = get_stmts("set_town_walker_destination")
    if len(st) == 79 and st[-1] == s("try_end"):
        logs.append("Fix 3b (set_town_walker_destination): already applied")
    else:
        assert len(st) == 81
        assert st[78] == s("assign", "reg1", ":l3")
        assert st[79].base_op == wb.op("display_message")
        set_stmts("set_town_walker_destination", st[:78] + st[80:])
        logs.append("Fix 3b (set_town_walker_destination): removed debug display_message")

    # --- Fix 3c: script_item_swap_sandal (+23 typo -> +3) ---
    st = get_stmts("item_swap_sandal")
    if st[49] == s("val_add", ":l7", 3):
        logs.append("Fix 3c (item_swap_sandal): already applied")
    else:
        assert st[48] == s("eq", ":l5", 7)
        assert st[49] == s("val_add", ":l7", 23)
        st[49] = s("val_add", ":l7", 3)
        logs.append("Fix 3c (item_swap_sandal): val_add :l7, 23 -> 3")

    # --- Fix 4b: script_call_election (preserve player vote, guard invalid troop IDs, remove debug) ---
    st = get_stmts("call_election")
    if st[6] == s("try_begin") and st[7] == s("neq", ":l3", "trp_player"):
        logs.append("Fix 4b (call_election): already applied")
    else:
        assert len(st) == 95, f"Unexpected call_election len {len(st)}"
        assert st[6] == s("troop_set_slot", ":l3", 156, 0)
        assert st[19] == s("str_store_troop_name", 2, "reg1")
        assert st[46].base_op == wb.op("display_message")
        assert st[56].base_op == wb.op("display_message")
        assert st[87] == s("faction_set_slot", ":l0", 11, ":l1")
        new_st = [
            *st[0:6],
            # Only clear slot 156 for non-player troops so player ballot choice is preserved
            s("try_begin"),
            s("neq", ":l3", "trp_player"),
            s("troop_set_slot", ":l3", 156, 0),
            s("try_end"),
            *st[7:19],
            # Remove lines 19-20 (uninitialized reg1 debug print)
            *st[21:44],
            # Remove lines 44-46 (debug "testing with...")
            *st[47:53],
            # Remove lines 53-56 (debug "...votes for..."), and guard :l11 >= 0 (in case player abstained)
            s("try_begin"),
            s("ge", ":l11", 0),
            *st[57:60],
            s("try_end"),
            *st[60:78],
            # Guard :l17 >= 0 before touching previous leader slot
            s("try_begin"),
            s("ge", ":l17", 0),
            st[78],
            s("try_end"),
            *st[79:87],
            # Guard :l1 >= 0 before assigning new faction leader
            s("ge", ":l1", 0),
            st[87],
            st[88],
            st[89],
            # Guard winner/old-leader announcement against -1
            s("try_begin"),
            s("ge", ":l1", 0),
            s("ge", ":l17", 0),
            *st[90:95],
            s("try_end"),
        ]
        set_stmts("call_election", new_st)
        logs.append("Fix 4b (call_election): preserved player vote, guarded invalid troops, removed debug spam")

    # --- Fix 6b & 11: script_game_event_simulate_battle (party_is_active guard + :l22 pop bug) ---
    st = get_stmts("game_event_simulate_battle")
    if st[13] == s("party_is_active", ":l0"):
        logs.append("Fix 6b/11 (game_event_simulate_battle): already applied")
    else:
        assert st[12] == s("ge", ":l0", 1)
        assert st[13] == s("party_slot_eq", ":l0", 0, 33)
        assert st[558] == s("party_get_slot", ":l82", "$g_encountered_party", 301)
        assert st[559] == s("val_div", ":l82", 10)
        assert st[560] == s("party_set_slot", "$g_encountered_party", 301, ":l82")
        new_st = (
            st[:13]
            + [s("party_is_active", ":l0")]
            + st[13:558]
            + [
                s("party_get_slot", ":l82", ":l22", 301),
                s("val_div", ":l82", 10),
                s("val_max", ":l82", 10),
                s("party_set_slot", ":l22", 301, ":l82"),
            ]
            + st[561:]
        )
        set_stmts("game_event_simulate_battle", new_st)
        logs.append("Fix 6b/11 (game_event_simulate_battle): added party_is_active(:l0) + fixed $g_encountered_party -> :l22 with floor 10")

    # --- Fix 6c: script_cf_population_party_add_members (never fail callers) ---
    st = get_stmts("cf_population_party_add_members")
    if len(st) == 15 and st[4] == s("try_begin"):
        logs.append("Fix 6c (cf_population_party_add_members): already applied")
    else:
        assert len(st) == 10 and st[7] == s("ge", ":l4", 100)
        new_st = [
            *st[0:4],
            s("try_begin"),
            s("call_script", "script_get_closest_center", ":l0"),
            s("assign", ":l3", "reg0"),
            s("gt", ":l3", 0),
            s("party_is_active", ":l3"),
            s("party_get_slot", ":l4", ":l3", 301),
            s("ge", ":l4", 100),
            s("val_sub", ":l4", ":l2"),
            s("val_max", ":l4", 0),
            s("party_set_slot", ":l3", 301, ":l4"),
            s("try_end"),
        ]
        set_stmts("cf_population_party_add_members", new_st)
        logs.append("Fix 6c (cf_population_party_add_members): wrapped pop deduction in try_begin with floor 0")

    # --- Fix 6d: script_cf_population_add_party_template (never fail callers) ---
    st = get_stmts("cf_population_add_party_template")
    if len(st) == 17 and st[6] == s("try_begin"):
        logs.append("Fix 6d (cf_population_add_party_template): already applied")
    else:
        assert len(st) == 12 and st[9] == s("ge", ":l6", 100)
        new_st = [
            *st[0:6],
            s("try_begin"),
            s("call_script", "script_get_closest_center", ":l0"),
            s("assign", ":l5", "reg0"),
            s("gt", ":l5", 0),
            s("party_is_active", ":l5"),
            s("party_get_slot", ":l6", ":l5", 301),
            s("ge", ":l6", 100),
            s("val_sub", ":l6", ":l4"),
            s("val_max", ":l6", 0),
            s("party_set_slot", ":l5", 301, ":l6"),
            s("try_end"),
        ]
        set_stmts("cf_population_add_party_template", new_st)
        logs.append("Fix 6d (cf_population_add_party_template): wrapped pop deduction in try_begin with floor 0")

    # --- Fix 6e: script_cf_migrate_to_most_prosperous_friendly_town_in_trade_route ---
    st = get_stmts("cf_migrate_to_most_prosperous_friendly_town_in_trade_route")
    if len(st) == 37 and st[4] == s("assign", ":l13", ":l3"):
        logs.append("Fix 6e (cf_migrate_to_most_prosperous...): already applied")
    else:
        assert len(st) == 36
        assert st[3] == s("party_get_slot", ":l3", ":l0", 50)
        assert st[17] == s("store_sub", ":l9", ":l8", ":l3")
        new_st = (
            st[:4]
            + [s("assign", ":l13", ":l3")]
            + st[4:17]
            + [s("store_sub", ":l9", ":l8", ":l13")]
            + st[18:]
        )
        set_stmts("cf_migrate_to_most_prosperous_friendly_town_in_trade_route", new_st)
        logs.append("Fix 6e (cf_migrate_to_most_prosperous...): saved initial prosperity :l13 so delta != 0")

    # --- Fix 6f: script_center_process_population (3-arg eq + duplicate eq) ---
    st = get_stmts("center_process_population")
    if st[9] == s("eq", ":l5", ":l0") and st[73] == s("eq", ":l12", 28) and st[74] == s("val_add", ":l15", 1):
        logs.append("Fix 6f (center_process_population): already applied")
    else:
        assert st[9].base_op == wb.op("eq") and len(st[9].args) == 3
        assert st[73] == s("eq", ":l12", 28) and st[74] == s("eq", ":l12", 28)
        new_st = st[:9] + [s("eq", ":l5", ":l0")] + st[10:74] + st[75:]
        set_stmts("center_process_population", new_st)
        logs.append("Fix 6f (center_process_population): fixed 3-arg eq and duplicate eq :l12, 28")

    # --- Fix 7a: script_calculate_hero_weekly_net_income_and_add_to_wealth (improvement overflow) ---
    st = get_stmts("calculate_hero_weekly_net_income_and_add_to_wealth")
    if st[98] == s("neg|party_slot_ge", ":l21", ":l23", 3):
        logs.append("Fix 7a (calculate_hero_weekly_net_income...): already applied")
    else:
        assert st[98] == s("neg|party_slot_eq", ":l21", ":l23", 3)
        assert st[105] == s("neg|party_slot_eq", ":l21", ":l23", 1)
        assert st[107] == s("call_script", "script_list_add", "trp_upgrades", ":l23")
        assert st[115] == s("party_get_slot", ":l26", ":l20", ":l24")
        fixed_loop_body = [
            s("try_begin"),
            *st[93:98],
            s("neg|party_slot_ge", ":l21", ":l23", 3),
            s("assign", ":l22", 1),
            s("call_script", "script_list_add", "trp_upgrades", ":l23"),
            s("else_try"),
            *st[101:105],
            s("neg|party_slot_ge", ":l21", ":l23", 1),
            s("assign", ":l22", 1),
            s("call_script", "script_list_add", "trp_upgrades", ":l23"),
            s("try_end"),
        ]
        new_st = (
            st[:92]
            + fixed_loop_body
            + st[108:115]
            + [s("party_get_slot", ":l26", ":l21", ":l24")]
            + st[116:]
        )
        set_stmts("calculate_hero_weekly_net_income_and_add_to_wealth", new_st)
        logs.append("Fix 7a (calculate_hero_weekly_net_income...): moved list_add inside max-level checks, fixed :l20 -> :l21")

    # --- Fix 8: script_jacobhinds_end_tournament_fight (infinite 3-participant loop) ---
    st = get_stmts("jacobhinds_end_tournament_fight")
    if len(st) == 11 and st[7] == s("call_script", "script_jacobhinds_add_tournament_participant", "trp_player"):
        logs.append("Fix 8 (jacobhinds_end_tournament_fight): already applied")
    else:
        assert len(st) == 58
        assert st[4] == s("call_script", "script_jacobhinds_remove_tournament_participants_randomly", ":l2")
        assert st[57] == s("jump_to_menu", "menu_town_tournament")
        new_st = [
            s("store_script_param", ":l0", 1),
            s("call_script", "script_jacobhinds_get_num_tournament_participants"),
            s("assign", ":l1", "reg0"),
            s("store_div", ":l2", ":l1", 2),
            s("call_script", "script_jacobhinds_remove_tournament_participants_randomly", ":l2"),
            s("try_begin"),
            s("eq", ":l0", 1),
            s("call_script", "script_jacobhinds_add_tournament_participant", "trp_player"),
            s("try_end"),
            s("assign", "$g_tournament_player_team_won", ":l0"),
            s("jump_to_menu", "menu_town_tournament"),
        ]
        set_stmts("jacobhinds_end_tournament_fight", new_st)
        logs.append("Fix 8 (jacobhinds_end_tournament_fight): replaced spectator-scraping loop with clean 1v1 winner progression")

    # --- Fix 12: script_assign_lords_to_empty_centers (guard :l7 >= 0) ---
    st = get_stmts("assign_lords_to_empty_centers")
    if st[120] == s("ge", ":l7", 0):
        logs.append("Fix 12 (assign_lords_to_empty_centers): already applied")
    else:
        assert st[119] == s("else_try")
        assert st[120] == s("troop_slot_eq", ":l7", 46, 0)
        new_st = st[:120] + [s("ge", ":l7", 0)] + st[120:]
        set_stmts("assign_lords_to_empty_centers", new_st)
        logs.append("Fix 12 (assign_lords_to_empty_centers): added (ge, :l7, 0) before troop_slot_eq")

    # --- Fix 13: script_decide_faction_ai (guard :l3 >= 0) ---
    st = get_stmts("decide_faction_ai")
    if st[556] == s("ge", ":l3", 0):
        logs.append("Fix 13 (decide_faction_ai): already applied")
    else:
        assert st[555] == s("assign", ":l59", 30)
        assert st[556] == s("troop_get_slot", ":l60", ":l3", 10)
        new_st = st[:556] + [s("ge", ":l3", 0)] + st[556:]
        set_stmts("decide_faction_ai", new_st)
        logs.append("Fix 13 (decide_faction_ai): added (ge, :l3, 0) before troop_get_slot")

    wb.write_scripts(scripts)
    return logs


def patch_presentations(wb: WarbandModule) -> list[str]:
    """Fix 4a: Kasthind election ballot (prsnt_player_ballot) swapped slot args + Cancel/Abstain button + layout."""
    prsnts = wb.parse_presentations()
    pmap = {p["id"]: p for p in prsnts}
    p = pmap["prsnt_player_ballot"]
    s = wb.stmt
    logs = []

    ti0, st0 = p["triggers"][0]
    ti1, st1 = p["triggers"][1]
    if len(st1) >= 5 and st1[4] == s("val_sub", ":l1", 1):
        logs.append("Fix 4a (prsnt_player_ballot): already applied")
        return logs

    assert len(st0) == 36
    assert st0[31] == s("troop_set_slot", ":l1", "trp_temp_array_a", ":l3")
    assert st0[30].base_op == wb.op("create_button_overlay")
    btn_qstr = st0[30].args[1]  # preserve exact qstr "{s1}, {s2}Relation: {reg0}"

    new_st0 = [
        s("set_fixed_point_multiplier", 1000),
        # Clear previous overlay->troop mappings so stale IDs never collide
        s("try_for_range", ":l4", 0, 200),
        s("troop_set_slot", "trp_temp_array_a", ":l4", 0),
        s("try_end"),
        s("str_clear", 0),
        s("create_text_overlay", "$g_presentation_ballot_container", 0, 131072),
        s("position_set_x", 1, 250),
        s("position_set_y", 1, 130),
        s("overlay_set_position", "$g_presentation_ballot_container", 1),
        s("position_set_x", 1, 505),
        s("position_set_y", 1, 500),
        s("overlay_set_area_size", "$g_presentation_ballot_container", 1),
        s("set_container_overlay", "$g_presentation_ballot_container"),
        s("assign", ":l5", 10),
        s("assign", ":l0", "$players_kingdom"),
        s("try_for_range", ":l1", "trp_kingdom_heroes_including_player_begin", "trp_kingdom_1_pretender"),
        s("troop_slot_eq", ":l1", 2, 2),
        s("store_troop_faction", ":l2", ":l1"),
        s("eq", ":l2", ":l0"),
        s("str_clear", 2),
        s("str_store_troop_name", 1, ":l1"),
        s("try_begin"),
        s("faction_slot_eq", ":l0", 8, ":l1"),
        s("else_try"),
        s("faction_slot_eq", ":l0", 11, ":l1"),
        s("try_begin"),
        s("call_script", "script_dplmc_print_cultural_word_to_sreg", ":l1", 4, 2),
        s("else_try"),
        s("call_script", "script_dplmc_print_cultural_word_to_sreg", ":l1", 5, 2),
        s("try_end"),
        s("try_end"),
        s("call_script", "script_troop_get_relation_with_troop", ":l1", "trp_player"),
        s("create_button_overlay", ":l3", btn_qstr, 16),
        # Store (candidate + 1) so troop index 0 (trp_player) is distinguishable from empty (0)
        s("store_add", ":l6", ":l1", 1),
        s("troop_set_slot", "trp_temp_array_a", ":l3", ":l6"),
        s("position_set_x", 1, 20),
        s("position_set_y", 1, ":l5"),
        s("overlay_set_position", ":l3", 1),
        s("val_add", ":l5", 35),
        s("try_end"),
        # Place Cancel/Abstain button outside scrollable container so ballot is always closable
        s("set_container_overlay", -1),
        s("create_game_button_overlay", ":l3", "qstr_Cancel"),
        s("troop_set_slot", "trp_temp_array_a", ":l3", -1),
        s("position_set_x", 1, 500),
        s("position_set_y", 1, 60),
        s("overlay_set_position", ":l3", 1),
        s("presentation_set_duration", 999999),
    ]

    new_st1 = [
        s("store_trigger_param_1", ":l0"),
        s("troop_get_slot", ":l1", "trp_temp_array_a", ":l0"),
        s("try_begin"),
        s("gt", ":l1", 0),
        s("val_sub", ":l1", 1),
        s("troop_set_slot", "trp_player", 156, ":l1"),
        s("presentation_set_duration", 0),
        s("call_script", "script_call_election", "$players_kingdom"),
        s("jump_to_menu", "menu_previous_election_results"),
        s("else_try"),
        s("eq", ":l1", -1),
        s("troop_set_slot", "trp_player", 156, -1),
        s("presentation_set_duration", 0),
        s("call_script", "script_call_election", "$players_kingdom"),
        s("jump_to_menu", "menu_previous_election_results"),
        s("try_end"),
    ]

    p["triggers"][0] = (ti0, new_st0)
    p["triggers"][1] = (ti1, new_st1)
    wb.write_presentations(prsnts)
    logs.append("Fix 4a (prsnt_player_ballot): fixed swapped troop_set_slot args, button spacing, and added Cancel/Abstain button")
    return logs


def patch_triggers(wb: WarbandModule) -> list[str]:
    """
    Fix 6a: Trigger #2 (1.8 billion migrating tribes uninitialized :l21/:l22 + size cap + :l1->:l5).
    Fix 9c: Trigger #1 (ferry menu rearm interval 0.0 -> 0.5).
    """
    trigs = wb.parse_triggers()
    s = wb.stmt
    logs = []

    # --- Fix 9c: Trigger #1 rearm interval ---
    ci, di, ri, c1, q1 = trigs[1]
    if ri == 0.5:
        logs.append("Fix 9c (trigger #1 ferry rearm): already applied")
    else:
        assert ci == 0.0 and di == 0.0 and ri == 0.0
        assert q1[3] == s("jump_to_menu", "menu_airship_buy")
        trigs[1] = (ci, di, 0.5, c1, q1)
        logs.append("Fix 9c (trigger #1 ferry rearm): 0.0 -> 0.5")

    # --- Fix 6a: Trigger #2 migrating tribes ---
    ci, di, ri, c2, q2 = trigs[2]
    if q2[137] == s("neg|party_slot_eq", ":l5", 73, 0) and q2[152] == s("assign", ":l21", 0):
        logs.append("Fix 6a (trigger #2 migrating tribes): already applied")
    else:
        assert len(q2) == 214, f"Unexpected trigger #2 len {len(q2)}"
        assert q2[137] == s("neg|party_slot_eq", ":l1", 73, 0)
        assert q2[152] == s("store_random_in_range", ":l20", 0, ":l19")
        assert q2[153] == s("eq", ":l20", 2)
        assert q2[158] == s("try_end")
        assert q2[159] == s("try_begin")
        assert q2[162] == s("party_add_members", ":l5", "trp_nord_recruit", ":l21")
        assert q2[168] == s("try_end")
        new_q2 = (
            q2[:137]
            + [s("neg|party_slot_eq", ":l5", 73, 0)]
            + q2[138:152]
            + [
                s("assign", ":l21", 0),
                s("assign", ":l22", 0),
                s("lt", ":l7", 250),  # cap tribe party growth at 250
                s("gt", ":l19", 0),   # avoid store_random_in_range(0, 0) / negative
                *q2[152:158],
                s("val_clamp", ":l21", 0, 7),
                s("val_clamp", ":l22", 0, 7),
                # Move party_add_members INSIDE the (eq, :l20, 2) try_begin block!
                *q2[159:169],
                s("try_end"),
            ]
            + q2[169:]
        )
        trigs[2] = (ci, di, ri, c2, new_q2)
        logs.append("Fix 6a (trigger #2 migrating tribes): initialized :l21/:l22, moved party_add_members inside eq :l20==2, capped size <250, fixed :l1->:l5")

    wb.write_triggers(trigs)
    return logs


def patch_simple_triggers(wb: WarbandModule) -> list[str]:
    """
    Fix 5a: simple_trigger #114 (reset dissident timers + $auto_enter_town + $g_town_visit_after_rest).
    Fix 6g: simple_trigger #137 line 167 (don't double-deduct pop on recruiter garrison delivery).
    Fix 7b: simple_trigger #85 (clamp completed building levels to valid max).
    """
    sts = wb.parse_simple_triggers()
    s = wb.stmt
    logs = []

    # --- Fix 7b: simple_trigger #85 clamp completed building level ---
    iv85, st85 = sts[85]
    if st85[8] == s("try_begin") and st85[14] == s("val_clamp", ":l4", 1, 4):
        logs.append("Fix 7b (simple_trigger #85 building level clamp): already applied")
    else:
        assert len(st85) == 17
        assert st85[7] == s("val_add", ":l4", 1)
        assert st85[8] == s("party_set_slot", ":l0", ":l1", ":l4")
        clamp_block = [
            s("try_begin"),
            s("this_or_next|eq", ":l1", 127),
            s("this_or_next|eq", ":l1", 128),
            s("this_or_next|eq", ":l1", 129),
            s("this_or_next|eq", ":l1", 130),
            s("eq", ":l1", 135),
            s("val_clamp", ":l4", 1, 4),  # val_clamp upper bound is exclusive -> [1, 3]
            s("else_try"),
            s("val_clamp", ":l4", 1, 2),  # -> [1, 1]
            s("try_end"),
        ]
        sts[85] = (iv85, st85[:8] + clamp_block + st85[8:])
        logs.append("Fix 7b (simple_trigger #85): clamped completed improvement levels to [1..3] / [1..1]")

    # --- Fix 5a: simple_trigger #114 dissident rest completion ---
    iv114, st114 = sts[114]
    if len(st114) == 10 and st114[4] == s("assign", "$harsh_threaten_required_hours", 0):
        logs.append("Fix 5a (simple_trigger #114): already applied")
    else:
        assert len(st114) == 6
        assert st114[4] == s("rest_for_hours", 0, 0, 0)
        assert st114[5] == s("jump_to_menu", "menu_executions_complete")
        new_st114 = [
            *st114[:4],
            s("assign", "$harsh_threaten_required_hours", 0),
            s("assign", "$harsh_threaten_remaining_hours", 0),
            s("assign", "$auto_enter_town", 0),
            s("assign", "$g_town_visit_after_rest", 0),
            *st114[4:],
        ]
        sts[114] = (iv114, new_st114)
        logs.append("Fix 5a (simple_trigger #114): reset dissident timers and $auto_enter_town/$g_town_visit_after_rest")

    # --- Fix 6g: simple_trigger #137 line 167 ---
    iv137, st137 = sts[137]
    old_call = s("call_script", "script_cf_population_party_add_members", ":l8", ":l6", ":l36")
    new_call = s("party_add_members", ":l8", ":l6", ":l36")
    if st137[167] == new_call:
        logs.append("Fix 6g (simple_trigger #137): already applied")
    else:
        assert st137[167] == old_call, f"Unexpected st137[167]: {st137[167]}"
        st137[167] = new_call
        logs.append("Fix 6g (simple_trigger #137): replaced cf_population_party_add_members on garrison delivery with party_add_members")

    wb.write_simple_triggers(sts)
    return logs


def patch_menus(wb: WarbandModule) -> list[str]:
    """
    Fix 3d: Always allow Guild Master & Village Elder meetings from town/village menus.
    Fix 5b: menu_executions_complete timer/auto-enter cleanup outside else_try.
    Fix 7c: menu_town & menu_village improvement name register s30 -> s0.
    Fix 9a-b, 9d-e: menu_airship_buy (Leave relocates to land, Repay gold check & loan reset, consistent fare),
                    menu_castle_besiege airship bombard slot 10->20,
                    menu_simple_encounter force_surrender naval check.
    """
    menus = wb.parse_menus()
    mmap = {m["id"]: m for m in menus}
    s = wb.stmt
    logs = []

    def get_opt(menu_id: str, opt_id: str) -> dict:
        for o in mmap[menu_id]["options"]:
            if o["id"] == opt_id:
                return o
        raise KeyError(f"{menu_id}:{opt_id} not found")

    # --- Fix 3d: Always allow Guild Master / Village Elder direct menu access ---
    gm_opt = get_opt("menu_town", "mno_dplmc_guild_master_meeting")
    gm_den = get_opt("menu_town", "mno_dplmc_guild_master_meeting_denied")
    if len(gm_opt["conds"]) == 5 and gm_den["conds"][0] == s("eq", 1, 0):
        logs.append("Fix 3d-town (Guild Master menu): already applied")
    else:
        assert gm_opt["conds"][0] == s("party_slot_eq", "$current_town", 0, 3)
        gm_opt["conds"] = [
            s("party_slot_eq", "$current_town", 0, 3),
            s("party_get_slot", ":l1", "$current_town", 25),
            s("ge", ":l1", 1),
            s("this_or_next|eq", "$entry_to_town_forbidden", 0),
            s("eq", "$sneaked_into_town", 1),
        ]
        gm_den["conds"] = [s("eq", 1, 0)] + gm_den["conds"]
        logs.append("Fix 3d-town: enabled direct Guild Master meeting without prior scene visit")

    ve_opt = get_opt("menu_village", "mno_dplmc_village_elder_meeting")
    ve_den = get_opt("menu_village", "mno_dplmc_village_elder_meeting_denied")
    if len(ve_opt["conds"]) == 5 and ve_den["conds"][0] == s("eq", 1, 0):
        logs.append("Fix 3d-village (Village Elder menu): already applied")
    else:
        assert len(ve_opt["conds"]) == 7
        ve_opt["conds"] = ve_opt["conds"][:5]
        ve_den["conds"] = [s("eq", 1, 0)] + ve_den["conds"]
        logs.append("Fix 3d-village: enabled direct Village Elder meeting without prior scene visit")

    # --- Fix 5b: menu_executions_complete cleanup outside else_try ---
    ec_ops = mmap["menu_executions_complete"]["ops"]
    if len(ec_ops) >= 50 and ec_ops[-2] == s("assign", "$auto_enter_town", 0):
        logs.append("Fix 5b (menu_executions_complete): already applied")
    else:
        assert len(ec_ops) == 48
        assert ec_ops[45] == s("assign", "$harsh_threaten_required_hours", 0)
        assert ec_ops[46] == s("assign", "$harsh_threaten_remaining_hours", 0)
        assert ec_ops[47] == s("try_end")
        mmap["menu_executions_complete"]["ops"] = ec_ops[:45] + [
            s("try_end"),
            s("assign", "$harsh_threaten_required_hours", 0),
            s("assign", "$harsh_threaten_remaining_hours", 0),
            s("assign", "$auto_enter_town", 0),
            s("assign", "$g_town_visit_after_rest", 0),
        ]
        logs.append("Fix 5b (menu_executions_complete): moved timer resets outside else_try and cleared $auto_enter_town")

    # --- Fix 7c: menu_town & menu_village currently-building name register s30 -> s0 ---
    t_ops = mmap["menu_town"]["ops"]
    if t_ops[299] == s("str_store_string_reg", 37, 0):
        logs.append("Fix 7c-town (menu_town s30->s0): already applied")
    else:
        assert t_ops[299] == s("str_store_string", 37, 30)
        t_ops[299] = s("str_store_string_reg", 37, 0)
        logs.append("Fix 7c-town (menu_town): fixed str_store_string(37, 30) -> str_store_string_reg(37, 0)")

    v_ops = mmap["menu_village"]["ops"]
    if v_ops[287] == s("str_store_string_reg", 37, 0):
        logs.append("Fix 7c-village (menu_village s30->s0): already applied")
    else:
        assert v_ops[287] == s("str_store_string_reg", 37, 30)
        v_ops[287] = s("str_store_string_reg", 37, 0)
        logs.append("Fix 7c-village (menu_village): fixed str_store_string_reg(37, 30) -> str_store_string_reg(37, 0)")

    # --- Fix 9a: menu_airship_buy ---
    pay_opt = get_opt("menu_airship_buy", "mno_boat_travel_pay")
    if pay_opt["conseqs"][0] == s("call_script", "script_party_count_fit_for_battle", "p_main_party"):
        logs.append("Fix 9a-pay: already applied")
    else:
        assert pay_opt["conseqs"][0] == s("call_script", "script_party_count_members_with_full_health", "p_main_party")
        pay_opt["conseqs"][0] = s("call_script", "script_party_count_fit_for_battle", "p_main_party")
        logs.append("Fix 9a-pay: aligned fare script with condition (party_count_fit_for_battle)")

    broke_opt = get_opt("menu_airship_buy", "mno_boat_travel_broke")
    if len(broke_opt["conseqs"]) == 5:
        logs.append("Fix 9a-leave: already applied")
    else:
        assert broke_opt["conseqs"] == [s("change_screen_return")]
        broke_opt["conseqs"] = [
            s("call_script", "script_get_closest_center", "p_main_party"),
            s("party_get_position", 1, "reg0"),
            s("map_get_land_position_around_position", 2, 1, 2),
            s("party_set_position", "p_main_party", 2),
            s("change_screen_return"),
        ]
        logs.append("Fix 9a-leave: Leave now relocates player onto nearest land to prevent water-loop softlock")

    repay_opt = get_opt("menu_airship_buy", "mno_boat_travel_repay")
    if len(repay_opt["conds"]) == 7 and len(repay_opt["conseqs"]) == 7:
        logs.append("Fix 9a-repay: already applied")
    else:
        assert repay_opt["conds"] == [s("gt", "$ship_loan", 0)]
        repay_opt["conds"] = [
            s("gt", "$ship_loan", 0),
            s("call_script", "script_party_count_fit_for_battle", "p_main_party"),
            s("val_mul", "reg0", 5),
            s("store_add", ":l1", "$ship_loan", "reg0"),
            s("store_troop_gold", ":l0", "trp_player"),
            s("ge", ":l0", ":l1"),
            s("assign", "reg0", "$ship_loan"),
        ]
        repay_opt["conseqs"] = [
            s("call_script", "script_party_count_fit_for_battle", "p_main_party"),
            s("val_mul", "reg0", 5),
            s("store_add", ":l1", "$ship_loan", "reg0"),
            s("troop_remove_gold", "trp_player", ":l1"),
            s("assign", "$ship_loan", 0),
            s("party_set_slot", "p_main_party", 74, 10),
            s("change_screen_return"),
        ]
        logs.append("Fix 9a-repay: required gold >= loan+fare, displayed loan in reg0, reset $ship_loan to 0")

    # --- Fix 9d: menu_castle_besiege airship bombard slot 10 -> 20 ---
    bomb_opt = get_opt("menu_castle_besiege", "mno_siege_airship_bombard")
    if bomb_opt["conds"][1] == s("party_slot_eq", "p_main_party", 74, 20):
        logs.append("Fix 9d (airship bombard): already applied")
    else:
        assert bomb_opt["conds"][1] == s("party_slot_eq", "p_main_party", 74, 10)
        bomb_opt["conds"][1] = s("party_slot_eq", "p_main_party", 74, 20)
        logs.append("Fix 9d (airship bombard): fixed slot 74 check 10 (ferry) -> 20 (airship)")

    # --- Fix 9e: menu_simple_encounter force_surrender naval check ---
    fs_opt = get_opt("menu_simple_encounter", "mno_force_surrender")
    if len(fs_opt["conds"]) == 10 and fs_opt["conds"][0] == s("party_get_current_terrain", ":l0", "p_main_party"):
        logs.append("Fix 9e (force_surrender): already applied")
    else:
        assert len(fs_opt["conds"]) == 7
        fs_opt["conds"] = [
            s("party_get_current_terrain", ":l0", "p_main_party"),
            s("eq", ":l0", 7),
            s("party_slot_ge", "p_main_party", 74, 1),
            *fs_opt["conds"],
        ]
        logs.append("Fix 9e (force_surrender): restricted to sea terrain (7) with ship/airship (slot 74 >= 1)")

    wb.write_menus(menus)
    return logs


def patch_dialogs(wb: WarbandModule) -> list[str]:
    """
    Fix 7d: Chamberlain fief building dialogs #795 & #817 (invalid party ID :l4 -> $diplomacy_var).
    Fix 15: Guild Master 'Track Down Bandits' dialogs #3192 & #3193 (guard dead bandit party).
    """
    dlgs = wb.parse_dialogs()
    s = wb.stmt
    logs = []

    # --- Fix 7d: Chamberlain fief building ---
    d795 = dlgs[795]
    if d795["conds"][35] == s("party_get_slot", ":l5", "$diplomacy_var", ":l4"):
        logs.append("Fix 7d-795 (chamberlain build status): already applied")
    else:
        assert d795["id"] == "dlga_dplmc_chamberlain_manage_fiefs_build_ask:dplmc_chamberlain_pretalk"
        assert d795["conds"][35] == s("party_get_slot", ":l5", ":l4", 124)
        assert d795["conds"][37] == s("call_script", "script_get_improvement_details", ":l4", "$current_town", ":l5")
        d795["conds"][35] = s("party_get_slot", ":l5", "$diplomacy_var", ":l4")
        d795["conds"][37] = s("call_script", "script_get_improvement_details", ":l4", "$diplomacy_var", ":l5")
        logs.append("Fix 7d-795: fixed party_get_slot(:l4, 124) -> ($diplomacy_var, :l4) and $current_town -> $diplomacy_var")

    d817 = dlgs[817]
    if d817["conds"][1] == s("call_script", "script_get_improvement_details", "$g_improvement_type", "$diplomacy_var", -2):
        logs.append("Fix 7d-817 (chamberlain build confirm): already applied")
    else:
        assert d817["id"] == "dlga_dplmc_chamberlain_manage_fiefs_build_confirm_ask:dplmc_chamberlain_manage_fiefs_confirm"
        assert d817["conds"][1] == s("call_script", "script_get_improvement_details", "$g_improvement_type", "$current_town", -2)
        d817["conds"][1] = s("call_script", "script_get_improvement_details", "$g_improvement_type", "$diplomacy_var", -2)
        logs.append("Fix 7d-817: fixed $current_town -> $diplomacy_var")

    # --- Fix 15: Guild Master 'Track Down Bandits' dead party guard ---
    d3192 = dlgs[3192]
    if len(d3192["conds"]) == 5 and d3192["conds"][2] == s("gt", ":l0", 0):
        logs.append("Fix 15-3192 (track down bandits cond): already applied")
    else:
        assert d3192["id"] == "dlga_merchant_quest_brief:merchant_quest_track_bandits_choice"
        assert len(d3192["conds"]) == 3
        d3192["conds"] = [
            d3192["conds"][0],
            d3192["conds"][1],
            s("gt", ":l0", 0),
            s("party_is_active", ":l0"),
            d3192["conds"][2],
        ]
        logs.append("Fix 15-3192: guarded dead bandit party with gt(:l0, 0) and party_is_active(:l0)")

    d3193 = dlgs[3193]
    if len(d3193["conseqs"]) == 13 and d3193["conseqs"][3] == s("gt", ":l0", 0):
        logs.append("Fix 15-3193 (track down bandits conseq): already applied")
    else:
        assert d3193["id"] == "dlga_merchant_quest_track_bandits_choice:merchant_quest_track_bandits_brief"
        assert len(d3193["conseqs"]) == 11
        d3193["conseqs"] = (
            d3193["conseqs"][:3]
            + [s("gt", ":l0", 0), s("party_is_active", ":l0")]
            + d3193["conseqs"][3:]
        )
        logs.append("Fix 15-3193: guarded party_set_flags/str_store_party_name on dead bandit party")

    wb.write_dialogs(dlgs)
    return logs


def main() -> None:
    mod_dir = REPO_ROOT / "mod"
    header_ops = REPO_ROOT / "tools" / "header_operations.py"
    wb = WarbandModule(mod_dir, header_ops)

    print("=== Applying Phase 1 Fixes to Sayazn 3.0 ===")
    print("Fix 1 (module.ini):", patch_module_ini(mod_dir))
    print("Fix 16 (missing meshes):", patch_missing_meshes(mod_dir))
    for line in patch_mission_templates(wb):
        print(line)
    for line in patch_scripts(wb):
        print(line)
    for line in patch_presentations(wb):
        print(line)
    for line in patch_triggers(wb):
        print(line)
    for line in patch_simple_triggers(wb):
        print(line)
    for line in patch_menus(wb):
        print(line)
    for line in patch_dialogs(wb):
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
