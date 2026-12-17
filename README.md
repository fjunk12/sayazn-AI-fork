# Sayazn 3.0 — Personal Bugfix Fork

Personal bugfix and tooling fork for Mount & Blade: Warband mod **Sayazn 3.0** (by Jacobhinds).

- `original` branch: untouched backup of the original `Sayazn.rar` text/config archive.
- `main` branch: unpacked text/config files in `mod/` plus Warband disassembler, validator, and reproducible patch scripts in `tools/`.

## How to Install

1. Install base **Sayazn 3.0** into your Warband `Modules/Sayazn/` folder as usual (textures, meshes, sounds, music, scenes).
2. Back up your existing `Modules/Sayazn/*.txt` and `Modules/Sayazn/module.ini`.
3. Copy all files from `mod/` in this repository into `Modules/Sayazn/`, overwriting the `.txt` files and `module.ini`.
4. All Phase 1 fixes preserve every existing symbol ID (scripts, troops, items, parties, menus, variables) for maximum save-game compatibility, though a new campaign is still recommended if an existing save already has billion-sized migrating tribes or broken settlement populations.

## Optional: 2.0-Style Lite Mode Toggle

By default, `mod/` ships with the **fixed** Sayazn 3.0 Population, Migrating Tribes, and Ferry Rent systems enabled. If you ever want a 2.0-style fallback with those systems disabled:

```bash
python3 tools/toggle_lite_mode.py --status
python3 tools/toggle_lite_mode.py --disable   # Disable Population, Migrating Tribes & Ferry Rent
python3 tools/toggle_lite_mode.py --enable    # Re-enable fixed 3.0 systems (default)
```

## Tooling (`tools/`)

- `tools/warband.py` — Compiled Warband `.txt` parser, disassembler, cross-file `grep`, serializer, and structural validator (`python3 tools/warband.py validate`).
- `tools/apply_phase1.py` — Reproducible, idempotent Phase 1 patcher (crashes, softlocks, red script/mesh errors).
- `tools/apply_phase2.py` — Reproducible, idempotent Phase 2 patcher (gameplay, quests, morale, banners, arena, custom battles).
- `tools/apply_phase3.py` — Reproducible, idempotent Phase 3 patcher (custom regiments, zero-stat/proficiency troops, bullets, Native leftover strings).
- `tools/apply_phase4_balance.py` — Reproducible, idempotent Phase 4 modernization & firearm balance patcher.
- `tools/toggle_lite_mode.py` — Cleanly toggles Population/Migrating Tribes/Ferry Rent without shifting any IDs.
- `tools/header_operations.py` — Canonical Warband opcode definitions.

## Phase 1 Changelog (Crashes, Softlocks & Red Script/Mesh Errors)

### Tier 1 — Crashes & Softlocks
1. **Viking Conquest CD-Key Prompt & Corrupted `module.ini` Resource Loads (`mod/module.ini`)**:
   - Commented out `operation_set_version = 1166` (Sayazn 3.0 uses 0 VC-only opcodes).
   - Removed hidden `0x1F` control byte from `load_mod_resource = sayazn_ishtar_desert_light` so Kethem desert light armours actually load.
   - Commented out the duplicate `load_mod_resource = sayazn_new_dome_helmet` line.
2. **Battle Corner Teleport On Foot (`mod/mission_templates.txt`)**: Removed the player-teleport + disabled `script_cf_player_attempt_formation` block in `mst_lead_charge` (#70), `mst_village_raid` (#67), and `mst_quick_battle_battle` (#69) so players on foot are never stranded in the corner, messages stay enabled, and formation globals reset properly.
3. **Town Street 64-Clone Explosion, Debug Spam & Sandals Bug (`mod/scripts.txt`, `mod/menus.txt`)**:
   - Fixed `script_init_town_walkers` calling `set_visitors` with `$num_town_walkers` inside the 8-walker loop (64 clones stacked on 8 spawn points) -> `set_visitor`.
   - Removed leftover `"moving to entry point number {reg1}"` debug spam in `script_set_town_walker_destination`.
   - Fixed `script_item_swap_sandal` typo (`val_add :l7, 23` -> `3`) that swapped sandals into `itm_banner_yari` or past `itm_items_end`.
   - Enabled direct Guild Master (`menu_town`) and Village Elder (`menu_village`) meetings without requiring a prior scene visit.
4. **Kasthind Election Unclosable Ballot Softlock (`mod/presentations.txt`, `mod/scripts.txt`)**:
   - Fixed swapped `troop_set_slot` arguments in `prsnt_player_ballot`, fixed button layout/spacing, cleared stale overlay slots, and added a persistent `Cancel` (abstain) button outside the scroll container.
   - Fixed `script_call_election` wiping `trp_player` slot 156 before reading the player's vote, removed debug spam (including uninitialized `reg1`), and guarded invalid `-1` troop IDs.
5. **"Find and Execute Potential Dissidents" Infinite Loop (`mod/menus.txt`, `mod/simple_triggers.txt`)**:
   - Moved `$harsh_threaten_required_hours` / `$harsh_threaten_remaining_hours` resets outside the `else_try` branch in `menu_executions_complete`.
   - Cleared `$auto_enter_town` and `$g_town_visit_after_rest` in both `simple_trigger #114` and `menu_executions_complete`.
6. **1.8 Billion Migrating Tribes & City Population Collapse (`mod/triggers.txt`, `mod/scripts.txt`, `mod/simple_triggers.txt`)**:
   - Fixed `trigger #2`: initialized `:l21`/`:l22`, moved `party_add_members` inside the `(eq, :l20, 2)` block, capped tribe growth (`< 250`), and fixed `:l1` -> `:l5` on line 137.
   - Fixed `script_game_event_simulate_battle` dividing `$g_encountered_party` population by 10 on every AI siege -> `:l22` (the captured center) with a minimum floor of `10`.
   - Wrapped `script_cf_population_party_add_members` and `script_cf_population_add_party_template` population deductions in `try_begin`/`try_end` with floor `0` so callers (including the Recruiter Kit) never abort.
   - Stopped `simple_trigger #137` from double-deducting population on recruiter garrison delivery.
   - Fixed `script_cf_migrate_to_most_prosperous_friendly_town_in_trade_route` overwriting initial prosperity before subtracting.
   - Fixed 3-argument `eq` and duplicate `eq :l12, 28` in `script_center_process_population`.
7. **Settlement Improvement Overflow & Display Bugs (`mod/scripts.txt`, `mod/simple_triggers.txt`, `mod/menus.txt`, `mod/conversation.txt`)**:
   - Fixed `script_calculate_hero_weekly_net_income_and_add_to_wealth` adding maxed improvements to `trp_upgrades` every week (`THIS IS A BUG, PLEASE REPORT :---)`), missing `:l22 = 1` in `else_try`, and reading `:l20` (`p_salt_mine`) instead of `:l21`.
   - Clamped completed improvement levels in `simple_trigger #85` to `[1..3]` / `[1..1]`.
   - Fixed `menu_town` and `menu_village` reading `s30` instead of `s0` for currently-building improvement names.
   - Fixed Chamberlain building dialogs (`#795`, `#817`) passing improvement slot ID `:l4` as a party ID and using `$current_town` instead of `$diplomacy_var`.
8. **Tournament Infinite Loop (`mod/scripts.txt`)**: Fixed `script_jacobhinds_end_tournament_fight` pulling arena spectator town walkers back into `trp_jacobhinds_tournament_array` so 1v1 tournaments cleanly progress to victory (`64 -> 32 -> 16 -> 8 -> 4 -> 2 -> 1`).
9. **Ferry Rent Loop & Airship Exploits (`mod/menus.txt`, `mod/triggers.txt`)**:
   - Clicking `Leave.` on `menu_airship_buy` now relocates the player onto the nearest land tile to prevent re-triggering the water popup.
   - Fixed `mno_boat_travel_repay` to check `gold >= loan + fare`, display the loan in `{reg0}`, and reset `$ship_loan` to `0` after repayment; aligned `mno_boat_travel_pay` fare calculation with its condition.
   - Set `trigger #1` rearm interval from `0.0` to `0.5`.
   - Fixed `menu_castle_besiege` airship bombard slot 74 check (`10` -> `20`).
   - Restricted `menu_simple_encounter:mno_force_surrender` ("Force the enemy ship to surrender") to sea terrain (`7`) with a ship/airship (`slot 74 >= 1`).

### Tier 2 — Red Script & Mesh Errors
10. **`game_event_simulate_battle`**: Added `(party_is_active, :l0)` guard before `(party_slot_eq, :l0, 0, 33)`.
11. **`assign_lords_to_empty_centers`**: Added `(ge, :l7, 0)` guard before `(troop_slot_eq, :l7, 46, 0)`.
12. **`decide_faction_ai`**: Added `(ge, :l3, 0)` guard before `(troop_get_slot, :l60, :l3, 10)`.
13. **Battle Cheer Trigger (`Invalid Agent ID: -1111413008`)**: Added missing `(try_for_agents, :l3) ... (try_end)` loop and fixed swapped `snd_man_victory` / `snd_woman_victory` across all 10 battle mission templates.
14. **Guild Master "Track Down Bandits" (`conversation.txt` #3192–#3193)**: Guarded dead bandit parties with `(gt, :l0, 0)` and `(party_is_active, :l0)`.
15. **Missing Meshes (`item_kinds1.txt`, `meshes.txt`)**: Fixed `itm_sayazn_banner` (`banner_yari` -> `banner_1`), `itm_sayazn_ishtar_boots_black` (`sayazn_ishtar_new_armour_black` -> `sayazn_ishtar_new_armour_brown`), and `mesh_banner_kingdom_3b` (`banner_kingdom_3b` -> `banner_kingdom_3a`).

## Phase 2 Changelog (Gameplay, Quests, Battle Morale, Banners & Custom Battles)

1. **Khaldim Village Recruits (`mod/scripts.txt`)**: Fixed `game_start` lines 178–182 where `fac_culture_7` (Khaldim) was copy-pasted with Gathan (`trp_khergit_*`) troops instead of `trp_khaldim_recruit`..`trp_khaldim_guard`.
2. **Musketeer Instant-Routing & Morale Tuning (`mod/mission_templates.txt`, `mod/scripts.txt`)**:
   - Across all 10 battle mission templates, added missing `(set_fixed_point_multiplier, 100)` before the close-quarters enemy check (previously `try_for_agents` radius `1000` acted as `1,000 meters` whenever fixed-point was `1`, routing entire musket armies at battle start!).
   - Tightened melee-proximity radius to `7.0m` (`700`), tuned drain from `-3000/s` to `-1000/s` (keeping Sayazn's square-formation mechanic meaningful without instant 3-second routs), and exempted bayonet-armed elite `trp_khaldim_guard` (Gvardiya).
   - Raised `script_decide_run_away_or_not` initial battle grace period from `4s` to `15s`.
3. **Banner Selection & Display Mismatch (`mod/presentations.txt`, `mod/scripts.txt`)**:
   - Fixed `prsnt_banner_selection` multiplying page number by `17` instead of `16`, removed leftover `"PLAYER BANNER NUMBER"` debug spam, and mapped clicked `mesh_banner_*` indices 1-to-1 onto `spr_banner_*`.
   - Added exact piecewise `spr_banner_*` -> `mesh_arms_*` mapping in `script_agent_troop_get_banner_mesh` so all 208 overlapping banners match 1-for-1 across selection, shields/armor, and world-map heraldic flags (zero ID shifts).
4. **Arena Periodic FPS Stutter (`mod/mission_templates.txt`)**: Capped the `mst_arena_melee_fight` trigger `#10` spawn-point search from `10,000` iterations (which ran every 0.2s on compact custom arenas) to `24` iterations with a `6m` min distance.
5. **Freelancer Join/Leave Relation Exploit (`mod/scripts.txt`)**: Required at least `14` days of service in `script_event_player_discharge` before awarding the `+5` faction/lord relation bonus.
6. **Starting Merchant Lingering After 31-Assassins Quest (`mod/menus.txt`, `mod/conversation.txt`)**: Guarded tavern merchant spawning with `(neg|check_quest_finished, qst_defeat_assassins)`, set `$g_merchant_has_joined = 1` upon completing `dlg #330`, and blocked startup merchants from falling through to `"Any orders, sir?"` (`dlg #2994`).
7. **Custom Battles Cleanup (`mod/scripts.txt`, `mod/presentations.txt`)**: Initialized `:l7 = 0` in `script_spawn_quick_battle_army` and added `(reset_visitors)` after all 4 `(modify_visitors_at_site, :l17)` calls in `prsnt_game_custom_battle_designer`.

## Phase 3 Changelog (Troops, Items, Balance & Polish)

1. **Custom Regiments Complete Repair (`mod/troops.txt`)**:
   - Increased `skl_inventory_management` from `2` to `10` on all 7 `trp_custom_troop_*_selection` troops so all 50–64 items (including boots, gloves, cartridges, arrows, and horses) appear in the in-game equipment screen.
   - Populated proper Level-20 attributes, weapon proficiencies, and role-appropriate combat skills on all 7 base `trp_custom_troop_*` troops.
2. **Zero-STR & Zero-Melee-Proficiency Combat Troops (`mod/troops.txt`)**:
   - Assigned tier-scaled attributes to all 18 combat troops that had `STR = 0` (including Provincial musketeers, Zeldansir warriors, and Kasthind Lancers).
   - Assigned tier-scaled melee proficiencies (`1H`/`2H`/`Polearm`) to all 27 mid/high-tier combat troops that had `0/0/0` melee proficiency (including Sayaznid Special Regiments, Khaldim Musketeers, and Sengahid Warrior Nuns / Bhikkhuni / Abbatissa).
3. **Non-Retrievable Musket Bullets (`mod/item_kinds1.txt`)**: Added `itp_no_pick_up_from_ground` (`0x2000000000`) to `itm_cartridges`, `itm_cartridge_scattershot`, `itm_dummy_bullet`, `itm_cartridges_large`, `itm_sayazn_fire_bullets`, and `itm_lee_enfield_cartridge`.
4. **Native Warband Leftover Strings (`mod/quick_strings.txt`, `mod/strings.txt`, `mod/conversation.txt`)**: Replaced leftover Native faction labels (`Swadians` -> `Sayaznids`, `Vaegirs` -> `Provincials`, `Khergits` -> `Gathans`, `Nords` -> `Ishtaris`, `Rhodoks` -> `Gashajini`, `Sarranids` -> `Kasthindi`) and `Calradia`/`Calradian` references with `Kharisir`/`Kharisiri`.

## Phase 4 Changelog (Modernization & Firearm Rebalance)

1. **Modern Rifle Rebalance (`mod/item_kinds1.txt`)**: Replaced 10-round 100-damage semi-auto stats with historically grounded breech-loader / 3-round repeater stats so modernized nations retain a meaningful advantage (~1.5x faster reload, higher accuracy & punch) without wiping out smoothbore armies 6:1:
   - `itm_martini_henry_rifle_bayonet` (line infantry): mag `10 -> 1`, reload `58 -> 55`, pierce dmg `100 -> 80`, accuracy `94 -> 92`.
   - `itm_martini_henry_rifle` (elite guard): mag `10 -> 3`, reload `78 -> 56`, pierce dmg `100 -> 82`, accuracy `94`.
   - `itm_krag_carbine` (cavalry): mag `10 -> 3`, reload `45`, pierce dmg `100 -> 76`, accuracy `78 -> 80`.
   - `itm_krag_carbine_accurate` (sharpshooter): mag `10 -> 3`, reload `35 -> 38`, pierce dmg `100 -> 84`, accuracy `100 -> 96`.
2. **Khaldim Modernization Unlock (`mod/scripts.txt`)**: Removed the hardcoded `(faction_set_slot, fac_kingdom_7, 101, 1)` lockout in `game_start:75` so Khaldim can actually modernize instead of staying pre-modern forever.
3. **Modern Ishtar Roster Activated (`mod/scripts.txt`)**: Fixed unreachable dead code in `script_faction_set_modern` so Imaz Ishtar, Zanj Ishtar, Ishtar, and Ishtari Rebels all receive their dedicated `pt_kingdom_modern_ishtar_reinforcements` instead of smoothbore mercenaries.
4. **Freelancer Desertion Fix (`mod/scripts.txt`)**: Removed stray `(faction_set_slot, :l0, 101, 0)` from `script_event_player_deserts` so deserting never wipes a faction's modernization flag.
5. **Small & Tall Nations Can Modernize (`mod/scripts.txt`)**: Updated `script_cf_faction_process_modernisation` so factions modernize at either `total >= 200` (large empires) OR `average >= 12.0` improvement points per owned settlement (allowing smaller well-developed nations like Khaldim, Gathan, Gashajin, Kasthind, Qara-Kuttan, Ishtar, and Sengahid to modernize too).
6. **Modern Troop Upgrade Paths & Recruitment Slots (`mod/troops.txt`, `mod/scripts.txt`)**:
   - Connected missing upgrade paths: `trp_modern_desert_infantry_1 -> infantry_2`, `trp_modern_ishtar_infantry_1 -> infantry_2`, `trp_rhodok_modern_infantry -> trp_rhodok_modern_light_infantry`, and `trp_sarranid_modern_cavalry -> trp_sarranid_modern_carbine`.
   - Fixed Kasthind modern cavalry recruitment slot (`49`) to `trp_sarranid_modern_cavalry` and preserved Revolutionaries' dedicated `trp_new_model_*` recruitment slots on modernization.