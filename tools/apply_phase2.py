#!/usr/bin/env python3
"""
Phase 2 Bugfix Patcher for Sayazn 3.0 (Gameplay, Quests, Battle Morale, Banners & Custom Battles).

Applies all 7 surgical Phase 2 fixes to mod/ without shifting any Warband symbol IDs
(100% save-game compatible). Safe to re-run (idempotent). Requires Phase 1 applied first.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from warband import Statement, TAG_MESH, TAG_SCENE_PROP, WarbandModule  # noqa: E402


def verify_banner_maps(wb: WarbandModule) -> None:
    """Exhaustively verify our piecewise banner index formulas against meshes.txt and scene_props.txt."""
    meshes = wb.symbols[TAG_MESH]
    sprs = wb.symbols[TAG_SCENE_PROP]
    m_start = meshes.index("mesh_banner_1_01")
    a_start = meshes.index("mesh_arms_1_01")
    s_start = sprs.index("spr_banner_1_01")

    mb_names = [meshes[m_start + k].removeprefix("mesh_banner_") for k in range(220)]
    sb_names = [sprs[s_start + k].removeprefix("spr_banner_") for k in range(211)]
    ma_names = [meshes[a_start + k].removeprefix("mesh_arms_") for k in range(216)]

    # Verify mb -> sb piecewise formula
    def mb_to_sb(k: int) -> int:
        # Missing from spr_banner: 20, 41, 62, 83, 125, 146, 167, 209, 219
        if k in (20, 41, 62, 83, 125, 146, 167, 209, 219):
            k -= 1
        if k >= 210:
            return k - 8
        if k >= 168:
            return k - 7
        if k >= 147:
            return k - 6
        if k >= 126:
            return k - 5
        if k >= 84:
            return k - 4
        if k >= 63:
            return k - 3
        if k >= 42:
            return k - 2
        if k >= 21:
            return k - 1
        return k

    for k, name in enumerate(mb_names):
        if name in sb_names:
            mapped = mb_to_sb(k)
            assert sb_names[mapped] == name, f"mb_to_sb mismatch at {k} ({name}): got {sb_names[mapped]}"

    # Verify sb -> ma piecewise formula
    def sb_to_ma(k: int) -> int:
        if k >= 171:
            return k + 4
        if k >= 168:
            return 174  # 7_08..7_10 missing in mesh_arms -> fallback to 7_07
        if k >= 161:
            return k + 7
        if k >= 141:
            return k + 6
        if k >= 121:
            return k + 5
        if k >= 80:
            return k + 4
        if k >= 60:
            return k + 3
        if k >= 40:
            return k + 2
        if k >= 20:
            return k + 1
        return k

    for k, name in enumerate(sb_names):
        if name in ma_names:
            mapped = sb_to_ma(k)
            assert ma_names[mapped] == name, f"sb_to_ma mismatch at {k} ({name}): got {ma_names[mapped]}"


def patch_scripts(wb: WarbandModule) -> list[str]:
    """
    Fix 2.1: Khaldim village recruits (fac_culture_7 slots 41..45 in game_start).
    Fix 2.2b: Morale routing initial grace period (4s -> 15s in decide_run_away_or_not).
    Fix 2.3b: Exact banner spr_banner -> mesh_arms offset map in agent_troop_get_banner_mesh.
    Fix 2.5: Freelancer discharge requires >= 14 days served before granting +5 relation.
    Fix 2.7a: Initialize :l7 = 0 at top of spawn_quick_battle_army.
    """
    scripts = wb.parse_scripts()
    idx_map = {n: i for i, (n, _, _) in enumerate(scripts)}
    s = wb.stmt
    logs = []

    def get_st(name: str) -> list[Statement]:
        return scripts[idx_map[name]][2]

    def set_st(name: str, new_st: list[Statement]) -> None:
        n, fl, _ = scripts[idx_map[name]]
        scripts[idx_map[name]] = (n, fl, new_st)

    # --- Fix 2.1: Khaldim village recruits (fac_culture_7) ---
    st = get_st("game_start")
    if st[178] == s("faction_set_slot", "fac_culture_7", 41, "trp_khaldim_recruit"):
        logs.append("Fix 2.1 (Khaldim village recruits): already applied")
    else:
        assert st[178] == s("faction_set_slot", "fac_culture_7", 41, "trp_khergit_tribesman")
        assert st[179] == s("faction_set_slot", "fac_culture_7", 42, "trp_khergit_skirmisher")
        assert st[180] == s("faction_set_slot", "fac_culture_7", 43, "trp_khergit_horseman")
        assert st[181] == s("faction_set_slot", "fac_culture_7", 44, "trp_khergit_horse_archer")
        assert st[182] == s("faction_set_slot", "fac_culture_7", 45, "trp_khergit_horseman")
        st[178] = s("faction_set_slot", "fac_culture_7", 41, "trp_khaldim_recruit")
        st[179] = s("faction_set_slot", "fac_culture_7", 42, "trp_khaldim_militia")
        st[180] = s("faction_set_slot", "fac_culture_7", 43, "trp_khaldim_musketeer")
        st[181] = s("faction_set_slot", "fac_culture_7", 44, "trp_khaldim_pikeman")
        st[182] = s("faction_set_slot", "fac_culture_7", 45, "trp_khaldim_guard")
        logs.append("Fix 2.1 (Khaldim village recruits): fac_culture_7 slots 41..45 trp_khergit_* -> trp_khaldim_*")

    # --- Fix 2.2b: decide_run_away_or_not grace period 4s -> 15s ---
    st = get_st("decide_run_away_or_not")
    if st[21] == s("ge", ":l1", 15):
        logs.append("Fix 2.2b (decide_run_away_or_not grace period): already applied")
    else:
        assert st[21] == s("ge", ":l1", 4)
        st[21] = s("ge", ":l1", 15)
        logs.append("Fix 2.2b (decide_run_away_or_not): raised battle-start routing grace period 4s -> 15s")

    # --- Fix 2.3b: agent_troop_get_banner_mesh exact spr_banner -> mesh_arms piecewise map ---
    st = get_st("agent_troop_get_banner_mesh")
    if len(st) > 130 and st[126] == s("try_begin"):
        logs.append("Fix 2.3b (agent_troop_get_banner_mesh): already applied")
    else:
        assert len(st) == 130
        assert st[122] == s("troop_get_slot", ":l19", ":l2", 13)
        assert st[125] == s("val_sub", ":l19", "spr_banner_1_01")
        assert st[126] == s("store_add", ":l3", ":l19", "mesh_arms_1_01")
        sb_to_ma_block = [
            s("try_begin"),
            s("ge", ":l19", 171),
            s("val_add", ":l19", 4),
            s("else_try"),
            s("ge", ":l19", 168),
            s("assign", ":l19", 174),  # 7_08..7_10 lack mesh_arms -> fallback 7_07
            s("else_try"),
            s("ge", ":l19", 161),
            s("val_add", ":l19", 7),
            s("else_try"),
            s("ge", ":l19", 141),
            s("val_add", ":l19", 6),
            s("else_try"),
            s("ge", ":l19", 121),
            s("val_add", ":l19", 5),
            s("else_try"),
            s("ge", ":l19", 80),
            s("val_add", ":l19", 4),
            s("else_try"),
            s("ge", ":l19", 60),
            s("val_add", ":l19", 3),
            s("else_try"),
            s("ge", ":l19", 40),
            s("val_add", ":l19", 2),
            s("else_try"),
            s("ge", ":l19", 20),
            s("val_add", ":l19", 1),
            s("try_end"),
        ]
        new_st = st[:126] + sb_to_ma_block + st[126:]
        set_st("agent_troop_get_banner_mesh", new_st)
        logs.append("Fix 2.3b (agent_troop_get_banner_mesh): added exact spr_banner -> mesh_arms piecewise mapping")

    # --- Fix 2.5: Freelancer discharge relation exploit (require >= 14 days served) ---
    st = get_st("event_player_discharge")
    if st[1] == s("try_begin") and st[2] == s("store_current_day", ":l3"):
        logs.append("Fix 2.5 (event_player_discharge): already applied")
    else:
        assert len(st) == 19
        assert st[1] == s("call_script", "script_change_player_relation_with_faction_ex", ":l0", 5)
        guard_block = [
            s("try_begin"),
            s("store_current_day", ":l3"),
            s("troop_get_slot", ":l4", "trp_player", 111),  # enlistment day saved in event_player_enlists:3
            s("val_sub", ":l3", ":l4"),
            s("ge", ":l3", 14),
            st[1],
            s("try_end"),
        ]
        set_st("event_player_discharge", st[:1] + guard_block + st[2:])
        logs.append("Fix 2.5 (event_player_discharge): required >= 14 days served before +5 faction/lord relation reward")

    # --- Fix 2.7a: spawn_quick_battle_army initialize :l7 = 0 ---
    st = get_st("spawn_quick_battle_army")
    if st[7] == s("assign", ":l7", 0):
        logs.append("Fix 2.7a (spawn_quick_battle_army): already applied")
    else:
        assert st[6] == s("store_script_param", ":l6", 7)
        assert st[7] == s("try_begin")
        set_st("spawn_quick_battle_army", st[:7] + [s("assign", ":l7", 0)] + st[7:])
        logs.append("Fix 2.7a (spawn_quick_battle_army): initialized :l7 = 0 before naval map check")

    wb.write_scripts(scripts)
    return logs


def patch_mission_templates(wb: WarbandModule) -> list[str]:
    """
    Fix 2.2a: Musketeer instant-routing trigger across 10 battle MTs:
              - Set fixed_point_multiplier = 100 so try_for_agents radius is 7m (not 1,000m!)
              - Exempt elite bayonet-armed Khaldim Gvardiya (trp_khaldim_guard)
              - Tune proximity morale drain -3000 -> -1000 so musketeers don't rout in 3 seconds
    Fix 2.4: Arena melee fight periodic FPS stutter (10,000-iteration spawn search -> 24 iterations, 6m min dist).
    """
    mts = wb.parse_mission_templates()
    mt_map = {m["id"]: m for m in mts}
    s = wb.stmt
    logs = []

    # --- Fix 2.2a: Musketeer morale proximity trigger across 10 battle MTs ---
    musket_targets = [
        ("mst_lead_charge", 41),
        ("mst_village_attack_bandits", 36),
        ("mst_village_raid", 38),
        ("mst_sea_battle", 38),
        ("mst_besiege_inner_battle_castle", 37),
        ("mst_besiege_inner_battle_town_center", 37),
        ("mst_castle_attack_walls_defenders_sally", 39),
        ("mst_castle_attack_walls_belfry", 51),
        ("mst_castle_attack_walls_ladder", 46),
        ("mst_quick_battle_battle", 40),
    ]
    patched_musket = 0
    for mt_id, tid in musket_targets:
        ci, di, ri, conds, conseqs = mt_map[mt_id]["triggers"][tid]
        if conseqs[0] == s("set_fixed_point_multiplier", 100):
            continue
        assert len(conseqs) == 58, f"{mt_id}:trig{tid} unexpected len {len(conseqs)}"
        assert conseqs[26] == s("neq", ":l3", "trp_khaldim_bannerman_2")
        assert conseqs[40] == s("try_for_agents", ":l11", 1, 1000)
        assert conseqs[54] == s("val_sub", ":l14", 3000)
        new_conseqs = (
            [s("set_fixed_point_multiplier", 100)]
            + conseqs[:27]
            + [s("neq", ":l3", "trp_khaldim_guard")]  # exempt bayonet-armed Khaldim Gvardiya
            + conseqs[27:40]
            + [s("try_for_agents", ":l11", 1, 700)]  # 7.0m close-quarters radius at fixed_point_multiplier=100
            + conseqs[41:54]
            + [s("val_sub", ":l14", 1000)]  # -1000/s instead of -3000/s
            + conseqs[55:]
        )
        mt_map[mt_id]["triggers"][tid] = (ci, di, ri, conds, new_conseqs)
        patched_musket += 1
    logs.append(f"Fix 2.2a (Musketeer instant-routing & morale): patched {patched_musket}/10 battle MTs")

    # --- Fix 2.4: Arena periodic FPS stutter ---
    ci, di, ri, conds, conseqs = mt_map["mst_arena_melee_fight"]["triggers"][10]
    if conseqs[7] == s("assign", ":l2", 24) and conseqs[15] == s("gt", ":l6", 600):
        logs.append("Fix 2.4 (mst_arena_melee_fight stutter): already applied")
    else:
        assert conseqs[7] == s("assign", ":l2", 10000)
        assert conseqs[15] == s("gt", ":l6", 1200)
        conseqs[7] = s("assign", ":l2", 24)
        conseqs[15] = s("gt", ":l6", 600)
        mt_map["mst_arena_melee_fight"]["triggers"][10] = (ci, di, ri, conds, conseqs)
        logs.append("Fix 2.4 (mst_arena_melee_fight): capped spawn search loop 10000 -> 24 iterations and min dist 12m -> 6m")

    wb.write_mission_templates(mts)
    return logs


def patch_presentations(wb: WarbandModule) -> list[str]:
    """
    Fix 2.3a: prsnt_banner_selection page multiplier 17 -> 16, exact mb->sb offset map, remove debug message.
    Fix 2.7b: prsnt_game_custom_battle_designer insert reset_visitors after modify_visitors_at_site.
    """
    prsnts = wb.parse_presentations()
    pmap = {p["id"]: p for p in prsnts}
    s = wb.stmt
    logs = []

    # --- Fix 2.3a: prsnt_banner_selection ---
    p = pmap["prsnt_banner_selection"]
    ti1, st1 = p["triggers"][1]
    if st1[8] == s("store_mul", ":l2", 16, "$g_presentation_page_no"):
        logs.append("Fix 2.3a (prsnt_banner_selection): already applied")
    else:
        assert len(st1) == 38
        assert st1[8] == s("store_mul", ":l2", 17, "$g_presentation_page_no")
        assert st1[10] == s("store_add", ":l3", ":l1", "spr_banner_1_01")
        assert st1[12].base_op == wb.op("display_message")
        mb_to_sb_block = [
            # If clicked one of the 9 meshes absent from scene_props.txt, step back 1 so it stays valid
            s("try_begin"),
            s("this_or_next|eq", ":l1", 20),
            s("this_or_next|eq", ":l1", 41),
            s("this_or_next|eq", ":l1", 62),
            s("this_or_next|eq", ":l1", 83),
            s("this_or_next|eq", ":l1", 125),
            s("this_or_next|eq", ":l1", 146),
            s("this_or_next|eq", ":l1", 167),
            s("this_or_next|eq", ":l1", 209),
            s("eq", ":l1", 219),
            s("val_sub", ":l1", 1),
            s("try_end"),
            s("try_begin"),
            s("ge", ":l1", 210),
            s("val_sub", ":l1", 8),
            s("else_try"),
            s("ge", ":l1", 168),
            s("val_sub", ":l1", 7),
            s("else_try"),
            s("ge", ":l1", 147),
            s("val_sub", ":l1", 6),
            s("else_try"),
            s("ge", ":l1", 126),
            s("val_sub", ":l1", 5),
            s("else_try"),
            s("ge", ":l1", 84),
            s("val_sub", ":l1", 4),
            s("else_try"),
            s("ge", ":l1", 63),
            s("val_sub", ":l1", 3),
            s("else_try"),
            s("ge", ":l1", 42),
            s("val_sub", ":l1", 2),
            s("else_try"),
            s("ge", ":l1", 21),
            s("val_sub", ":l1", 1),
            s("try_end"),
        ]
        new_st1 = (
            st1[:8]
            + [s("store_mul", ":l2", 16, "$g_presentation_page_no")]
            + [st1[9]]
            + mb_to_sb_block
            + [st1[10]]
            # Drop st1[11..12] (assign reg1 / display_message "PLAYER BANNER NUMBER: ...")
            + st1[13:]
        )
        p["triggers"][1] = (ti1, new_st1)
        logs.append("Fix 2.3a (prsnt_banner_selection): fixed 17->16 multiplier, mapped mesh->spr 1-to-1, removed debug message")

    # --- Fix 2.7b: prsnt_game_custom_battle_designer reset_visitors ---
    p_cb = pmap["prsnt_game_custom_battle_designer"]
    ti_cb, st_cb = p_cb["triggers"][1]
    mod_op = s("modify_visitors_at_site", ":l17")
    rst_op = s("reset_visitors")
    already = 0
    inserted = 0
    new_st_cb: list[Statement] = []
    for i, stmt in enumerate(st_cb):
        new_st_cb.append(stmt)
        if stmt == mod_op:
            if i + 1 < len(st_cb) and st_cb[i + 1] == rst_op:
                already += 1
            else:
                new_st_cb.append(rst_op)
                inserted += 1
    if inserted:
        p_cb["triggers"][1] = (ti_cb, new_st_cb)
        logs.append(f"Fix 2.7b (prsnt_game_custom_battle_designer): inserted reset_visitors after {inserted} modify_visitors_at_site calls")
    else:
        assert already == 4, f"Expected 4 modify_visitors_at_site calls, saw {already}"
        logs.append("Fix 2.7b (prsnt_game_custom_battle_designer): already applied")

    wb.write_presentations(prsnts)
    return logs


def patch_menus_and_dialogs(wb: WarbandModule) -> list[str]:
    """
    Fix 2.6: Starting merchant lingering in tavern after 31-assassins quest ('Any orders, sir?'):
             - Guard menu_town:mno_town_tavern merchant spawn with (neg|check_quest_finished, qst_defeat_assassins)
             - Set $g_merchant_has_joined = 1 at dlg #330 (qst_defeat_assassins completion)
             - Guard dlg #2994 (mercenary_after_recruited) against startup merchants
    """
    s = wb.stmt
    logs = []

    menus = wb.parse_menus()
    mmap = {m["id"]: m for m in menus}
    tav = next(o for o in mmap["menu_town"]["options"] if o["id"] == "mno_town_tavern")
    con = tav["conseqs"]
    guard_stmt = s("neg|check_quest_finished", "qst_defeat_assassins")
    if guard_stmt in con:
        logs.append("Fix 2.6a (menu_town:mno_town_tavern merchant spawn): already applied")
    else:
        anchor = s("neq", "$g_merchant_has_joined", 1)
        idx = con.index(anchor)
        assert con[idx + 1] == s("this_or_next|neg|check_quest_finished", "qst_collect_men")
        tav["conseqs"] = con[:idx + 1] + [guard_stmt] + con[idx + 1:]
        wb.write_menus(menus)
        logs.append("Fix 2.6a (menu_town:mno_town_tavern): stopped spawning merchant after qst_defeat_assassins completes")

    dlgs = wb.parse_dialogs()
    dlgs_changed = False

    d330 = dlgs[330]
    done_stmt = s("assign", "$g_merchant_has_joined", 1)
    if done_stmt in d330["conseqs"]:
        logs.append("Fix 2.6b (dlg #330 merchant end): already applied")
    else:
        assert d330["id"] == "dlga_merchant_quest_jacobhinds_end:close_window"
        d330["conseqs"] = d330["conseqs"] + [done_stmt]
        dlgs_changed = True
        logs.append("Fix 2.6b (dlg #330): set $g_merchant_has_joined = 1 on qst_defeat_assassins completion")

    d2994 = dlgs[2994]
    not_merch = s("neg|is_between", "$g_talk_troop", "trp_swadian_merchant", "trp_startup_merchants_end")
    if not_merch in d2994["conds"]:
        logs.append("Fix 2.6c (dlg #2994 mercenary_after_recruited): already applied")
    else:
        assert d2994["id"] == "dlga_start:mercenary_after_recruited"
        d2994["conds"] = d2994["conds"] + [not_merch]
        dlgs_changed = True
        logs.append("Fix 2.6c (dlg #2994): prevented startup merchants from falling through to 'Any orders, sir?'")

    if dlgs_changed:
        wb.write_dialogs(dlgs)

    return logs


def main() -> None:
    mod_dir = REPO_ROOT / "mod"
    header_ops = REPO_ROOT / "tools" / "header_operations.py"
    wb = WarbandModule(mod_dir, header_ops)

    print("=== Verifying Banner Index Mapping Tables ===")
    verify_banner_maps(wb)
    print("All 208 overlapping banners verified 1-to-1 across mesh_banner / spr_banner / mesh_arms!")

    print("\n=== Applying Phase 2 Fixes to Sayazn 3.0 ===")
    for line in patch_scripts(wb):
        print(line)
    for line in patch_mission_templates(wb):
        print(line)
    for line in patch_presentations(wb):
        print(line)
    for line in patch_menus_and_dialogs(wb):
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
