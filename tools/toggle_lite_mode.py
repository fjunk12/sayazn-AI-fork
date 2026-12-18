#!/usr/bin/env python3
"""
Lite Mode (2.0-Style Fallback) Toggle for Sayazn 3.0.

Cleanly disables or re-enables the Sayazn 3.0 Population, Migrating Tribes, and Ferry Rent
systems without shifting any Warband symbol IDs (save-game friendly).

Usage:
    python3 tools/toggle_lite_mode.py --status
    python3 tools/toggle_lite_mode.py --disable   # Enable 2.0-style Lite Mode (disable Pop/Tribes/Ferry)
    python3 tools/toggle_lite_mode.py --enable    # Restore full fixed 3.0 systems (default)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from warband import WarbandModule  # noqa: E402


def _find_tribes_try_idx(wb: WarbandModule, q2: list) -> int:
    s = wb.stmt
    marker = s("eq", 1, 0)
    tfp = s("try_for_parties", ":l5")
    idx_tfp = q2.index(tfp)
    if idx_tfp >= 2 and q2[idx_tfp - 1] == marker and q2[idx_tfp - 2] == s("try_begin"):
        return idx_tfp - 2
    assert idx_tfp >= 1 and q2[idx_tfp - 1] == s("try_begin"), "Unexpected trigger #2 structure before try_for_parties :l5"
    return idx_tfp - 1


def get_status(wb: WarbandModule) -> dict[str, bool]:
    """Return True for each system that is currently ENABLED (False = disabled / Lite Mode)."""
    s = wb.stmt
    marker = s("eq", 1, 0)

    trigs = wb.parse_triggers()
    ferry_enabled = not (trigs[1][3] and trigs[1][3][0] == marker)

    # Top-level (try_begin) wrapping all Migrating Tribes logic
    t2_conseqs = trigs[2][4]
    t2_idx = _find_tribes_try_idx(wb, t2_conseqs)
    tribes_enabled = not (len(t2_conseqs) > t2_idx + 1 and t2_conseqs[t2_idx + 1] == marker)

    sts = wb.parse_simple_triggers()
    pop_triggers_enabled = all(
        not (sts[i][1] and sts[i][1][0] == marker) for i in (8, 9, 10, 11)
    )

    scripts = dict((n, st) for n, _, st in wb.parse_scripts())
    pop_recruit_enabled = not (
        scripts["cf_population_party_add_members"][5] == marker
        and scripts["cf_population_add_party_template"][7] == marker
    )

    return {
        "ferry_rent": ferry_enabled,
        "migrating_tribes": tribes_enabled,
        "population_growth_migration": pop_triggers_enabled,
        "population_recruit_drain": pop_recruit_enabled,
    }


def set_systems_enabled(wb: WarbandModule, enable: bool) -> None:
    s = wb.stmt
    marker = s("eq", 1, 0)

    # 1. triggers.txt: Trigger #1 (Ferry rent) & Trigger #2 (Migrating Tribes)
    trigs = wb.parse_triggers()
    ci1, di1, ri1, c1, q1 = trigs[1]
    if enable:
        if c1 and c1[0] == marker:
            c1 = c1[1:]
    else:
        if not (c1 and c1[0] == marker):
            c1 = [marker] + c1
    trigs[1] = (ci1, di1, ri1, c1, q1)

    ci2, di2, ri2, c2, q2 = trigs[2]
    t2_idx = _find_tribes_try_idx(wb, q2)
    if enable:
        if len(q2) > t2_idx + 1 and q2[t2_idx + 1] == marker:
            q2 = q2[: t2_idx + 1] + q2[t2_idx + 2 :]
    else:
        if not (len(q2) > t2_idx + 1 and q2[t2_idx + 1] == marker):
            q2 = q2[: t2_idx + 1] + [marker] + q2[t2_idx + 1 :]
    trigs[2] = (ci2, di2, ri2, c2, q2)
    wb.write_triggers(trigs)

    # 2. simple_triggers.txt: #8, #9, #10 (center_process_population), #11 (migration)
    sts = wb.parse_simple_triggers()
    for i in (8, 9, 10, 11):
        iv, st = sts[i]
        if enable:
            if st and st[0] == marker:
                st = st[1:]
        else:
            if not (st and st[0] == marker):
                st = [marker] + st
        sts[i] = (iv, st)
    wb.write_simple_triggers(sts)

    # 3. scripts.txt: cf_population_party_add_members & cf_population_add_party_template
    scripts = wb.parse_scripts()
    idx_map = {n: i for i, (n, _, _) in enumerate(scripts)}
    for name, try_idx in [
        ("cf_population_party_add_members", 4),
        ("cf_population_add_party_template", 6),
    ]:
        n, flag, st = scripts[idx_map[name]]
        assert st[try_idx] == s("try_begin"), (
            f"{name} must have Phase 1 fixes applied first (expected try_begin at {try_idx})"
        )
        if enable:
            if st[try_idx + 1] == marker:
                st = st[: try_idx + 1] + st[try_idx + 2 :]
        else:
            if st[try_idx + 1] != marker:
                st = st[: try_idx + 1] + [marker] + st[try_idx + 1 :]
        scripts[idx_map[name]] = (n, flag, st)
    wb.write_scripts(scripts)


def main() -> None:
    ap = argparse.ArgumentParser(description="Toggle Sayazn 3.0 Population/Tribes/Ferry Lite Mode")
    grp = ap.add_mutually_exclusive_group(required=True)
    grp.add_argument("--status", action="store_true", help="Show current enabled/disabled status")
    grp.add_argument("--disable", action="store_true", help="Disable Population, Migrating Tribes & Ferry Rent (2.0-style Lite Mode)")
    grp.add_argument("--enable", action="store_true", help="Enable fixed 3.0 Population, Migrating Tribes & Ferry Rent (default)")
    args = ap.parse_args()

    mod_dir = REPO_ROOT / "mod"
    header_ops = REPO_ROOT / "tools" / "header_operations.py"
    wb = WarbandModule(mod_dir, header_ops)

    if args.status:
        st = get_status(wb)
        for k, v in st.items():
            print(f"  {k}: {'ENABLED' if v else 'DISABLED (Lite Mode)'}")
        return

    set_systems_enabled(wb, enable=args.enable)
    wb_check = WarbandModule(mod_dir, header_ops)
    errs, _ = wb_check.validate_all()
    if errs:
        print("VALIDATION FAILED:", errs[:10])
        sys.exit(1)

    mode = "ENABLED (Full Fixed 3.0)" if args.enable else "DISABLED (2.0-Style Lite Mode)"
    print(f"Systems set to: {mode}")
    for k, v in get_status(wb_check).items():
        print(f"  {k}: {'ENABLED' if v else 'DISABLED'}")
    print("Validation: PASSED (0 errors)")


if __name__ == "__main__":
    main()
