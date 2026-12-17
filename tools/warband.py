#!/usr/bin/env python3
"""
Mount & Blade: Warband compiled module (.txt) parser, disassembler,
searcher, and validator for Sayazn 3.0 modding.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

# Tag bit encoding (Warband 1.1xx)
OP_NUM_VALUE_BITS = 56
OP_MASK = (1 << OP_NUM_VALUE_BITS) - 1
OP_NEG = 0x80000000
OP_THIS_OR_NEXT = 0x40000000
OP_BASE_MASK = 0x3FFFFFFF

TAG_REGISTER = 1
TAG_VARIABLE = 2
TAG_STRING = 3
TAG_ITEM = 4
TAG_TROOP = 5
TAG_FACTION = 6
TAG_QUEST = 7
TAG_PARTY_TPL = 8
TAG_PARTY = 9
TAG_SCENE = 10
TAG_MISSION_TPL = 11
TAG_MENU = 12
TAG_SCRIPT = 13
TAG_PARTICLE_SYS = 14
TAG_SCENE_PROP = 15
TAG_SOUND = 16
TAG_LOCAL_VARIABLE = 17
TAG_MAP_ICON = 18
TAG_SKILL = 19
TAG_MESH = 20
TAG_PRESENTATION = 21
TAG_QUICK_STRING = 22
TAG_TRACK = 23
TAG_TABLEAU = 24
TAG_ANIMATION = 25

TRY_OPEN_OPS = {4, 6, 7, 11, 12, 16, 17}  # try_begin, try_for_*
TRY_ELSE_OP = 5  # else_try
TRY_END_OP = 3  # try_end

# Special trigger intervals
TRIGGER_INTERVAL_NAMES = {
    -5.0: "ti_simulate_battle",
    -6.0: "ti_on_party_encounter",
    -8.0: "ti_question_answered",
    -15.0: "ti_server_player_joined",
    -16.0: "ti_on_multiplayer_mission_end",
    -19.0: "ti_before_mission_start",
    -20.0: "ti_after_mission_start",
    -21.0: "ti_tab_pressed",
    -22.0: "ti_inventory_key_pressed",
    -23.0: "ti_escape_pressed",
    -24.0: "ti_battle_window_opened",
    -25.0: "ti_on_agent_spawn",
    -26.0: "ti_on_agent_killed_or_wounded",
    -27.0: "ti_on_agent_knocked_down",
    -28.0: "ti_on_agent_hit",
    -29.0: "ti_on_player_exit",
    -30.0: "ti_on_leave_area",
    -40.0: "ti_on_scene_prop_init",
    -42.0: "ti_on_scene_prop_hit",
    -43.0: "ti_on_scene_prop_destroy",
    -44.0: "ti_on_scene_prop_use",
    -45.0: "ti_on_scene_prop_is_animating",
    -46.0: "ti_on_scene_prop_animation_finished",
    -47.0: "ti_on_scene_prop_start_use",
    -48.0: "ti_on_scene_prop_cancel_use",
    -50.0: "ti_on_init_item",
    -51.0: "ti_on_weapon_attack",
    -52.0: "ti_on_missile_hit",
    -53.0: "ti_on_item_picked_up",
    -54.0: "ti_on_item_dropped",
    -55.0: "ti_on_agent_mount",
    -56.0: "ti_on_agent_dismount",
    -57.0: "ti_on_item_wielded",
    -58.0: "ti_on_item_unwielded",
    -60.0: "ti_on_presentation_load",
    -61.0: "ti_on_presentation_run",
    -62.0: "ti_on_presentation_event_state_change",
    -63.0: "ti_on_presentation_mouse_enter_leave",
    -64.0: "ti_on_presentation_mouse_press",
    -70.0: "ti_on_init_map_icon",
    -71.0: "ti_on_order_issued",
    -75.0: "ti_on_switch_to_map",
    -76.0: "ti_scene_prop_deformation_finished",
    -80.0: "ti_on_shield_hit",
    -100.0: "ti_on_missile_dive",
    -101.0: "ti_on_agent_start_reloading",
    -102.0: "ti_on_agent_end_reloading",
}


def load_opcodes(header_path: Path) -> Tuple[Dict[int, str], Dict[str, int]]:
    """Parse opcode definitions from header_operations.py."""
    id_to_name: Dict[int, str] = {}
    name_to_id: Dict[str, int] = {}
    # Prefer canonical modern names over deprecated aliases
    deprecated = {"end_try", "else_try_begin", "store_troop_health_deprecated"}
    assign_re = re.compile(r"^([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(0x[0-9a-fA-F]+|\d+)\b")
    for line in header_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = assign_re.match(line.strip())
        if not m:
            continue
        name, raw_val = m.group(1), m.group(2)
        val = int(raw_val, 0)
        if name in {"neg", "this_or_next", "lhs_operations", "global_lhs_operations", "can_fail_operations"}:
            continue
        name_to_id[name] = val
        if val not in id_to_name or (id_to_name[val] in deprecated and name not in deprecated):
            id_to_name[val] = name
    # Ensure canonical names
    id_to_name[3] = "try_end"
    id_to_name[4] = "try_begin"
    id_to_name[5] = "else_try"
    id_to_name[30] = "ge"
    id_to_name[31] = "eq"
    id_to_name[32] = "gt"
    id_to_name[33] = "is_between"
    return id_to_name, name_to_id


def encode_tag(tag: int, idx: int) -> int:
    return (tag << OP_NUM_VALUE_BITS) | idx


def decode_arg(val: int) -> Tuple[int, int]:
    """Return (tag, index_or_value). tag == 0 means plain integer."""
    if val >= 0:
        tag = val >> OP_NUM_VALUE_BITS
        if tag != 0:
            return tag, val & OP_MASK
    return 0, val


@dataclass
class Statement:
    raw_op: int
    args: List[int]

    @property
    def base_op(self) -> int:
        return self.raw_op & OP_BASE_MASK

    @property
    def is_neg(self) -> bool:
        return bool(self.raw_op & OP_NEG)

    @property
    def is_this_or_next(self) -> bool:
        return bool(self.raw_op & OP_THIS_OR_NEXT)

    def to_tokens(self) -> List[str]:
        return [str(self.raw_op), str(len(self.args))] + [str(a) for a in self.args]


def parse_block_from_tokens(tokens: Sequence[str], pos: int) -> Tuple[List[Statement], int]:
    count = int(tokens[pos])
    pos += 1
    stmts: List[Statement] = []
    for _ in range(count):
        op = int(tokens[pos])
        nargs = int(tokens[pos + 1])
        pos += 2
        args = [int(tokens[pos + i]) for i in range(nargs)]
        pos += nargs
        stmts.append(Statement(op, args))
    return stmts, pos


def serialize_block(stmts: Sequence[Statement]) -> str:
    parts = [str(len(stmts))]
    for s in stmts:
        parts.extend(s.to_tokens())
    return " ".join(parts)


class WarbandModule:
    def __init__(self, mod_dir: Path, header_ops_path: Path):
        self.mod_dir = Path(mod_dir)
        self.op_names, self.op_ids = load_opcodes(header_ops_path)
        self.symbols: Dict[int, List[str]] = {}
        self.quick_string_text: Dict[int, str] = {}
        self.string_text: Dict[int, str] = {}
        self.dialog_states: List[str] = []
        self._load_all_symbols()

    def _read_lines(self, filename: str) -> List[str]:
        return (self.mod_dir / filename).read_text(encoding="utf-8", errors="replace").splitlines()

    def _load_all_symbols(self) -> None:
        # variables.txt
        self.symbols[TAG_VARIABLE] = [l.strip() for l in self._read_lines("variables.txt") if l.strip()]

        # dialog_states.txt
        self.dialog_states = [l.strip() for l in self._read_lines("dialog_states.txt") if l.strip()]

        # strings.txt
        lines = self._read_lines("strings.txt")
        strs = []
        for l in lines[2:]:
            l = l.strip()
            if not l:
                continue
            parts = l.split(" ", 1)
            idx = len(strs)
            strs.append(parts[0])
            self.string_text[idx] = parts[1].replace("_", " ") if len(parts) > 1 else ""
        self.symbols[TAG_STRING] = strs

        # quick_strings.txt
        lines = self._read_lines("quick_strings.txt")
        qstrs = []
        for l in lines[1:]:
            l = l.strip()
            if not l:
                continue
            parts = l.split(" ", 1)
            idx = len(qstrs)
            qstrs.append(parts[0])
            self.quick_string_text[idx] = parts[1].replace("_", " ") if len(parts) > 1 else ""
        self.symbols[TAG_QUICK_STRING] = qstrs

        # item_kinds1.txt
        items = []
        for l in self._read_lines("item_kinds1.txt")[2:]:
            s = l.strip()
            if s.startswith("itm_"):
                items.append(s.split()[0])
        self.symbols[TAG_ITEM] = items

        # troops.txt
        troops = []
        for l in self._read_lines("troops.txt")[2:]:
            s = l.strip()
            if s.startswith("trp_"):
                troops.append(s.split()[0])
        self.symbols[TAG_TROOP] = troops

        # factions.txt
        facs = []
        for l in self._read_lines("factions.txt")[2:]:
            s = l.strip()
            for tok in s.split():
                if tok.startswith("fac_"):
                    facs.append(tok)
                    break
        self.symbols[TAG_FACTION] = facs

        # quests.txt
        quests = []
        for l in self._read_lines("quests.txt")[2:]:
            s = l.strip()
            if s.startswith("qst_"):
                quests.append(s.split()[0])
        self.symbols[TAG_QUEST] = quests

        # party_templates.txt
        pts = []
        for l in self._read_lines("party_templates.txt")[2:]:
            s = l.strip()
            if s.startswith("pt_"):
                pts.append(s.split()[0])
        self.symbols[TAG_PARTY_TPL] = pts

        # parties.txt
        parties = []
        for l in self._read_lines("parties.txt")[2:]:
            parts = l.strip().split()
            if len(parts) >= 4 and parts[3].startswith("p_"):
                parties.append(parts[3])
        self.symbols[TAG_PARTY] = parties

        # scenes.txt
        scenes = []
        for l in self._read_lines("scenes.txt")[2:]:
            s = l.strip()
            if s.startswith("scn_"):
                scenes.append(s.split()[0])
        self.symbols[TAG_SCENE] = scenes

        # mission_templates.txt
        mts = []
        for l in self._read_lines("mission_templates.txt")[2:]:
            s = l.strip()
            if s.startswith("mst_"):
                mts.append(s.split()[0])
        self.symbols[TAG_MISSION_TPL] = mts

        # menus.txt
        menus = []
        for l in self._read_lines("menus.txt")[2:]:
            s = l.strip()
            if s.startswith("menu_"):
                menus.append(s.split()[0])
        self.symbols[TAG_MENU] = menus

        # scripts.txt
        scripts = []
        lines = self._read_lines("scripts.txt")
        i = 2
        while i < len(lines):
            s = lines[i].strip()
            if s and not s[0].isdigit() and not s.startswith("-"):
                scripts.append("script_" + s.split()[0])
                i += 2
            else:
                i += 1
        self.symbols[TAG_SCRIPT] = scripts

        # particle_systems.txt
        psys = []
        for l in self._read_lines("particle_systems.txt")[2:]:
            s = l.strip()
            if s.startswith("psys_"):
                psys.append(s.split()[0])
        self.symbols[TAG_PARTICLE_SYS] = psys

        # scene_props.txt
        sprs = []
        for l in self._read_lines("scene_props.txt")[2:]:
            s = l.strip()
            if s.startswith("spr_"):
                sprs.append(s.split()[0])
        self.symbols[TAG_SCENE_PROP] = sprs

        # sounds.txt (after sound files list, entries are snd_*)
        snds = []
        for l in self._read_lines("sounds.txt"):
            s = l.strip()
            if s.startswith("snd_"):
                snds.append(s.split()[0])
        self.symbols[TAG_SOUND] = snds

        # map_icons.txt
        icons = []
        lines = self._read_lines("map_icons.txt")
        n_icons = int(lines[1].strip())
        # Parse map icons structurally
        i = 2
        while i < len(lines) and len(icons) < n_icons:
            s = lines[i].strip()
            if not s:
                i += 1
                continue
            parts = s.split()
            if len(parts) >= 8 and not parts[0].lstrip("-").isdigit():
                icons.append("icon_" + parts[0])
                n_trig = int(parts[8]) if len(parts) > 8 else 0
                i += 1 + n_trig
            else:
                i += 1
        self.symbols[TAG_MAP_ICON] = icons

        # skills.txt
        skls = []
        for l in self._read_lines("skills.txt")[1:]:
            s = l.strip()
            if s.startswith("skl_"):
                skls.append(s.split()[0])
        self.symbols[TAG_SKILL] = skls

        # meshes.txt
        meshes = []
        for l in self._read_lines("meshes.txt")[1:]:
            s = l.strip()
            if s.startswith("mesh_"):
                meshes.append(s.split()[0])
        self.symbols[TAG_MESH] = meshes

        # presentations.txt
        prsnts = []
        for l in self._read_lines("presentations.txt")[2:]:
            s = l.strip()
            if s.startswith("prsnt_"):
                prsnts.append(s.split()[0])
        self.symbols[TAG_PRESENTATION] = prsnts

        # music.txt
        tracks = []
        for l in self._read_lines("music.txt")[1:]:
            s = l.strip()
            if s:
                tracks.append("track_" + s.split()[0])
        self.symbols[TAG_TRACK] = tracks

        # tableau_materials.txt
        tabs = []
        for l in self._read_lines("tableau_materials.txt")[1:]:
            s = l.strip()
            if s.startswith("tab_"):
                tabs.append(s.split()[0])
        self.symbols[TAG_TABLEAU] = tabs

        # actions.txt
        anims = []
        for l in self._read_lines("actions.txt")[1:]:
            if l and not l.startswith("  ") and l.strip():
                parts = l.strip().split()
                if len(parts) == 4 and parts[1].isdigit() and parts[2].isdigit() and parts[3].isdigit():
                    anims.append("anim_" + parts[0])
        self.symbols[TAG_ANIMATION] = anims

    def format_op(self, stmt: Statement) -> str:
        base = stmt.base_op
        if stmt.is_neg and base == 30:
            name = "lt"
        elif stmt.is_neg and base == 31:
            name = "neq"
        elif stmt.is_neg and base == 32:
            name = "le"
        else:
            name = self.op_names.get(base, f"op_{base}")
            if stmt.is_neg:
                name = f"neg|{name}"
        if stmt.is_this_or_next:
            name = f"this_or_next|{name}"
        return name

    def format_arg(self, val: int, show_qstr_text: bool = True) -> str:
        tag, idx = decode_arg(val)
        if tag == 0:
            return str(val)
        if tag == TAG_REGISTER:
            return f"reg{idx}"
        if tag == TAG_LOCAL_VARIABLE:
            return f":l{idx}"
        if tag == TAG_VARIABLE:
            tbl = self.symbols[TAG_VARIABLE]
            return f"${tbl[idx]}" if idx < len(tbl) else f"$var_{idx}?"
        if tag == TAG_QUICK_STRING:
            tbl = self.symbols[TAG_QUICK_STRING]
            qname = tbl[idx] if idx < len(tbl) else f"qstr_{idx}?"
            if show_qstr_text and idx in self.quick_string_text:
                txt = self.quick_string_text[idx]
                if len(txt) > 55:
                    txt = txt[:52] + "..."
                return f'@"{txt}"'
            return qname
        if tag == TAG_STRING:
            tbl = self.symbols[TAG_STRING]
            sname = tbl[idx] if idx < len(tbl) else f"str_{idx}?"
            if show_qstr_text and idx in self.string_text:
                txt = self.string_text[idx]
                if len(txt) > 40:
                    txt = txt[:37] + "..."
                return f'{sname}/*"{txt}"*/'
            return sname
        tbl = self.symbols.get(tag)
        if tbl is not None:
            if idx < len(tbl):
                return tbl[idx]
            return f"TAG{tag}[{idx}?/len={len(tbl)}]"
        return f"TAG{tag}:{idx}"

    def format_block(
        self,
        stmts: Sequence[Statement],
        start_line: int = 0,
        end_line: Optional[int] = None,
        show_raw_op: bool = False,
    ) -> str:
        lines: List[str] = []
        indent = 0
        for idx, stmt in enumerate(stmts):
            base = stmt.base_op
            if base in (TRY_END_OP, TRY_ELSE_OP):
                indent = max(0, indent - 1)
            if idx >= start_line and (end_line is None or idx <= end_line):
                op_str = self.format_op(stmt)
                if show_raw_op:
                    op_str = f"{op_str}[{base}]"
                args_str = ", ".join(self.format_arg(a) for a in stmt.args)
                prefix = "  " * indent
                call = f"({op_str}, {args_str})" if args_str else f"({op_str})"
                lines.append(f"{idx:4d}: {prefix}{call}")
            if base in TRY_OPEN_OPS or base == TRY_ELSE_OP:
                indent += 1
        return "\n".join(lines)

    # ---------- Structured file parsers ----------

    def parse_scripts(self) -> List[Tuple[str, int, List[Statement]]]:
        lines = self._read_lines("scripts.txt")
        n = int(lines[1].strip())
        out = []
        i = 2
        while i < len(lines) and len(out) < n:
            hdr = lines[i].strip().split()
            name = hdr[0]
            flag = int(hdr[1])
            toks = lines[i + 1].strip().split()
            stmts, end_pos = parse_block_from_tokens(toks, 0)
            assert end_pos == len(toks), f"Trailing tokens in script {name}"
            out.append((name, flag, stmts))
            i += 2
        assert len(out) == n, f"Expected {n} scripts, parsed {len(out)}"
        return out

    def parse_simple_triggers(self) -> List[Tuple[float, List[Statement]]]:
        lines = self._read_lines("simple_triggers.txt")
        n = int(lines[1].strip())
        out = []
        for l in lines[2:]:
            s = l.strip()
            if not s:
                continue
            toks = s.split()
            interval = float(toks[0])
            stmts, end_pos = parse_block_from_tokens(toks, 1)
            assert end_pos == len(toks), f"Trailing tokens in simple_trigger {len(out)}"
            out.append((interval, stmts))
        assert len(out) == n, f"Expected {n} simple triggers, parsed {len(out)}"
        return out

    def parse_triggers(self) -> List[Tuple[float, float, float, List[Statement], List[Statement]]]:
        lines = self._read_lines("triggers.txt")
        n = int(lines[1].strip())
        out = []
        for l in lines[2:]:
            s = l.strip()
            if not s:
                continue
            toks = s.split()
            check_i, delay_i, rearm_i = float(toks[0]), float(toks[1]), float(toks[2])
            conds, pos = parse_block_from_tokens(toks, 3)
            conseqs, pos = parse_block_from_tokens(toks, pos)
            assert pos == len(toks), f"Trailing tokens in trigger {len(out)}"
            out.append((check_i, delay_i, rearm_i, conds, conseqs))
        assert len(out) == n, f"Expected {n} triggers, parsed {len(out)}"
        return out

    def parse_mission_templates(self):
        lines = self._read_lines("mission_templates.txt")
        n = int(lines[1].strip())
        # Tokenize everything after line 2; each MT starts with mst_*
        toks = " ".join(lines[2:]).split()
        pos = 0
        out = []
        for _ in range(n):
            mt_id = toks[pos]
            assert mt_id.startswith("mst_"), f"Expected mst_ at token {pos}, got {mt_id}"
            mt_name = toks[pos + 1]
            flags = int(toks[pos + 2])
            mt_type = int(toks[pos + 3])
            desc = toks[pos + 4]
            pos += 5
            n_spawn = int(toks[pos])
            pos += 1
            spawns = []
            for _ in range(n_spawn):
                entry_no = int(toks[pos])
                s_flags = int(toks[pos + 1])
                alter_flags = int(toks[pos + 2])
                ai_flags = int(toks[pos + 3])
                n_troops = int(toks[pos + 4])
                n_items = int(toks[pos + 5])
                items = [int(toks[pos + 6 + k]) for k in range(n_items)]
                pos += 6 + n_items
                spawns.append((entry_no, s_flags, alter_flags, ai_flags, n_troops, items))
            n_trigs = int(toks[pos])
            pos += 1
            trigs = []
            for _ in range(n_trigs):
                ci, di, ri = float(toks[pos]), float(toks[pos + 1]), float(toks[pos + 2])
                conds, pos = parse_block_from_tokens(toks, pos + 3)
                conseqs, pos = parse_block_from_tokens(toks, pos)
                trigs.append((ci, di, ri, conds, conseqs))
            out.append({
                "id": mt_id,
                "name": mt_name,
                "flags": flags,
                "type": mt_type,
                "desc": desc,
                "spawns": spawns,
                "triggers": trigs,
            })
        assert pos == len(toks), f"Trailing tokens in mission_templates.txt: {len(toks) - pos}"
        return out

    def parse_menus(self):
        text = (self.mod_dir / "menus.txt").read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        n = int(lines[1].strip())
        # Menus can span multiple lines; tokenize the body cleanly
        toks = " ".join(lines[2:]).split()
        pos = 0
        out = []
        for _ in range(n):
            menu_id = toks[pos]
            assert menu_id.startswith("menu_"), f"Expected menu_ at token {pos}, got {menu_id}"
            flags = int(toks[pos + 1])
            menu_text = toks[pos + 2]
            mesh_name = toks[pos + 3]
            pos += 4
            ops, pos = parse_block_from_tokens(toks, pos)
            n_opts = int(toks[pos])
            pos += 1
            opts = []
            for _ in range(n_opts):
                opt_id = toks[pos]
                pos += 1
                conds, pos = parse_block_from_tokens(toks, pos)
                opt_text = toks[pos]
                pos += 1
                conseqs, pos = parse_block_from_tokens(toks, pos)
                door_name = toks[pos]
                pos += 1
                opts.append({
                    "id": opt_id,
                    "conds": conds,
                    "text": opt_text,
                    "conseqs": conseqs,
                    "door": door_name,
                })
            out.append({
                "id": menu_id,
                "flags": flags,
                "text": menu_text,
                "mesh": mesh_name,
                "ops": ops,
                "options": opts,
            })
        assert pos == len(toks), f"Trailing tokens in menus.txt: {len(toks) - pos}"
        return out

    def parse_dialogs(self):
        lines = self._read_lines("conversation.txt")
        n = int(lines[1].strip())
        out = []
        for idx, l in enumerate(lines[2:]):
            s = l.strip()
            if not s:
                continue
            toks = s.split()
            dlg_id = toks[0]
            partner = int(toks[1])
            start_state = int(toks[2])
            conds, pos = parse_block_from_tokens(toks, 3)
            text = toks[pos]
            end_state = int(toks[pos + 1])
            pos += 2
            conseqs, pos = parse_block_from_tokens(toks, pos)
            voice = toks[pos]
            pos += 1
            assert pos == len(toks), f"Trailing tokens in dialog {idx} ({dlg_id})"
            out.append({
                "idx": idx,
                "id": dlg_id,
                "partner": partner,
                "start_state": start_state,
                "conds": conds,
                "text": text,
                "end_state": end_state,
                "conseqs": conseqs,
                "voice": voice,
            })
        assert len(out) == n, f"Expected {n} dialogs, parsed {len(out)}"
        return out

    def parse_presentations(self):
        lines = self._read_lines("presentations.txt")
        n = int(lines[1].strip())
        i = 2
        out = []
        while i < len(lines) and len(out) < n:
            if not lines[i].strip():
                i += 1
                continue
            hdr = lines[i].strip().split()
            prsnt_id, flags, mesh_id, n_trigs = hdr[0], int(hdr[1]), int(hdr[2]), int(hdr[3])
            i += 1
            trigs = []
            for _ in range(n_trigs):
                toks = lines[i].strip().split()
                ti = float(toks[0])
                stmts, pos = parse_block_from_tokens(toks, 1)
                assert pos == len(toks), f"Trailing tokens in prsnt {prsnt_id} trig {len(trigs)}"
                trigs.append((ti, stmts))
                i += 1
            out.append({"id": prsnt_id, "flags": flags, "mesh": mesh_id, "triggers": trigs})
        assert len(out) == n, f"Expected {n} presentations, parsed {len(out)}"
        return out

    def validate_block(self, stmts: Sequence[Statement], ctx: str) -> List[str]:
        errors: List[str] = []
        depth = 0
        for line_no, stmt in enumerate(stmts):
            base = stmt.base_op
            if base not in self.op_names:
                errors.append(f"{ctx} line {line_no}: unknown opcode {base}")
            if base in TRY_OPEN_OPS:
                depth += 1
            elif base == TRY_ELSE_OP:
                if depth <= 0:
                    errors.append(f"{ctx} line {line_no}: else_try outside try block")
            elif base == TRY_END_OP:
                depth -= 1
                if depth < 0:
                    errors.append(f"{ctx} line {line_no}: unmatched try_end")
            for a in stmt.args:
                tag, idx = decode_arg(a)
                if tag in self.symbols and idx >= len(self.symbols[tag]):
                    errors.append(
                        f"{ctx} line {line_no}: out-of-range TAG {tag} index {idx} (len={len(self.symbols[tag])})"
                    )
        if depth != 0:
            errors.append(f"{ctx}: unclosed try depth={depth}")
        return errors

    def validate_all(self) -> Tuple[List[str], Dict[int, int]]:
        errors: List[str] = []
        op_counts: Dict[int, int] = {}

        def check(stmts: Sequence[Statement], ctx: str) -> None:
            errors.extend(self.validate_block(stmts, ctx))
            for s in stmts:
                op_counts[s.base_op] = op_counts.get(s.base_op, 0) + 1

        for name, _, stmts in self.parse_scripts():
            check(stmts, f"script:{name}")
        for idx, (_, stmts) in enumerate(self.parse_simple_triggers()):
            check(stmts, f"simple_trigger:{idx}")
        for idx, (_, _, _, c, q) in enumerate(self.parse_triggers()):
            check(c, f"trigger:{idx}:cond")
            check(q, f"trigger:{idx}:conseq")
        for mt in self.parse_mission_templates():
            for ti, (_, _, _, c, q) in enumerate(mt["triggers"]):
                check(c, f"{mt['id']}:trig{ti}:cond")
                check(q, f"{mt['id']}:trig{ti}:conseq")
        for m in self.parse_menus():
            check(m["ops"], f"{m['id']}:ops")
            for o in m["options"]:
                check(o["conds"], f"{m['id']}:{o['id']}:cond")
                check(o["conseqs"], f"{m['id']}:{o['id']}:conseq")
        for d in self.parse_dialogs():
            check(d["conds"], f"dialog:{d['idx']}:{d['id']}:cond")
            check(d["conseqs"], f"dialog:{d['idx']}:{d['id']}:conseq")
        for p in self.parse_presentations():
            for ti, (_, stmts) in enumerate(p["triggers"]):
                check(stmts, f"{p['id']}:trig{ti}")
        return errors, op_counts

    # ---------- Symbol & statement encoders ----------

    def _build_reverse_symbols(self) -> Dict[Tuple[int, str], int]:
        if not hasattr(self, "_rev_symbols"):
            rev: Dict[Tuple[int, str], int] = {}
            for tag, names in self.symbols.items():
                for idx, name in enumerate(names):
                    rev[(tag, name)] = idx
            self._rev_symbols = rev
        return self._rev_symbols

    def sym(self, spec: object) -> int:
        """Encode a Warband operand from int or symbolic string."""
        if isinstance(spec, int):
            return spec
        if not isinstance(spec, str):
            raise TypeError(f"Unsupported operand spec: {spec!r}")
        if spec.startswith(":l"):
            return encode_tag(TAG_LOCAL_VARIABLE, int(spec[2:]))
        if spec.startswith("reg") and spec[3:].isdigit():
            return encode_tag(TAG_REGISTER, int(spec[3:]))
        if spec.startswith("$"):
            name = spec[1:]
            rev = self._build_reverse_symbols()
            if (TAG_VARIABLE, name) not in rev:
                raise KeyError(f"Unknown global variable: {spec}")
            return encode_tag(TAG_VARIABLE, rev[(TAG_VARIABLE, name)])
        prefix_tags = [
            ("script_", TAG_SCRIPT),
            ("prsnt_", TAG_PRESENTATION),
            ("qstr_", TAG_QUICK_STRING),
            ("str_", TAG_STRING),
            ("itm_", TAG_ITEM),
            ("trp_", TAG_TROOP),
            ("fac_", TAG_FACTION),
            ("qst_", TAG_QUEST),
            ("pt_", TAG_PARTY_TPL),
            ("p_", TAG_PARTY),
            ("scn_", TAG_SCENE),
            ("mst_", TAG_MISSION_TPL),
            ("menu_", TAG_MENU),
            ("psys_", TAG_PARTICLE_SYS),
            ("spr_", TAG_SCENE_PROP),
            ("snd_", TAG_SOUND),
            ("icon_", TAG_MAP_ICON),
            ("skl_", TAG_SKILL),
            ("mesh_", TAG_MESH),
            ("track_", TAG_TRACK),
            ("tab_", TAG_TABLEAU),
            ("anim_", TAG_ANIMATION),
        ]
        rev = self._build_reverse_symbols()
        for prefix, tag in prefix_tags:
            if spec.startswith(prefix):
                if (tag, spec) not in rev:
                    raise KeyError(f"Unknown symbol: {spec}")
                return encode_tag(tag, rev[(tag, spec)])
        raise KeyError(f"Cannot encode symbol: {spec!r}")

    def op(self, name: str) -> int:
        """Encode an opcode name (supporting neg|, this_or_next|, lt, neq, le)."""
        flags = 0
        cur = name
        while True:
            if cur.startswith("this_or_next|"):
                flags |= OP_THIS_OR_NEXT
                cur = cur[len("this_or_next|"):]
            elif cur.startswith("neg|"):
                flags |= OP_NEG
                cur = cur[len("neg|"):]
            else:
                break
        if cur == "lt":
            flags |= OP_NEG
            base = 30
        elif cur == "neq":
            flags |= OP_NEG
            base = 31
        elif cur == "le":
            flags |= OP_NEG
            base = 32
        elif cur in self.op_ids:
            base = self.op_ids[cur]
        else:
            raise KeyError(f"Unknown opcode: {name!r}")
        return flags | base

    def stmt(self, op_name: str, *args: object) -> Statement:
        return Statement(self.op(op_name), [self.sym(a) for a in args])

    # ---------- Structured file writers ----------

    def _write_crlf(self, filename: str, lines: Sequence[str]) -> None:
        (self.mod_dir / filename).write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))

    def write_scripts(self, scripts: Sequence[Tuple[str, int, List[Statement]]]) -> None:
        lines = ["scriptsfile version 1", str(len(scripts))]
        for name, flag, stmts in scripts:
            lines.append(f"{name} {flag}")
            lines.append(" " + serialize_block(stmts) + " ")
        self._write_crlf("scripts.txt", lines)

    def write_simple_triggers(self, triggers: Sequence[Tuple[float, List[Statement]]]) -> None:
        lines = ["simple_triggers_file version 1", str(len(triggers))]
        for interval, stmts in triggers:
            lines.append(f"{interval:.6f}  {serialize_block(stmts)} ")
        self._write_crlf("simple_triggers.txt", lines)

    def write_triggers(self, triggers: Sequence[Tuple[float, float, float, List[Statement], List[Statement]]]) -> None:
        lines = ["triggersfile version 1", str(len(triggers))]
        for ci, di, ri, conds, conseqs in triggers:
            lines.append(f"{ci:.6f} {di:.6f} {ri:.6f}  {serialize_block(conds)}  {serialize_block(conseqs)} ")
        self._write_crlf("triggers.txt", lines)

    def write_mission_templates(self, mts: Sequence[dict]) -> None:
        lines = ["missionsfile version 1", f" {len(mts)}"]
        for mt in mts:
            lines.append(f"{mt['id']} {mt['name']} {mt['flags']}  {mt['type']}")
            lines.append(f"{mt['desc']} ")
            lines.append("")
            spawns = mt["spawns"]
            if not spawns:
                lines.append("0 ")
            else:
                for idx, (entry_no, s_flags, alter_flags, ai_flags, n_troops, items) in enumerate(spawns):
                    items_part = (" " + " ".join(str(x) for x in items)) if items else ""
                    row = f"{entry_no} {s_flags} {alter_flags} {ai_flags} {n_troops} {len(items)} {items_part} "
                    if idx == 0:
                        lines.append(f"{len(spawns)} {row}")
                    else:
                        lines.append(row)
            trigs = mt["triggers"]
            lines.append(str(len(trigs)))
            for ci, di, ri, conds, conseqs in trigs:
                lines.append(f"{ci:.6f} {di:.6f} {ri:.6f}  {serialize_block(conds)}  {serialize_block(conseqs)} ")
            lines.append("")
            lines.append("")
        self._write_crlf("mission_templates.txt", lines)

    def write_menus(self, menus: Sequence[dict]) -> None:
        lines = ["menusfile version 1", f" {len(menus)}"]
        for m in menus:
            lines.append(
                f"{m['id']} {m['flags']} {m['text']} {m['mesh']} {serialize_block(m['ops'])} {len(m['options'])}"
            )
            opt_chunks = []
            for o in m["options"]:
                opt_chunks.append(
                    f" {o['id']}  {serialize_block(o['conds'])}  {o['text']}  {serialize_block(o['conseqs'])}  {o['door']} "
                )
            lines.append("".join(opt_chunks))
        self._write_crlf("menus.txt", lines)

    def write_dialogs(self, dialogs: Sequence[dict]) -> None:
        lines = ["dialogsfile version 2", str(len(dialogs))]
        for d in dialogs:
            lines.append(
                f"{d['id']} {d['partner']} {d['start_state']}  {serialize_block(d['conds'])} {d['text']}  {d['end_state']}  {serialize_block(d['conseqs'])} {d['voice']} "
            )
        self._write_crlf("conversation.txt", lines)

    def write_presentations(self, prsnts: Sequence[dict]) -> None:
        lines = ["presentationsfile version 1", f" {len(prsnts)}"]
        for p in prsnts:
            lines.append(f"{p['id']} {p['flags']} {p['mesh']} {len(p['triggers'])}")
            for ti, stmts in p["triggers"]:
                lines.append(f"{ti:.6f}  {serialize_block(stmts)} ")
            lines.append("")
            lines.append("")
        self._write_crlf("presentations.txt", lines)



def main() -> None:
    repo = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="Warband .txt disassembler & validator")
    ap.add_argument("--mod", default=str(repo / "mod"))
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("validate")
    sub.add_parser("opcodes")

    p_sc = sub.add_parser("script")
    p_sc.add_argument("pattern")
    p_sc.add_argument("--lines", help="start:end")
    p_sc.add_argument("--raw", action="store_true")

    p_mt = sub.add_parser("mt")
    p_mt.add_argument("pattern")
    p_mt.add_argument("--trigger", type=int, default=None)
    p_mt.add_argument("--lines", help="start:end")

    p_mn = sub.add_parser("menu")
    p_mn.add_argument("pattern")

    p_dl = sub.add_parser("dialog")
    p_dl.add_argument("pattern")

    p_st = sub.add_parser("simple_trigger")
    p_st.add_argument("index", help="int index or 'list'")

    p_tr = sub.add_parser("trigger")
    p_tr.add_argument("index", help="int index or 'list'")

    p_pr = sub.add_parser("prsnt")
    p_pr.add_argument("pattern")

    p_gr = sub.add_parser("grep")
    p_gr.add_argument("pattern")
    p_gr.add_argument("--limit", type=int, default=80)

    args = ap.parse_args()
    wb = WarbandModule(Path(args.mod), Path(__file__).resolve().parent / "header_operations.py")

    def parse_range(s: Optional[str]) -> Tuple[int, Optional[int]]:
        if not s:
            return 0, None
        a, b = s.split(":")
        return (int(a) if a else 0), (int(b) if b else None)

    if args.cmd == "validate":
        errs, op_counts = wb.validate_all()
        print(f"Parsed all module logic files successfully! Unique opcodes used: {len(op_counts)}")
        print(f"Symbol counts: scripts={len(wb.symbols[TAG_SCRIPT])}, troops={len(wb.symbols[TAG_TROOP])}, "
              f"items={len(wb.symbols[TAG_ITEM])}, parties={len(wb.symbols[TAG_PARTY])}, "
              f"vars={len(wb.symbols[TAG_VARIABLE])}, menus={len(wb.symbols[TAG_MENU])}")
        if errs:
            print(f"Validation issues ({len(errs)}):")
            for e in errs[:50]:
                print("  -", e)
            sys.exit(1)
        else:
            print("ALL VALIDATION CHECKS PASSED (0 errors).")

    elif args.cmd == "opcodes":
        _, op_counts = wb.validate_all()
        # Warband 1.161+/1.166 VC-era opcodes are often in specific ranges (e.g. 2600+, 1890+, etc.)
        # Print highest opcodes and any opcodes added in 1.161-1.168
        vc_suspect = [op for op in sorted(op_counts) if op >= 2400 or op in range(1890, 1910) or op in range(2070, 2100)]
        print(f"Total unique opcodes: {len(op_counts)}, max opcode: {max(op_counts)}")
        for op in sorted(op_counts):
            name = wb.op_names.get(op, f"UNKNOWN_{op}")
            if op in vc_suspect or "vc" in name or "world_map" in name or "party_set_extra" in name or op >= 2350:
                print(f"  {op:4d} {name:45s} count={op_counts[op]}")

    elif args.cmd == "script":
        rx = re.compile(args.pattern, re.IGNORECASE)
        s0, s1 = parse_range(args.lines)
        for name, flag, stmts in wb.parse_scripts():
            if rx.search(name):
                print(f"=== script:{name} (flag={flag}, len={len(stmts)}) ===")
                print(wb.format_block(stmts, s0, s1, show_raw_op=args.raw))

    elif args.cmd == "mt":
        rx = re.compile(args.pattern, re.IGNORECASE)
        s0, s1 = parse_range(args.lines)
        for mt in wb.parse_mission_templates():
            if rx.search(mt["id"]):
                print(f"=== {mt['id']} (flags={mt['flags']}, type={mt['type']}, spawns={len(mt['spawns'])}, triggers={len(mt['triggers'])}) ===")
                if args.trigger is not None:
                    ci, di, ri, conds, conseqs = mt["triggers"][args.trigger]
                    cname = TRIGGER_INTERVAL_NAMES.get(ci, str(ci))
                    print(f"-- trigger #{args.trigger} ({cname}, {di}, {ri}) --")
                    print("  CONDITIONS:")
                    print(wb.format_block(conds, s0, s1))
                    print("  CONSEQUENCES:")
                    print(wb.format_block(conseqs, s0, s1))
                else:
                    for ti, (ci, di, ri, conds, conseqs) in enumerate(mt["triggers"]):
                        cname = TRIGGER_INTERVAL_NAMES.get(ci, str(ci))
                        print(f"  trig #{ti:2d}: ({cname}, {di}, {ri}) conds={len(conds)} conseqs={len(conseqs)}")

    elif args.cmd == "menu":
        rx = re.compile(args.pattern, re.IGNORECASE)
        for m in wb.parse_menus():
            if rx.search(m["id"]) or rx.search(m["text"]):
                print(f"=== {m['id']} (flags={m['flags']}, mesh={m['mesh']}) ===")
                print(f"  TEXT: {m['text'].replace('_', ' ')}")
                if m["ops"]:
                    print("  OPS:")
                    print(wb.format_block(m["ops"]))
                for oi, o in enumerate(m["options"]):
                    print(f"  OPT #{oi} {o['id']}: {o['text'].replace('_', ' ')} (door={o['door']})")
                    if o["conds"]:
                        print("    CONDS:")
                        print(wb.format_block(o["conds"]))
                    if o["conseqs"]:
                        print("    CONSEQS:")
                        print(wb.format_block(o["conseqs"]))

    elif args.cmd == "dialog":
        rx = re.compile(args.pattern, re.IGNORECASE)
        for d in wb.parse_dialogs():
            if rx.search(d["id"]) or rx.search(d["text"]):
                st = wb.dialog_states[d["start_state"]] if d["start_state"] < len(wb.dialog_states) else str(d["start_state"])
                en = wb.dialog_states[d["end_state"]] if d["end_state"] < len(wb.dialog_states) else str(d["end_state"])
                print(f"=== dialog #{d['idx']} {d['id']} (partner={d['partner']}, {st} -> {en}) ===")
                print(f"  TEXT: {d['text'].replace('_', ' ')}")
                if d["conds"]:
                    print("  CONDS:")
                    print(wb.format_block(d["conds"]))
                if d["conseqs"]:
                    print("  CONSEQS:")
                    print(wb.format_block(d["conseqs"]))

    elif args.cmd == "simple_trigger":
        sts = wb.parse_simple_triggers()
        if args.index == "list":
            for i, (iv, stmts) in enumerate(sts):
                ivn = TRIGGER_INTERVAL_NAMES.get(iv, str(iv))
                print(f"  #{i:3d}: interval={ivn:20s} stmts={len(stmts)}")
        else:
            idx = int(args.index)
            iv, stmts = sts[idx]
            print(f"=== simple_trigger #{idx} (interval={TRIGGER_INTERVAL_NAMES.get(iv, iv)}, len={len(stmts)}) ===")
            print(wb.format_block(stmts))

    elif args.cmd == "trigger":
        trs = wb.parse_triggers()
        if args.index == "list":
            for i, (ci, di, ri, c, q) in enumerate(trs):
                print(f"  #{i:2d}: ({ci}, {di}, {ri}) conds={len(c)} conseqs={len(q)}")
        else:
            idx = int(args.index)
            ci, di, ri, c, q = trs[idx]
            print(f"=== trigger #{idx} ({ci}, {di}, {ri}) ===")
            print("  CONDS:")
            print(wb.format_block(c))
            print("  CONSEQS:")
            print(wb.format_block(q))

    elif args.cmd == "prsnt":
        rx = re.compile(args.pattern, re.IGNORECASE)
        for p in wb.parse_presentations():
            if rx.search(p["id"]):
                print(f"=== {p['id']} (flags={p['flags']}, mesh={p['mesh']}, trigs={len(p['triggers'])}) ===")
                for ti, (iv, stmts) in enumerate(p["triggers"]):
                    print(f"  -- trig #{ti} ({TRIGGER_INTERVAL_NAMES.get(iv, iv)}) --")
                    print(wb.format_block(stmts))

    elif args.cmd == "grep":
        rx = re.compile(args.pattern, re.IGNORECASE)
        hits = 0

        def search_block(ctx: str, stmts: Sequence[Statement]) -> None:
            nonlocal hits
            for idx, s in enumerate(stmts):
                line = f"({wb.format_op(s)}, {', '.join(wb.format_arg(a) for a in s.args)})"
                if rx.search(line):
                    print(f"[{ctx}:{idx}] {line}")
                    hits += 1
                    if hits >= args.limit:
                        return

        for name, _, stmts in wb.parse_scripts():
            search_block(f"script:{name}", stmts)
            if hits >= args.limit:
                break
        if hits < args.limit:
            for i, (_, stmts) in enumerate(wb.parse_simple_triggers()):
                search_block(f"simple_trigger:{i}", stmts)
                if hits >= args.limit:
                    break
        if hits < args.limit:
            for i, (_, _, _, c, q) in enumerate(wb.parse_triggers()):
                search_block(f"trigger:{i}:cond", c)
                search_block(f"trigger:{i}:conseq", q)
                if hits >= args.limit:
                    break
        if hits < args.limit:
            for mt in wb.parse_mission_templates():
                for ti, (_, _, _, c, q) in enumerate(mt["triggers"]):
                    search_block(f"{mt['id']}:trig{ti}:cond", c)
                    search_block(f"{mt['id']}:trig{ti}:conseq", q)
                    if hits >= args.limit:
                        break
                if hits >= args.limit:
                    break
        if hits < args.limit:
            for m in wb.parse_menus():
                search_block(f"{m['id']}:ops", m["ops"])
                for o in m["options"]:
                    search_block(f"{m['id']}:{o['id']}:cond", o["conds"])
                    search_block(f"{m['id']}:{o['id']}:conseq", o["conseqs"])
                    if hits >= args.limit:
                        break
                if hits >= args.limit:
                    break
        if hits < args.limit:
            for d in wb.parse_dialogs():
                search_block(f"dlg:{d['idx']}:{d['id']}:cond", d["conds"])
                search_block(f"dlg:{d['idx']}:{d['id']}:conseq", d["conseqs"])
                if hits >= args.limit:
                    break
        if hits < args.limit:
            for p in wb.parse_presentations():
                for ti, (_, stmts) in enumerate(p["triggers"]):
                    search_block(f"{p['id']}:trig{ti}", stmts)
                    if hits >= args.limit:
                        break
                if hits >= args.limit:
                    break
        print(f"--- {hits} hit(s) ---")


if __name__ == "__main__":
    main()
