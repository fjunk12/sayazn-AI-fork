#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 16 Patcher (Playtest Round 6 — RGL CTD, Bannermen, Horseback Weapons, Market Prices & Gunfire Audio).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Town Street Exit RGL Crash (`mod/scripts.txt` — `script_cf_center_is_port`):
     - Fixed swapped `(party_set_position, 8, p_temp_party)` -> `(party_set_position, p_temp_party, 8)`
       which crashed with `Unable to position party {!}enemies killed at (x, y)` on `Tab` exit.

  2. Bannermen Close-Quarters Sidearms & Switcher AI (`mod/troops.txt`, `mod/mission_templates.txt`):
     - Equipped all 7 banner-only standard bearers (`trp_swadian_bannerman`, `trp_vaegir_bannerman`,
       `trp_nord_bannerman`, `trp_great_nord_bannerman`, `trp_rhodok_bannerman`,
       `trp_sarranid_bannerman`, `trp_khaldim_bannerman`) with culturally matched 1H swords.
     - Removed the 3 `(neq, :l3, itm_banner_yari*)` exclusions from the close-quarters polearm
       sidearm-switcher across all 15 battle/siege/naval MTs so standard bearers automatically draw
       their sword when enemies close within `2.6m` and raise their banner again once clear (`> 4.2m`).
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
# 1. scripts.txt: fix town street exit RGL CTD in script_cf_center_is_port
# ---------------------------------------------------------------------------

def patch_scripts(m: wb.WarbandModule) -> int:
    scripts = m.parse_scripts()
    by_name = {name: i for i, (name, _, _) in enumerate(scripts)}
    changes = 0

    idx = by_name["cf_center_is_port"]
    sname, flag, stmts = scripts[idx]
    op_psp = m.op_ids["party_set_position"]
    p_tp = m.sym("p_temp_party")
    new_stmts = list(stmts)
    fixed_port = False
    for i, st in enumerate(new_stmts):
        if (st.raw_op & 0xFFFF) == op_psp and st.args == [8, p_tp]:
            new_stmts[i] = m.stmt("party_set_position", "p_temp_party", 8)
            fixed_port = True
    if fixed_port:
        scripts[idx] = (sname, flag, new_stmts)
        changes += 1
        print("  [scripts.txt] Fixed swapped args in script_cf_center_is_port:4 (party_set_position, p_temp_party, 8)")

    if changes:
        m.write_scripts(scripts)
    return changes


# ---------------------------------------------------------------------------
# 2. Bannermen sidearms (troops.txt) & switcher enablement (mission_templates.txt)
# ---------------------------------------------------------------------------

BANNERMAN_SIDEARMS: dict[str, str] = {
    "trp_swadian_bannerman": "itm_arabian_sword_d",
    "trp_vaegir_bannerman": "itm_scimitar",
    "trp_nord_bannerman": "itm_sashud",
    "trp_great_nord_bannerman": "itm_sashud",
    "trp_rhodok_bannerman": "itm_sayazn_tulwar",
    "trp_sarranid_bannerman": "itm_sayazn_kopis",
    "trp_khaldim_bannerman": "itm_arabian_sword_d",
}


def patch_bannermen_troops(m: wb.WarbandModule) -> int:
    path = MOD_DIR / "troops.txt"
    lines, eol = _read_lines_crlf(path)
    patched = 0
    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("trp_"):
            tid = s.split()[0]
            if tid in BANNERMAN_SIDEARMS:
                itm_id = m.sym(BANNERMAN_SIDEARMS[tid]) & 0xFFFFFFFF
                toks = lines[i + 1].strip().split()
                cur_ids = {int(toks[k]) for k in range(0, len(toks), 2) if int(toks[k]) >= 0}
                if itm_id not in cur_ids:
                    for k in range(0, len(toks), 2):
                        if int(toks[k]) == -1:
                            toks[k] = str(itm_id)
                            toks[k + 1] = "0"
                            lines[i + 1] = "  " + " ".join(toks) + " "
                            patched += 1
                            break
            i += 6
        else:
            i += 1
    if patched:
        _write_lines_crlf(path, lines, eol)
        print(f"  [troops.txt] Equipped {patched} bannermen troops with 1H sidearms")
    return patched


def patch_bannermen_switcher(m: wb.WarbandModule) -> int:
    mts = m.parse_mission_templates()
    op_wield = m.op_ids["agent_set_wielded_item"]
    raw_neq = m.stmt("neq", ":l3", 0).raw_op
    banner_syms = {m.sym("itm_banner_yari"), m.sym("itm_banner_yari_2"), m.sym("itm_banner_yari_3")}
    patched = 0
    for mt in mts:
        for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
            if (
                any((st.raw_op & 0xFFFF) == op_wield for st in conseqs)
                and any(650 in st.args for st in conseqs)
                and any(st.raw_op == raw_neq and len(st.args) == 2 and st.args[1] in banner_syms for st in conseqs)
            ):
                new_conseqs = [
                    st for st in conseqs
                    if not (st.raw_op == raw_neq and len(st.args) == 2 and st.args[1] in banner_syms)
                ]
                mt["triggers"][ti] = (ci, di, ri, conds, new_conseqs)
                patched += 1
    if patched:
        m.write_mission_templates(mts)
        print(f"  [mission_templates.txt] Enabled bannermen sidearm switching across {patched} battle MTs")
    return patched


# ---------------------------------------------------------------------------
# 3. item_kinds1.txt: horseback weapon capability & flag consistency
# ---------------------------------------------------------------------------

ITP_CANT_USE_ON_HORSEBACK = 0x0000000010000000
ITCF_HORSE_1H_ALL = 0x0000000001F00000     # thrust + overswing L/R + slash L/R on horseback
ITCF_HORSE_1H_SWING = 0x0000000001E00000   # overswing L/R + slash L/R on horseback
ITCF_POLE_THRUST_PAIR = 0x0000000004000100  # itcf_thrust_polearm | itcf_thrust_onehanded_lance

HORSEBACK_CAPS_ADD: dict[str, int] = {
    # 1H weapons missing all horseback attack bits
    "itm_sayazn_long_dagger": ITCF_HORSE_1H_ALL,
    "itm_infantry_sword": ITCF_HORSE_1H_ALL,
    "itm_hatchet": ITCF_HORSE_1H_SWING,
    "itm_hand_axe": ITCF_HORSE_1H_SWING,
    # Polearms/forks missing itcf_thrust_polearm & itcf_thrust_onehanded_lance
    "itm_battle_fork": ITCF_POLE_THRUST_PAIR,
    "itm_pitch_fork": ITCF_POLE_THRUST_PAIR,
    "itm_shortened_spear": ITCF_POLE_THRUST_PAIR,
    "itm_javelin_melee": ITCF_POLE_THRUST_PAIR,
    "itm_jarid_melee": ITCF_POLE_THRUST_PAIR,
}

CANT_HORSE_PROPS_ADD: set[str] = {
    # Heavy foot-only polearms with zero horseback attacks missing the stat-page tag
    "itm_long_axe",
    "itm_awlpike_long",
}


def patch_horseback_weapons() -> int:
    path = MOD_DIR / "item_kinds1.txt"
    lines, eol = _read_lines_crlf(path)
    patched = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if not s.startswith("itm_"):
            continue
        toks = s.split()
        tid = toks[0]
        if tid not in HORSEBACK_CAPS_ADD and tid not in CANT_HORSE_PROPS_ADD:
            continue
        nm = int(toks[3])
        b = 4 + 2 * nm
        props = int(toks[b])
        caps = int(toks[b + 1])
        new_props = props | ITP_CANT_USE_ON_HORSEBACK if tid in CANT_HORSE_PROPS_ADD else props
        new_caps = caps | HORSEBACK_CAPS_ADD.get(tid, 0)
        if new_props != props or new_caps != caps:
            toks[b] = str(new_props)
            toks[b + 1] = str(new_caps)
            # Preserve leading/trailing spaces on item header line
            lead = ln[: len(ln) - len(ln.lstrip(" "))]
            trail = " " if ln.endswith(" ") else ""
            lines[idx] = lead + " ".join(toks) + trail
            patched += 1
    if patched:
        _write_lines_crlf(path, lines, eol)
        print(f"  [item_kinds1.txt] Fixed horseback capabilities/flags on {patched} melee weapons")
    return patched


# ---------------------------------------------------------------------------
# 4. item_kinds1.txt: normalize armor & equipment market prices
# ---------------------------------------------------------------------------

ITP_MERCHANDISE = 0x0000000000010000

NON_ARMOR_PRICE_FIXES: dict[str, int] = {
    # Horses
    "itm_saddle_horse": 240,            # Black Horse (2 arm, 60 HP, 37 spd; was 1250)
    "itm_courser": 950,                 # White Courser (12 arm, 90 HP, 45 spd; was 600)
    "itm_sayazn_courser": 1050,         # Cavalry Horse (12 arm, 100 HP, 40 spd; was 1600)
    "itm_sayazn_ishtar_horse": 1150,    # Igrend Horse (10 arm, 100 HP, 40 spd, 16 chg; was 1600)
    # Muskets / Rifles
    "itm_light_crossbow": 220,          # Arquebus (was 67 — cheaper than cartridges)
    "itm_hunting_crossbow": 320,        # Hunting Musket (was 170)
    "itm_wheellock_rifle": 260,         # Wheellock (was 200)
    "itm_matchlock_1": 480,             # Sayaznid Matchlock (68 dmg, 89 acc; was 230)
    "itm_sniper_crossbow": 950,         # Rifled Matchlock (56 dmg, 22 spd; was 2045)
    "itm_heavy_crossbow": 2400,         # Double-Barrelled Musket (mag 2; was 3600)
    # Shields & Swords
    "itm_sayazn_mirror_shield": 720,    # Identical stats to Steel Shield (697; was 1200)
    "itm_sashud": 420,                  # Short/slow 1H sword (was 920)
    "itm_sayazn_mid_sashud": 780,       # Bastard sword (was 1060)
    "itm_strange_great_sword": 1150,    # Weaker than 1123-kora Great Sword (was 1920)
}


def _armor_target_price(itype: int, ha: int, ba: int, la: int) -> int:
    if itype == 12:  # Helmet
        eff = ha + ba * 0.5
        if eff <= 0:
            return 25
        if eff <= 10:
            return max(25, int(round(eff * 10)))
        if eff <= 25:
            return int(round(100 + ((eff - 10) ** 1.55) * 4.5))
        return min(9000, int(round(400 + ((eff - 25) ** 1.78) * 6.5)))
    if itype == 13:  # Body Armor
        eff = ba + la * 0.45 + ha * 0.45
        if eff <= 0:
            return 40
        if eff <= 15:
            return max(40, int(round(eff * 12)))
        if eff <= 35:
            return int(round(180 + ((eff - 15) ** 1.65) * 5.8))
        return min(14000, int(round(993 + ((eff - 35) ** 1.85) * 8.2)))
    if itype == 14:  # Boots
        eff = la + ba * 0.5
        if eff <= 0:
            return 30
        if eff <= 12:
            return max(30, int(round(eff * 10)))
        return min(3000, int(round(120 + ((eff - 12) ** 1.75) * 7.5)))
    if itype == 15:  # Gloves
        eff = ba
        if eff <= 0:
            return 50
        return min(2500, max(60, int(round((eff ** 2.2) * 18))))
    return 0


def patch_market_prices() -> int:
    path = MOD_DIR / "item_kinds1.txt"
    lines, eol = _read_lines_crlf(path)
    armor_patched = 0
    other_patched = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if not s.startswith("itm_"):
            continue
        toks = s.split()
        tid = toks[0]
        nm = int(toks[3])
        b = 4 + 2 * nm
        props = int(toks[b])
        itype = props & 0xFF
        cur_price = int(toks[b + 2])
        new_price = cur_price

        if tid in NON_ARMOR_PRICE_FIXES:
            new_price = NON_ARMOR_PRICE_FIXES[tid]
        elif itype in (12, 13, 14, 15) and (props & ITP_MERCHANDISE):
            ha, ba, la = int(toks[b + 6]), int(toks[b + 7]), int(toks[b + 8])
            if ha + ba + la > 0:
                new_price = _armor_target_price(itype, ha, ba, la)

        if new_price != cur_price:
            toks[b + 2] = str(new_price)
            lead = ln[: len(ln) - len(ln.lstrip(" "))]
            trail = " " if ln.endswith(" ") else ""
            lines[idx] = lead + " ".join(toks) + trail
            if tid in NON_ARMOR_PRICE_FIXES:
                other_patched += 1
            else:
                armor_patched += 1

    if armor_patched or other_patched:
        _write_lines_crlf(path, lines, eol)
        print(f"  [item_kinds1.txt] Normalized market prices: {armor_patched} armors + {other_patched} horses/muskets/shields/swords")
    return armor_patched + other_patched


# ---------------------------------------------------------------------------
# 5. Gunfire audio: sounds.txt flags + distance-tiered firing sounds
# ---------------------------------------------------------------------------

GUNFIRE_SOUND_FLAGS: dict[str, int] = {
    "snd_bullet_pass_by": 0x000DA0,           # 3D, pri=10, vol=13 (was 0 = fully muted)
    "snd_release_crossbow_medium": 0x000CE1,  # sf_2d | pri=12 | vol=12 (med1..6.wav, was unused)
    "snd_release_crossbow_far": 0x0009D1,     # sf_2d | pri=13 | vol=9 (was vol=6)
}


def patch_gunfire_audio_sounds() -> int:
    path = MOD_DIR / "sounds.txt"
    lines, eol = _read_lines_crlf(path)
    patched = 0
    for idx, ln in enumerate(lines):
        toks = ln.split(" ")
        if toks and toks[0] in GUNFIRE_SOUND_FLAGS:
            want = str(GUNFIRE_SOUND_FLAGS[toks[0]])
            if toks[1] != want:
                toks[1] = want
                lines[idx] = " ".join(toks)
                patched += 1
    if patched:
        _write_lines_crlf(path, lines, eol)
        print(f"  [sounds.txt] Retuned {patched} gunfire sound flags (bullet whiz unmuted, mid/far cracks boosted)")
    return patched


# script -> (close-range sound block kind, distance var, random var, is_long_gun)
GUNFIRE_SCRIPTS: dict[str, tuple[str, str, str, bool]] = {
    "effects_musket": ("musket", ":l3", ":l0", True),
    "effects_arquebus": ("snd_arquebus", ":l3", ":l0", True),
    "effects_rifle": ("snd_release_rifle", ":l3", ":l0", True),
    "effects_pistol": ("snd_pistol_shot_1", ":l3", ":l2", False),
    "effects_shotgun": ("snd_arquebus", ":l9", ":l1", True),
    "effects_nun_gun": ("snd_arquebus", ":l9", ":l1", True),
}


def _gunfire_block(m: wb.WarbandModule, close: str, d: str, r: str, long_gun: bool) -> list:
    S = m.stmt

    def chance(n: int, snd: str) -> list:
        return [S("try_begin"), S("store_random_in_range", r, 0, n), S("eq", r, 0),
                S("play_sound", snd), S("try_end")]

    blk = [S("mission_cam_get_position", 2),
           S("get_distance_between_positions_in_meters", d, 1, 2),
           S("try_begin"), S("lt", d, 30)]
    if close == "musket":
        blk += [S("try_begin"), S("store_random_in_range", r, 0, 5), S("eq", r, 0),
                S("play_sound", "snd_arquebus"), S("else_try"),
                S("play_sound", "snd_pistol_shot"), S("try_end")]
    else:
        blk += [S("play_sound", close)]
    if long_gun:
        blk += chance(2, "snd_release_crossbow_medium")
    blk += [S("else_try"), S("lt", d, 85)]
    blk += [S("play_sound", "snd_release_crossbow_medium")] if long_gun else chance(2, "snd_release_crossbow_medium")
    blk += [S("else_try")]
    blk += [S("play_sound", "snd_release_crossbow_far")] if long_gun else chance(3, "snd_release_crossbow_far")
    blk += [S("try_end")]
    return blk


def patch_gunfire_audio_scripts(m: wb.WarbandModule) -> int:
    scripts = m.parse_scripts()
    by_name = {name: i for i, (name, _, _) in enumerate(scripts)}
    op_cam = m.op_ids["mission_cam_get_position"]
    op_play = m.op_ids["play_sound"]
    op_movex = m.op_ids["position_move_x"]
    patched = 0
    for sname, (close, d, r, long_gun) in GUNFIRE_SCRIPTS.items():
        idx = by_name[sname]
        name, flag, stmts = scripts[idx]
        if any((st.raw_op & 0xFFFF) == op_cam for st in stmts):
            continue
        op_try = m.op_ids["try_begin"]
        start = next(i for i, st in enumerate(stmts) if (st.raw_op & 0xFFFF) in (op_play, op_try))
        end = next(i for i, st in enumerate(stmts) if (st.raw_op & 0xFFFF) == op_movex)
        new_stmts = stmts[:start] + _gunfire_block(m, close, d, r, long_gun) + stmts[end:]
        scripts[idx] = (name, flag, new_stmts)
        patched += 1
    if patched:
        m.write_scripts(scripts)
        print(f"  [scripts.txt] Distance-tiered gunfire audio in {patched} firearm effect scripts")
    return patched


def main() -> int:
    print("=== Applying Phase 16 (Playtest 6 Fixes) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_scripts(m)
    total += patch_bannermen_troops(m)
    total += patch_bannermen_switcher(m)
    total += patch_horseback_weapons()
    total += patch_market_prices()
    total += patch_gunfire_audio_sounds()
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total += patch_gunfire_audio_scripts(m)
    print(f"=== Phase 16 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
