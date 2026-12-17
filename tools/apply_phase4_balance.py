#!/usr/bin/env python3
"""
Phase 4 Balance & Modernization Patcher for Sayazn 3.0.

Fixes broken faction modernization paths and rebalances modern breech-loading/repeating rifles
so modernized nations keep a meaningful technological edge without annihilating smoothbore
armies in a single 10-round 100-damage burst.

Preserves all Warband symbol IDs (100% save-game compatible). Safe to re-run (idempotent).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from warband import Statement, WarbandModule  # noqa: E402


def patch_modern_rifles(mod_dir: Path) -> list[str]:
    """
    Fix 4.1: Rebalance the 4 'New Model' rifles in item_kinds1.txt:
      - itm_martini_henry_rifle_bayonet (line infantry breech-loader): mag 10->1, spd 58->55, dmg 100->80 (336), acc 94->92
      - itm_martini_henry_rifle (elite guard repeater):                mag 10->3, spd 78->56, dmg 100->82 (338), acc 94->94
      - itm_krag_carbine (cavalry repeating carbine):                  mag 10->3, spd 45->45, dmg 100->76 (332), acc 78->80
      - itm_krag_carbine_accurate (sharpshooter repeater):             mag 10->3, spd 35->38, dmg 100->84 (340), acc 100->96
    Smoothbore baseline for comparison: mag 1, spd 35-38, dmg 68-72 (324-328), acc 70-92.
    """
    path = mod_dir / "item_kinds1.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()
    # item_id -> (acc [+8], spd [+11], mag [+14], thrust_dmg [+15])
    specs = {
        "itm_martini_henry_rifle_bayonet": (92, 55, 1, 336),
        "itm_martini_henry_rifle": (94, 56, 3, 338),
        "itm_krag_carbine": (80, 45, 3, 332),
        "itm_krag_carbine_accurate": (96, 38, 3, 340),
    }
    patched = 0
    found = 0
    logs = []
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("itm_"):
            continue
        toks = s.split()
        tid = toks[0]
        if tid not in specs:
            continue
        found += 1
        nm = int(toks[3])
        b = 4 + 2 * nm
        new_acc, new_spd, new_mag, new_dmg = specs[tid]
        cur = (int(toks[b + 8]), int(toks[b + 11]), int(toks[b + 14]), int(toks[b + 15]))
        if cur == (new_acc, new_spd, new_mag, new_dmg):
            logs.append(f"Fix 4.1 ({tid}): already applied")
            continue
        toks[b + 8] = str(new_acc)
        toks[b + 11] = str(new_spd)
        toks[b + 14] = str(new_mag)
        toks[b + 15] = str(new_dmg)
        # Preserve original leading space and double-space delimiters around mesh list
        prefix_end = b
        mesh_part = "  ".join(
            f"{toks[4 + 2*k]} {toks[5 + 2*k]}" for k in range(nm)
        )
        header_part = f" {toks[0]} {toks[1]} {toks[2]} {toks[3]}  {mesh_part}  "
        stats_part = " ".join(toks[prefix_end:])
        lines[idx] = header_part + stats_part
        patched += 1
        logs.append(
            f"Fix 4.1 ({tid}): acc {cur[0]}->{new_acc}, spd {cur[1]}->{new_spd}, mag {cur[2]}->{new_mag}, dmg {cur[3]-256}->{new_dmg-256}"
        )
    assert found == len(specs), f"Expected {len(specs)} rifles, found {found}"
    if patched:
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
    return logs


def patch_modernization_scripts(wb: WarbandModule) -> list[str]:
    """
    Fix 4.2: Unlock Khaldim (fac_kingdom_7) modernization (remove hardcoded slot 101=1 in game_start:75).
    Fix 4.3: Route Ishtar factions (4, 4a, 4b, 11) to dedicated Modern Ishtar reinforcements in faction_set_modern
             (removing unreachable dead-code branch).
    Fix 4.4: Stop Freelancer desertion (event_player_deserts:6) from wiping faction slot 101 to 0.
    Fix 4.5: Allow small/tall nations to modernize via average settlement development (>= 12.0/center)
             in addition to the 200-point empire total in cf_faction_process_modernisation.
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

    # --- Fix 4.2: Khaldim modernization lockout in game_start:75 ---
    st = get_st("game_start")
    lock_stmt = s("faction_set_slot", "fac_kingdom_7", 101, 1)
    noop_stmt = s("val_add", ":l5", 0)
    if st[75] == noop_stmt:
        logs.append("Fix 4.2 (Khaldim modernization unlock): already applied")
    else:
        assert st[75] == lock_stmt, f"Unexpected game_start:75: {st[75]}"
        assert st[76] == s("try_for_range", ":l6", "fac_player_supporters_faction", "fac_kingdom_custom_religious")
        st[75] = noop_stmt
        logs.append("Fix 4.2 (Khaldim modernization unlock): removed hardcoded fac_kingdom_7 slot 101=1 lockout")

    # --- Fix 4.3 & 4.7: Modern Ishtar roster + Kasthind modern cav slot 49 + Revolutionaries New Model Army ---
    st = get_st("faction_set_modern")
    if (
        st[17] == s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_ishtar_reinforcements")
        and s("faction_set_slot", ":l0", 49, "trp_sarranid_modern_cavalry") in st
        and s("eq", ":l0", "fac_kingdom_10") in st
    ):
        logs.append("Fix 4.3/4.7 (faction_set_modern rosters): already applied")
    else:
        assert st[0] == s("store_script_param_1", ":l0")
        assert st[1] == s("faction_set_slot", ":l0", 101, 1)
        new_st = [
            s("store_script_param_1", ":l0"),
            s("faction_set_slot", ":l0", 101, 1),
            s("try_begin"),
            # Sayazn & Sayaznid Provinces -> dedicated Sayaznid modern roster
            s("this_or_next|eq", ":l0", "fac_kingdom_1"),
            s("eq", ":l0", "fac_kingdom_2"),
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_1_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_1_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_1_reinforcements"),
            s("assign", ":l1", "trp_swadian_new_infantry"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("else_try"),
            # Imaz Ishtar, Zanj Ishtar, Ishtar, Ishtari Rebels -> dedicated Modern Ishtar roster
            s("this_or_next|eq", ":l0", "fac_kingdom_4"),
            s("this_or_next|eq", ":l0", "fac_kingdom_4a"),
            s("this_or_next|eq", ":l0", "fac_kingdom_11"),
            s("eq", ":l0", "fac_kingdom_4b"),
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_ishtar_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_ishtar_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_ishtar_reinforcements"),
            s("assign", ":l1", "trp_modern_ishtar_infantry_2"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("faction_set_slot", ":l0", 48, "trp_modern_ishtar_infantry_1"),
            s("faction_set_slot", ":l0", 49, "trp_modern_ishtar_cavalry"),
            s("else_try"),
            # Gashajin -> dedicated Gashajin modern roster
            s("eq", ":l0", "fac_kingdom_5"),
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_5_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_5_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_5_reinforcements"),
            s("assign", ":l1", "trp_rhodok_modern_infantry"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("else_try"),
            # Kasthind -> dedicated Kasthind modern roster (also fix modern cavalry slot 49)
            s("eq", ":l0", "fac_kingdom_6"),
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_6_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_6_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_6_reinforcements"),
            s("assign", ":l1", "trp_sarranid_modern_infantry"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("faction_set_slot", ":l0", 49, "trp_sarranid_modern_cavalry"),
            s("else_try"),
            # Revolutionaries -> preserve dedicated New Model Army recruitment slots 48/49
            s("eq", ":l0", "fac_kingdom_10"),
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_generic_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_generic_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_generic_reinforcements"),
            s("assign", ":l1", "trp_new_model_infantry"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("faction_set_slot", ":l0", 48, "trp_new_model_militia"),
            s("faction_set_slot", ":l0", 49, "trp_new_model_cavalry"),
            s("else_try"),
            # Desert Kingdoms (Qara-Shajan, Qara-Kuttan, Qara-Kethem) -> Modern Desert roster
            s("this_or_next|eq", ":l0", "fac_kingdom_3a"),
            s("this_or_next|eq", ":l0", "fac_kingdom_3b"),
            s("eq", ":l0", "fac_kingdom_4c"),
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_desert_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_desert_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_desert_reinforcements"),
            s("assign", ":l1", "trp_modern_desert_infantry_2"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("faction_set_slot", ":l0", 48, "trp_modern_desert_infantry_1"),
            s("faction_set_slot", ":l0", 49, "trp_modern_desert_cavalry"),
            s("else_try"),
            # Gathan, Khaldim, Order of Sengahid, Player Kingdom -> Modern Generic roster
            s("faction_set_slot", ":l0", 77, "pt_kingdom_modern_generic_reinforcements"),
            s("faction_set_slot", ":l0", 78, "pt_kingdom_modern_generic_reinforcements"),
            s("faction_set_slot", ":l0", 79, "pt_kingdom_modern_generic_reinforcements"),
            s("assign", ":l1", "trp_modern_generic_infantry_2"),
            s("faction_set_slot", ":l0", 50, ":l1"),
            s("faction_set_slot", ":l0", 51, ":l1"),
            s("faction_set_slot", ":l0", 52, ":l1"),
            s("faction_set_slot", ":l0", 48, "trp_modern_generic_infantry_1"),
            s("faction_set_slot", ":l0", 49, "trp_modern_generic_cavalry"),
            s("try_end"),
        ]
        set_st("faction_set_modern", new_st)
        logs.append("Fix 4.3/4.7 (faction_set_modern): activated Modern Ishtar, fixed Kasthind modern cav slot 49, preserved Revolutionaries New Model Army")

    # --- Fix 4.4: Freelancer desertion wiping faction slot 101 ---
    st = get_st("event_player_deserts")
    bad_reset = s("faction_set_slot", ":l0", 101, 0)
    if bad_reset not in st:
        logs.append("Fix 4.4 (event_player_deserts): already applied")
    else:
        assert st[6] == bad_reset
        set_st("event_player_deserts", st[:6] + st[7:])
        logs.append("Fix 4.4 (event_player_deserts): removed stray faction_set_slot(:l0, 101, 0)")

    # --- Fix 4.5: Allow small/tall nations to modernize in cf_faction_process_modernisation ---
    st = get_st("cf_faction_process_modernisation")
    if len(st) > 35 and st[4] == s("assign", ":l7", 0):
        logs.append("Fix 4.5 (cf_faction_process_modernisation): already applied")
    else:
        assert len(st) == 33
        assert st[3] == s("assign", ":l2", 0)
        assert st[6] == s("eq", ":l0", ":l4")
        assert st[28] == s("ge", ":l2", 200)
        new_st = [
            *st[:4],
            s("assign", ":l7", 0),  # settlement count for faction :l0
            *st[4:7],
            s("val_add", ":l7", 1),
            *st[7:28],
            # Compute scaled average development per settlement: :l8 = (:l2 * 10) / :l7 (0 if :l7 == 0)
            s("assign", ":l8", 0),
            s("try_begin"),
            s("gt", ":l7", 0),
            s("store_mul", ":l8", ":l2", 10),
            s("val_div", ":l8", ":l7"),
            s("try_end"),
            # Modernize if total >= 200 (large empire) OR avg >= 12.0 per settlement (well-developed smaller nation)
            s("this_or_next|ge", ":l2", 200),
            s("ge", ":l8", 120),
            *st[29:],
        ]
        set_st("cf_faction_process_modernisation", new_st)
        logs.append("Fix 4.5 (cf_faction_process_modernisation): added tall-nation modernization path (avg >= 12.0 dev/settlement OR total >= 200)")

    wb.write_scripts(scripts)
    return logs


def patch_modern_troop_upgrades(mod_dir: Path, wb: WarbandModule) -> list[str]:
    """
    Fix 4.6: Repair missing upgrade links in modern troop trees (mod/troops.txt):
      - trp_modern_desert_infantry_1  -> trp_modern_desert_infantry_2
      - trp_modern_ishtar_infantry_1  -> trp_modern_ishtar_infantry_2
      - trp_rhodok_modern_infantry    -> (trp_rhodok_modern_grenadiers, trp_rhodok_modern_light_infantry)
      - trp_sarranid_modern_cavalry   -> trp_sarranid_modern_carbine
    """
    trp_syms = wb.symbols[5]  # TAG_TROOP
    tid_to_idx = {name: i for i, name in enumerate(trp_syms)}

    specs = {
        "trp_modern_desert_infantry_1": (tid_to_idx["trp_modern_desert_infantry_2"], 0),
        "trp_modern_ishtar_infantry_1": (tid_to_idx["trp_modern_ishtar_infantry_2"], 0),
        "trp_rhodok_modern_infantry": (
            tid_to_idx["trp_rhodok_modern_grenadiers"],
            tid_to_idx["trp_rhodok_modern_light_infantry"],
        ),
        "trp_sarranid_modern_cavalry": (tid_to_idx["trp_sarranid_modern_carbine"], 0),
    }

    path = mod_dir / "troops.txt"
    lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()
    patched = 0
    logs = []

    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if not s.startswith("trp_"):
            i += 1
            continue
        toks = s.split()
        tid = toks[0]
        if tid in specs:
            u1, u2 = specs[tid]
            cur = (int(toks[8]), int(toks[9]))
            if cur == (u1, u2):
                logs.append(f"Fix 4.6 ({tid} upgrade): already applied")
            else:
                toks[8], toks[9] = str(u1), str(u2)
                lines[i] = " ".join(toks)
                patched += 1
                logs.append(f"Fix 4.6 ({tid}): upgrade {cur} -> ({trp_syms[u1]}, {trp_syms[u2] if u2 else '-'})")
        i += 6

    if patched:
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
    return logs


def main() -> None:
    mod_dir = REPO_ROOT / "mod"
    header_ops = REPO_ROOT / "tools" / "header_operations.py"
    wb = WarbandModule(mod_dir, header_ops)

    print("=== Applying Phase 4 Modernization & Firearm Balance Patches ===")
    for line in patch_modern_rifles(mod_dir):
        print(line)
    for line in patch_modernization_scripts(wb):
        print(line)
    for line in patch_modern_troop_upgrades(mod_dir, wb):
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
