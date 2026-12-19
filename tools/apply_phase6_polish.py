#!/usr/bin/env python3
"""Idempotent Phase 6 patcher for Sayazn 3.0 — animations, weapon caps, naked walkers,
aristocracy family-tree overflow, Shastavi & Kasthind fixes, banditry/mercenary & UI,
arena ceiling instant-loss, regiment free-exploit logic bugs, forest/prison scenes,
rumor/pretender string offsets, Native lore cleanup, and in-game documentation.

Preserves ALL symbol IDs across every file (0 ID shifts).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warband as wb  # noqa: E402

MOD_DIR = Path(__file__).resolve().parent.parent / "mod"
HEADER_OPS = Path(__file__).resolve().parent / "header_operations.py"

THIS_OR_NEXT = 0x40000000
NEG = 0x80000000


def _ensure_crlf_preserve(path: Path, text: str) -> None:
    raw = path.read_bytes()
    if b"\r\n" in raw:
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    path.write_text(text, encoding="utf-8", newline="")


# ---------------------------------------------------------------------------
# 1. actions.txt: crouch_ready_pistol backwards frame typo + ride_4 stiff gallop
# ---------------------------------------------------------------------------
def patch_actions(mod_dir: Path) -> list[str]:
    p = mod_dir / "actions.txt"
    text = p.read_text(encoding="utf-8")
    lines = text.splitlines()
    log: list[str] = []

    # 1a. crouch_ready_pistol: 1.000000 anim_human 22500 22210 -> 0.300000 anim_human 22500 22515
    crouch_fixed = False
    for i, line in enumerate(lines):
        if line.strip().startswith("crouch_ready_pistol "):
            nxt = lines[i + 1]
            if "anim_human 22500 22210" in nxt:
                lines[i + 1] = nxt.replace(
                    "1.000000 anim_human 22500 22210",
                    "0.300000 anim_human 22500 22515",
                )
                crouch_fixed = True
                log.append("actions.txt: fixed crouch_ready_pistol backwards frame range (22500..22210 -> 22500..22515)")
            elif "anim_human 22500 22515" in nxt:
                log.append("actions.txt: crouch_ready_pistol already fixed")
            break
    if not crouch_fixed and not any("crouch_ready_pistol" in x for x in log):
        raise RuntimeError("crouch_ready_pistol not found in actions.txt")

    # 1b. ride_4: replace frozen 2.0s upright new_ride_4b/4d/4e with Native 0.5s anim_human 10800 10815
    ride_fixed = False
    for i, line in enumerate(lines):
        parts = line.split()
        if parts and parts[0] == "ride_4":
            n_seq = int(parts[3])
            seqs = lines[i + 1 : i + 1 + n_seq]
            if any("new_ride_4b" in s for s in seqs):
                lines[i] = " ride_4 257 16777216  1"
                lines[i + 1 : i + 1 + n_seq] = [
                    "  0.500000 anim_human 10800 10815 268435489 0 0.000000 0.000000 0.000000 0.000000 "
                ]
                ride_fixed = True
                log.append("actions.txt: restored smooth Native gallop on ride_4 (0.5s anim_human 10800..10815)")
            elif n_seq == 1 and ("anim_human 10800 10815" in seqs[0] or "anim_human_02 150 165" in seqs[0]):
                log.append("actions.txt: ride_4 already fixed")
            break
    if not ride_fixed and not any("ride_4" in x for x in log):
        raise RuntimeError("ride_4 not found in actions.txt")

    if crouch_fixed or ride_fixed:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
    return log


# ---------------------------------------------------------------------------
# 2. module.ini: duplicate ani_man_walk + display_wp_firearms = 1
# ---------------------------------------------------------------------------
def patch_module_ini(mod_dir: Path) -> list[str]:
    p = mod_dir / "module.ini"
    text = p.read_text(encoding="utf-8")
    lines = text.splitlines()
    log: list[str] = []
    changed = False

    # 2a. display_wp_firearms = 0 -> 1
    for i, l in enumerate(lines):
        if l.strip() == "display_wp_firearms = 0":
            lines[i] = "display_wp_firearms = 1 # Show Firearms proficiency for pistols & revolvers"
            changed = True
            log.append("module.ini: set display_wp_firearms = 1")
            break
    else:
        if any(l.strip().startswith("display_wp_firearms = 1") for l in lines):
            log.append("module.ini: display_wp_firearms already 1")

    # 2b. duplicate load_resource = ani_man_walk (keep first, comment out second)
    seen = 0
    for i, l in enumerate(lines):
        if l.strip() == "load_resource = ani_man_walk":
            seen += 1
            if seen == 2:
                lines[i] = "#load_resource = ani_man_walk # duplicate removed (already loaded above)"
                changed = True
                log.append(f"module.ini: commented out duplicate load_resource = ani_man_walk at line {i + 1}")
    if seen <= 1 and not any("ani_man_walk" in x for x in log):
        log.append("module.ini: duplicate ani_man_walk already removed")

    if changed:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
    return log


# ---------------------------------------------------------------------------
# 3. item_kinds1.txt: 1H axes overswing + halberds/poleaxes/glaives side swings
# ---------------------------------------------------------------------------
def patch_items(mod_dir: Path) -> list[str]:
    p = mod_dir / "item_kinds1.txt"
    lines = p.read_text(encoding="utf-8").splitlines()
    log: list[str] = []
    changed = 0

    ITCF_THRUST_1H = 0x1
    ITCF_OVERSWING_1H = 0x2
    ITCF_THRUST_POLE = 0x100
    ITCF_OVERSWING_POLE = 0x200
    ITCF_SLASHR_POLE = 0x400
    ITCF_SLASHL_POLE = 0x800
    ALL_POLE_ATTACKS = ITCF_THRUST_POLE | ITCF_OVERSWING_POLE | ITCF_SLASHR_POLE | ITCF_SLASHL_POLE

    # Halberds/poleaxes/glaives that currently lack side swings (and have low pierce swing dmg)
    HALBERD_SWING_DMG = {
        "itm_long_axe": 30,               # cut (type 0)
        "itm_long_axe_alt": 32,           # cut
        "itm_long_axe_b": 32,             # cut
        "itm_long_axe_b_alt": 34,         # cut
        "itm_long_axe_c": 34,             # cut
        "itm_long_axe_c_alt": 34,         # cut
        "itm_great_long_bardiche": 32,    # cut
        "itm_sayazn_dagger_axe": 33,      # cut
        "itm_sayazn_dagger_axe_cross": 34,# cut
    }
    HALBERD_CAP_ONLY = {
        "itm_long_bardiche",              # already 38 cut from Phase 5
        "itm_bec_de_corbin_a",            # already 38 blunt
    }

    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("itm_"):
            continue
        toks = s.split()
        iid = toks[0]
        n_mesh = int(toks[3])
        base = 4 + 2 * n_mesh
        caps = int(toks[base + 1])
        swing = int(toks[base + 16])
        orig_caps, orig_swing = caps, swing

        if iid in ("itm_hatchet", "itm_hand_axe"):
            caps = (caps & ~ITCF_THRUST_1H) | ITCF_OVERSWING_1H
        elif iid in HALBERD_SWING_DMG:
            caps = caps | ALL_POLE_ATTACKS
            # Encode cut damage (damage_type=0, bits 8..9 = 0)
            swing = HALBERD_SWING_DMG[iid]
        elif iid in HALBERD_CAP_ONLY:
            caps = caps | ALL_POLE_ATTACKS

        if caps != orig_caps or swing != orig_swing:
            toks[base + 1] = str(caps)
            toks[base + 16] = str(swing)
            lead = line[: len(line) - len(line.lstrip())]
            lines[i] = lead + " ".join(toks) + " "
            changed += 1

    if changed:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
        log.append(f"item_kinds1.txt: patched weapon capabilities/swings on {changed} items (hatchet/hand_axe + 11 halberds/poleaxes)")
    else:
        log.append("item_kinds1.txt: weapon capabilities already patched")
    return log


# ---------------------------------------------------------------------------
# 4. troops.txt: town walkers & musicians guarantee_armor + guarantee_boots + tf_female
# ---------------------------------------------------------------------------
def patch_troops(mod_dir: Path) -> list[str]:
    p = mod_dir / "troops.txt"
    lines = p.read_text(encoding="utf-8").splitlines()
    TF_FEMALE = 0x1
    TF_GUARANTEE_BOOTS = 0x100
    TF_GUARANTEE_ARMOR = 0x200

    changed = 0
    for i, line in enumerate(lines):
        if not line.startswith("trp_"):
            continue
        toks = line.split()
        tid = toks[0]
        is_walker = tid.startswith("trp_town_walker_") and tid != "trp_town_walkers_end"
        is_musician = tid in ("trp_musican_male", "trp_musican_female")
        if not (is_walker or is_musician):
            continue
        flags = int(toks[3])
        new_flags = flags | TF_GUARANTEE_BOOTS | TF_GUARANTEE_ARMOR
        if tid.endswith("_f") or tid == "trp_musican_female":
            new_flags |= TF_FEMALE
        if new_flags != flags:
            toks[3] = str(new_flags)
            lines[i] = " ".join(toks)
            changed += 1

    if changed:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
        return [f"troops.txt: added guarantee_armor/boots (+ tf_female on female entries) to {changed} town walkers & musicians"]
    return ["troops.txt: town walkers & musicians already patched"]


# ---------------------------------------------------------------------------
# 5. scenes.txt: fix 49-hex-char corrupted terrain codes
# ---------------------------------------------------------------------------
def patch_scenes(mod_dir: Path) -> list[str]:
    p = mod_dir / "scenes.txt"
    lines = p.read_text(encoding="utf-8").splitlines()
    fixes = {
        "scn_random_scene_steppe_forest": (
            "0x00000001aa40007f0008561800004a760000126b00006c477",
            "0x00000001aa40007f0008561800004a760000126b00006c47",
        ),
        "scn_multi_scene_4": (
            "0x0000000132e982ba000edbbb00003ff30000ce180000d0ec9",
            "0x0000000132e982ba000edbbb00003ff30000ce180000d0ec",
        ),
    }
    changed = 0
    for i, line in enumerate(lines):
        for sid, (old_tc, new_tc) in fixes.items():
            if line.startswith(sid + " ") and old_tc in line:
                lines[i] = line.replace(old_tc, new_tc)
                changed += 1
    if changed:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
        return [f"scenes.txt: fixed {changed} corrupted 49-char hex terrain codes (steppe_forest, multi_scene_4)"]
    return ["scenes.txt: terrain codes already fixed"]


# ---------------------------------------------------------------------------
# 6. factions.txt: Zanj_ishtar -> Zanj_Ishtar
# ---------------------------------------------------------------------------
def patch_factions(mod_dir: Path) -> list[str]:
    p = mod_dir / "factions.txt"
    text = p.read_text(encoding="utf-8")
    if "fac_kingdom_4a Zanj_ishtar " in text:
        text = text.replace("fac_kingdom_4a Zanj_ishtar ", "fac_kingdom_4a Zanj_Ishtar ", 1)
        _ensure_crlf_preserve(p, text)
        return ["factions.txt: capitalized Zanj_ishtar -> Zanj_Ishtar"]
    return ["factions.txt: Zanj_Ishtar already capitalized"]


# ---------------------------------------------------------------------------
# 7. scripts.txt: aristocracy overflow, Shastavi, Kasthind, game_start, rumors,
#    fief capture, forest scenes, campaign_speed guard, global logic bugs
# ---------------------------------------------------------------------------
def patch_scripts(mod: wb.WarbandModule) -> list[str]:
    scripts = mod.parse_scripts()
    smap = {name: (idx, flag, ops) for idx, (name, flag, ops) in enumerate(scripts)}
    log: list[str] = []
    dirty = False

    def set_ops(name: str, new_ops: list[wb.Statement]) -> None:
        nonlocal dirty
        idx, flag, _ = smap[name]
        scripts[idx] = (name, flag, new_ops)
        smap[name] = (idx, flag, new_ops)
        dirty = True

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # 7a. script_initialize_aristocracy — fix 57-troop lady overflow & cross-kingdom desync
    ops = smap["initialize_aristocracy"][2]
    if len(ops) == 232:
        # Build clean per-kingdom dispatch resetting :l2 (lady ptr), :l20 (lady end), :l18 (elder count), :l19 (sister end / parent offset)
        # Locals used originally: :l0..:l17 -> :l18, :l19, :l20 are completely free!
        L = lambda n: f":l{n}"
        kingdom_table = [
            ("trp_knight_1_1",  "trp_knight_2_1",  1,  8, 12, "trp_kingdom_1_lady_1",  20),
            ("trp_knight_2_1",  "trp_knight_3_1",  7,  8, 12, "trp_kingdom_2_lady_1",  20),
            ("trp_knight_3_1",  "trp_knight_3a_1", 13, 8, 12, "trp_kingdom_3_lady_1",  20),
            ("trp_knight_3a_1", "trp_knight_4_1",  19, 8, 12, "trp_kingdom_3a_lady_1", 20),
            ("trp_knight_4_1",  "trp_knight_4a_1", 25, 4,  6, "trp_kingdom_4_lady_1",  10),
            ("trp_knight_4a_1", "trp_knight_4b_1", 28, 4,  6, "trp_kingdom_4a_lady_1", 10),
            ("trp_knight_4b_1", "trp_knight_4c_1", 31, 8, 12, "trp_kingdom_4b_lady_1", 20),
            ("trp_knight_4c_1", "trp_knight_5_1",  37, 4,  6, "trp_kingdom_4c_lady_1", 10),
            ("trp_knight_5_1",  "trp_knight_6_1",  43, 8, 12, "trp_kingdom_5_lady_1",  20),
            ("trp_knight_6_1",  "trp_knight_7_1",  49, 8, 12, "trp_kingdom_6_lady_1",  20),
            ("trp_knight_7_1",  "trp_knight_8_1",  52, 4,  6, "trp_kingdom_7_lady_1",  10),
        ]
        dispatch: list[wb.Statement] = [st("try_begin")]
        for k_idx, (k_start, k_end, l5_val, elder_n, sis_end, lady_start, lady_cnt) in enumerate(kingdom_table):
            if k_idx > 0:
                dispatch.append(st("else_try"))
            dispatch += [
                st("is_between", L(0), k_start, k_end),
                st("store_sub", L(4), L(0), k_start),
                st("assign", L(5), l5_val),
                st("assign", L(18), elder_n),
                st("assign", L(19), sis_end),
                st("try_begin"),
                st("eq", L(4), 0),
                st("assign", L(2), lady_start),
                st("store_add", L(20), lady_start, lady_cnt),
                st("try_end"),
            ]
        # 0-lady kingdoms (Sengahid, Revolutionaries, Ishtari Rebels): no ladies, no parent link
        dispatch += [
            st("else_try"),
            st("assign", L(4), 99),
            st("assign", L(5), 58),
            st("assign", L(18), 0),
            st("assign", L(19), 0),
            st("assign", L(2), "trp_heroes_end"),
            st("assign", L(20), "trp_heroes_end"),
            st("try_end"),
        ]

        # Sanity-check anchor lines in original script
        assert mod.format_block([ops[14]]).strip().endswith("(try_begin)")
        assert mod.format_block([ops[58]]).strip().endswith("(try_end)")
        assert mod.format_block([ops[60]]).strip().endswith("(lt, :l4, 8)")
        assert mod.format_block([ops[74]]).strip().endswith("(troop_slot_eq, :l0, 30, -1)")
        assert mod.format_block([ops[91]]).strip().endswith("(try_begin)")
        assert mod.format_block([ops[92]]).strip().endswith("(troop_set_slot, :l2, 31, :l0)")
        assert mod.format_block([ops[93]]).strip().endswith("(store_sub, :l9, :l2, 1)")
        assert mod.format_block([ops[102]]).strip().endswith("(try_end)")
        assert mod.format_block([ops[143]]).strip().endswith("(is_between, :l4, 8, 12)")
        assert mod.format_block([ops[177]]).strip().endswith("(store_sub, :l7, :l0, 12)")
        assert mod.format_block([ops[178]]).strip().endswith("(try_begin)")

        daughter_parent_ops = [
            st("troop_get_slot", L(9), L(0), 30),
            st("call_script", "script_init_troop_age", L(2), 19),
            st("try_begin"),
            st("call_script", "script_cf_dplmc_troop_is_female", L(0)),
            st("troop_set_slot", L(2), 32, L(0)),
            st("troop_set_slot", L(2), 31, L(9)),
            st("else_try"),
            st("troop_set_slot", L(2), 31, L(0)),
            st("troop_set_slot", L(2), 32, L(9)),
            st("try_end"),
        ]

        new_ops = (
            ops[:14]
            + dispatch
            + [ops[59], st("lt", L(4), L(18))]  # line 60: lt :l4, :l18
            + ops[61:74]
            + [st("lt", L(2), L(20)), ops[74]]  # guard wife ptr < kingdom lady end
            + ops[75:92]
            + [st("lt", L(2), L(20))]           # guard daughter ptr < kingdom lady end
            + daughter_parent_ops
            + ops[103:143]
            + [st("is_between", L(4), L(18), L(19)), st("lt", L(2), L(20))]  # sister guard
            + ops[144:177]
            + [st("store_sub", L(7), L(0), L(19)), ops[178], st("gt", L(19), 0)]  # younger son uses own-kingdom offset & skips 0-lady kingdoms
            + ops[179:]
        )
        set_ops("initialize_aristocracy", new_ops)
        log.append("scripts.txt: fixed initialize_aristocracy lady-pointer overflow, cross-kingdom family desync, & female-lord daughter parents")
    else:
        log.append("scripts.txt: initialize_aristocracy already patched")

    # 7b. script_set_player_kingdom_7 — Khaldim culture troops + all 10 ladies
    ops = list(smap["set_player_kingdom_7"][2])
    c7_changed = False
    if "trp_khergit_tribesman" in mod.format_block([ops[37]]):
        ops[37] = st("faction_set_slot", "fac_culture_7", 41, "trp_khaldim_recruit")
        ops[38] = st("faction_set_slot", "fac_culture_7", 42, "trp_khaldim_militia")
        ops[39] = st("faction_set_slot", "fac_culture_7", 43, "trp_khaldim_musketeer")
        ops[40] = st("faction_set_slot", "fac_culture_7", 44, "trp_khaldim_pikeman")
        ops[41] = st("faction_set_slot", "fac_culture_7", 45, "trp_khaldim_guard")
        c7_changed = True
    if "(store_add, :l6, trp_kingdom_7_lady_1, 1)" in mod.format_block([ops[49]]):
        ops[49] = st("store_add", ":l6", "trp_kingdom_7_lady_1", 10)
        c7_changed = True
    if c7_changed:
        set_ops("set_player_kingdom_7", ops)
        log.append("scripts.txt: fixed set_player_kingdom_7 (Khaldim culture troops + transfer all 10 Khaldim ladies)")
    else:
        log.append("scripts.txt: set_player_kingdom_7 already patched")

    # 7c. script_set_player_kingdom_6 — fix slot 52 -> 49 for noble cav
    ops = list(smap["set_player_kingdom_6"][2])
    if "(faction_set_slot, :l0, 52, trp_sarranid_horseman)" in mod.format_block([ops[6]]):
        ops[6] = st("faction_set_slot", ":l0", 49, "trp_sarranid_horseman")
        set_ops("set_player_kingdom_6", ops)
        log.append("scripts.txt: fixed set_player_kingdom_6 slot 52 -> 49 for trp_sarranid_horseman")
    else:
        log.append("scripts.txt: set_player_kingdom_6 already patched")

    # 7d. script_election_depose_player — reactivate fac_kingdom_6 & set $players_kingdom = fac_kingdom_6
    ops = list(smap["election_depose_player"][2])
    if "(assign, $players_kingdom, fac_player_supporters_faction)" in mod.format_block([ops[1]]):
        ops[1:2] = [
            st("faction_set_slot", "fac_kingdom_6", 21, 0),
            st("assign", "$players_kingdom", "fac_kingdom_6"),
        ]
        set_ops("election_depose_player", ops)
        log.append("scripts.txt: fixed election_depose_player to reactivate fac_kingdom_6 & restore $players_kingdom")
    else:
        log.append("scripts.txt: election_depose_player already patched")

    # 7e. script_call_election — set new leader slot 11 even when player is deposed
    ops = list(smap["call_election"][2])
    # Find call_script, script_election_depose_player
    dep_idx = next((i for i, x in enumerate(ops) if "script_election_depose_player" in mod.format_block([x])), None)
    nxt_txt = mod.format_block([ops[dep_idx + 1]]) if dep_idx is not None and dep_idx + 1 < len(ops) else ""
    if dep_idx is not None and "faction_set_slot, :l0, 11, :l1" not in nxt_txt and "faction_set_slot, fac_kingdom_6, 11, :l1" not in nxt_txt:
        ops.insert(dep_idx + 1, st("faction_set_slot", ":l0", 11, ":l1"))
        set_ops("call_election", ops)
        log.append("scripts.txt: fixed call_election to assign new Kasthind leader when player is deposed")
    else:
        log.append("scripts.txt: call_election depose leader assignment already patched")

    # 7f. script_game_start — town merchant faction :l19->:l20, generic town walls random, safe Native prisons
    ops = list(smap["game_start"][2])
    gs_changes = 0
    for i, x in enumerate(ops):
        s = mod.format_block([x]).strip()
        if s.endswith("(store_random_in_range, :l43, scn_town_1_prison, scn_town_31_prison)"):
            ops[i] = st("store_random_in_range", ":l43", "scn_town_1_prison", "scn_town_23_prison")
            gs_changes += 1
        elif s.endswith("(party_get_slot, :l41, :l19, 61)"):
            ops[i] = st("party_get_slot", ":l41", ":l20", 61)
            gs_changes += 1
    # Replace try_for_range :l44, scn_castle_2_exterior, scn_jacobhinds_messy_scenes_end ... try_end
    for i in range(len(ops) - 2):
        s0 = mod.format_block([ops[i]]).strip()
        s1 = mod.format_block([ops[i + 1]]).strip()
        s2 = mod.format_block([ops[i + 2]]).strip()
        if (
            "(try_for_range, :l44, scn_castle_2_exterior, scn_jacobhinds_messy_scenes_end)" in s0
            and "(party_set_slot, :l20, 18, :l44)" in s1
            and "(try_end)" in s2
        ):
            ops[i : i + 3] = [
                st("store_random_in_range", ":l44", "scn_castle_2_exterior", "scn_jacobhinds_messy_scenes_end"),
                st("party_set_slot", ":l20", 18, ":l44"),
            ]
            gs_changes += 1
            break
    if gs_changes:
        set_ops("game_start", ops)
        log.append(f"scripts.txt: patched game_start ({gs_changes} fixes: 8 safe Native prison pools, town merchant :l19->:l20, random generic town walls)")
    else:
        log.append("scripts.txt: game_start Phase 6 fixes already applied")

    # 7g. script_game_get_party_speed_multiplier — guard $campaign_speed <= 0 fallback to 6
    ops = list(smap["game_get_party_speed_multiplier"][2])
    if not any("le, $campaign_speed, 0" in mod.format_block([x]) for x in ops):
        idx_mul = next(i for i, x in enumerate(ops) if "(val_mul, :l1, $campaign_speed)" in mod.format_block([x]))
        ops[idx_mul:idx_mul] = [
            st("try_begin"),
            st("le", "$campaign_speed", 0),
            st("assign", "$campaign_speed", 6),
            st("try_end"),
        ]
        set_ops("game_get_party_speed_multiplier", ops)
        log.append("scripts.txt: added $campaign_speed <= 0 fallback guard in game_get_party_speed_multiplier")
    else:
        log.append("scripts.txt: game_get_party_speed_multiplier guard already present")

    # 7h. script_get_rumor_to_s61:76 — str_store_string -> str_store_troop_name
    ops = list(smap["get_rumor_to_s61"][2])
    if "(str_store_string, 6, :l11)" in mod.format_block([ops[76]]):
        ops[76] = st("str_store_troop_name", 6, ":l11")
        set_ops("get_rumor_to_s61", ops)
        log.append("scripts.txt: fixed get_rumor_to_s61:76 gibberish rumor (str_store_string -> str_store_troop_name)")
    else:
        log.append("scripts.txt: get_rumor_to_s61 already fixed")

    # 7i. script_give_center_to_faction_aux:31 — troop_slot_eq :l2 -> :l5
    ops = list(smap["give_center_to_faction_aux"][2])
    if "(this_or_next|troop_slot_eq, :l2, 60, :l0)" in mod.format_block([ops[31]]):
        ops[31] = st("this_or_next|troop_slot_eq", ":l5", 60, ":l0")
        set_ops("give_center_to_faction_aux", ops)
        log.append("scripts.txt: fixed give_center_to_faction_aux:31 invalid troop ID (:l2 faction -> :l5 lord)")
    else:
        log.append("scripts.txt: give_center_to_faction_aux already fixed")

    # 7j. script_setup_random_scene — don't swallow forests into steppe on big/small battles + enable plain_3
    ops = list(smap["setup_random_scene"][2])
    srs_changed = False
    if "(store_random_in_range, :l0, 0, 2)" in mod.format_block([ops[0]]):
        ops[0] = st("store_random_in_range", ":l0", 0, 3)
        srs_changed = True
    # Guard both (ge, :l3, 100) and (le, :l3, 50) blocks with open-terrain check (:l1 in 2,3,4,5)
    # Check if already guarded
    if not any("this_or_next|eq, :l1, 2" in mod.format_block([x]) for x in ops[:35]):
        open_terrain_guard = [
            st("this_or_next|eq", ":l1", 2),
            st("this_or_next|eq", ":l1", 3),
            st("this_or_next|eq", ":l1", 4),
            st("eq", ":l1", 5),
        ]
        # Insert after (le, :l3, 50) first (higher index), then after (ge, :l3, 100)
        idx_le50 = next(i for i, x in enumerate(ops) if "(le, :l3, 50)" in mod.format_block([x]))
        idx_ge100 = next(i for i, x in enumerate(ops) if "(ge, :l3, 100)" in mod.format_block([x]))
        ops[idx_le50 + 1 : idx_le50 + 1] = open_terrain_guard
        ops[idx_ge100 + 1 : idx_ge100 + 1] = open_terrain_guard
        srs_changed = True
    if srs_changed:
        set_ops("setup_random_scene", ops)
        log.append("scripts.txt: fixed setup_random_scene (forest battles no longer fall back to steppe; plain_3 enabled)")
    else:
        log.append("scripts.txt: setup_random_scene already fixed")

    # 7k. Global logic scanner fixes in scripts.txt
    # select_battle_tactic_aux:29 remove this_or_next|
    ops = list(smap["select_battle_tactic_aux"][2])
    if "(this_or_next|neq, :l9, fac_kingdom_3)" in mod.format_block([ops[29]]):
        ops[29] = wb.Statement(ops[29].raw_op & ~THIS_OR_NEXT, list(ops[29].args))
        set_ops("select_battle_tactic_aux", ops)
        log.append("scripts.txt: fixed select_battle_tactic_aux:29 tautology (Gathan/Qara-Shajan horse-archer AI)")

    # set_class_speed:13,14,19,20 remove this_or_next|
    ops = list(smap["set_class_speed"][2])
    scs_cnt = 0
    for idx in (13, 14, 19, 20):
        if ops[idx].raw_op & THIS_OR_NEXT:
            ops[idx] = wb.Statement(ops[idx].raw_op & ~THIS_OR_NEXT, list(ops[idx].args))
            scs_cnt += 1
    if scs_cnt:
        set_ops("set_class_speed", ops)
        log.append(f"scripts.txt: fixed set_class_speed tautologies ({scs_cnt} ops; charging units no longer speed-capped)")

    # child_hair_init:28 remove this_or_next|
    ops = list(smap["child_hair_init"][2])
    if "(this_or_next|neq, :l3, 3)" in mod.format_block([ops[28]]):
        ops[28] = wb.Statement(ops[28].raw_op & ~THIS_OR_NEXT, list(ops[28].args))
        set_ops("child_hair_init", ops)
        log.append("scripts.txt: fixed child_hair_init:28 tautology")

    # calculate_center_assailability_score & _dk2 missing this_or_next|
    for sname, indices in [
        ("calculate_center_assailability_score", (283, 287, 288, 306, 310, 311)),
        ("calculate_center_assailability_score_dk2", (263, 267, 268, 286, 290, 291)),
    ]:
        ops = list(smap[sname][2])
        cnt = 0
        for idx in indices:
            if not (ops[idx].raw_op & THIS_OR_NEXT):
                ops[idx] = wb.Statement(ops[idx].raw_op | THIS_OR_NEXT, list(ops[idx].args))
                cnt += 1
        if cnt:
            set_ops(sname, ops)
            log.append(f"scripts.txt: added {cnt} missing this_or_next| flags in {sname}")

    # script_dplmc_store_is_female_troop_1_troop_2: fix reg0 typo -> :l2 / :l3 + handle skins 3 (fallback_woman) & 4 (shastavi_woman)
    ops = list(smap["dplmc_store_is_female_troop_1_troop_2"][2])
    if any("(eq, reg0, 3)" in mod.format_block([x]) for x in ops):
        new_fem_ops = [
            st("store_script_param_1", ":l0"),
            st("store_script_param_2", ":l1"),
            st("troop_get_type", ":l2", ":l0"),
            st("troop_get_type", ":l3", ":l1"),
            st("try_begin"),
            st("this_or_next|eq", ":l2", 0),
            st("eq", ":l2", 2),
            st("assign", ":l2", 0),
            st("else_try"),
            st("this_or_next|eq", ":l2", 3),
            st("eq", ":l2", 4),
            st("assign", ":l2", 1),
            st("try_end"),
            st("try_begin"),
            st("this_or_next|eq", ":l3", 0),
            st("eq", ":l3", 2),
            st("assign", ":l3", 0),
            st("else_try"),
            st("this_or_next|eq", ":l3", 3),
            st("eq", ":l3", 4),
            st("assign", ":l3", 1),
            st("try_end"),
            st("assign", "reg0", ":l2"),
            st("assign", "reg1", ":l3"),
        ]
        set_ops("dplmc_store_is_female_troop_1_troop_2", new_fem_ops)
        log.append("scripts.txt: fixed dplmc_store_is_female_troop_1_troop_2 reg0 typo (fallback_woman/shastavi_woman now normalize to 1)")
    else:
        log.append("scripts.txt: dplmc_store_is_female_troop_1_troop_2 already fixed")

    # script_dplmc_store_troop_is_female_reg: normalize non-male skins (3/4) to 1
    ops = list(smap["dplmc_store_troop_is_female_reg"][2])
    if len(ops) == 32 and "(try_end)" in mod.format_block([ops[8]]):
        ops[8:8] = [st("else_try"), st("assign", ":l2", 1)]
        set_ops("dplmc_store_troop_is_female_reg", ops)
        log.append("scripts.txt: normalized fallback_woman/shastavi_woman -> 1 in dplmc_store_troop_is_female_reg")

    # script_npc_decision_checklist_marry_female_pc: fix swapped faction_get_slot(:l16, 11, $g_talk_troop_faction)
    ops = list(smap["npc_decision_checklist_marry_female_pc"][2])
    marry_fixed = 0
    new_marry_ops: list[wb.Statement] = []
    for i, x in enumerate(ops):
        if "(faction_get_slot, :l16, 11, $g_talk_troop_faction)" in mod.format_block([x]):
            new_marry_ops.append(st("faction_get_slot", ":l16", "$g_talk_troop_faction", 11))
            # If next op is NOT str_store_troop_name 4, :l16, add it so {s4} is populated for the refusal string
            if i + 1 < len(ops) and "str_store_troop_name, 4, :l16" not in mod.format_block([ops[i + 1]]):
                new_marry_ops.append(st("str_store_troop_name", 4, ":l16"))
            marry_fixed += 1
        else:
            new_marry_ops.append(x)
    if marry_fixed:
        set_ops("npc_decision_checklist_marry_female_pc", new_marry_ops)
        log.append(f"scripts.txt: fixed {marry_fixed} swapped faction_get_slot calls in npc_decision_checklist_marry_female_pc")

    # script_cf_object_set_damage: fix off-by-one loop ($g_flammable_object_slot+1 -> $g_flammable_object_slot) & (gt :l3, 0 -> ge :l3, 0) so ship slot #0 takes hull damage
    ops = list(smap["cf_object_set_damage"][2])
    osd_changed = False
    if "(store_add, :l4, $g_flammable_object_slot, 1)" in mod.format_block([ops[5]]):
        ops[5] = st("assign", ":l4", "$g_flammable_object_slot")
        osd_changed = True
    if "(gt, :l3, 0)" in mod.format_block([ops[12]]):
        ops[12] = st("ge", ":l3", 0)
        osd_changed = True
    if osd_changed:
        set_ops("cf_object_set_damage", ops)
        log.append("scripts.txt: fixed cf_object_set_damage off-by-one (ship slot #0 now takes hull damage)")
    else:
        log.append("scripts.txt: cf_object_set_damage already fixed")

    # script_multiplayer_find_spawn_point:14 add missing this_or_next| (Deathmatch OR Duel)
    ops = list(smap["multiplayer_find_spawn_point"][2])
    if "(eq, $g_multiplayer_game_type, 0)" in mod.format_block([ops[14]]) and not (ops[14].raw_op & THIS_OR_NEXT):
        ops[14] = wb.Statement(ops[14].raw_op | THIS_OR_NEXT, list(ops[14].args))
        set_ops("multiplayer_find_spawn_point", ops)
        log.append("scripts.txt: fixed multiplayer_find_spawn_point:14 missing this_or_next|")

    if dirty:
        mod.write_scripts(scripts)
    return log


# ---------------------------------------------------------------------------
# 8. simple_triggers.txt: #86 prosperity call, #87 guard, #90 Ishtar shrines, #152 10 days
# ---------------------------------------------------------------------------
def patch_simple_triggers(mod: wb.WarbandModule) -> list[str]:
    sts = mod.parse_simple_triggers()
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # st#86: replace duplicate party_set_slot(:l0, script_change_center_prosperity, :l1) with call_script
    iv, ops = sts[86]
    ops = list(ops)
    if len(ops) >= 9 and "party_set_slot, :l0, script_change_center_prosperity" in mod.format_block([ops[7]]):
        ops[7:9] = [st("call_script", "script_change_center_prosperity", ":l0", ":l1")]
        sts[86] = (iv, ops)
        dirty = True
        log.append("simple_triggers.txt: fixed st#86 broken prosperity call (party_set_slot -> call_script)")
    else:
        log.append("simple_triggers.txt: st#86 already fixed")

    # st#87: guard :l5 > 0 before calling cf_population_add_party_template
    iv, ops = sts[87]
    ops = list(ops)
    if not any("(gt, :l5, 0)" in mod.format_block([x]) for x in ops):
        idx_call = next(i for i, x in enumerate(ops) if "script_cf_population_add_party_template" in mod.format_block([x]))
        ops.insert(idx_call, st("gt", ":l5", 0))
        sts[87] = (iv, ops)
        dirty = True
        log.append("simple_triggers.txt: guarded st#87 against empty faction reinforcement template (:l5 > 0)")
    else:
        log.append("simple_triggers.txt: st#87 already guarded")

    # st#90: Ishtari shrine missing this_or_next| + include fac_kingdom_4
    iv, ops = sts[90]
    ops = list(ops)
    if "(eq, :l1, fac_kingdom_4a)" in mod.format_block([ops[3]]) and not (ops[3].raw_op & THIS_OR_NEXT):
        ops[3:7] = [
            st("this_or_next|eq", ":l1", "fac_kingdom_4"),
            st("this_or_next|eq", ":l1", "fac_kingdom_4a"),
            st("this_or_next|eq", ":l1", "fac_kingdom_4b"),
            st("this_or_next|eq", ":l1", "fac_kingdom_4c"),
            st("eq", ":l1", "fac_kingdom_11"),
        ]
        sts[90] = (iv, ops)
        dirty = True
        log.append("simple_triggers.txt: fixed st#90 Ishtari shrine missing this_or_next| (+ fac_kingdom_4)")
    else:
        log.append("simple_triggers.txt: st#90 already fixed")

    # st#152: Shastavi Gathan quest timeout 168h (7d) -> 240h (10d) to match letter text
    iv, ops = sts[152]
    ops = list(ops)
    if "(store_add, :l3, $shastavi_gathan_quest_time, 168)" in mod.format_block([ops[35]]):
        ops[35] = st("store_add", ":l3", "$shastavi_gathan_quest_time", 240)
        sts[152] = (iv, ops)
        dirty = True
        log.append("simple_triggers.txt: fixed st#152 Shastavi Gathan quest timeout (168h -> 240h / 10 days)")
    else:
        log.append("simple_triggers.txt: st#152 already fixed")

    if dirty:
        mod.write_simple_triggers(sts)
    return log


# ---------------------------------------------------------------------------
# 9. menus.txt: banditry/mercenaries/UI, castle_taken 4x div-by-0, husband softlock,
#    regiment free exploit, town veterans/tavern/arena, choose_skill, Shastavi stories
# ---------------------------------------------------------------------------
def patch_menus(mod: wb.WarbandModule) -> list[str]:
    menus = mod.parse_menus()
    mmap = {m["id"]: m for m in menus}
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    def opt(mid: str, oid: str, nth: int = 0) -> dict:
        matches = [o for o in mmap[mid]["options"] if o["id"] == oid]
        return matches[nth]

    # 9a. Mercenaries serving a kingdom don't gain banditry in wartime
    banditry_sites = [
        ("menu_simple_encounter", "mno_encounter_attack", "conseqs"),
        ("menu_order_attack_begin", "mno_order_attack_begin", "conseqs"),
        ("menu_village_loot_no_resist", "mno_village_loot", "conseqs"),
    ]
    bm_cnt = 0
    for mid, oid, key in banditry_sites:
        o = opt(mid, oid)
        blk = o[key]
        for i, x in enumerate(blk):
            if "(eq, $player_has_homage, 0)" in mod.format_block([x]):
                if i + 1 < len(blk) and "script_cf_change_player_banditry" in mod.format_block([blk[i + 1]]):
                    blk.insert(i + 1, st("eq", "$players_kingdom", 0))
                    bm_cnt += 1
                    dirty = True
                    break
    # Also menu_battle_debrief:ops
    bd_ops = mmap["menu_battle_debrief"]["ops"]
    for i, x in enumerate(bd_ops):
        if "(eq, $player_has_homage, 0)" in mod.format_block([x]):
            if i + 1 < len(bd_ops) and "script_cf_change_player_banditry" in mod.format_block([bd_ops[i + 1]]):
                bd_ops.insert(i + 1, st("eq", "$players_kingdom", 0))
                bm_cnt += 1
                dirty = True
                break
    if bm_cnt:
        log.append(f"menus.txt: exempted hired mercenaries ($players_kingdom > 0) from Banditry across {bm_cnt} menus")
    else:
        log.append("menus.txt: mercenary Banditry exemption already applied")

    # 9b. menu_village:mno_recruit_bandits — don't require positive village/faction relation!
    o = opt("menu_village", "mno_recruit_bandits")
    if any("script_cf_village_recruit_volunteers_cond" in mod.format_block([x]) for x in o["conds"]):
        o["conds"] = [
            st("ge", "$player_banditry", 20),
            st("party_get_slot", ":l0", "$current_town", 93),
            st("ge", ":l0", 1),
            st("neg|party_slot_eq", "$current_town", 35, 2),
            st("neg|party_slot_eq", "$current_town", 35, 1),
            st("neg|party_slot_ge", "$current_town", 39, 1),
            st("party_get_free_companions_capacity", ":l1", "p_main_party"),
            st("ge", ":l1", 1),
        ]
        dirty = True
        log.append("menus.txt: fixed menu_village:mno_recruit_bandits so hostile relations don't lock out bandit recruitment")
    else:
        log.append("menus.txt: menu_village:mno_recruit_bandits already fixed")

    # 9c. menu_recruit_bandits — cap count to min(25, free_capacity)
    rb_ops = mmap["menu_recruit_bandits"]["ops"]
    if not any("party_get_free_companions_capacity" in mod.format_block([x]) for x in rb_ops):
        idx_reg3 = next(i for i, x in enumerate(rb_ops) if "(assign, reg3, :l2)" in mod.format_block([x]))
        rb_ops[idx_reg3:idx_reg3] = [
            st("party_get_free_companions_capacity", ":l5", "p_main_party"),
            st("val_clamp", ":l2", 1, 26),
            st("val_min", ":l2", ":l5"),
            st("val_max", ":l2", 1),
        ]
        dirty = True
        log.append("menus.txt: capped menu_recruit_bandits to min(25, free party capacity)")
    else:
        log.append("menus.txt: menu_recruit_bandits already capped")

    # 9d. menu_character_report — set reg13 = $player_banditry & initialize reg63 (is_female)
    cr_ops = mmap["menu_character_report"]["ops"]
    if not any("(assign, reg13, $player_banditry)" in mod.format_block([x]) for x in cr_ops):
        idx_hon = next(i for i, x in enumerate(cr_ops) if "(assign, reg3, $player_honor)" in mod.format_block([x]))
        cr_ops[idx_hon:idx_hon] = [
            st("assign", "reg13", "$player_banditry"),
            st("call_script", "script_dplmc_store_troop_is_female_reg", "trp_player", 63),
        ]
        dirty = True
        log.append("menus.txt: menu_character_report now displays Banditry score (reg13) & initializes gender reg63")
    else:
        log.append("menus.txt: menu_character_report already patched")

    # 9e. menu_castle_taken — fix 4x division-by-zero in spoils/exterminate options
    ct_fixed = 0
    for oid in (
        "mno_dplmc_spoils_yourself",
        "mno_dplmc_spoils_accompanying_vassals",
        "mno_dplmc_spoils_all_vassals",
        "mno_exterminate_populace",
    ):
        o = opt("menu_castle_taken", oid)
        blk = o["conseqs"]
        # Find the loop: try_for_range :loop, p_town_1, p_village_1 -> party_get_slot :fac, $g_encountered_party, 61 -> eq :fac, fac_kingdom_8 ... store_div :out, 100/500, :min_dist
        for i in range(len(blk) - 7):
            s_for = mod.format_block([blk[i]]).strip()
            s_get = mod.format_block([blk[i + 1]]).strip()
            s_eq = mod.format_block([blk[i + 2]]).strip()
            if (
                "try_for_range," in s_for
                and "p_town_1, p_village_1" in s_for
                and "party_get_slot," in s_get
                and "$g_encountered_party, 61" in s_get
                and "fac_kingdom_8" in s_eq
            ):
                loop_var = blk[i].args[0]
                fac_var = blk[i + 1].args[0]
                # Predecessor blk[i - 1] is (assign, :min_dist, 0 or 100)
                min_var = blk[i - 1].args[0]
                # Fix init to 100 (instead of 0)
                blk[i - 1] = wb.Statement(blk[i - 1].raw_op, [min_var, 100])
                # Fix party_get_slot to read loop_var instead of $g_encountered_party
                blk[i + 1] = wb.Statement(blk[i + 1].raw_op, [fac_var, loop_var, 61])
                # Find store_div ..., 100/500, min_var right after try_end
                idx_div = next(
                    j for j in range(i + 3, min(len(blk), i + 12))
                    if "store_div," in mod.format_block([blk[j]]) and blk[j].args[2] == min_var
                )
                blk.insert(idx_div, wb.Statement(mod.op("val_max"), [min_var, 1]))
                ct_fixed += 1
                dirty = True
                break
    if ct_fixed:
        log.append(f"menus.txt: fixed division-by-zero & center lookup in {ct_fixed} menu_castle_taken sacking options")
    else:
        log.append("menus.txt: menu_castle_taken sacking options already fixed")

    # 9f. menu_requested_castle_granted_to_player_husband — add missing change_screen_return
    o = opt("menu_requested_castle_granted_to_player_husband", "mno_continue")
    if not any("change_screen_return" in mod.format_block([x]) for x in o["conseqs"]):
        o["conseqs"].append(st("change_screen_return"))
        dirty = True
        log.append("menus.txt: added missing change_screen_return to menu_requested_castle_granted_to_player_husband")
    else:
        log.append("menus.txt: menu_requested_castle_granted_to_player_husband already fixed")

    # 9g. menu_town: mno_recruit_veterans (missing this_or_next|), mno_town_tavern (240h + val_add :l2 + wrap 31), mno_town_arena (56/57)
    o = opt("menu_town", "mno_recruit_veterans")
    if not (o["conds"][0].raw_op & THIS_OR_NEXT):
        o["conds"][0] = wb.Statement(o["conds"][0].raw_op | THIS_OR_NEXT, list(o["conds"][0].args))
        o["conds"][1] = wb.Statement(o["conds"][1].raw_op | THIS_OR_NEXT, list(o["conds"][1].args))
        dirty = True
        log.append("menus.txt: fixed menu_town:mno_recruit_veterans missing this_or_next| (unlocks Ishtar Veterans)")
    else:
        log.append("menus.txt: menu_town:mno_recruit_veterans already fixed")

    o = opt("menu_town", "mno_town_tavern")
    tav_cnt = 0
    blk = o["conseqs"]
    for i, x in enumerate(blk):
        s = mod.format_block([x]).strip()
        if "(store_add, :l5, $shastavi_gathan_quest_time, 168)" in s:
            blk[i] = st("store_add", ":l5", "$shastavi_gathan_quest_time", 240)
            tav_cnt += 1
        elif "(store_sub, :l6, $shastavi_gathan_quest_time, 168)" in s:
            blk[i] = st("store_sub", ":l6", "$shastavi_gathan_quest_time", 240)
            tav_cnt += 1
        elif "(val_sub, :l18, 22)" in s:
            blk[i] = st("val_sub", ":l18", 31)
            tav_cnt += 1
    idx_pret = next((i for i, x in enumerate(blk) if "(set_visitor, :l2, trp_kingdom_3_pretender)" in mod.format_block([x])), None)
    if idx_pret is not None and "(val_add, :l2, 1)" not in mod.format_block([blk[idx_pret + 1]]):
        blk.insert(idx_pret + 1, st("val_add", ":l2", 1))
        tav_cnt += 1
    if tav_cnt:
        dirty = True
        log.append(f"menus.txt: patched menu_town:mno_town_tavern ({tav_cnt} fixes: 10d Shastavi window + :l2 increment + 31-town wrap)")
    else:
        log.append("menus.txt: menu_town:mno_town_tavern already patched")

    o = opt("menu_town", "mno_town_arena")
    blk = o["conseqs"]
    ar_cnt = 0
    for i, x in enumerate(blk):
        s = mod.format_block([x]).strip()
        if "(set_visitor, 43, trp_veteran_fighter)" in s:
            blk[i] = st("set_visitor", 56, "trp_veteran_fighter")
            ar_cnt += 1
        elif "(set_visitor, 44, trp_hired_blade)" in s:
            blk[i] = st("set_visitor", 57, "trp_hired_blade")
            ar_cnt += 1
    if ar_cnt:
        dirty = True
        log.append("menus.txt: fixed menu_town:mno_town_arena sparring viewer entries (43/44 -> 56/57)")
    else:
        log.append("menus.txt: menu_town:mno_town_arena already patched")

    # 9h. menu_recruit_regiment_menu (12) + menu_recruit_kasthind_mercenary_menu (4): missing this_or_next| on neg|troops_can_join
    reg_cnt = 0
    op_tcj = mod.op("troops_can_join")
    op_dis = mod.op("disable_menu_option")
    for mid in ("menu_recruit_regiment_menu", "menu_recruit_kasthind_mercenary_menu"):
        for o in mmap[mid]["options"]:
            c = o["conds"]
            for i in range(len(c) - 2):
                if (
                    (c[i].raw_op & 0x3FFFFFFF) == op_tcj
                    and (c[i].raw_op & NEG)
                    and not (c[i].raw_op & THIS_OR_NEXT)
                    and (c[i + 2].raw_op & 0x3FFFFFFF) == op_dis
                ):
                    c[i] = wb.Statement(c[i].raw_op | THIS_OR_NEXT, list(c[i].args))
                    reg_cnt += 1
                    dirty = True
    if reg_cnt:
        log.append(f"menus.txt: fixed {reg_cnt} free-regiment / capacity-overflow bugs (added this_or_next| before disable_menu_option)")
    else:
        log.append("menus.txt: regiment recruitment disable_menu_option checks already fixed")

    # 9i. menu_recruit_ishtar_veterans:mno_recruit_one — require troops_can_join 1
    o = opt("menu_recruit_ishtar_veterans", "mno_recruit_one")
    if not any("troops_can_join" in mod.format_block([x]) for x in o["conds"]):
        o["conds"].append(st("troops_can_join", 1))
        dirty = True
        log.append("menus.txt: added troops_can_join(1) check to menu_recruit_ishtar_veterans:mno_recruit_one")
    else:
        log.append("menus.txt: menu_recruit_ishtar_veterans already patched")

    # 9j. menu_rebellion_in_cur_town:mno_continue_rebel — $g_talk_troop -> town lord
    o = opt("menu_rebellion_in_cur_town", "mno_continue_rebel")
    blk = o["conseqs"]
    idx_gt = next((i for i, x in enumerate(blk) if "script_change_player_relation_with_troop, $g_talk_troop" in mod.format_block([x])), None)
    if idx_gt is not None:
        blk[idx_gt : idx_gt + 1] = [
            st("try_begin"),
            st("party_get_slot", ":l1", "$current_town", 7),
            st("ge", ":l1", 0),
            st("call_script", "script_change_player_relation_with_troop", ":l1", -30),
            st("try_end"),
        ]
        dirty = True
        log.append("menus.txt: fixed menu_rebellion_in_cur_town relation hit ($g_talk_troop -> town lord)")
    else:
        log.append("menus.txt: menu_rebellion_in_cur_town already patched")

    # 9k. menu_choose_skill:mno_begin_adventuring (Custom Character, OPT #2) — tautology + fallback genders 2/3
    o = opt("menu_choose_skill", "mno_begin_adventuring", nth=2)
    blk = o["conseqs"]
    cs_cnt = 0
    for i, x in enumerate(blk):
        s = mod.format_block([x]).strip()
        if "(this_or_next|neq, $character_gender, 2)" in s:
            blk[i] = wb.Statement(x.raw_op & ~THIS_OR_NEXT, list(x.args))
            cs_cnt += 1
    # Also support fallback_man (2) with male (0) and fallback_woman (3) with female (1) in background 5, 6, and answer_3==9
    if not any("eq, $character_gender, 2)" in mod.format_block([x]) for x in blk[:105]):
        # Scan backwards so inserts don't shift earlier indices
        for i in range(len(blk) - 1, 55, -1):
            s = mod.format_block([blk[i]]).strip()
            prev = mod.format_block([blk[i - 1]]).strip() if i > 0 else ""
            if "(eq, $character_gender, 0)" in s and "$background_type" in prev:
                blk[i : i + 1] = [
                    st("this_or_next|eq", "$character_gender", 0),
                    st("eq", "$character_gender", 2),
                ]
                cs_cnt += 1
            elif "(eq, $character_gender, 1)" in s and ("$background_type" in prev or "$background_answer_3, 9" in prev):
                blk[i : i + 1] = [
                    st("this_or_next|eq", "$character_gender", 1),
                    st("eq", "$character_gender", 3),
                ]
                cs_cnt += 1
    if cs_cnt:
        dirty = True
        log.append(f"menus.txt: fixed menu_choose_skill ({cs_cnt} fixes: gender tautology + fallback_man/woman backgrounds)")
    else:
        log.append("menus.txt: menu_choose_skill already patched")

    # 9l. Shastavi campaign menus: shastavi_4 good option ambition 2->0, story_part_2 s2/s3/reg2, story_part_3 s2/s3/:l3
    o = opt("menu_start_game_shastavi_4", "mno_shastavi_good")
    if "(val_add, $shastavi_ambition, 2)" in mod.format_block([o["conseqs"][0]]):
        o["conseqs"][0] = st("val_add", "$shastavi_ambition", 0)
        dirty = True
        log.append("menus.txt: fixed menu_start_game_shastavi_4:mno_shastavi_good ambition (+2 -> +0)")

    p2_ops = mmap["menu_shastavi_story_part_2"]["ops"]
    if not any("str_store_party_name, 2," in mod.format_block([x]) for x in p2_ops):
        p2_ops[2:2] = [
            st("try_begin"),
            st("is_between", "$g_encountered_party", "p_town_1", "p_village_1"),
            st("str_store_party_name", 2, "$g_encountered_party"),
            st("store_faction_of_party", ":l1", "$g_encountered_party"),
            st("else_try"),
            st("str_store_party_name", 2, "$current_town"),
            st("store_faction_of_party", ":l1", "$current_town"),
            st("try_end"),
            st("str_store_faction_name", 3, ":l1"),
            st("try_begin"),
            st("this_or_next|eq", ":l1", "fac_kingdom_1"),
            st("eq", ":l1", "fac_kingdom_2"),
            st("assign", "reg2", 1),
            st("else_try"),
            st("assign", "reg2", 0),
            st("try_end"),
        ]
        dirty = True
        log.append("menus.txt: fixed menu_shastavi_story_part_2 uninitialized {s2}/{s3}/{reg2}")

    p3_ops = mmap["menu_shastavi_story_part_3"]["ops"]
    if any("(str_store_troop_name, 3, $defeated_king)" in mod.format_block([x]) for x in p3_ops):
        mmap["menu_shastavi_story_part_3"]["ops"] = [
            st("set_background_mesh", "mesh_pic_shastavi_story_shah"),
            st("play_sound", "snd_sayazn_important_event"),
            st("assign", ":l0", 9999),
            st("assign", ":l3", -1),
            st("try_for_range", ":l1", "trp_npc1", "trp_heroes_end"),
            st("this_or_next|troop_slot_eq", ":l1", 2, 2),
            st("troop_slot_eq", ":l1", 2, 6),
            st("store_troop_faction", ":l2", ":l1"),
            st("eq", ":l2", "fac_player_supporters_faction"),
            st("call_script", "script_troop_get_player_relation", ":l1"),
            st("lt", "reg0", ":l0"),
            st("assign", ":l0", "reg0"),
            st("assign", ":l3", ":l1"),
            st("try_end"),
            st("try_begin"),
            st("ge", ":l3", 0),
            st("str_store_troop_name", 3, ":l3"),
            st("call_script", "script_dplmc_store_troop_is_female", ":l3"),
            st("assign", "reg3", "reg0"),
            st("else_try"),
            st("str_store_troop_name", 3, "trp_knight_7_1"),
            st("assign", "reg3", 0),
            st("try_end"),
            st("try_begin"),
            st("ge", "$defeated_king", 0),
            st("store_troop_faction", ":l4", "$defeated_king"),
            st("str_store_faction_name", 2, ":l4"),
            st("else_try"),
            st("str_store_faction_name", 2, "fac_kingdom_1"),
            st("try_end"),
        ]
        dirty = True
        log.append("menus.txt: fixed menu_shastavi_story_part_3 (initialized :l3, fixed s3 overwrite -> s2 faction name)")

    if dirty:
        mod.write_menus(menus)
    return log


# ---------------------------------------------------------------------------
# 10. conversation.txt: arena melee ceiling fix (#3440), pretender & monarch
#     string offsets (#1242,1247-1249,1891-1892), ishtar_settlers (#3622),
#     guild master dead bounty party (#3191)
# ---------------------------------------------------------------------------
def patch_dialogs(mod: wb.WarbandModule) -> list[str]:
    dlgs = mod.parse_dialogs()
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # 10a. dlg#3440: arena_master_melee_talk -> mst_arena_melee_fight + :l0 + practice gear
    d = dlgs[3440]
    assert d["id"] == "dlga_arena_master_melee_talk:close_window"
    if any("scn_jacobhinds_arena_fight" in mod.format_block([x]) for x in d["conseqs"]):
        d["conseqs"] = [
            st("assign", "$last_training_fight_town", "$current_town"),
            st("store_current_hours", "$training_fight_time"),
            st("assign", "$g_mt_mode", 1),
            st("party_get_slot", ":l0", "$current_town", 16),
            st("modify_visitors_at_site", ":l0"),
            st("reset_visitors"),
            st("store_random_in_range", "$g_player_entry_point", 32, 40),
            st("set_visitor", "$g_player_entry_point", "trp_player"),
            # Equip arena melee fighters on entries 32..39 with tunics & practice weapons
            st("try_for_range", ":l1", 32, 40),
            st("mission_tpl_entry_clear_override_items", "mst_arena_melee_fight", ":l1"),
            st("store_mod", ":l2", ":l1", 4),
            st("try_begin"),
            st("eq", ":l2", 0),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_arena_tunic_red"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_practice_sword"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_practice_shield"),
            st("else_try"),
            st("eq", ":l2", 1),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_arena_tunic_blue"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_heavy_practice_sword"),
            st("else_try"),
            st("eq", ":l2", 2),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_arena_tunic_green"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_practice_staff"),
            st("else_try"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_arena_tunic_white"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_practice_axe"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", ":l1", "itm_practice_shield"),
            st("try_end"),
            st("try_end"),
            # Give player's chosen spawn entry a distinct yellow tunic + sword & shield
            st("mission_tpl_entry_clear_override_items", "mst_arena_melee_fight", "$g_player_entry_point"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", "$g_player_entry_point", "itm_arena_tunic_yellow"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", "$g_player_entry_point", "itm_practice_sword"),
            st("mission_tpl_entry_add_override_item", "mst_arena_melee_fight", "$g_player_entry_point", "itm_practice_shield"),
            st("set_jump_mission", "mst_arena_melee_fight"),
            st("set_jump_entry", "$g_player_entry_point"),
            st("jump_to_scene", ":l0"),
        ]
        dirty = True
        log.append("conversation.txt: fixed dlg#3440 arena melee fight (mst_arena_melee_fight + real arena scene + 32..39 spawn + practice weapons)")
    else:
        log.append("conversation.txt: dlg#3440 already patched")

    # 10b. Pretender story string offsets (dlg#1242, 1247, 1248, 1249): use $g_talk_troop - trp_kingdom_1_pretender
    pret_specs = [
        (1242, "conds", "str_swadian_rebellion_pretender_intro"),
        (1247, "conseqs", "str_swadian_rebellion_pretender_story_1"),
        (1248, "conseqs", "str_swadian_rebellion_pretender_story_2"),
        (1249, "conseqs", "str_swadian_rebellion_pretender_story_3"),
    ]
    pret_fixed = 0
    for idx, key, base_str in pret_specs:
        blk = dlgs[idx][key]
        if any("(val_sub, :l0, fac_kingdom_1)" in mod.format_block([x]) for x in blk):
            # Replace troop_get_slot :l0, $g_talk_troop, 14 + val_sub :l0, fac_kingdom_1 -> store_sub :l0, $g_talk_troop, trp_kingdom_1_pretender
            i_get = next(i for i, x in enumerate(blk) if "(troop_get_slot, :l0, $g_talk_troop, 14)" in mod.format_block([x]))
            assert "(val_sub, :l0, fac_kingdom_1)" in mod.format_block([blk[i_get + 1]])
            blk[i_get : i_get + 2] = [st("store_sub", ":l0", "$g_talk_troop", "trp_kingdom_1_pretender")]
            pret_fixed += 1
            dirty = True
    if pret_fixed:
        log.append(f"conversation.txt: fixed pretender story string offset in {pret_fixed} dialogs (Pittash/Jutam/Hammarand)")
    else:
        log.append("conversation.txt: pretender story offsets already fixed")

    # 10c. Monarch pretender response string offsets (dlg#1891, 1892): map fac_kingdom_1..6 -> 0..5
    mon_fixed = 0
    for idx, base_str in [
        (1891, "str_swadian_rebellion_monarch_response_1"),
        (1892, "str_swadian_rebellion_monarch_response_2"),
    ]:
        blk = dlgs[idx]["conseqs"]
        if "(store_sub, :l0, $g_talk_troop_faction, fac_kingdom_1)" in mod.format_block([blk[0]]):
            dlgs[idx]["conseqs"] = [
                st("assign", ":l0", 0),
                st("try_begin"),
                st("eq", "$g_talk_troop_faction", "fac_kingdom_1"),
                st("assign", ":l0", 0),
                st("else_try"),
                st("eq", "$g_talk_troop_faction", "fac_kingdom_2"),
                st("assign", ":l0", 1),
                st("else_try"),
                st("eq", "$g_talk_troop_faction", "fac_kingdom_3"),
                st("assign", ":l0", 2),
                st("else_try"),
                st("eq", "$g_talk_troop_faction", "fac_kingdom_4"),
                st("assign", ":l0", 3),
                st("else_try"),
                st("eq", "$g_talk_troop_faction", "fac_kingdom_5"),
                st("assign", ":l0", 4),
                st("else_try"),
                st("eq", "$g_talk_troop_faction", "fac_kingdom_6"),
                st("assign", ":l0", 5),
                st("try_end"),
                st("val_add", ":l0", base_str),
                st("str_store_string", 48, ":l0"),
            ]
            mon_fixed += 1
            dirty = True
    if mon_fixed:
        log.append(f"conversation.txt: fixed monarch pretender response string offset in {mon_fixed} dialogs")
    else:
        log.append("conversation.txt: monarch pretender response offsets already fixed")

    # 10d. dlg#3622: ishtar_settlers.2 missing this_or_next|
    d = dlgs[3622]
    assert d["id"] == "dlga_start:ishtar_settlers.2"
    if not (d["conds"][3].raw_op & THIS_OR_NEXT):
        d["conds"][3] = wb.Statement(d["conds"][3].raw_op | THIS_OR_NEXT, list(d["conds"][3].args))
        dirty = True
        log.append("conversation.txt: fixed dlg#3622 missing this_or_next| on pt_sea_raiders")
    else:
        log.append("conversation.txt: dlg#3622 already fixed")

    # 10e. dlg#3191: guard str_store_party_name 7, $g_bandit_party_for_bounty against dead party ("Tools" bug)
    d = dlgs[3191]
    assert d["id"] == "dlga_merchant_quest_requested:merchant_quest_brief.1"
    blk = d["conseqs"]
    if not any("party_is_active, $g_bandit_party_for_bounty" in mod.format_block([x]) for x in blk):
        idx_s7 = next(i for i, x in enumerate(blk) if "(str_store_party_name, 7, $g_bandit_party_for_bounty)" in mod.format_block([x]))
        blk[idx_s7 : idx_s7 + 1] = [
            st("try_begin"),
            st("gt", "$g_bandit_party_for_bounty", 0),
            st("party_is_active", "$g_bandit_party_for_bounty"),
            st("str_store_party_name", 7, "$g_bandit_party_for_bounty"),
            st("else_try"),
            st("str_store_string", 7, "str_bandits"),
            st("try_end"),
        ]
        dirty = True
        log.append("conversation.txt: guarded dlg#3191 bounty party name against dead party (prevents stale 'Tools')")
    else:
        log.append("conversation.txt: dlg#3191 already guarded")

    if dirty:
        mod.write_dialogs(dlgs)
    return log


# ---------------------------------------------------------------------------
# 11. mission_templates.txt: arena return entries, tournament forfeit script,
#     castle_visit universal prison guard key drop
# ---------------------------------------------------------------------------
def patch_mission_templates(mod: wb.WarbandModule) -> list[str]:
    mts = mod.parse_mission_templates()
    mtmap = {m["id"]: m for m in mts}
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # 11a. mst_arena_melee_fight T09: sparring visitors 35/36 -> 56/57
    t9_q = mtmap["mst_arena_melee_fight"]["triggers"][9][4]
    ar9 = 0
    for i, x in enumerate(t9_q):
        s = mod.format_block([x]).strip()
        if "(set_visitor, 35, trp_veteran_fighter)" in s:
            t9_q[i] = st("set_visitor", 56, "trp_veteran_fighter")
            ar9 += 1
        elif "(set_visitor, 36, trp_hired_blade)" in s:
            t9_q[i] = st("set_visitor", 57, "trp_hired_blade")
            ar9 += 1
    if ar9:
        dirty = True
        log.append("mission_templates.txt: fixed mst_arena_melee_fight T09 return sparring entries (35/36 -> 56/57)")

    # 11b. mst_jacobhinds_tournament T03: call script_jacobhinds_end_tournament_fight(0) on forfeit
    t3_q = mtmap["mst_jacobhinds_tournament"]["triggers"][3][4]
    if not any("script_jacobhinds_end_tournament_fight" in mod.format_block([x]) for x in t3_q):
        idx_fin = next(i for i, x in enumerate(t3_q) if "(finish_mission, 0)" in mod.format_block([x]))
        t3_q.insert(idx_fin, st("call_script", "script_jacobhinds_end_tournament_fight", 0))
        dirty = True
        log.append("mission_templates.txt: added missing script_jacobhinds_end_tournament_fight(0) on tournament forfeit (T03)")

    # 11c. mst_jacobhinds_arena_melee_fight T03 & T06: end_tournament_fight -> jacobhinds_end_tournament_fight
    jam_cnt = 0
    for ti in (3, 6):
        q = mtmap["mst_jacobhinds_arena_melee_fight"]["triggers"][ti][4]
        for i, x in enumerate(q):
            s = mod.format_block([x]).strip()
            if "(call_script, script_end_tournament_fight, 0)" in s:
                q[i] = st("call_script", "script_jacobhinds_end_tournament_fight", 0)
                jam_cnt += 1
            elif "(call_script, script_end_tournament_fight, 1)" in s:
                q[i] = st("call_script", "script_jacobhinds_end_tournament_fight", 1)
                jam_cnt += 1
    if jam_cnt:
        dirty = True
        log.append(f"mission_templates.txt: updated {jam_cnt} script_end_tournament_fight calls in mst_jacobhinds_arena_melee_fight")

    # 11d. mst_castle_visit T01: accept ANY faction's prison guard (slot 51) for dungeon key drop
    cv_q = mtmap["mst_castle_visit"]["triggers"][1][4]
    if not any("faction_slot_eq" in mod.format_block([x]) for x in cv_q):
        idx_tb = next(i for i, x in enumerate(cv_q) if "(try_begin)" in mod.format_block([x]))
        cv_q[idx_tb + 1 : idx_tb + 1] = [
            st("store_faction_of_party", ":l4", "$current_town"),
            st("this_or_next|faction_slot_eq", ":l4", 51, ":l2"),
        ]
        dirty = True
        log.append("mission_templates.txt: mst_castle_visit T01 now recognizes all Sayazn factions' prison guards (slot 51)")

    # 11e. mst_ship_battle T0 & mst_quick_battle_sea T4 (-19.0): reset $g_flammable_object_slot = 0
    sea_reset = 0
    for mt_id, ti in (("mst_ship_battle", 0), ("mst_quick_battle_sea", 4)):
        q = mtmap[mt_id]["triggers"][ti][4]
        if not any("$g_flammable_object_slot" in mod.format_block([x]) for x in q):
            q.insert(0, st("assign", "$g_flammable_object_slot", 0))
            sea_reset += 1
            dirty = True
    if sea_reset:
        log.append(f"mission_templates.txt: reset $g_flammable_object_slot = 0 at mission start in {sea_reset} naval battle MTs")

    if dirty:
        mod.write_mission_templates(mts)
    elif not log:
        log.append("mission_templates.txt: Phase 6 fixes already applied")
    return log


# ---------------------------------------------------------------------------
# 11b. scene_props.txt: spr_sayazn_airship_new & spr_klabautermann_ship1
# ---------------------------------------------------------------------------
def _fmt_prop_trigger(interval: float, ops: list[wb.Statement]) -> str:
    toks = [str(len(ops))]
    for s in ops:
        toks.append(str(s.raw_op))
        toks.append(str(len(s.args)))
        toks.extend(str(a) for a in s.args)
    return f"{interval:.6f}  " + " ".join(toks) + " "


def patch_scene_props(mod: wb.WarbandModule) -> list[str]:
    p = mod.mod_dir / "scene_props.txt"
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    log: list[str] = []
    dirty = False

    def st(op_name: str, *args) -> wb.Statement:
        return mod.stmt(op_name, *args)

    # 1) spr_sayazn_airship_new T0 (-40.0): init :l2 = -1, fix duplicate fac_kingdom_10 -> 7/8/11, guard prop_instance_set_material
    air_idx = next(i for i, l in enumerate(lines) if l.startswith("spr_sayazn_airship_new "))
    air_ops = [
        st("store_trigger_param_1", ":l0"),
        st("set_position_delta", 1700, 110, 800),
        st("particle_system_add_new", "psys_sayazn_chimney_smoke"),
        st("set_position_delta", 1700, -110, 800),
        st("particle_system_add_new", "psys_sayazn_chimney_smoke"),
        st("scene_prop_get_slot", ":l1", ":l0", 20),
        st("assign", ":l2", -1),
        st("try_begin"),
        st("eq", ":l1", "fac_kingdom_1"),
        st("assign", ":l2", "qstr_std_banners_a"),
        st("else_try"),
        st("eq", ":l1", "fac_kingdom_2"),
        st("assign", ":l2", "qstr_std_banners_b"),
        st("else_try"),
        st("eq", ":l1", "fac_kingdom_3"),
        st("assign", ":l2", "qstr_std_banners_f"),
        st("else_try"),
        st("this_or_next|eq", ":l1", "fac_kingdom_4c"),
        st("this_or_next|eq", ":l1", "fac_kingdom_3b"),
        st("eq", ":l1", "fac_kingdom_3a"),
        st("assign", ":l2", "qstr_std_banners_d"),
        st("else_try"),
        st("this_or_next|eq", ":l1", "fac_kingdom_4"),
        st("this_or_next|eq", ":l1", "fac_kingdom_4a"),
        st("eq", ":l1", "fac_kingdom_4b"),
        st("assign", ":l2", "qstr_std_banners_c"),
        st("else_try"),
        st("eq", ":l1", "fac_kingdom_5"),
        st("assign", ":l2", "qstr_std_banners_e"),
        st("else_try"),
        st("eq", ":l1", "fac_kingdom_6"),
        st("assign", ":l2", "qstr_std_banners_g"),
        st("else_try"),
        st("eq", ":l1", "fac_kingdom_10"),
        st("assign", ":l2", "qstr_std_banners_h"),
        st("else_try"),
        st("this_or_next|eq", ":l1", "fac_kingdom_7"),
        st("this_or_next|eq", ":l1", "fac_kingdom_8"),
        st("eq", ":l1", "fac_kingdom_11"),
        st("assign", ":l2", "qstr_std_banners_i"),
        st("try_end"),
        st("try_begin"),
        st("neq", ":l2", -1),
        st("prop_instance_set_material", ":l0", 30, ":l2"),
        st("try_end"),
    ]
    air_line = _fmt_prop_trigger(-40.0, air_ops)
    if lines[air_idx + 1] != air_line:
        assert lines[air_idx + 1].startswith("-40.000000 ")
        lines[air_idx + 1] = air_line
        dirty = True
        log.append("scene_props.txt: fixed spr_sayazn_airship_new uninitialized material & duplicate fac_kingdom_10 branch")
    else:
        log.append("scene_props.txt: spr_sayazn_airship_new already fixed")

    # 2) spr_klabautermann_ship1 T1 (-42.0 hit) & T2 (-43.0 destroy): resolve prop instance ID -> ship slot index
    ship_idx = next(i for i, l in enumerate(lines) if l.startswith("spr_klabautermann_ship1 "))
    ship_t1_ops = [
        st("assign", ":l0", 2),
        st("store_trigger_param_1", ":l1"),
        st("store_trigger_param_2", ":l2"),
        st("assign", ":l3", -1),
        st("try_for_range", ":l4", 0, "$g_flammable_object_slot"),
        st("troop_slot_eq", "trp_object_instance_no", ":l4", ":l1"),
        st("assign", ":l3", ":l4"),
        st("try_end"),
        st("try_begin"),
        st("ge", ":l3", 0),
        st("troop_slot_ge", "trp_ship_colisions", ":l3", 0),
        st("val_div", ":l2", 2),
        st("try_end"),
        st("call_script", "script_cf_object_set_damage", ":l1", ":l2", ":l0"),
    ]
    ship_t2_ops = [
        st("store_trigger_param_1", ":l0"),
        st("assign", "reg0", ":l0"),
        st("display_message", "qstr_Ship_{reg0}__was_des"),
        st("assign", ":l1", -1),
        st("try_for_range", ":l2", 0, "$g_flammable_object_slot"),
        st("troop_slot_eq", "trp_object_instance_no", ":l2", ":l0"),
        st("assign", ":l1", ":l2"),
        st("try_end"),
        st("try_begin"),
        st("ge", ":l1", 0),
        st("troop_set_slot", "trp_object_durability", ":l1", 0),
        st("try_end"),
    ]
    ship_t1_line = _fmt_prop_trigger(-42.0, ship_t1_ops)
    ship_t2_line = _fmt_prop_trigger(-43.0, ship_t2_ops)
    ship_fixed = 0
    if lines[ship_idx + 2] != ship_t1_line:
        assert lines[ship_idx + 2].startswith("-42.000000 ")
        lines[ship_idx + 2] = ship_t1_line
        ship_fixed += 1
    if lines[ship_idx + 3] != ship_t2_line:
        assert lines[ship_idx + 3].startswith("-43.000000 ")
        lines[ship_idx + 3] = ship_t2_line
        ship_fixed += 1
    if ship_fixed:
        dirty = True
        log.append(f"scene_props.txt: fixed spr_klabautermann_ship1 instance-ID vs ship-slot mismatch ({ship_fixed} triggers)")
    else:
        log.append("scene_props.txt: spr_klabautermann_ship1 already fixed")

    if dirty:
        _ensure_crlf_preserve(p, "\n".join(lines) + "\n")
    return log


# ---------------------------------------------------------------------------
# 12. strings.txt, quick_strings.txt, info_pages.txt, Mod-Specific Key Bindings.txt
# ---------------------------------------------------------------------------
def patch_strings_and_docs(mod_dir: Path) -> list[str]:
    log: list[str] = []

    # 12a. strings.txt in-place text fixes (0 ID shifts!)
    sp = mod_dir / "strings.txt"
    slines = sp.read_text(encoding="utf-8").splitlines()
    str_replacements: dict[str, str] = {
        # Character report Banditry display + King/Queen ternary fix
        "str_renown_reg2_honour_rating_reg3s12_friends_s8_enemies_s6_s9":
            "Renown:_{reg2}.^Honour_rating:_{reg3}.{s12}^Banditry:_{reg13}.^Friends:_{s8}.^Enemies:_{s6}.^{s9}",
        "str_you_are_king_queen_of_s8_s9":
            "You_are_{reg63?Queen:King}_of_{s8}.^{s9}",
        # Kingdom adjectives aligned with fac_kingdom_1..11 (offsets 0..14)
        "str_kingdom_4_adjective": "Imazid",
        "str_kingdom_4a_adjective": "Zanjid",
        "str_kingdom_4b_adjective": "Ishtari",
        "str_kingdom_10_adjective": "Revolutionary",
        "str_kingdom_11_adjective": "Ishtari_Rebel",
        # Pretender stories & monarch responses (replace Native Rhodok/Sarranid/Nord leftovers)
        "str_rhodok_rebellion_pretender_story_1":
            "The_people_of_Gashajin_were_never_meant_to_bow_to_a_usurper_chieftain._The_Shahdom_of_Gasha_belongs_by_blood_and_tradition_to_the_High_Kings_who_raised_its_walls_from_the_ashes_of_the_old_wars._Our_ancestral_councils_in_Gasha,_Alaq,_and_Ilem_were_sworn_to_uphold_that_sacred_line,_until_Ortom_seized_power_by_force.",
        "str_rhodok_rebellion_pretender_story_2":
            "When_the_old_Shah_passed,_there_were_only_two_claimants_before_the_council_of_lords:_myself,_High_King_Pittash,_and_Chieftain_Ortom._While_the_nobles_deliberated,_Ortom_marched_armed_retainers_into_the_hall,_warning_that_a_Sayaznid_army_was_poised_to_strike_Gasha_--_and_threatening_to_abandon_them_to_slaughter_unless_they_named_him_Gashajinshah.",
        "str_rhodok_rebellion_pretender_story_3":
            "Well,_Ortom_held_back_the_Sayaznids,_and_for_that,_as_a_son_of_Gashajin,_I_give_him_his_due._When_I_reclaim_the_throne,_I_will_myself_place_the_laurel_of_victory_upon_his_brow._And_right_after_that,_I_will_have_his_head_removed_from_his_shoulders,_for_he_trampled_our_ancient_laws_to_wear_a_stolen_crown.",
        "str_rhodok_rebellion_monarch_response_1":
            "No_doubt_Pittash_told_you_that_I_defiled_some_hallowed_Gashajin_custom_by_forcing_the_council's_hand._Let_me_tell_you_something._Those_fat_nobles_make_grand_speeches_about_ancient_titles,_then_sell_the_throne_to_whichever_princeling_last_dined_in_their_palace_and_promised_to_forgive_their_debts.",
        "str_rhodok_rebellion_monarch_response_2":
            "The_only_tradition_that_concerns_Pittash_and_his_friends_is_their_tradition_of_growing_fat_behind_city_walls._Meanwhile,_my_men_march_through_dust_and_gunsmoke,_bleeding_to_keep_the_Sayaznids_and_Qara-Shajan_off_our_borders._When_Pittash_earns_his_scars_in_the_line_of_fire,_I'll_listen_to_his_claim.",
        "str_sarranid_rebellion_pretender_story_1":
            "I_was_born_far_from_the_grand_halls_of_Kasthind,_to_a_humble_merchant_household,_yet_there_is_no_shame_in_that_--_for_Kasthind_itself_was_built_by_seafarers_and_traders._The_late_First_Councillor_saw_my_mind_for_statecraft_and_trade,_brought_me_into_his_inner_court,_and_entrusted_me_with_the_treasury_and_the_fleets_of_the_Republic.",
        "str_sarranid_rebellion_pretender_story_2":
            "When_my_patron_died,_the_great_houses_of_Kasthind_backed_my_rule_as_Empress_Jutam_to_keep_peace_among_the_rival_guilds._They_insisted_I_share_command_with_a_veteran_admiral,_and_together_we_kept_the_ports_open_and_the_coin_flowing._For_a_brief_golden_season,_Kasthind_prospered_under_our_hand.",
        "str_sarranid_rebellion_pretender_story_3":
            "Alas,_my_admiral_fell_in_a_border_skirmish_against_raiders_from_the_steppe._Before_word_even_reached_my_palace,_the_scheming_Councillor_Gudan_bribed_the_city_garrison,_drove_me_from_the_council_chamber_at_bayonet_point,_and_declared_himself_head_of_the_Republic._So_be_it_--_I_shall_raise_an_army_and_reclaim_Kasthind.",
        "str_sarranid_rebellion_monarch_response_1":
            "The_Republic_of_Kasthind_is_governed_by_its_Council,_not_by_self-styled_empresses._I_served_loyally_while_the_old_coalition_held_the_votes_of_the_burghers,_for_stability_is_the_lifeblood_of_trade._Once_Jutam_tried_to_dissolve_the_elections_and_crown_herself_for_life,_the_Council_rightly_cast_her_out.",
        "str_sarranid_rebellion_monarch_response_2":
            "Understand_this:_Jutam_did_not_rise_through_honest_ballots_or_service_to_the_Republic._She_bewitched_an_aging_councillor_and_plotted_to_turn_our_free_ports_into_a_hereditary_throne._Now_she_wanders_foreign_taverns_calling_herself_Empress,_begging_sellswords_to_undo_the_will_of_Kasthind.",
        "str_nord_rebellion_monarch_response_1":
            "Hammarand?_That_bitter_exile?_Perhaps_you_have_heard_the_saying,_'A_man_who_despises_his_own_harbour_will_sink_any_ship_he_steers.'_He_looks_down_his_nose_at_every_soul_in_Kharisir_and_dreams_only_of_dragging_our_people_into_a_fool's_war_across_the_sea._If_Hammarand_ruled_Imaz_Ishtar,_our_captains_would_laugh_him_off_the_pier!",
        "str_nord_rebellion_monarch_response_2":
            "Our_exiled_elders_may_have_dreamed_of_old_Ishtari_glory,_but_it_is_not_arrogance_or_noble_pedigree_that_keeps_Imaz_Ishtar_alive._We_hold_these_ports_by_the_strength_of_our_spears_and_the_loyalty_of_our_people._Hammarand_can_preach_his_grand_ambitions_in_foreign_taverns_all_he_likes_--_he_will_never_sit_on_my_throne.",
        # Active companions npc5 (Zahira, Tsai Ke Shun / Gathan) & npc6 (Azir, Khun / Sayazn)
        "str_npc5_home_intro":
            "Bahadur,_we_are_nearing_Tsai_Ke_Shun,_a_great_trading_town_of_the_Gathan_borderlands._My_mother's_sister_went_here_to_marry_a_townsman_and_I_thought_to_seek_service_with_the_lord_here._That_is_when_I_ran_into_you.",
        "str_npc5_home_description":
            "Gathans_had_always_come_here,_to_trade_and_raid,_and_as_the_old_empires_frayed_we_began_to_settle._Just_like_the_Provincials,_Sayaznids,_Gashajini,_Ishtaris_and_Kasthindi,_our_clans_fought_and_bargained_for_every_pass._When_the_great_wars_swept_the_steppe_in_my_grandfather's_day,_we_rode_into_this_region_in_force_and_made_these_strongholds_our_own.",
        "str_npc5_home_recap":
            "I_was_born_in_the_highlands_on_the_other_side_of_the_mountains,_past_Hid-Sha_Re,_but_I_have_relatives_in_{s21}.",
        "str_npc5_turn_against":
            "{playername}_Bahadur!_I_took_your_salt,_and_was_well_rewarded_for_it!_However,_I_will_remind_you_of_an_old_truth_--_that_while_a_Gathani_may_be_an_ardent_follower,_and_a_devoted_friend,_they_will_never_be_your_slave...._Anyway,_today_I_come_against_you_with_my_sword_raised._But_I_hope_that_one_day_we_raise_a_glass_together,_to_a_friendship_renewed.",
        "str_npc6_home_description":
            "Here_in_the_valley_of_Khun,_our_dialect_and_customs_are_closer_than_anywhere_else_in_Kharisir_to_those_of_the_Old_Kingdom_of_Sayazn._We_grow_tea,_olives_and_grain,_and_we_still_keep_the_old_ways_--_we_keep_our_pledges_and_pay_our_debts.",
        "str_npc6_home_description_2":
            "We_folk_of_Khun_also_never_forget_an_insult,_and_avenge_any_wrong_done_unto_us._Old-fashioned_Sayaznid_honour,_I_dare_say,_has_brought_me_to_my_current_fallen_state._Our_lord_bows_to_the_Shah_in_Khalahar,_but_as_far_as_we_are_concerned_the_court_has_lost_its_way,_and_we_are_the_Old_Kingdom's_true_heirs.",
        "str_npc6_kingsupport_2":
            "I_would._I_would_tell_anyone_who_listens_of_your_deeds_on_behalf_of_the_weak_and_helpless,_of_your_ability_to_lead_men_against_great_odds_and_triumph,_and_tell_them_that_if_you_were_to_become_{reg63?Queen:King},_there_would_be_one_law_and_one_peace_--_from_the_Gashajin_plains_to_the_Provincial_frontier,_from_the_Gathan_highlands_to_the_Ishtari_shore.",
        # Custom battle Native leftovers
        "str_custom_battle_1":
            "{!}A_Sayaznid_captain_is_travelling_with_his_household_cavalry_when_he_spots_a_group_of_raiders_preparing_to_attack_a_small_hamlet._Shouting_out_his_warcry,_he_spurs_his_horse_forward,_and_leads_his_loyal_men_to_a_fierce_battle.",
        "str_custom_battle_3":
            "{!}A_local_commander_is_leading_the_defense_of_her_fortress_against_a_Sayaznid_army._Now,_as_the_besiegers_prepare_for_a_final_assault_on_the_walls,_she_must_make_sure_the_attack_does_not_succeed.",
    }
    s_changed = 0
    for i, line in enumerate(slines):
        parts = line.split(" ", 1)
        if len(parts) == 2 and parts[0] in str_replacements:
            new_line = f"{parts[0]} {str_replacements[parts[0]]}"
            if line != new_line:
                slines[i] = new_line
                s_changed += 1
    if s_changed:
        _ensure_crlf_preserve(sp, "\n".join(slines) + "\n")
        log.append(f"strings.txt: updated {s_changed} strings (Banditry report, King/Queen fix, adjectives, pretenders, npc5/6 lore)")
    else:
        log.append("strings.txt: Phase 6 string updates already applied")

    # 12b. quick_strings.txt typo fix
    qp = mod_dir / "quick_strings.txt"
    qtext = qp.read_text(encoding="utf-8")
    if "They_agrees_to_join_you" in qtext:
        qtext = qtext.replace("They_agrees_to_join_you", "They_agree_to_join_you")
        _ensure_crlf_preserve(qp, qtext)
        log.append("quick_strings.txt: fixed typo 'They agrees' -> 'They agree'")

    # 12c. info_pages.txt — add concise in-game documentation of Sayazn mechanics (0 ID shifts!)
    ip_path = mod_dir / "info_pages.txt"
    iplines = ip_path.read_text(encoding="utf-8").splitlines()
    ip_appends = {
        "ip_morale": (
            "^^SAYAZN_BATTLE_CONTROLS_&_FORMATIONS:^"
            "Musket_infantry_lose_morale_rapidly_when_caught_in_close_melee_in_open_order._"
            "Press_2_(or_your_infantry_group)_then_T_to_form_Square,_which_protects_musketeers_against_melee_morale_shock_and_cavalry_charges.^"
            "Hotkeys:_T_=_Form_Square,_O_=_Toggle_Battle_UI_(tooltips),_V_=_Cheer_/_Play_Instrument,_Z_=_Crouch."
        ),
        "ip_economy": (
            "^^MODERNIZATION:^"
            "Building_improvements_in_towns,_fortresses,_and_villages_raises_your_faction's_development_score._"
            "A_kingdom_modernizes_when_it_reaches_200_total_development_points_OR_an_average_of_12_points_per_owned_settlement_(allowing_smaller_tall_nations_to_modernize_too)._"
            "Check_Reports_->_View_Modernisation_Progress_at_any_time."
        ),
        "ip_politics": (
            "^^BANDITRY_&_REPUTATION:^"
            "Independent_adventurers_who_raid_villages,_attack_caravans,_or_harass_peasants_outside_of_kingdom_service_accumulate_Banditry_(shown_in_Reports_->_View_Character_Report)._"
            "Banditry_above_30_locks_out_regular_village_volunteers_but_unlocks_bandit_recruitment_(at_20+);_losing_to_a_hostile_lord_at_20+_Banditry_risks_summary_execution!_"
            "Serving_a_kingdom_as_a_mercenary_or_vassal_exempts_wartime_operations_from_Banditry."
        ),
        "ip_fac_description_8": (
            "^^RECRUITMENT_NOTE:^"
            "Because_the_Order_of_Sengahid_holds_monasteries_rather_than_ordinary_peasant_villages,_players_can_raise_Sengahid_warrior_nuns_by_rescuing_Peasant_Women_from_bandits_and_upgrading_them_into_Trainee_Warrior_Nuns."
        ),
    }
    ip_changed = 0
    for i, line in enumerate(iplines):
        for ip_id, suffix in ip_appends.items():
            if line.startswith(ip_id + " ") and suffix not in line:
                iplines[i] = line + suffix
                ip_changed += 1
    if ip_changed:
        _ensure_crlf_preserve(ip_path, "\n".join(iplines) + "\n")
        log.append(f"info_pages.txt: added in-game Sayazn guides to {ip_changed} Concept pages (hotkeys, modernization, banditry, Sengahid)")
    else:
        log.append("info_pages.txt: in-game guides already present")

    # 12d. Mod-Specific Key Bindings.txt
    kb_path = mod_dir / "Mod-Specific Key Bindings.txt"
    kb_expected = (
        "T = Form Square (protects musketeers from melee morale shock & cavalry)\r\n"
        "O = Toggle Battle UI (e.g. item and troop name popups)\r\n"
        "V = Cheer / Play Instrument\r\n"
        "Z = Crouch\r\n"
    )
    if kb_path.read_bytes() != kb_expected.encode("utf-8"):
        kb_path.write_bytes(kb_expected.encode("utf-8"))
        log.append("Mod-Specific Key Bindings.txt: clarified T = Form Square note")
    else:
        log.append("Mod-Specific Key Bindings.txt: already updated")

    return log


def main() -> None:
    print("=== Applying Phase 6 Polish & Deep-Audit Fixes ===")
    for fn in (patch_actions, patch_module_ini, patch_items, patch_troops, patch_scenes, patch_factions, patch_strings_and_docs):
        for msg in fn(MOD_DIR):
            print(" ", msg)

    mod = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    for fn in (patch_scripts, patch_simple_triggers, patch_menus, patch_dialogs, patch_mission_templates, patch_scene_props):
        for msg in fn(mod):
            print(" ", msg)
    print("=== Phase 6 Complete ===")


if __name__ == "__main__":
    main()
