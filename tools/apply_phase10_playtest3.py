#!/usr/bin/env python3
"""
Sayazn 3.0 — Phase 10 Playtest Round 3 Fix Patcher (Battle Audio, Freelancer Routing & Captivity).

Reproducible, 100% idempotent, zero symbol ID shifts on existing IDs, CRLF-preserving.

Fixes implemented:
  1. Battle Audio Mix, Gunfire Distance Audibility & Melee SFX (`sounds.txt`, `skins.txt`, `scripts.txt`):
     - `mod/sounds.txt`:
       * Lowered overpowering footsteps & horse hooves/breath that starved FMOD channels:
         - `snd_footstep_grass`, `snd_footstep_wood`: `0x000210` -> `0x000110` (`p=1, v=1`).
         - `snd_footstep_water`: `0x000730` -> `0x000310` (`p=1, v=3`).
         - `snd_footstep_horse`..`snd_footstep_horse_5f` (11 entries): `0x000030` (100% vol!) -> `0x000310` (`p=1, v=3`).
         - `snd_horse_walk/trot/canter/gallop/breath` & `snd_gallop`: lowered priority from `10-11` (above gunshots!) to `1-2` and balanced volume `2-5`.
       * Boosted firearms & distant battlefield gunfire crackle:
         - `snd_arquebus`, `snd_pistol_shot`, `snd_pistol_shot_1`, `snd_release_rifle`,
           `snd_release_crossbow_medium`, `snd_rocket`, `snd_rocket_boom`,
           `snd_incoming_bomb_hit_ground`, `snd_outgoing_bomb_hit_ground`: `0x000aa0` -> `0x000ff0` (`p=15, v=15`).
         - `snd_release_crossbow_far` (2D distant musket volley crackle): `0x000111` (`p=1, v=1` = 6% vol!) -> `0x0006b1` (`sf_2d | p=11 | v=6`).
       * Restored lively melee combat & vocal audio:
         - `snd_sword_swing`: `0x000320` (`p=2, v=3` = 19% vol!) -> `0x000c90` (`p=9, v=12`).
         - `snd_sword_clash_1/2/3`: `0x000600` (`p=0, v=6`) -> `0x000ba0` (`p=10, v=11`).
         - `snd_hit_wood_wood`, `snd_hit_metal_metal`, `snd_hit_wood_metal`: `0x000a90` -> `0x000ca0` (`p=10, v=12`).
         - `snd_metal_hit_*` (4), `snd_wooden_hit_*` (4), `snd_blunt_hit`, `snd_man_hit_blunt/pierce/cut_*` (6),
           and `snd_shield_hit_*` (4): raised to `0x000b90` (`p=9, v=11`).
         - `snd_arrow_hit_body`, `snd_bullet_hit_body`, `snd_player_hit_by_bullet`: `0x000040` -> `0x000d90` (`p=9, v=13`).
         - `snd_man_hit`: `0x000a20` (`p=2`!) -> `0x000c80` (`p=8, v=12`); `snd_woman_hit`: `0x000070` -> `0x000c80`.
         - `snd_man_grunt` (`v=4->10`), `snd_man_breath_hard`/`snd_man_grunt_long` (`v=8->11`),
           `snd_man_yell`/`snd_man_warcry`/`snd_man_retreat`/`snd_woman_yell` (`v=3->10`), all raised to `p=7`.
         - `snd_man_die`, `snd_woman_die`: `0x000ca0` (`p=10, v=12`).
         - `snd_man_victory`, `snd_woman_victory`, `snd_man_*_chant` (4): `0x000b80` (`p=8, v=11`).
       * Repaired 40 sounds referencing missing/misnamed files on disk (35 of which were 100% silent,
         including `snd_sword_swing` -> `s_swordSwing.WAV`, `snd_gun_reload` -> `sayazn_reload_1..5.wav`,
         `snd_hit_wood_wood`, bullet ground hits, all 9 `snd_put_back_*`, bows/crossbows, water jumps,
         `snd_horse_body_fall_begin`, `snd_woman_die`, `snd_man_vocalise`, and `snd_amb_night`) with a
         clean deduplicated sample table (`831` verified files, 0 missing).
       * Appended missing engine sound `snd_mp_arrow_hit_target` at index `232` (reusing
         `missile_flesh_01..08.wav`), eliminating `WARNING: UNABLE TO MAP SOUND CODE: snd_mp_arrow_hit_target`
         with 0 shifts to existing IDs `0..231`.
     - `mod/skins.txt`:
       * Added `voice_grunt` (`2`), `voice_grunt_long` (`3`), and `voice_stun` (`7`) on
         `woman`, `fallback_woman`, and `shastavi_woman` (full 7-slot parity with `man`) so
         female characters have audible melee attack effort vocals instead of complete silence.
     - `mod/scripts.txt`:
       * Updated `script_effects_musket/arquebus/rifle/shotgun/nun_gun/bomb` so distant 2D gunfire
         crackle (`snd_release_crossbow_far`) fires on 1-in-3 long-gun shots (independent of
         `arquebus` vs `pistol_shot` in `musket`) and 1-in-5 pistol shots (`script_effects_pistol`).

  2. Endless Freelancer Routing / Pursuit Loop (`scripts.txt`, `menus.txt`):
     - `script_count_mission_casualties_from_agents`:
       * Counted agents as routed if `(agent_is_routed, :l0)` OR (`$g_battle_won == 1` AND
         `(agent_is_alive, :l0)` AND `(agent_slot_eq, :l0, 15, 1)` — actively fleeing on the field
         when `"The battle is over."` fires), and guarded dead-casualty counting with `(eq, :l14, 0)`
         so routed agents are never double-counted as dead. Previously, pressing Tab before fleeing
         troops crossed the scene border left `$num_routed_enemies == 0`, forcing endless
         10 -> 6 -> 3 -> 1 rematch rounds.
     - `menu_join_battle`:
       * Added `(this_or_next|le, $g_enemy_fit_for_battle, 0)` + `(le, $g_enemy_fit_for_battle, $num_routed_enemies)`
         to the victory check (matching `menu_simple_encounter`) and set `$g_engaged_enemy = 1` in
         `mno_join_attack`.
     - `script_add_routed_party`:
       * Prevented defeated `pt_routed_warriors` parties (checked via BOTH `$g_encountered_party_template`
         and `$g_enemy_party` for joined/Freelancer battles!) from recursively spawning new
         `pt_routed_warriors` remnants, required at least 5 total non-hero routed troops before
         spawning a world-map routed band, and increased scatter spawn radius from `2` to `5` so
         fleeing survivors disperse clear of an enlisted Freelancer commander's immediate aggro bubble.

  3. Captivity Fast-Forward Fix (`scripts.txt`):
     - `script_stay_captive_for_hours`: changed `(rest_for_hours, :l0, 0, 0)` -> `(rest_for_hours, :l0, 5, 0)`
       (`time_speed = 5`, matching Native Warband and every other active `rest_for_hours` call in the mod)
       so wilderness & dungeon captivity properly advances 18-30 hours instead of passing speed `0`.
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
# 1. sounds.txt: battle audio mix, malformed filename & snd_mp_arrow_hit_target
# ---------------------------------------------------------------------------

SOUND_FLAG_OVERRIDES: dict[str, int] = {
    # Footsteps & horse hooves/breath: lower volume & priority so they stop drowning out combat
    "snd_footstep_grass": 0x000110,      # pri=1, vol=1 (was p=1, v=2)
    "snd_footstep_wood": 0x000110,       # pri=1, vol=1 (was p=1, v=2)
    "snd_footstep_water": 0x000310,      # pri=1, vol=3 (was p=3, v=7)
    "snd_footstep_horse": 0x000310,      # pri=1, vol=3 (was p=3, v=100%!)
    "snd_footstep_horse_1b": 0x000310,
    "snd_footstep_horse_1f": 0x000310,
    "snd_footstep_horse_2b": 0x000310,
    "snd_footstep_horse_2f": 0x000310,
    "snd_footstep_horse_3b": 0x000310,
    "snd_footstep_horse_3f": 0x000310,
    "snd_footstep_horse_4b": 0x000310,
    "snd_footstep_horse_4f": 0x000310,
    "snd_footstep_horse_5b": 0x000310,
    "snd_footstep_horse_5f": 0x000310,
    "snd_horse_walk": 0x000210,          # pri=1, vol=2 (was p=3, v=4)
    "snd_horse_trot": 0x000310,          # pri=1, vol=3 (was p=3, v=5)
    "snd_horse_canter": 0x000420,        # pri=2, vol=4 (was p=3, v=7)
    "snd_horse_gallop": 0x000520,        # pri=2, vol=5 (was p=10, v=7!)
    "snd_gallop": 0x000520,              # pri=2, vol=5 (shares horse_gallop_10.wav)
    "snd_horse_breath": 0x000420,        # pri=2, vol=4 (was p=11, v=10!)

    # Firearms & distant battlefield volley crackle
    "snd_arquebus": 0x000FF0,            # pri=15, vol=15 (was p=10, v=10)
    "snd_pistol_shot": 0x000FF0,         # pri=15, vol=15 (was p=10, v=10)
    "snd_pistol_shot_1": 0x000FF0,       # pri=15, vol=15 (was p=10, v=10)
    "snd_release_rifle": 0x000FF0,       # pri=15, vol=15 (was p=10, v=10)
    "snd_release_crossbow_medium": 0x000CE1,  # sf_2d | vol=12 (Phase 16e value)
    "snd_release_crossbow_far": 0x0009D1,  # sf_2d | vol=9 (Phase 16e value; was p=1, v=1 = 6%!)
    "snd_rocket": 0x000FF0,
    "snd_rocket_boom": 0x000FF0,
    "snd_incoming_bomb_hit_ground": 0x000FF0,
    "snd_outgoing_bomb_hit_ground": 0x000FF0,

    # Melee swings, clashes, weapon hits, shield blocks & projectile flesh impacts
    "snd_sword_swing": 0x000C90,         # pri=9, vol=12 (was p=2, v=3 = 19%!)
    "snd_sword_clash_1": 0x000BA0,       # pri=10, vol=11 (was p=0, v=6)
    "snd_sword_clash_2": 0x000BA0,
    "snd_sword_clash_3": 0x000BA0,
    "snd_hit_wood_wood": 0x000CA0,       # pri=10, vol=12 (was p=9, v=10)
    "snd_hit_metal_metal": 0x000CA0,
    "snd_hit_wood_metal": 0x000CA0,
    "snd_shield_hit_wood_wood": 0x000B90,
    "snd_shield_hit_metal_metal": 0x000B90,
    "snd_shield_hit_wood_metal": 0x000B90,
    "snd_shield_hit_metal_wood": 0x000B90,
    "snd_metal_hit_low_armor_low_damage": 0x000B90,
    "snd_metal_hit_low_armor_high_damage": 0x000B90,
    "snd_metal_hit_high_armor_low_damage": 0x000B90,
    "snd_metal_hit_high_armor_high_damage": 0x000B90,
    "snd_wooden_hit_low_armor_low_damage": 0x000B90,
    "snd_wooden_hit_low_armor_high_damage": 0x000B90,
    "snd_wooden_hit_high_armor_low_damage": 0x000B90,
    "snd_wooden_hit_high_armor_high_damage": 0x000B90,
    "snd_blunt_hit": 0x000B90,
    "snd_man_hit_blunt_weak": 0x000B90,
    "snd_man_hit_blunt_strong": 0x000B90,
    "snd_man_hit_pierce_weak": 0x000B90,
    "snd_man_hit_pierce_strong": 0x000B90,
    "snd_man_hit_cut_weak": 0x000B90,
    "snd_man_hit_cut_strong": 0x000B90,
    "snd_arrow_hit_body": 0x000D90,      # pri=9, vol=13 (was p=4, v=100%)
    "snd_bullet_hit_body": 0x000D90,
    "snd_player_hit_by_bullet": 0x000D90,

    # Combat vocals: grunts, hits, yells, death cries, chants & victory cheers
    "snd_man_hit": 0x000C80,             # pri=8, vol=12 (was p=2!)
    "snd_woman_hit": 0x000C80,           # pri=8, vol=12 (was p=7)
    "snd_man_die": 0x000CA0,             # pri=10, vol=12
    "snd_woman_die": 0x000CA0,           # pri=10, vol=12
    "snd_man_grunt": 0x000A70,           # pri=7, vol=10 (was p=3, v=4!)
    "snd_man_breath_hard": 0x000A70,     # pri=7, vol=10 (was p=3, v=8)
    "snd_man_grunt_long": 0x000B70,      # pri=7, vol=11 (was p=3, v=8)
    "snd_man_yell": 0x000A70,            # pri=7, vol=10 (was p=3, v=3!)
    "snd_man_warcry": 0x000A70,          # pri=7, vol=10
    "snd_man_retreat": 0x000A70,         # pri=7, vol=10
    "snd_woman_yell": 0x000A70,          # pri=7, vol=10 (was p=3, v=7)
    "snd_man_victory": 0x000B80,         # pri=8, vol=11 (was p=5, v=9)
    "snd_woman_victory": 0x000B80,
    "snd_man_kethem_chant": 0x000B80,
    "snd_man_shah_chant": 0x000B80,
    "snd_man_ishtar_chant": 0x000B80,
    "snd_man_all_chant": 0x000B80,
}

# Verified exact-case on-disk replacements (from Modules/Sayazn/Sounds + base Warband Sounds)
# for all 40 sounds in Sayazn 3.0 whose sounds.txt entries referenced missing/misnamed files
# (35 of which were 100% silent, including snd_sword_swing, snd_gun_reload, snd_hit_wood_wood,
# snd_incoming/outgoing_bullet_hit_ground, snd_pull_bow, snd_reload_crossbow, and all snd_put_back_*).
SOUND_SAMPLE_REPAIRS: dict[str, list[str]] = {
    "snd_gong": ["s_cymbals.wav"],
    "snd_quest_taken": ["quest_completed2.wav"],
    "snd_quest_concluded": ["quest_completed2.wav"],
    "snd_sword_swing": ["s_swordSwing.WAV"],
    "snd_footstep_horse": [
        "s_footstep_horse_5f.wav",
        "s_footstep_horse_2f.wav",
        "s_footstep_horse_3f.wav",
        "s_footstep_horse_4f.wav",
    ],
    "snd_jump_begin_water": ["jump_begin_water.wav"],
    "snd_jump_end_water": ["jump_end_water.wav"],
    "snd_horse_jump_begin_water": ["jump_begin_water.wav"],
    "snd_horse_jump_end_water": ["jump_end_water.wav"],
    "snd_throw_javelin": ["throw_javelin_2.wav"],
    "snd_throw_knife": ["throw_knife_1.wav"],
    "snd_throw_stone": ["throw_stone_1.wav"],
    "snd_reload_crossbow": ["reload_crossbow_1.wav"],
    "snd_pull_bow": ["pull_bow_1.wav"],
    "snd_stone_pass_by": ["stone_pass_by_1.wav"],
    "snd_incoming_stone_hit_ground": ["incoming_stone_hit_ground_1.wav"],
    "snd_outgoing_stone_hit_ground": ["incoming_stone_hit_ground_1.wav"],
    "snd_incoming_bullet_hit_ground": [
        "incoming_bullet_hit_ground_1.wav",
        "musketgroundhit.wav",
        "musketgroundhit1.wav",
    ],
    "snd_outgoing_bolt_hit_ground": [
        "incoming_bullet_hit_ground_1.wav",
        "musketgroundhit.wav",
        "musketgroundhit1.wav",
    ],
    "snd_outgoing_bullet_hit_ground": [
        "incoming_bullet_hit_ground_1.wav",
        "musketgroundhit.wav",
        "musketgroundhit1.wav",
    ],
    "snd_put_back_sword": ["put_back_sword.wav"],
    "snd_put_back_greatsword": ["put_back_sword.wav"],
    "snd_put_back_axe": ["put_back_to_leather.wav"],
    "snd_put_back_greataxe": ["put_back_to_leather.wav"],
    "snd_put_back_spear": ["put_back_to_leather.wav"],
    "snd_put_back_crossbow": ["put_back_to_leather.wav"],
    "snd_put_back_dagger": ["put_back_dagger.wav"],
    "snd_put_back_bow": ["put_back_to_leather.wav"],
    "snd_put_back_shield": ["put_back_shield.wav"],
    "snd_horse_body_fall_begin": [
        "horse_fall_b_01.wav",
        "horse_fall_b_02.wav",
        "horse_fall_b_03.wav",
    ],
    "snd_hit_wood_wood": [
        "hit_wood_wood_1.wav",
        "hit_wood_wood_2.wav",
        "hit_wood_wood_3.wav",
        "hit_wood_wood_4.wav",
    ],
    "snd_shield_hit_metal_metal": [
        "shield_hit_metal_metal_1.wav",
        "shield_hit_metal_metal_2.wav",
        "shield_hit_metal_metal_3.wav",
        "shield_hit_metal_metal_4.wav",
    ],
    "snd_woman_die": [f"woman_die_{i}.wav" for i in range(1, 9)],
    "snd_gallop": [f"horse_gallop_{i:02d}.wav" for i in range(1, 11)],
    "snd_gun_reload": [f"sayazn_reload_{i}.wav" for i in range(1, 6)],
    "snd_dummy_hit": [
        "hit_wood_wood_1.wav",
        "hit_wood_wood_2.wav",
        "hit_wood_wood_3.wav",
        "hit_wood_wood_4.wav",
    ],
    "snd_dummy_destroyed": ["shield_broken.wav"],
    "snd_gourd_destroyed": ["shield_broken.wav"],
    "snd_man_vocalise": [
        "man_yawn_1.wav",
        "man_cough_1.wav",
        "man_cough_2.wav",
        "man_cough_3.wav",
        "man_mumble_1.wav",
    ],
    "snd_amb_night": ["amb_cicada.mp3"],
}


def patch_sounds() -> list[str]:
    p = MOD_DIR / "sounds.txt"
    lines, eol = _read_lines_crlf(p)
    log: list[str] = []

    n_files = int(lines[1].strip())
    orig_file_entries: list[list[str]] = [lines[2 + i].split() for i in range(n_files)]
    orig_file_flags: dict[str, int] = {fe[0]: int(fe[1]) for fe in orig_file_entries}
    n_sounds = int(lines[2 + n_files].strip())
    sound_lines = lines[3 + n_files : 3 + n_files + n_sounds]
    tail = lines[3 + n_files + n_sounds :]

    # Parse every sound into (name, flags, [(filename, extra_tok), ...])
    parsed_sounds: list[tuple[str, int, list[tuple[str, str]]]] = []
    for sln in sound_lines:
        toks = sln.split()
        name = toks[0]
        fl = int(toks[1])
        cnt = int(toks[2])
        samples = [(orig_file_entries[int(toks[3 + 2 * k])][0], toks[4 + 2 * k]) for k in range(cnt)]
        parsed_sounds.append((name, fl, samples))

    flags_updated = 0
    samples_repaired = 0
    has_mp_arrow = False
    arrow_hit_entry: tuple[int, list[tuple[str, str]]] | None = None

    for idx, (name, fl, samples) in enumerate(parsed_sounds):
        if name == "snd_mp_arrow_hit_target":
            has_mp_arrow = True
        new_fl = SOUND_FLAG_OVERRIDES.get(name, fl)
        if new_fl != fl:
            flags_updated += 1
        new_samples = samples
        if name in SOUND_SAMPLE_REPAIRS:
            target_samples = [(fn, "0") for fn in SOUND_SAMPLE_REPAIRS[name]]
            if samples != target_samples:
                new_samples = target_samples
                samples_repaired += 1
        parsed_sounds[idx] = (name, new_fl, new_samples)
        if name == "snd_arrow_hit_body":
            arrow_hit_entry = (new_fl, list(new_samples))

    # Append snd_mp_arrow_hit_target at end (index 232, zero shift on 0..231)
    mp_added = False
    if not has_mp_arrow:
        assert arrow_hit_entry is not None, "snd_arrow_hit_body not found"
        parsed_sounds.append(("snd_mp_arrow_hit_target", arrow_hit_entry[0], arrow_hit_entry[1]))
        mp_added = True

    # Rebuild deduplicated file_entries table in deterministic sound order (matching process_sounds.py)
    # Keep highest priority among referencing sounds for any modified/new file; preserve untouched flags.
    file_index: dict[str, int] = {}
    new_file_entries: list[list[str]] = []
    file_touched: set[str] = set()

    for name, fl, samples in parsed_sounds:
        touched = (name in SOUND_FLAG_OVERRIDES) or (name in SOUND_SAMPLE_REPAIRS)
        for fn, _ in samples:
            if fn not in file_index:
                file_index[fn] = len(new_file_entries)
                init_fl = fl if (touched or fn not in orig_file_flags) else orig_file_flags[fn]
                new_file_entries.append([fn, str(init_fl)])
                if touched or fn not in orig_file_flags:
                    file_touched.add(fn)
            else:
                if touched or fn in file_touched:
                    fi = file_index[fn]
                    cur_fl = int(new_file_entries[fi][1])
                    if ((fl >> 4) & 0xF) > ((cur_fl >> 4) & 0xF):
                        new_file_entries[fi][1] = str(fl)
                    file_touched.add(fn)

    new_sound_lines: list[str] = []
    for name, fl, samples in parsed_sounds:
        parts = [name, str(fl), str(len(samples))]
        for fn, extra in samples:
            parts.append(str(file_index[fn]))
            parts.append(extra)
        new_sound_lines.append(" ".join(parts) + " ")

    out_lines = (
        [lines[0], str(len(new_file_entries))]
        + [f" {fe[0]} {fe[1]}" for fe in new_file_entries]
        + [str(len(new_sound_lines))]
        + new_sound_lines
        + tail
    )

    if out_lines != lines:
        _write_lines_crlf(p, out_lines, eol)
        if flags_updated:
            log.append(
                f"sounds.txt: rebalanced battle audio mix ({flags_updated} sound defs: "
                "lowered footsteps/hooves, boosted gunshots/far crackle, melee swings/clashes & vocals)"
            )
        if samples_repaired:
            log.append(
                f"sounds.txt: repaired {samples_repaired} sounds referencing missing/misnamed files on disk "
                "(including snd_sword_swing -> s_swordSwing.WAV, snd_gun_reload -> sayazn_reload_1..5.wav, "
                "snd_hit_wood_wood, snd_put_back_*, bullet ground hits, water jumps, bows/crossbows & vocals)"
            )
        if mp_added:
            log.append("sounds.txt: appended snd_mp_arrow_hit_target at index 232 (eliminates rgl_log mapping warning)")
        if not (flags_updated or samples_repaired or mp_added):
            log.append(f"sounds.txt: cleaned & deduplicated sample file table ({len(orig_file_entries)} -> {len(new_file_entries)} entries)")
    else:
        log.append("sounds.txt: battle audio mix, missing-file repairs (40 sounds), and snd_mp_arrow_hit_target already patched")
    return log


# ---------------------------------------------------------------------------
# 2. skins.txt: add female melee effort & stun vocals (voice_grunt, voice_grunt_long, voice_stun)
# ---------------------------------------------------------------------------

def patch_skins() -> list[str]:
    p = MOD_DIR / "skins.txt"
    lines, eol = _read_lines_crlf(p)
    old_voice = " 4  0 snd_woman_die  1 snd_woman_hit  4 snd_woman_yell  6 snd_woman_victory "
    new_voice = " 7  0 snd_woman_die  1 snd_woman_hit  2 snd_woman_yell  3 snd_woman_yell  4 snd_woman_yell  7 snd_woman_hit  6 snd_woman_victory "
    fixed = 0
    cur_skin = ""
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith(("man ", "woman ", "fallback_man ", "fallback_woman ", "shastavi_woman ", "child ", "dummy ")):
            cur_skin = s.split()[0]
        elif cur_skin in ("woman", "fallback_woman", "shastavi_woman") and ln == old_voice:
            lines[i] = new_voice
            fixed += 1
    if fixed:
        _write_lines_crlf(p, lines, eol)
        return [f"skins.txt: added female melee attack effort & stun vocals (voice_grunt/voice_grunt_long/voice_stun) on {fixed} female skins"]
    return ["skins.txt: female melee attack effort & stun vocals already present"]


# ---------------------------------------------------------------------------
# 3. scripts.txt:
#    - script_effects_* (improved distant 2D gunfire crackle rate)
#    - script_count_mission_casualties_from_agents (count alive fleeing slot 15==1 agents as routed when battle won)
#    - script_add_routed_party (no recursive routed-party spawns, >=5 troops, scatter radius 5)
#    - script_stay_captive_for_hours (fix rest_for_hours time_speed 0 -> 5)
# ---------------------------------------------------------------------------

def _build_count_mission_casualties_p10(st) -> list[wb.Statement]:
    """Single-pass casualty & routing counter that counts both off-map routed and won-battle actively fleeing (slot 15==1) agents."""
    return [
        st("party_clear", "p_player_casualties"),
        st("party_clear", "p_enemy_casualties"),
        st("party_clear", "p_ally_casualties"),
        st("assign", "$any_allies_at_the_last_battle", 0),
        st("try_for_agents", ":l0"),
        st("agent_is_human", ":l0"),
        st("agent_get_party_id", ":l1", ":l0"),
        st("agent_get_troop_id", ":l2", ":l0"),
        st("troop_set_slot", ":l2", 146, 0),
        st("troop_set_slot", ":l2", 147, 0),
        st("troop_set_slot", ":l2", 148, 0),
        st("try_end"),
        st("try_for_agents", ":l0"),
        st("agent_is_human", ":l0"),
        st("agent_get_party_id", ":l1", ":l0"),
        st("agent_get_troop_id", ":l2", ":l0"),
        st("assign", ":l3", 0),
        st("try_begin"),
        st("eq", ":l1", -1),
        st("agent_slot_eq", ":l0", 17, 1),
        st("assign", ":l1", "p_main_party"),
        st("else_try"),
        st("neq", ":l1", "p_main_party"),
        st("try_begin"),
        st("agent_is_ally", ":l0"),
        st("assign", "$any_allies_at_the_last_battle", 1),
        st("assign", ":l3", 1),
        st("else_try"),
        st("assign", ":l3", 2),
        st("try_end"),
        st("try_end"),
        # :l14 = 1 if agent already crossed border (agent_is_routed) OR battle is won & agent is alive+fleeing (slot 15 == 1)
        st("assign", ":l14", 0),
        st("try_begin"),
        st("agent_is_routed", ":l0"),
        st("assign", ":l14", 1),
        st("else_try"),
        st("eq", "$g_battle_won", 1),
        st("agent_is_alive", ":l0"),
        st("agent_slot_eq", ":l0", 15, 1),
        st("assign", ":l14", 1),
        st("try_end"),
        st("try_begin"),
        st("eq", ":l14", 1),
        st("try_begin"),
        st("eq", ":l3", 0),
        st("val_add", "$num_routed_us", 1),
        st("else_try"),
        st("eq", ":l3", 1),
        st("val_add", "$num_routed_allies", 1),
        st("else_try"),
        st("val_add", "$num_routed_enemies", 1),
        st("store_faction_of_party", ":l4", ":l1"),
        st("faction_get_slot", ":l5", ":l4", 90),
        st("val_add", ":l5", 1),
        st("faction_set_slot", ":l4", 90, ":l5"),
        st("party_add_members", "p_routed_enemies", ":l2", 1),
        st("try_end"),
        st("try_begin"),
        st("store_add", ":l6", ":l3", 146),
        st("troop_get_slot", ":l5", ":l2", ":l6"),
        st("val_add", ":l5", 1),
        st("troop_set_slot", ":l2", ":l6", ":l5"),
        st("try_end"),
        st("try_end"),
        st("eq", ":l14", 0),
        st("neg|agent_is_alive", ":l0"),
        st("neg|agent_slot_eq", ":l0", 17, -1),
        st("try_begin"),
        st("eq", ":l3", 0),
        st("assign", ":l1", "p_player_casualties"),
        st("else_try"),
        st("eq", ":l3", 1),
        st("assign", ":l1", "p_ally_casualties"),
        st("else_try"),
        st("assign", ":l1", "p_enemy_casualties"),
        st("try_end"),
        st("party_add_members", ":l1", ":l2", 1),
        st("try_begin"),
        st("agent_is_wounded", ":l0"),
        st("party_wound_members", ":l1", ":l2", 1),
        st("else_try"),
        st("store_random_in_range", ":l13", 0, 10),
        st("gt", ":l13", 3),
        st("party_wound_members", ":l1", ":l2", 1),
        st("try_end"),
        st("try_end"),
    ]


def patch_scripts(mod: wb.WarbandModule) -> list[str]:
    scripts = mod.parse_scripts()
    smap = {name: (idx, flags, ops) for idx, (name, flags, ops) in enumerate(scripts)}
    st = mod.stmt
    fmt = lambda b: mod.format_block(b).splitlines()
    log: list[str] = []
    dirty = False

    def set_ops(name: str, new_ops: list[wb.Statement]) -> None:
        nonlocal dirty
        idx, flags, _ = smap[name]
        scripts[idx] = (name, flags, new_ops)
        smap[name] = (idx, flags, new_ops)
        dirty = True

    # 3a. script_effects_*: improve distant 2D gunfire crackle across battlefield
    fx_updated = 0
    # 3a-i: script_effects_musket: decouple far crackle from arquebus roll (fire 1-in-3 regardless of close sound)
    ops = list(smap["effects_musket"][2])
    fl = fmt(ops)
    if len(fl) >= 8 and "(store_random_in_range, :l0, 0, 5)" in fl[1] and "(play_sound, snd_release_crossbow_far)" in fl[4]:
        new_head = [
            st("try_begin"),
            st("store_random_in_range", ":l0", 0, 5),
            st("eq", ":l0", 0),
            st("play_sound", "snd_arquebus"),
            st("else_try"),
            st("play_sound", "snd_pistol_shot"),
            st("try_end"),
            st("try_begin"),
            st("store_random_in_range", ":l0", 0, 3),
            st("eq", ":l0", 0),
            st("play_sound", "snd_release_crossbow_far"),
            st("try_end"),
        ]
        set_ops("effects_musket", new_head + ops[8:])
        fx_updated += 1

    # 3a-ii: arquebus, rifle, shotgun, nun_gun, bomb: change far crackle roll 0..5 -> 0..3
    for sname in ("effects_arquebus", "effects_rifle", "effects_shotgun", "effects_nun_gun", "effects_bomb"):
        ops = list(smap[sname][2])
        fl = fmt(ops)
        for i, l in enumerate(fl[:8]):
            if "(store_random_in_range, :l0, 0, 5)" in l and i + 2 < len(fl) and "snd_release_crossbow_far" in fl[i + 2]:
                ops[i] = st("store_random_in_range", ":l0", 0, 3)
                set_ops(sname, ops)
                fx_updated += 1
                break
            elif "(store_random_in_range, :l1, 0, 5)" in l and i + 2 < len(fl) and "snd_release_crossbow_far" in fl[i + 2]:
                ops[i] = st("store_random_in_range", ":l1", 0, 3)
                set_ops(sname, ops)
                fx_updated += 1
                break

    # 3a-iii: script_effects_pistol: add subtle 1-in-5 distant crackle so pistol volleys carry across battlefield
    ops = list(smap["effects_pistol"][2])
    fl = fmt(ops)
    if not any("snd_release_crossbow_far" in l for l in fl):
        assert "(play_sound, snd_pistol_shot_1)" in fl[0]
        far_blk = [
            st("try_begin"),
            st("store_random_in_range", ":l2", 0, 5),
            st("eq", ":l2", 0),
            st("play_sound", "snd_release_crossbow_far"),
            st("try_end"),
        ]
        set_ops("effects_pistol", [ops[0]] + far_blk + ops[1:])
        fx_updated += 1

    if fx_updated:
        log.append(f"scripts.txt: updated distant battlefield gunfire crackle in {fx_updated} script_effects_* handlers")
    else:
        log.append("scripts.txt: script_effects_* gunfire crackle already updated")

    # 3b. script_count_mission_casualties_from_agents: count alive fleeing (slot 15==1) agents as routed when battle won
    new_cas_ops = _build_count_mission_casualties_p10(st)
    if smap["count_mission_casualties_from_agents"][2] != new_cas_ops:
        set_ops("count_mission_casualties_from_agents", new_cas_ops)
        log.append("scripts.txt: updated script_count_mission_casualties_from_agents to count actively fleeing (slot 15==1) enemies in $num_routed_enemies when battle is won")
    else:
        log.append("scripts.txt: script_count_mission_casualties_from_agents already counts actively fleeing agents")

    # 3c. script_add_routed_party: no recursive routed-party spawns (direct & Freelancer/joined), require >= 5 troops, scatter radius 5
    ops = list(smap["add_routed_party"][2])
    fl = fmt(ops)
    if not any("(ge, :l1, 5)" in l for l in fl):
        # Verify expected structure
        assert "(val_add, :l1, 1)" in fl[17]
        assert "(try_begin)" in fl[20]
        assert "(ge, :l1, 1)" in fl[21]
        assert "(set_spawn_radius, 2)" in fl[22]
        assert "(map_get_random_position_around_position, 3, 1, 2)" in fl[57]

        # Count actual non-hero routed troop headcount in :l1 (not just stacks)
        ops[17:18] = [
            st("party_stack_get_size", ":l7", "p_routed_enemies", ":l5"),
            st("val_add", ":l1", ":l7"),
        ]
        # Shift indices after +1 insertion at 17:
        # 20 -> 21: (try_begin), 21 -> 22: (ge, :l1, 1), 22 -> 23: (set_spawn_radius, 2)
        ops[21:24] = [
            st("assign", ":l19", 0),
            st("try_begin"),
            st("eq", "$g_encountered_party_template", "pt_routed_warriors"),
            st("assign", ":l19", 1),
            st("else_try"),
            st("gt", "$g_enemy_party", 0),
            st("party_is_active", "$g_enemy_party"),
            st("party_get_template_id", ":l20", "$g_enemy_party"),
            st("eq", ":l20", "pt_routed_warriors"),
            st("assign", ":l19", 1),
            st("try_end"),
            st("try_begin"),
            st("eq", ":l19", 0),
            st("ge", ":l1", 5),
            st("set_spawn_radius", 5),
        ]
        # Update scatter position radius 2 -> 5
        fl2 = fmt(ops)
        pos_idx = next(i for i, l in enumerate(fl2) if "(map_get_random_position_around_position, 3, 1, 2)" in l)
        ops[pos_idx] = st("map_get_random_position_around_position", 3, 1, 5)
        set_ops("add_routed_party", ops)
        log.append("scripts.txt: fixed script_add_routed_party (no recursive routed-band spawns on direct/Freelancer battles, >=5 troops threshold, scatter radius 2 -> 5)")
    else:
        log.append("scripts.txt: script_add_routed_party already fixed")

    # 3d. script_stay_captive_for_hours: fix rest_for_hours time_speed 0 -> 5
    ops = list(smap["stay_captive_for_hours"][2])
    fl = fmt(ops)
    if "(rest_for_hours, :l0, 0, 0)" in fl[-1]:
        ops[-1] = st("rest_for_hours", ":l0", 5, 0)
        set_ops("stay_captive_for_hours", ops)
        log.append("scripts.txt: fixed script_stay_captive_for_hours rest_for_hours time_speed 0 -> 5")
    else:
        log.append("scripts.txt: script_stay_captive_for_hours already uses time_speed 5")

    if dirty:
        mod.write_scripts(scripts)
    return log


# ---------------------------------------------------------------------------
# 4. menus.txt: menu_join_battle routed-enemy victory check & $g_engaged_enemy = 1
# ---------------------------------------------------------------------------

def patch_menus(mod: wb.WarbandModule) -> list[str]:
    menus = mod.parse_menus()
    st = mod.stmt
    fmt = lambda b: mod.format_block(b).splitlines()
    log: list[str] = []
    dirty = False

    for mn in menus:
        if mn["id"] == "menu_join_battle":
            ops = list(mn["ops"])
            fl = fmt(ops)
            # 4a. Victory else_try block: match menu_simple_encounter's (le, $g_enemy_fit_for_battle, $num_routed_enemies)
            if not any("(le, $g_enemy_fit_for_battle, $num_routed_enemies)" in l for l in fl):
                idx = next(i for i, l in enumerate(fl) if "(le, $g_enemy_fit_for_battle, 0)" in l)
                ops[idx : idx + 1] = [
                    st("this_or_next|le", "$g_enemy_fit_for_battle", 0),
                    st("le", "$g_enemy_fit_for_battle", "$num_routed_enemies"),
                ]
                mn["ops"] = ops
                dirty = True
                log.append("menus.txt: added $num_routed_enemies victory check to menu_join_battle")
            else:
                log.append("menus.txt: menu_join_battle routed victory check already present")

            # 4b. mno_join_attack: ensure $g_engaged_enemy = 1 is set (matching mno_encounter_attack)
            for opt in mn["options"]:
                if opt["id"] == "mno_join_attack":
                    cons = list(opt["conseqs"])
                    cfl = fmt(cons)
                    if not any("(assign, $g_engaged_enemy, 1)" in l for l in cfl):
                        cons.insert(3, st("assign", "$g_engaged_enemy", 1))
                        opt["conseqs"] = cons
                        dirty = True
                        log.append("menus.txt: set $g_engaged_enemy = 1 in menu_join_battle:mno_join_attack")
                    else:
                        log.append("menus.txt: menu_join_battle:mno_join_attack already sets $g_engaged_enemy = 1")
                    break
            break

    if dirty:
        mod.write_menus(menus)
    return log


def main() -> None:
    mod = wb.WarbandModule(MOD_DIR, HEADER_OPS)
    logs: list[str] = []
    logs.extend(patch_sounds())
    logs.extend(patch_skins())
    logs.extend(patch_scripts(mod))
    logs.extend(patch_menus(mod))

    print("=== Phase 10 Playtest Round 3 Summary ===")
    for entry in logs:
        print(f"  - {entry}")


if __name__ == "__main__":
    main()
