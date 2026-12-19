#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 16 Patcher (Playtest Round 6 — Town Street Exit RGL CTD & Incremental Fixes).

Reproducible, 100% idempotent, zero symbol ID shifts, CRLF-preserving.

Fixes implemented:
  1. Town Street Exit RGL Crash (`mod/scripts.txt` — `script_cf_center_is_port`):
     - Fixed the infamous `RGL ERROR: Unable to position party {!}enemies killed at (x, y)`
       crash when pressing `Tab` to leave a town street scene.
     - Line 4 of `script_cf_center_is_port` had swapped arguments:
       `(party_set_position, 8, p_temp_party)` instead of `(party_set_position, p_temp_party, 8)`.
     - Party ID `8` is `p_temp_killed` (`{!}enemies killed`) and `p_temp_party` has ID `1` (`pos1`).
       Leaving a large outdoor town street left 3D scene coordinates (e.g. `126.40, 279.78`,
       outside world-map bounds `Y = [-145..145]`) in `pos1`; returning to `menu_town` invoked
       `script_cf_center_is_port` and tried to move party #8 off the map, causing an instant CTD.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
HEADER_OPS = ROOT / "tools" / "header_operations.py"

sys.path.insert(0, str(ROOT / "tools"))
import warband as wb


def patch_scripts(m: wb.WarbandModule) -> int:
    scripts = m.parse_scripts()
    by_name = {name: i for i, (name, _, _) in enumerate(scripts)}
    changes = 0

    # 1. script_cf_center_is_port: fix swapped (party_set_position, 8, p_temp_party) -> (p_temp_party, 8)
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


def main() -> int:
    print("=== Applying Phase 16 (Town Street Exit RGL Crash & Playtest 6 Fixes) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_scripts(m)
    print(f"=== Phase 16 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
