#!/usr/bin/env python3
"""
Phase 7 Playtest Bugfix & Performance Patcher for Sayazn 3.0.

Fixes issues identified from real playtesting, screenshots, and rgl_log.txt:
  1. scripts.txt:
     - script_game_event_simulate_battle:534: fix OPCODE 2204 Invalid Party ID: -1
       (replace party lookup on besieging lord's slot 10 with store_troop_faction;
       also fix line 523 Sengahid center check & guard divisor >= 1).
     - script_agent_troop_get_banner_mesh: extend upper bound spr_banner_10_20+1 ->
       spr_banner_kingdom_10+1 so all 13 monarchs (including Queen Shastavi) show
       their kingdom banners in battle instead of falling back.
     - script_get_banner_mesh_for_party: fix raw spr_banner_* (scene prop ID)
       passed as a mesh ID into tab_heraldic_banner_03 -> exact 211-banner
       piecewise spr_banner_* -> mesh_banner_* mapping (fixes world-map banners
       for Queen Shastavi, all monarchs, and all 205 lords).
     - script_set_player_kingdom_7: assign Queen Shastavi's banner (slot 13/17,
       faction slot 15, and p_main_party banner icon) when playing as Shastavi.
     - script_game_start: assign missing kingdom banners for fac_kingdom_4c
       (Qara-Kethem / trp_kingdom_4c_lord) and fac_kingdom_11 (Ishtari Rebels).
     - script_initialize_banner_info: populate missing trp_banner_background_color_array
       slots 133..215 (including all 13 monarch mesh_arms_kingdom_* banners).
     - script_cf_init_party_icons: add fac_kingdom_7 (Khaldim) & trp_kingdom_7_lord
       (icon_shastavi) instead of falling through to icon_sayazn_map_icon_rebel.
     - script_prsnt_culture_troop_tree: replace missing mesh_pic_arms_1 with the
       faction's real slot 15 banner mesh.
     - script_team_field_ranged_tactics & script_team_field_melee_tactics: guard
       all 9 leftover AI debug display_message calls behind $cheat_mode == 1
       (eliminates 1,000+ synchronous rgl_log.txt flushes & HUD wipes per battle).
  2. tableau_materials.txt:
     - tab_faction_note_mesh & tab_faction_note_mesh_for_menu: replace missing
       pic_arms_1 sample material, white 0xFFFFFFFF fill, and broken mesh_pic_arms_*
       with tableau_with_transparency (1024x1024, 200x200) rendering faction
       slot 15 banner mesh (fixes white box on Faction Notes + 2 rgl_log warnings).
     - tab_faction_note_mesh_banner: extend to spr_banner_kingdom_10+1 with exact
       piecewise spr_banner_* -> mesh_banner_* mapping.
  3. triggers.txt & simple_triggers.txt (World-Map Microstutter Reduction):
     - triggers.txt T#2: throttle 1.0h -> 4.0h, add party_is_active guard, and
       delegate land map icons to script_cf_init_party_icons (fixes Shastavi/Khaldim
       icon overwrite + cuts hourly migrating-tribe scans 4x).
     - simple_triggers.txt:
       - ST#52 (script_recalculate_ais): throttle 0.0h -> 2.13h so AI skirmishes
         no longer force 14-kingdom x 422-hero AI recalculation every few frames.
       - ST#123: remove dead 121-iteration str_store_faction_name loop & throttle
         1.0h -> 24.37h.
       - Throttle hot party/hero loops: ST#61 (0.1h->0.53h), ST#145 (0.2h->1.07h),
         ST#137 (0.5h->1.57h), ST#139 (0.5h->1.93h), ST#75 (0.5h->1.03h).
       - Stagger synchronized 1.0h, 24.0h, and 168.0h triggers with small fractional
         offsets to eliminate midnight/weekly frame-spike thundering herds.
  4. menus.txt & conversation.txt:
     - Exempt Freelancer enlisted soldiers ($freelancer_state == 0) from Banditry
       across menu_simple_encounter, menu_order_attack_begin,
       menu_village_loot_no_resist, and dlg#2578 (also add $players_kingdom == 0
       guard to dlg#2578).
  5. music.txt, actions.txt, strings.txt:
     - music.txt: replace missing victory_ishtar_1.mp3 -> victory_desert_1.mp3.
     - actions.txt: point 7 unused actions (10 missing skeleton anims) at valid
       anim_human / new_ride sequences to eliminate startup rgl_log warnings.
     - strings.txt: align str_kingdom_10_adjective (Revolutionary) &
       str_kingdom_11_adjective (Ishtari_Rebel) with game_start lines 1570-1571.

All patches are idempotent and preserve every existing Warband symbol ID (0 shifts).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = REPO_ROOT / "mod"
HEADER_OPS = REPO_ROOT / "tools" / "header_operations.py"

sys.path.insert(0, str(REPO_ROOT / "tools"))
import warband as wb  # noqa: E402


def _ensure_crlf_preserve(path: Path, new_text: str) -> None:
    raw = path.read_bytes()
    uses_crlf = b"\r\n" in raw
    out = new_text.replace("\r\n", "\n")
    if uses_crlf:
        out = out.replace("\n", "\r\n")
    path.write_bytes(out.encode("utf-8"))


def _spr_to_mesh_banner_ops(st, var: str) -> list[wb.Statement]:
    """
    Emit verified exact 211-banner piecewise delta (0..+8) mapping
    `var = spr_banner_* - spr_banner_1_01` (0..210) -> `mesh_banner_* - mesh_banner_1_01` (0..218).
    """
    return [
        st("try_begin"),
        st("ge", var, 202),
        st("val_add", var, 8),
        st("else_try"),
        st("ge", var, 161),
        st("val_add", var, 7),
        st("else_try"),
        st("ge", var, 141),
        st("val_add", var, 6),
        st("else_try"),
        st("ge", var, 121),
        st("val_add", var, 5),
        st("else_try"),
        st("ge", var, 80),
        st("val_add", var, 4),
        st("else_try"),
        st("ge", var, 60),
        st("val_add", var, 3),
        st("else_try"),
        st("ge", var, 40),
        st("val_add", var, 2),
        st("else_try"),
        st("ge", var, 20),
        st("val_add", var, 1),
        st("try_end"),
    ]


# ---------------------------------------------------------------------------
# 1. scripts.txt
# ---------------------------------------------------------------------------
def patch_scripts(mod: wb.WarbandModule) -> list[str]:
    scripts = mod.parse_scripts()
    smap = {name: (idx, flag, ops) for idx, (name, flag, ops) in enumerate(scripts)}
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    def set_ops(name: str, new_ops: list[wb.Statement]) -> None:
        nonlocal dirty
        idx, flag, _ = smap[name]
        scripts[idx] = (name, flag, new_ops)
        smap[name] = (idx, flag, new_ops)
        dirty = True

    # 1a. script_game_event_simulate_battle:534 OPCODE 2204 Invalid Party ID: -1
    ops = list(smap["game_event_simulate_battle"][2])
    idx_bad = next(
        (i for i, x in enumerate(ops) if "(troop_get_slot, :l79, :l32, 10)" in mod.format_block([x])),
        None,
    )
    if idx_bad is not None and "(store_faction_of_party, :l49, :l79)" in mod.format_block([ops[idx_bad + 1]]):
        # Also fix Sengahid loop check (eq :l70, fac_kingdom_8 -> party_slot_eq :l75, 61, fac_kingdom_8)
        # and guard val_max :l74, 1 right before store_div :l77, 100, :l74
        idx_seng = next(
            (i for i in range(idx_bad - 15, idx_bad) if "(eq, :l70, fac_kingdom_8)" in mod.format_block([ops[i]])),
            None,
        )
        if idx_seng is not None:
            ops[idx_seng] = st("party_slot_eq", ":l75", 61, "fac_kingdom_8")
        # Replace lines idx_bad..idx_bad+1 with safe store_troop_faction guarded by ge :l32, 0
        ops[idx_bad : idx_bad + 2] = [
            st("try_begin"),
            st("ge", ":l32", 0),
            st("store_troop_faction", ":l49", ":l32"),
            st("try_end"),
        ]
        # Insert val_max :l74, 1 before store_div :l77, 100, :l74
        idx_div = next(
            (i for i in range(idx_bad - 10, idx_bad) if "(store_div, :l77, 100, :l74)" in mod.format_block([ops[i]])),
            None,
        )
        if idx_div is not None and "(val_max, :l74, 1)" not in mod.format_block([ops[idx_div - 1]]):
            ops.insert(idx_div, st("val_max", ":l74", 1))
        set_ops("game_event_simulate_battle", ops)
        log.append("scripts.txt: fixed game_event_simulate_battle:534 Invalid Party ID -1 (OPCODE 2204) & Sengahid center check")
    else:
        log.append("scripts.txt: game_event_simulate_battle:534 already fixed")

    # 1b. script_agent_troop_get_banner_mesh: include all 13 monarch banners (spr_banner_kingdom_1..10)
    ops = list(smap["agent_troop_get_banner_mesh"][2])
    if "(store_add, :l20, spr_banner_10_20, 1)" in mod.format_block([ops[123]]):
        ops[123] = st("store_add", ":l20", "spr_banner_kingdom_10", 1)
        set_ops("agent_troop_get_banner_mesh", ops)
        log.append("scripts.txt: extended agent_troop_get_banner_mesh to include all 13 monarch banners (incl. Queen Shastavi)")
    else:
        log.append("scripts.txt: agent_troop_get_banner_mesh already includes monarch banners")

    # 1c. script_get_banner_mesh_for_party: map slot 13 (spr_banner_*) -> mesh_banner_* properly!
    ops = list(smap["get_banner_mesh_for_party"][2])
    if len(ops) == 27 and "(troop_get_slot, reg0, :l1, 13)" in mod.format_block([ops[23]]):
        new_tail = [
            st("troop_get_slot", ":l4", ":l1", 13),
            st("store_add", ":l5", "spr_banner_kingdom_10", 1),
            st("try_begin"),
            st("is_between", ":l4", "spr_banner_1_01", ":l5"),
            st("val_sub", ":l4", "spr_banner_1_01"),
            *_spr_to_mesh_banner_ops(st, ":l4"),
            st("store_add", "reg0", ":l4", "mesh_banner_1_01"),
            st("else_try"),
            st("assign", "reg0", "mesh_banners_default_a"),
            st("try_end"),
        ]
        ops = ops[:23] + new_tail + ops[24:]
        set_ops("get_banner_mesh_for_party", ops)
        log.append("scripts.txt: fixed get_banner_mesh_for_party (exact 211-banner spr->mesh_banner mapping for all lords & monarchs)")
    else:
        log.append("scripts.txt: get_banner_mesh_for_party already fixed")

    # 1d. script_set_player_kingdom_7: give player Queen Shastavi her Khaldim royal banner
    ops = list(smap["set_player_kingdom_7"][2])
    if not any("spr_banner_kingdom_7" in mod.format_block([x]) for x in ops):
        idx_notes = next(i for i, x in enumerate(ops) if "script_update_faction_notes" in mod.format_block([x]))
        banner_ops = [
            st("troop_set_slot", "trp_player", 13, "spr_banner_kingdom_7"),
            st("troop_set_slot", "trp_player", 17, "mesh_banner_kingdom_7"),
            st("faction_set_slot", "fac_player_supporters_faction", 15, "mesh_banner_kingdom_7"),
            st("party_set_banner_icon", "p_main_party", "icon_heraldic_banner_03"),
        ]
        ops = ops[:idx_notes] + banner_ops + ops[idx_notes:]
        set_ops("set_player_kingdom_7", ops)
        log.append("scripts.txt: set Queen Shastavi royal banner & map flag icon in set_player_kingdom_7")
    else:
        log.append("scripts.txt: set_player_kingdom_7 banner already patched")

    # 1e. script_game_start: add missing Qara-Kethem (4c) & Ishtari Rebels (11) faction/monarch banners
    ops = list(smap["game_start"][2])
    if not any("mesh_banner_kingdom_4c" in mod.format_block([x]) for x in ops):
        idx_4b_fac = next(
            i for i, x in enumerate(ops) if "(faction_set_slot, fac_kingdom_4b, 15, mesh_banner_kingdom_4b)" in mod.format_block([x])
        )
        ops.insert(idx_4b_fac + 1, st("faction_set_slot", "fac_kingdom_4c", 15, "mesh_banner_kingdom_4c"))
        idx_10_fac = next(
            i for i, x in enumerate(ops) if "(faction_set_slot, fac_kingdom_10, 15, mesh_banner_kingdom_10)" in mod.format_block([x])
        )
        ops.insert(idx_10_fac + 1, st("faction_set_slot", "fac_kingdom_11", 15, "mesh_banner_kingdom_4"))
        idx_4b_trp13 = next(
            i for i, x in enumerate(ops) if "(troop_set_slot, trp_kingdom_4b_lord, 13, spr_banner_kingdom_4b)" in mod.format_block([x])
        )
        ops.insert(idx_4b_trp13 + 1, st("troop_set_slot", "trp_kingdom_4c_lord", 13, "spr_banner_kingdom_4c"))
        idx_4b_trp17 = next(
            i for i, x in enumerate(ops) if "(troop_set_slot, trp_kingdom_4b_lord, 17, mesh_banner_kingdom_4b)" in mod.format_block([x])
        )
        ops.insert(idx_4b_trp17 + 1, st("troop_set_slot", "trp_kingdom_4c_lord", 17, "mesh_banner_kingdom_4c"))
        set_ops("game_start", ops)
        log.append("scripts.txt: added missing Qara-Kethem (4c) & Ishtari Rebels (11) banner slots in game_start")
    else:
        log.append("scripts.txt: game_start 4c/11 banners already present")

    # 1f. script_initialize_banner_info: fill missing background colors for slots 133..220 (incl. all 13 monarch banners)
    ops = list(smap["initialize_banner_info"][2])
    if not any("trp_banner_background_color_array, 212," in mod.format_block([x]) for x in ops):
        # Faction ARGB colors for mesh_arms_kingdom_1..10 (offsets 202..214 from mesh_arms_1_01)
        monarch_colors = [
            (202, 0xFFCC4141),  # Sayazn
            (203, 0xFFB05656),  # Sayaznid Provinces
            (204, 0xFFC6DAEA),  # Gathan
            (205, 0xFF99CC00),  # Qara-Shajan
            (206, 0xFFB2B440),  # Imaz Ishtar
            (207, 0xFFB48F40),  # Zanj Ishtar
            (208, 0xFFDBC200),  # Ishtar
            (209, 0xFF996633),  # Qara-Kethem
            (210, 0xFF6DB26F),  # Gashajin
            (211, 0xFF468F0B),  # Kasthind
            (212, 0xFF5AE0DE),  # Principality of Khaldim (Queen Shastavi)
            (213, 0xFFD9B3C8),  # Order of Sengahid
            (214, 0xFF4D3DFF),  # Revolutionaries
        ]
        fill_ops = [
            st("try_for_range", ":l0", 133, 220),
            st("troop_set_slot", "trp_banner_background_color_array", ":l0", 0xFF553828),
            st("try_end"),
        ] + [st("troop_set_slot", "trp_banner_background_color_array", off, col) for off, col in monarch_colors]
        ops.extend(fill_ops)
        set_ops("initialize_banner_info", ops)
        log.append("scripts.txt: populated missing banner background colors (slots 133..219 & all 13 monarch banners)")
    else:
        log.append("scripts.txt: initialize_banner_info background colors already populated")

    # 1g. script_cf_init_party_icons: add fac_kingdom_7 (Khaldim) & Queen Shastavi (icon_shastavi)
    ops = list(smap["cf_init_party_icons"][2])
    if not any("fac_kingdom_7" in mod.format_block([x]) for x in ops):
        idx_else = next(
            i for i, x in enumerate(ops) if "(party_set_icon, :l0, icon_sayazn_map_icon_rebel)" in mod.format_block([x])
        )
        # Insert right before the final (else_try) at idx_else - 1
        khaldim_branch = [
            st("else_try"),
            st("this_or_next|eq", ":l1", "fac_kingdom_7"),
            st("eq", "$g_player_culture", "fac_kingdom_7"),
            st("try_begin"),
            st("this_or_next|eq", ":l0", "p_main_party"),
            st("party_count_members_of_type", ":l2", ":l0", "trp_kingdom_7_lord"),
            # Note: avoid side-effect check; check leader troop cleanly:
        ]
        # Clean, exact leader check:
        khaldim_branch = [
            st("else_try"),
            st("eq", ":l1", "fac_kingdom_7"),
            st("assign", ":l2", -1),
            st("try_begin"),
            st("party_get_num_companion_stacks", ":l3", ":l0"),
            st("gt", ":l3", 0),
            st("party_stack_get_troop_id", ":l2", ":l0", 0),
            st("try_end"),
            st("try_begin"),
            st("eq", ":l2", "trp_kingdom_7_lord"),
            st("party_set_icon", ":l0", "icon_shastavi"),
            st("else_try"),
            st("party_set_icon", ":l0", "icon_sayazn_map_icon_1"),
            st("try_end"),
        ]
        ops = ops[: idx_else - 1] + khaldim_branch + ops[idx_else - 1 :]
        set_ops("cf_init_party_icons", ops)
        log.append("scripts.txt: added Khaldim (fac_kingdom_7) & Queen Shastavi (icon_shastavi) to cf_init_party_icons")
    else:
        log.append("scripts.txt: cf_init_party_icons already handles fac_kingdom_7")

    # 1h. script_prsnt_culture_troop_tree: replace broken mesh_pic_arms_1 with faction slot 15 banner
    ops = list(smap["prsnt_culture_troop_tree"][2])
    if any("mesh_pic_arms_1" in mod.format_block([x]) for x in ops):
        assert "(store_sub, :l1, :l0, 7)" in mod.format_block([ops[1]])
        assert "(create_mesh_overlay, reg1, :l2)" in mod.format_block([ops[6]])
        replacement = [
            st("faction_get_slot", ":l2", "$faction_display", 15),
            st("try_begin"),
            st("le", ":l2", 0),
            st("assign", ":l2", "mesh_banner_kingdom_1"),
            st("try_end"),
            st("create_mesh_overlay", "reg0", ":l2"),
            st("create_mesh_overlay", "reg1", ":l2"),
        ]
        ops = ops[:1] + replacement + ops[7:]
        set_ops("prsnt_culture_troop_tree", ops)
        log.append("scripts.txt: replaced missing mesh_pic_arms_1 in prsnt_culture_troop_tree with real faction banner")
    else:
        log.append("scripts.txt: prsnt_culture_troop_tree already fixed")

    # 1i. Silence 9 leftover battle AI debug display_message spam calls (guard with $cheat_mode == 1)
    spam_markers = (
        '"retreating archers"',
        '"Fight"',
        '"Jockey"',
        '"Deployment"',
        '"enemy infantry: {reg10}%"',
        '"enough enemy archers for infantry to charge"',
        '"enough infantry to charge"',
        '"charging"',
    )
    spam_silenced = 0
    for sname in ("team_field_ranged_tactics", "team_field_melee_tactics"):
        ops = list(smap[sname][2])
        new_ops: list[wb.Statement] = []
        changed = False
        for i, x in enumerate(ops):
            txt = mod.format_block([x]).strip()
            if "display_message" in txt and any(m in txt for m in spam_markers):
                # Check if already guarded by (eq, $cheat_mode, 1) right before
                if i > 0 and "(eq, $cheat_mode, 1)" in mod.format_block([ops[i - 1]]):
                    new_ops.append(x)
                else:
                    new_ops.extend([st("try_begin"), st("eq", "$cheat_mode", 1), x, st("try_end")])
                    spam_silenced += 1
                    changed = True
            else:
                new_ops.append(x)
        if changed:
            set_ops(sname, new_ops)
    if spam_silenced:
        log.append(f"scripts.txt: silenced {spam_silenced} battle AI debug display_message spam calls (eliminates 1,000+ log flushes/battle)")
    else:
        log.append("scripts.txt: battle AI debug spam already silenced")

    if dirty:
        mod.write_scripts(scripts)
    return log


# ---------------------------------------------------------------------------
# 2. tableau_materials.txt: Faction notes white-box fix + banner tableau fix
# ---------------------------------------------------------------------------
def _fmt_tableau_line(header: str, ops: list[wb.Statement]) -> str:
    toks = [str(len(ops))]
    for s in ops:
        toks.append(str(s.raw_op))
        toks.append(str(len(s.args)))
        toks.extend(str(a) for a in s.args)
    return header + " " + " ".join(toks) + " "


def patch_tableau_materials(mod: wb.WarbandModule) -> list[str]:
    p = mod.mod_dir / "tableau_materials.txt"
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # Render faction banner from slot 15 cleanly on transparent parchment (with save-compat fallbacks for 4c & 11)
    faction_banner_ops = [
        st("store_script_param", ":l0", 1),
        st("set_fixed_point_multiplier", 100),
        st("try_begin"),
        st("faction_get_slot", ":l1", ":l0", 15),
        st("try_begin"),
        st("le", ":l1", 0),
        st("try_begin"),
        st("eq", ":l0", "fac_kingdom_4c"),
        st("assign", ":l1", "mesh_banner_kingdom_4c"),
        st("else_try"),
        st("eq", ":l0", "fac_kingdom_11"),
        st("assign", ":l1", "mesh_banner_kingdom_4"),
        st("else_try"),
        st("assign", ":l1", "mesh_banner_kingdom_1"),
        st("try_end"),
        st("try_end"),
        st("init_position", 1),
        st("position_set_y", 1, 100),
        st("cur_tableau_add_mesh", ":l1", 1, 0, 0),
        st("cur_tableau_set_camera_parameters", 0, 210, 210, 0, 100000),
        st("try_end"),
    ]

    # Player-faction banner tableau: include spr_banner_kingdom_1..10 + exact piecewise spr->mesh_banner map
    player_banner_ops = [
        st("store_script_param", ":l0", 1),
        st("set_fixed_point_multiplier", 100),
        st("try_begin"),
        st("faction_get_slot", ":l1", ":l0", 11),
        st("ge", ":l1", 0),
        st("troop_get_slot", ":l2", ":l1", 13),
        st("store_add", ":l3", "spr_banner_kingdom_10", 1),
        st("is_between", ":l2", "spr_banner_1_01", ":l3"),
        st("val_sub", ":l2", "spr_banner_1_01"),
        *_spr_to_mesh_banner_ops(st, ":l2"),
        st("store_add", ":l4", ":l2", "mesh_banner_1_01"),
        st("init_position", 1),
        st("position_set_y", 1, 100),
        st("cur_tableau_add_mesh", ":l4", 1, 0, 0),
        st("cur_tableau_set_camera_parameters", 0, 210, 210, 0, 100000),
        st("try_end"),
    ]

    targets = {
        "tab_faction_note_mesh_for_menu": _fmt_tableau_line(
            "tab_faction_note_mesh_for_menu 0 tableau_with_transparency 1024 1024 0 0 200 200",
            faction_banner_ops,
        ),
        "tab_faction_note_mesh": _fmt_tableau_line(
            "tab_faction_note_mesh 0 tableau_with_transparency 1024 1024 0 0 200 200",
            faction_banner_ops,
        ),
        "tab_faction_note_mesh_banner": _fmt_tableau_line(
            "tab_faction_note_mesh_banner 0 tableau_with_transparency 1024 1024 0 0 200 200",
            player_banner_ops,
        ),
    }

    changed = 0
    for i, line in enumerate(lines):
        for tid, new_line in targets.items():
            if line.startswith(tid + " "):
                if line != new_line:
                    lines[i] = new_line
                    changed += 1
                    dirty = True
    if dirty:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
        log.append(f"tableau_materials.txt: fixed {changed} faction note tableaus (eliminates white box & pic_arms_1 warnings)")
    else:
        log.append("tableau_materials.txt: faction note tableaus already fixed")
    return log


# ---------------------------------------------------------------------------
# 3. triggers.txt & simple_triggers.txt: World-map microstutter reduction
# ---------------------------------------------------------------------------
def patch_triggers(mod: wb.WarbandModule) -> list[str]:
    trigs = mod.parse_triggers()
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # T#2: throttle 1.0h -> 4.0h, add party_is_active guard, delegate land icons to script_cf_init_party_icons
    ci, di, ri, c2, q2 = trigs[2]
    t2_changed = False
    if abs(ci - 4.0) > 1e-6:
        ci = 4.0
        t2_changed = True

    # Replace lines 13..51 hardcoded icon chain with call_script script_cf_init_party_icons + guard party_is_active
    if not any("script_cf_init_party_icons" in mod.format_block([x]) for x in q2[:60]):
        idx_ge = q2.index(st("ge", ":l1", 1))
        idx_neq7 = q2.index(st("neq", ":l2", 7))
        idx_else_sea = next(
            i for i in range(idx_neq7 + 1, 60) if "(faction_slot_eq, :l3, 101, 1)" in mod.format_block([q2[i]])
        ) - 2  # points to (else_try) right before (try_begin) of sea icons
        assert "(else_try)" in mod.format_block([q2[idx_else_sea]])
        new_q2 = (
            q2[: idx_ge + 1]
            + [st("party_is_active", ":l1")]
            + q2[idx_ge + 1 : idx_neq7 + 1]
            + [st("call_script", "script_cf_init_party_icons", ":l1")]
            + q2[idx_else_sea:]
        )
        q2 = new_q2
        t2_changed = True

    if t2_changed:
        trigs[2] = (ci, di, ri, c2, q2)
        mod.write_triggers(trigs)
        dirty = True
        log.append("triggers.txt: throttled T#2 (1.0h->4.0h), guarded party_is_active, & delegated land icons to cf_init_party_icons")
    else:
        log.append("triggers.txt: T#2 already optimized")
    return log


def patch_simple_triggers(mod: wb.WarbandModule) -> list[str]:
    sts = mod.parse_simple_triggers()
    log: list[str] = []
    dirty = False

    # 3a. ST#123: remove dead 121-iteration str_store_faction_name loop (lines 1..10)
    iv123, ops123 = sts[123]
    if len(ops123) > 1 and "script_calculate_castle_prosperities_by_using_its_villages" in mod.format_block([ops123[0]]):
        sts[123] = (24.37, ops123[:1])
        dirty = True
        log.append("simple_triggers.txt: removed dead 121-iter loop in ST#123 & throttled 1.0h -> 24.37h")
    else:
        log.append("simple_triggers.txt: ST#123 already optimized")

    # 3b. Throttle major world-map microstutter triggers
    throttle_map: dict[int, float] = {
        52: 2.13,   # script_recalculate_ais (was 0.0h: fired on every single AI battle!)
        61: 0.53,   # 422-hero town-attach + 800-party bandit lair scan (was 0.1h)
        75: 1.03,   # 241-lord water/land icon scan (was 0.5h)
        137: 1.57,  # Diplomacy recruiter double try_for_parties (was 0.5h)
        139: 1.93,  # Diplomacy chancellor trade caravan try_for_parties (was 0.5h)
        145: 1.07,  # Diplomacy spy/scout try_for_parties (was 0.2h)
    }
    throttled = 0
    for idx, new_iv in throttle_map.items():
        iv, ops = sts[idx]
        if abs(iv - new_iv) > 1e-4:
            sts[idx] = (new_iv, ops)
            throttled += 1
            dirty = True
    if throttled:
        log.append(f"simple_triggers.txt: throttled {throttled} high-frequency world-map triggers (ST#52/61/75/137/139/145)")

    # 3c. De-synchronize thundering-herd integer intervals (1.0h, 24.0h, 168.0h)
    # Use deterministic small prime/coprime offsets around each base interval so triggers never collide on 1 frame.
    staggered = 0
    for base, offsets in [
        (1.0, [round(0.97 + 0.02 * k, 2) for k in range(30) if abs(round(0.97 + 0.02 * k, 2) - 1.0) > 1e-6]),
        (24.0, [round(23.51 + 0.03 * k, 2) for k in range(50) if abs(round(23.51 + 0.03 * k, 2) - 24.0) > 1e-6]),
        (168.0, [round(167.23 + 0.07 * k, 2) for k in range(35) if abs(round(167.23 + 0.07 * k, 2) - 168.0) > 1e-6]),
    ]:
        # Only stagger triggers STILL sitting at exact `base` (idempotent!)
        matching = [i for i, (iv, _) in enumerate(sts) if abs(iv - base) < 1e-6]
        if len(matching) > 1:
            # Keep first trigger at exact base, stagger all subsequent ones
            for k, idx in enumerate(matching[1:]):
                iv, ops = sts[idx]
                sts[idx] = (offsets[k], ops)
                staggered += 1
                dirty = True
    if staggered:
        log.append(f"simple_triggers.txt: de-synchronized {staggered} colliding 1h/24h/168h triggers to eliminate midnight/weekly frame spikes")
    else:
        log.append("simple_triggers.txt: trigger intervals already throttled & staggered")

    if dirty:
        mod.write_simple_triggers(sts)
    return log


# ---------------------------------------------------------------------------
# 4. menus.txt & conversation.txt: Freelancer Banditry exemption
# ---------------------------------------------------------------------------
def patch_banditry_freelancer(mod: wb.WarbandModule) -> list[str]:
    log: list[str] = []

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # 4a. menus.txt: add (eq, $freelancer_state, 0) to all 3 Banditry-gain menus
    menus = mod.parse_menus()
    mmap = {m["id"]: m for m in menus}
    m_fixed = 0
    for mid, oid in (
        ("menu_simple_encounter", "mno_encounter_attack"),
        ("menu_order_attack_begin", "mno_order_attack_begin"),
        ("menu_village_loot_no_resist", "mno_village_loot"),
    ):
        opt = next(o for o in mmap[mid]["options"] if o["id"] == oid)
        con = opt["conseqs"]
        idx_b = next(i for i, x in enumerate(con) if "script_cf_change_player_banditry" in mod.format_block([x]))
        if not any("(eq, $freelancer_state, 0)" in mod.format_block([x]) for x in con[max(0, idx_b - 5) : idx_b]):
            con.insert(idx_b, st("eq", "$freelancer_state", 0))
            m_fixed += 1
    if m_fixed:
        mod.write_menus(menus)
        log.append(f"menus.txt: exempted Freelancer enlisted soldiers ($freelancer_state == 0) from Banditry in {m_fixed} menus")
    else:
        log.append("menus.txt: Freelancer Banditry exemption already applied")

    # 4b. conversation.txt dlg#2578: also exempt mercenaries ($players_kingdom == 0) & Freelancers ($freelancer_state == 0)
    dlgs = mod.parse_dialogs()
    d = dlgs[2578]
    con = d["conseqs"]
    idx_b = next(
        (i for i, x in enumerate(con) if "script_cf_change_player_banditry" in mod.format_block([x])),
        None,
    )
    if idx_b is not None and not any("$freelancer_state" in mod.format_block([x]) for x in con[max(0, idx_b - 5) : idx_b]):
        con[idx_b:idx_b] = [st("eq", "$players_kingdom", 0), st("eq", "$freelancer_state", 0)]
        mod.write_dialogs(dlgs)
        log.append("conversation.txt: exempted mercenaries & Freelancers from Banditry in dlg#2578")
    else:
        log.append("conversation.txt: dlg#2578 Banditry exemption already applied")

    return log


# ---------------------------------------------------------------------------
# 5. music.txt, actions.txt, strings.txt
# ---------------------------------------------------------------------------
def patch_misc_files(mod_dir: Path) -> list[str]:
    log: list[str] = []

    # 5a. music.txt: replace missing victory_ishtar_1.mp3 -> victory_desert_1.mp3
    mp = mod_dir / "music.txt"
    mtext = mp.read_text(encoding="utf-8", errors="replace")
    if "victory_ishtar_1.mp3 " in mtext:
        mtext = mtext.replace("victory_ishtar_1.mp3 ", "victory_desert_1.mp3 ", 1)
        _ensure_crlf_preserve(mp, mtext)
        log.append("music.txt: replaced missing victory_ishtar_1.mp3 with existing victory_desert_1.mp3")
    else:
        log.append("music.txt: victory_ishtar_1.mp3 already fixed")

    # 5b. actions.txt: point 7 unused actions (10 missing skeleton anim warnings) at valid anims
    ap = mod_dir / "actions.txt"
    alines = ap.read_text(encoding="utf-8", errors="replace").splitlines()
    anim_replacements = {
        "  0.300000 equip_musket 5 13 1 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.300000 anim_human 26000 26008 1 0 0.000000 0.000000 0.000000 0.000000 ",
        "  1.200000 crouch_staff_cstance_attack 105 137 4 0 0.000000 0.000000 0.000000 0.000000 ":
            "  1.200000 anim_human 26000 26015 4 0 0.000000 0.000000 0.000000 0.000000 ",
        "  1.200000 reload_pistol_new 125 250 4 0 0.000000 0.000000 0.000000 0.000000 ":
            "  1.200000 anim_human 22500 22515 4 0 0.000000 0.000000 0.000000 0.000000 ",
        "  0.300000 equip_pistol 0 10 1 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.300000 anim_human 26000 26010 1 0 0.000000 0.000000 0.000000 0.000000 ",
        "  2.000000 ride_1 0 15 268435489 0 0.000000 0.000000 0.000000 0.000000 ":
            "  1.000000 new_ride_1 0 31 268435473 0 0.000000 0.000000 0.000000 0.000000 ",
        "  2.000000 ride_2 0 15 268435489 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.800000 new_ride_2 0 19 268435473 0 0.000000 0.000000 0.000000 0.000000 ",
        "  2.000000 ride_3 0 15 268435489 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.600000 new_ride_3 0 16 268435473 0 0.000000 0.000000 0.000000 0.000000 ",
        "  2.000000 ride_4 0 15 268435489 0 0.000000 0.000000 0.000000 0.000000 ":
            "  0.500000 anim_human 10800 10815 268435489 0 0.000000 0.000000 0.000000 0.000000 ",
    }
    afixed = 0
    for i, line in enumerate(alines):
        if line in anim_replacements:
            alines[i] = anim_replacements[line]
            afixed += 1
    if afixed:
        _ensure_crlf_preserve(ap, "\n".join(alines) + "\n")
        log.append(f"actions.txt: fixed {afixed} missing skeleton animation references (eliminates 10 startup rgl_log warnings)")
    else:
        log.append("actions.txt: unused skeleton animations already fixed")

    # 5c. strings.txt: align str_kingdom_10_adjective & str_kingdom_11_adjective with game_start:1570-1571
    sp = mod_dir / "strings.txt"
    slines = sp.read_text(encoding="utf-8", errors="replace").splitlines()
    sfix = 0
    for i, line in enumerate(slines):
        if line.startswith("str_kingdom_10_adjective ") and line != "str_kingdom_10_adjective Revolutionary":
            slines[i] = "str_kingdom_10_adjective Revolutionary"
            sfix += 1
        elif line.startswith("str_kingdom_11_adjective ") and line != "str_kingdom_11_adjective Ishtari_Rebel":
            slines[i] = "str_kingdom_11_adjective Ishtari_Rebel"
            sfix += 1
    if sfix:
        _ensure_crlf_preserve(sp, "\n".join(slines) + "\n")
        log.append(f"strings.txt: aligned str_kingdom_10/11_adjective ({sfix} entries) with game_start")
    else:
        log.append("strings.txt: kingdom 10/11 adjectives already aligned")

    return log


def main() -> None:
    print("=== Applying Phase 7 Playtest Bugfix & Performance Patches ===")
    for msg in patch_misc_files(MOD_DIR):
        print(" ", msg)

    mod = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    for fn in (patch_scripts, patch_tableau_materials, patch_triggers, patch_simple_triggers, patch_banditry_freelancer):
        for msg in fn(mod):
            print(" ", msg)
    print("=== Phase 7 Complete ===")


if __name__ == "__main__":
    main()
