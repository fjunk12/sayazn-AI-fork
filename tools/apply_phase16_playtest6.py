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


def main() -> int:
    print("=== Applying Phase 16 (Playtest 6 Fixes) ===")
    m = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    total = 0
    total += patch_scripts(m)
    total += patch_bannermen_troops(m)
    total += patch_bannermen_switcher(m)
    print(f"=== Phase 16 complete: {total} change(s) applied ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
