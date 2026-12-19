# Sayazn 3.0 — Personal Bugfix Fork

Personal bugfix and tooling fork for Mount & Blade: Warband mod **Sayazn 3.0** (by Jacobhinds).

- `original` branch: untouched backup of the original `Sayazn.rar` text/config archive.
- `main` branch: unpacked text/config files in `mod/` plus Warband disassembler, validator, and reproducible patch scripts in `tools/`.

## How to Install

1. Install base **Sayazn 3.0** into your Warband `Modules/Sayazn/` folder as usual (textures, meshes, sounds, music, scenes).
2. Back up your existing `Modules/Sayazn/*.txt` and `Modules/Sayazn/module.ini`.
3. Copy all files from `mod/` in this repository into `Modules/Sayazn/`, overwriting the `.txt` files and `module.ini`.
4. All fixes across Phases 1–16 preserve every existing symbol ID (scripts, troops, items, parties, menus, variables, strings, scenes, actions, tableaus, skins, sounds `0..231`) for maximum save-game compatibility, though a new campaign is still recommended for clean aristocracy/family-tree, garrison-cap, and starting-banner initialization.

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
- `tools/apply_phase5_deep_audit.py` — Reproducible, idempotent Phase 5 deep-audit patcher (86 troops, 7 party templates, 51 items/shops, scripts, triggers, menus, dialogs, presentations, mission templates, strings).
- `tools/apply_phase6_polish.py` — Reproducible, idempotent Phase 6 deep-audit & polish patcher (animations, weapon swings, town walkers, aristocracy/family trees, Shastavi/Kasthind campaigns, Banditry, arenas, prisons, naval props, logic-bug sweep, lore & in-game guides).
- `tools/apply_phase7_playtest.py` — Reproducible, idempotent Phase 7 playtest bugfix & performance patcher (microstutters, `simulate_battle:534`, Faction Notes white box, Queen Shastavi/monarch/lord banners, Freelancer Banditry, missing music & anim warnings).
- `tools/apply_phase8_reddit_audit.py` — Reproducible, idempotent Phase 8 Reddit deep-audit patcher (garrison caps, inverted revolution trigger, Kasthind elections, tournament menus, sitting NPC dialogue camera, vassal/sea map icon, shotgun effects, troop proficiencies, skins).
- `tools/apply_phase9_playtest2.py` — Reproducible, idempotent Phase 9 Playtest Round 2 patcher (`banner_kingdom_4c`, troop tree layout/overflow, 400+ battle script warnings, lost-battle-as-win casualty doubling, Freelancer leave quest, siege wave balance, battle/map microstutters, female proportions/clipping/riding animations, scavengeable cartridges).
- `tools/apply_phase10_playtest3.py` — Reproducible, idempotent Phase 10 Playtest Round 3 patcher (battle audio mix & distant musket fire, 40 missing/misnamed sound repairs incl. weapon swings & gun reloads, melee swings/clashes/vocals, female melee grunts, `snd_mp_arrow_hit_target` warning, endless Freelancer routing pursuit loop, captivity `rest_for_hours` speed fix).
- `tools/apply_phase11_polearms_and_log.py` — Reproducible, idempotent Phase 11 patcher (49 upgraded pikemen/spearmen 1H sidearms, close-quarters polearm-to-sidearm switching AI across 15 battle/siege/naval MTs, dual-deathcam conflict & fixed-point leak fix, Native texture/material fallbacks, 12 scene prop collision bodies & falling-leaf particle mesh fix).
- `tools/apply_phase12_playtest4.py` — Reproducible, idempotent Phase 12 Playtest Round 4 patcher (looter early-escape free-victory exploit & riderless-horse defeat fix, Freelancer commander-defeat `qst_freelancer_captured` rejoin quest & XP/rank preservation, battle `O(N^2)` & world-map AI microstutter elimination).
- `tools/apply_phase13_playtest5.py` — Reproducible, idempotent Phase 13 Playtest Round 5 patcher (unarmored `man_body` shirt-clipping fix in `module.ini`, `dlga_looter_leader_1:looter_leader_2` Invalid Troop ID error fix, and missing male face texture fallbacks in `script_cf_item_add_skin`).
- `tools/apply_phase14_troops_and_note.py` — Reproducible, idempotent Phase 14 patcher (level/role-scaled stat & proficiency normalization for under-statted regular combat troops and `prsnt_troop_note` blank `Equipments:` grid fix).
- `tools/apply_phase15_horses_and_battle_perf.py` — Reproducible, idempotent Phase 15 patcher (Native Warband `anim_human_02` horse riding animations for males & females, battle `field_tactics`/`T41`/order-panel throttling, 1-pass `form_infantry` shield-wall & `get_first_formation_member` early exits, and musket volley particle overdraw trim).
- `tools/apply_phase16_playtest6.py` — Reproducible, idempotent Phase 16 Playtest Round 6 patcher (town street exit RGL CTD, bannermen sidearms, horseback weapon flags, market price normalization, distance-tiered gunfire audio).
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

## Phase 5 Changelog (Full Codebase Deep Audit — Troops, Shops, Scripts, Triggers, Menus & UI)

1. **Troop Roster Audit (`mod/troops.txt`, `mod/party_templates.txt`)**:
   - Fixed 86 troops with missing firearm ammo, missing melee sidearms, missing boots/armor/horse guarantees, `tf_mounted` on foot soldiers, or zero weapon/combat skills (including Gathan/Qara-Shajan musketeers, Khaldim/Sayazn/Ishtar/Revolutionary specialists, and modern regiments).
   - Fixed 7 broken reinforcement/garrison party templates (including `pt_kingdom_10_reinforcements_*` New Model troops and `script_faction_set_modern` for Revolutionaries).
2. **Item, Weapon & Shop Economy Audit (`mod/item_kinds1.txt`, `mod/scripts.txt`)**:
   - Patched 51 items (restored missing `itp_merchandise` and faction availability flags for faction officer uniforms/weapons, cleaned up Native Calradian clutter, fixed broken firearm/bayonet/melee stats).
   - Fixed `script_refresh_center_weaponsmiths` so weapon shops stock their faction's firearms, bayonets, and officer gear reliably.
3. **Scripts, Triggers, Menus, Dialogs, Presentations & Mission Templates (`mod/simple_triggers.txt`, `mod/menus.txt`, `mod/conversation.txt`, `mod/presentations.txt`, `mod/mission_templates.txt`, `mod/strings.txt`, `mod/quick_strings.txt`)**:
   - Audited and fixed script/trigger/menu/dialog/presentation/mission-template bugs across settlements, recruitment, diplomacy, quests, custom battles, and UI strings.

## Phase 6 Changelog (Animations, Aristocracy, Campaigns, Arenas, Prisons, Logic Bugs & Polish)

1. **Animations, Weapons, Town Walkers & `module.ini` (`mod/actions.txt`, `mod/item_kinds1.txt`, `mod/troops.txt`, `mod/module.ini`)**:
   - Fixed `crouch_ready_pistol` backwards frame typo (`22500..22210` -> `22500..22515`) so crouching with pistols no longer plays rifle/crossbow animations.
   - Restored smooth Native gallop on `ride_4` (replacing the frozen upright 2-second gallop).
   - Enabled `display_wp_firearms = 1` in `module.ini` and removed duplicate `load_resource = ani_man_walk`.
   - Fixed `itm_hatchet` and `itm_hand_axe` to use overhead chop (`itcf_overswing_onehanded`) instead of stab (`itcf_thrust_onehanded`).
   - Added full polearm swings + proper cut swing damage (`30–34c`) to 11 thrust-only halberds, poleaxes, and glaives.
   - Added `tf_guarantee_boots | tf_guarantee_armor` to all 28 `trp_town_walker_*` and musician troops (plus `tf_female` on the 13 female entries) so town walkers never spawn naked, barefoot, or with male bodies.
2. **Aristocracy, Family Trees & Female-Skin Detection (`mod/scripts.txt`)**:
   - Fixed catastrophic 57-troop lady-pointer overflow in `script_initialize_aristocracy` (previously walked past `trp_heroes_end` into 30 castle seneschals and desynced noble families across kingdoms starting at Imaz Ishtar). Explicitly bounds each kingdom's lady slice, skips 0-lady factions, and fixes female elder lords' daughter parent links (`trp_knight_4a_3`, `trp_knight_4b_8`, `trp_knight_7_2`).
   - Fixed `script_dplmc_store_is_female_troop_1_troop_2` (`reg0` typo -> `:l2`/`:l3`) and `script_dplmc_store_troop_is_female_reg` so `fallback_woman` (40 ladies + 4 female knights) and `shastavi_woman` normalize to `1` across courtship, weddings, and family checks.
   - Fixed 2 swapped `(faction_get_slot, :l16, 11, $g_talk_troop_faction)` calls in `script_npc_decision_checklist_marry_female_pc`.
3. **Queen Shastavi, Kasthind Elections & Campaign Fixes (`mod/scripts.txt`, `mod/simple_triggers.txt`, `mod/menus.txt`, `mod/factions.txt`)**:
   - Fixed `script_set_player_kingdom_7` reverting `fac_culture_7` to Gathan troops and transferring only 1 of 10 Khaldim ladies (which made throne-room ladies treat Queen Shastavi like a foreign conqueror).
   - Fixed Shastavi menus (`shastavi_4` ambition, `story_part_2`/`3` uninitialized strings/registers) and extended the Gathan quest window from 7 days (`168h`) to 10 days (`240h`) to match the letter text (`simple_trigger #152` & `menu_town:mno_town_tavern`).
   - Fixed Kasthind re-election loss (`script_election_depose_player` + `script_call_election` + `set_player_kingdom_6` slot `52 -> 49`) to reactivate `fac_kingdom_6`, restore `$players_kingdom`, and assign the new elected leader.
   - Fixed `menu_castle_taken` division-by-zero (`100/0`, `500/0`) in all 4 sacking/exterminate options; fixed `menu_requested_castle_granted_to_player_husband` softlock (missing `change_screen_return`); fixed `menu_rebellion_in_cur_town` applying relation hit to `$g_talk_troop` instead of the town lord; fixed `menu_choose_skill` gender tautology and `fallback_man`/`fallback_woman` character-creation paths.
   - Fixed `simple_trigger #86` (`party_set_slot` -> `call_script` for prosperity), guarded `#87` against empty reinforcement templates, fixed `#90` Ishtari shrine condition, and fixed `script_give_center_to_faction_aux:31` (`:l2` faction -> `:l5` lord).
   - Capitalized `fac_kingdom_4a` (`Zanj_ishtar` -> `Zanj_Ishtar`) and guarded `$campaign_speed <= 0` in `script_game_get_party_speed_multiplier`.
4. **Banditry & Regiment Recruitment (`mod/menus.txt`, `mod/strings.txt`)**:
   - Exempted hired mercenaries (`$players_kingdom > 0`) from accumulating Banditry across 4 menus; removed village relation lockout from `mno_recruit_bandits` and capped bandit recruitment to `min(25, free_capacity)`; added visible `Banditry: {reg13}` to `menu_character_report` (and fixed `{reg63?Queen:King}` inversion).
   - Fixed 16 missing `this_or_next|` flags before `disable_menu_option` across `menu_recruit_regiment_menu` and `menu_recruit_kasthind_mercenary_menu` (eliminating the free-regiment exploit and party-cap overflow), unlocked `mno_recruit_veterans` for Ishtar towns, and added capacity check to `menu_recruit_ishtar_veterans`.
5. **Arenas, Prisons, Scenes, Naval Props & Global Logic-Bug Sweep (`mod/conversation.txt`, `mod/mission_templates.txt`, `mod/scripts.txt`, `mod/scenes.txt`, `mod/scene_props.txt`)**:
   - Fixed **Arena Ceiling Instant-Loss** (`dlg#3440`): now launches `mst_arena_melee_fight` in the town's real arena scene with player spawned on `32..39`, practice weapons/tunics assigned, and `mst_arena_melee_fight`/`menu_town` return sparring entries fixed (`35/36` & `43/44` -> `56/57`). Fixed tournament forfeit (`mst_jacobhinds_tournament` T03) and `mst_jacobhinds_arena_melee_fight` script calls.
   - Restricted all 8 random prison pools in `script_game_start` to working Native prison scenes (`scn_town_1_prison..scn_town_23_prison`), fixed merchant faction local typo (`:l19 -> :l20`) and generic town walls; updated `mst_castle_visit` T01 to recognize every Sayazn faction's prison guard (`slot 51`) for dungeon keys.
   - Fixed `script_setup_random_scene` so forest battles no longer fall back to treeless steppe and `scn_random_scene_plain_3` is reachable; fixed 2 corrupted 49-char hex terrain codes in `scenes.txt` (`scn_random_scene_steppe_forest`, `scn_multi_scene_4`).
   - Fixed naval battle ship hull-damage tracking (`spr_klabautermann_ship1` T1/T2 resolving prop instance IDs to ship slot indices, `script_cf_object_set_damage` off-by-one skipping ship slot `#0`, and resetting `$g_flammable_object_slot = 0` at mission start in `mst_ship_battle` / `mst_quick_battle_sea`) and fixed `spr_sayazn_airship_new` T0 uninitialized material & duplicate `fac_kingdom_10` branch.
   - Eliminated all remaining contradictory `eq` / tautological `this_or_next|neq` logic bugs across the entire module (`select_battle_tactic_aux`, `set_class_speed`, `child_hair_init`, `calculate_center_assailability_score` / `_dk2`, `dlg#3622`, and `multiplayer_find_spawn_point`).
6. **Lore, Rumors, Pretenders & In-Game Guides (`mod/conversation.txt`, `mod/scripts.txt`, `mod/strings.txt`, `mod/quick_strings.txt`, `mod/info_pages.txt`, `mod/Mod-Specific Key Bindings.txt`)**:
   - Fixed `script_get_rumor_to_s61:76` gibberish rumors (`str_store_string` -> `str_store_troop_name`) and guarded `dlg#3191` against dead bounty parties (fixing stale `"Tools"` dialogue).
   - Fixed pretender story (`dlg#1242/1247-1249`) and monarch response (`dlg#1891-1892`) string offsets (fixing High King Pittash calling himself Hammarand and Empress Jutam mentioning Rhodoks), rewrote remaining Native pretender/monarch/companion (`npc5`/`npc6`)/custom-battle lore strings, aligned `str_kingdom_*_adjective` entries, and fixed `"They agrees"` -> `"They agree"`.
   - Added concise Sayazn guides to in-game **Notes -> Concepts** (`info_pages.txt`: Battle Hotkeys & Square Formation, Modernization, Banditry, and Order of Sengahid recruitment) and clarified `T = Form Square` in `Mod-Specific Key Bindings.txt`.

## Phase 7 Changelog (Playtest Diagnostics, Banners, Faction Notes & Microstutter Fixes)

1. **`script_game_event_simulate_battle:534` (`OPCODE 2204: Invalid Party ID: -1`, `mod/scripts.txt`)**:
   - Replaced `troop_get_slot :l79, :l32, 10` + `store_faction_of_party :l49, :l79` (which errored whenever a conquering AI lord had no active party at siege conclusion) with `(ge, :l32, 0)` + `(store_troop_faction, :l49, :l32)`, fixed the Sengahid proximity check `(party_slot_eq, :l75, 61, fac_kingdom_8)`, and clamped the divisor `>= 1`.
2. **Faction Notes White Box & Troop Tree Missing Textures (`mod/tableau_materials.txt`, `mod/scripts.txt`)**:
   - Replaced non-existent `pic_arms_1` sample material, `0xFFFFFFFF` white fill, and broken `mesh_pic_arms_*` references in `tab_faction_note_mesh` and `tab_faction_note_mesh_for_menu` with `tableau_with_transparency` (`1024x1024`, `200x200`) rendering each faction's real `slot 15` kingdom banner cleanly on parchment (eliminating the white rectangle and both `Unable to find material pic_arms_1` warnings).
   - Updated `script_prsnt_culture_troop_tree` to also display real faction banners instead of `mesh_pic_arms_1`.
3. **Queen Shastavi, Monarch & World-Map Lord Banners (`mod/scripts.txt`, `mod/tableau_materials.txt`)**:
   - Extended `script_agent_troop_get_banner_mesh` and `tab_faction_note_mesh_banner` from `spr_banner_10_20 + 1` to `spr_banner_kingdom_10 + 1` so all 13 monarchs (including Queen Shastavi) display their royal banners in battle and Notes instead of falling back.
   - Fixed `script_get_banner_mesh_for_party` returning raw `slot 13` scene-prop IDs (`spr_banner_*`) as mesh IDs into `tab_heraldic_banner_03` -> exact 211-banner piecewise `spr_banner_*` -> `mesh_banner_*` mapping for all lords & monarchs on the world map.
   - Set Queen Shastavi's royal banner & map flag icon in `script_set_player_kingdom_7`, added missing `fac_kingdom_4c` (Qara-Kethem) & `fac_kingdom_11` banner slots in `script_game_start`, populated missing `trp_banner_background_color_array` slots `133..219` (with exact faction ARGB colors for all 13 monarch banners), and added `fac_kingdom_7` / `trp_kingdom_7_lord` (`icon_shastavi`) to `script_cf_init_party_icons`.
4. **World-Map & Battle Microstutter Elimination (`mod/simple_triggers.txt`, `mod/triggers.txt`, `mod/scripts.txt`)**:
   - Throttled `ST#52` (`script_recalculate_ais`) from `0.0h` -> `2.13h` so AI skirmishes across 14 kingdoms no longer force full 422-hero strategic AI recalculation every few frames.
   - Throttled `T#2` (`1.0h -> 4.0h`, guarded `party_is_active`, delegated land icons to `script_cf_init_party_icons`), removed the dead 121-iteration loop in `ST#123` (`1.0h -> 24.37h`), throttled over-frequent `try_for_parties` scans (`ST#61`, `ST#75`, `ST#137`, `ST#139`, `ST#145`), and staggered 76 colliding `1h`/`24h`/`168h` simple triggers to prevent midnight/weekly frame spikes.
   - Silenced 9 leftover battle AI debug `display_message` spam calls (`"enemy infantry: X%"`, `"charging"`, `"retreating archers"`, etc.) in `script_team_field_ranged_tactics` and `script_team_field_melee_tactics` behind `$cheat_mode == 1`, eliminating 1,000+ synchronous `rgl_log.txt` disk flushes and combat-feed wipes per battle.
5. **Additional `rgl_log.txt` Playtest Fixes (`mod/menus.txt`, `mod/conversation.txt`, `mod/music.txt`, `mod/actions.txt`, `mod/strings.txt`)**:
   - Exempted Freelancer enlisted soldiers (`$freelancer_state == 0`) from gaining Banditry in battles across 3 menus and `dlg#2578`.
   - Replaced missing `victory_ishtar_1.mp3` in `music.txt` with `victory_desert_1.mp3`.
   - Fixed 10 missing skeleton-animation references on 7 unused actions in `actions.txt` and aligned `str_kingdom_10/11_adjective` with `game_start`.

## Phase 8 Changelog (Reddit Deep-Audit — Revolutions, Garrison Caps, Elections, Sitting NPCs & Polish)

1. **Revolution System & Garrison Cap Overhaul (`mod/scripts.txt`, `mod/simple_triggers.txt`, `mod/menus.txt`, `mod/conversation.txt`)**:
   - Fixed `script_cf_max_garrison_size` lines 4 & 7 checking `(is_between, :l2, ...)` (where `:l2 == 0`) instead of `:l0`, which capped every town and castle garrison at ~50–100 troops instead of `200/100 + 50*fort + prosperity`.
   - Fixed `ST#92` inverted garrison revolutionary sentiment (`actual - ideal`, daily!), which added `+4..+6` unrest/day to well-garrisoned cities while empty 0-man towns *lost* unrest (`-2/day`). Flipped to `ideal - actual`, `/25`, clamped `[-4, +4]`, weekly (`168.35h`) alongside `ST#88`/`89`/`90`/`94` so strong garrisons suppress rebellion while depleted/conquered centers and Great Ishtar still revolt naturally.
   - Fixed `ST#93` dead lines 24–27 that aborted whenever `$rebel_town == $current_town` (making `menu_rebellion_in_cur_town` unreachable); now fires `menu_rebellion_in_cur_town` only when visiting inside that town (`neg|map_free` or `$rebellion_here == 1`) and added `fac_kingdom_4c` (Qara-Kethem) to Ishtari rebel checks (`ST#93` and `menu_rebellion_in_cur_town:mno_defeat_rebel`).
   - Removed the bogus `party slot 300` (+50..250 revolutionary sentiment) bump in `dlg#3658` (`dlga_ishtar_settlers_accept`) when welcoming peaceful settlers into your town.
   - Scaled bound-center unrest in `script_refresh_village_defenders` (`/6`, floor `10`) so town unrest >= 50 no longer wipes village militia to `0`, and fixed copy-paste `val_sub` -> `val_add` for debauched/sadistic lords in `script_troop_does_business_in_center`.
2. **Kasthind Republic Elections Complete Repair (`mod/scripts.txt`, `mod/simple_triggers.txt`, `mod/menus.txt`)**:
   - Included `trp_player` in both the winner-tallying and `$total_vote` loops of `script_call_election` (previously skipped because `store_troop_faction(trp_player)` is `fac_player_faction`, never `fac_kingdom_6`, making it impossible for the player to win an election).
   - Added renown tie-breaking (`relation * 10 + candidate_renown / 50`) so 0-relation ties go to respected high-renown senators instead of always picking troop ID #1 (`trp_knight_6_1`).
   - Fixed `ST#2`, `script_call_election`, `script_set_player_kingdom_6`, `script_election_depose_player`, `script_create_election_string_s0_and_s2`, and `menu_previous_election_results` so incumbent player re-elections trigger cleanly, transfer remaining fiefs (including player-owned centers) without losing ownership, avoid division-by-zero (`$total_vote >= 1`), display votes cast for `trp_player` (ID `0`), and show the voter's own renown weight (`:l3`) instead of the candidate's (`:l5`).
3. **Tournament Menu Fixes (`mod/menus.txt`)**:
   - Fixed `menu_tournament_participants` and `menu_town_tournament_won_by_another` calling Native `script_sort_tournament_participant_troops` / `script_get_num_tournament_participants` instead of `script_jacobhinds_*` (fixes blank "View participants" screen).
4. **Sitting NPC Dialogue Camera Fix (`mod/mission_templates.txt`)**:
   - Added a `0.25s` proximity trigger to `mst_town_default` (taverns) and `mst_castle_visit` (`scn_acastle_interior_generic`): seated patrons, musicians, lords, and ladies stand up when the player approaches within `3.0m` so the dialogue camera frames their face instead of empty air above their head, and sit back down once the player moves `>4.0m` away.
5. **Player Map Icon, Shotgun Effects, Troop Proficiencies & Skins (`mod/simple_triggers.txt`, `mod/scripts.txt`, `mod/troops.txt`, `mod/skins.txt`)**:
   - Fixed `ST#76` so vassals at sea show ship/airship icons and land vassal icons set by `script_cf_init_party_icons` are no longer overwritten back to `icon_player`.
   - Fixed `script_effects_shotgun` and `script_effects_nun_gun` (`store_trigger_param` -> `store_script_param_1`, moved ammo deduction outside the 8x/10x pellet loop) and fixed `script_cf_party_add_ammunition` clamp bound (`:l2` -> `:l3`).
   - Populated missing Throwing proficiencies on 5 combat troops (`trp_mercenary_kutt_cavalry`, `trp_swadian_special_gren_2`, `trp_khergit_skirmisher`, `trp_nun_recruit`, `trp_nun_musketeer`) and Firearms proficiencies on 3 pistol-armed troops (`trp_swadian_messenger`, `trp_sarranid_officer`, `trp_ishtar_bandit_female`).
   - Set `shastavi_woman 1` in `skins.txt` (`skf_use_morph_key_10`, fixing Queen Shastavi's feminine armor morphs) and fixed 39 36-bit overflowed hair color entries (`68451502092` -> `4278650892` black hair).

## Phase 9 Changelog (Playtest Round 2 — Troop Tree, Battle Logic, Female Models, Microstutters & Sieges)

1. **Missing `banner_kingdom_4c` Mesh & Giant Bottom Banner Bar (`mod/meshes.txt`, `mod/scene_props.txt`, `mod/scripts.txt`)**:
   - Repointed `mesh_banner_kingdom_4c`, `mesh_arms_kingdom_4c`, `spr_banner_kingdom_4c`, and `spr_arms_kingdom_4c` from non-existent `banner_kingdom_4c` to existing Ishtari `banner_kingdom_4a` (eliminates `get_object failed for mesh: banner_kingdom_4c`).
   - Replaced the two broken raw rotated banner slabs at the bottom of `script_prsnt_culture_troop_tree` with a single clean `tab_faction_note_mesh` emblem in the top-left corner `(40, 580)`.
2. **Troop Tree Overflow & Overlapping Labels (`mod/scripts.txt`)**:
   - Rebuilt `script_prsnt_culture_troop_tree` layout with collision-free per-column vertical spacing fitted cleanly inside `Y=[35..475]` and dynamic centered horizontal spacing inside `X=[90..890]` across all 15 cultures (including 6-column, 5-row Ishtar and Gashajin).
3. **400+ Battle Script Warning Spam (`mod/scripts.txt`)**:
   - Restored the missing `(else_try)` around line 68 of `script_team_field_melee_tactics` so infantry (`:l24 == 0`) and archers (`:l24 == 1`) both execute enemy-proximity tracking (previously lines 69–93 were dead code, leaving `:l29 == 0` forever and spamming `OPCODE 1770/1702: Invalid Agent ID: 0`), initialized `:l27`/`:l29 = -1`, guarded line 321 with `(ge, :l29, 0)` + `agent_is_active` + `agent_is_alive`, and guarded `script_classify_agent` with `reg0 = -1` and `agent_is_active` before `agent_is_alive`.
4. **Lost Battles Treated As Victories (`mod/scripts.txt`, `mod/mission_templates.txt`)**:
   - Fixed `script_count_mission_casualties_from_agents` removing the corrupted duplicate Native casualty loop (lines 74–153) left inside the same `try_for_agents` block after `(neg|agent_is_alive, :l0)`, which doubled every dead enemy in `p_enemy_casualties` (wiping enemy parties to 0 and jumping to `menu_total_victory` even after defeat!) and added dead player troops to `p_ally_casualties`; also fixed missing `agent_get_troop_id` (`:l2`) in loop 2 while preserving the 60% wound-survival roll in a single pass.
   - Across all 9 battle mission templates (`mst_lead_charge`, `mst_village_attack_bandits`, `mst_besiege_inner_battle_castle`, `mst_besiege_inner_battle_town_center`, `mst_castle_attack_walls_belfry`, `mst_castle_attack_walls_ladder`, `mst_ship_battle`, `mst_naval_battle`, `mst_select_naval`): restored missing `(neg|main_hero_fallen)` between `(this_or_next|eq, $g_dplmc_battle_continuation, 0)` and `(set_mission_result, 1)`, reset `$g_battle_result = 0` & `$pin_player_fallen = 0` at battle start, and set `$g_battle_result` / `set_mission_result(-1)` on Tab-retreat confirmation.
5. **Freelancer On-Leave Quest & Caravan Banditry (`mod/scripts.txt`, `mod/menus.txt`)**:
   - Fixed `script_event_player_returns_vacation` to restore `$freelancer_state = 1` and call `script_finish_quest` on `qst_freelancer_vacation` (`100`), preventing the leave quest from expiring and failing after rejoining your commander.
   - Exempted enlisted Freelancers (`$freelancer_state == 0`) from caravan-battle Banditry in `menu_battle_debrief`.
6. **Siege Chokepoint Balance (`mod/mission_templates.txt`)**:
   - Rebalanced `mst_castle_attack_walls_ladder` and `mst_castle_attack_walls_belfry`: reduced defender reinforcement waves (`7 -> 5`, size `7 -> 6`) and initial ladder wall spawns (`40..46`: `3 -> 2` gunners each, entry `11`: `21 -> 16`), and raised attacker waves (`5 -> 7`, size `8 -> 10`, threshold `6 -> 8`) to counter single-bridge gunfire chokepoints.
7. **Battle & World-Map Microstutters (`mod/mission_templates.txt`, `mod/simple_triggers.txt`, `mod/scripts.txt`)**:
   - Throttled the `0.25s` nested `O(N^2)` morale-proximity trigger to `1.0s` across all 10 battle MTs (fixes 4x/sec duplicate runs on integer `store_mission_timer_a` and cuts battle CPU load by 75%).
   - Throttled 10 remaining hot world-map triggers with coprime offsets (`ST#47/61/69/75/76/137/139/140/144/145`), fixed the stray `this_or_next|` on `fac_kingdom_4c` in `script_spawn_bandits` (line 112), and halved migrating-tribe caps (`pt_sea_raiders` & `pt_steppe_bandits`: `<= 30` -> `< 15`).
8. **Female Proportions, Armor Clipping & Horse Riding Animations (`mod/module.ini`, `mod/skins.txt`, `mod/actions.txt`)**:
   - Loaded Native `CommonRes/body_meshes` before mod `body_meshes` and `sayazn_body_meshes_colour` in `module.ini` (restores clean Native `woman_body`/`woman_calf_l`/`f_handL` while keeping Sayazn fallback body meshes) and moved `sayazn_ani_human_mounted` after Native `ani_stand_onhorse`.
   - Disabled broken skinny OpenBRF feminine armor morphs (`skf_use_morph_key_10 -> 0`) on `woman`, `fallback_woman`, and `shastavi_woman` in `skins.txt` (eliminates stick-figure arms and waistcoat/hose clipping while preserving female heads, hair, faces, voices, Native `woman_body`, and all `troop_get_type` gender checks).
   - Restored smooth Native `anim_human` riding animations on `ride_1` (`10600..10631`), `ride_2` (`10650..10669`), `ride_3` (`10700..10716`), and `unused_human_anim_44`.
9. **Scavengeable Gun Cartridges (`mod/item_kinds1.txt`)**:
   - Cleared `itp_no_pick_up_from_ground` on all 6 real cartridge items (`itm_cartridges`, `itm_cartridge_scattershot`, `itm_cartridges_large`, `itm_sayazn_fire_bullets`, `itm_lee_enfield_cartridge`, `itm_pistol_cartridges`), keeping it only on internal `itm_dummy_bullet`, so dropped guns and fallen gunners drop pickable ammo again.

## Phase 10 Changelog (Playtest Round 3 — Battle Audio Mix, Freelancer Routing & Captivity)

1. **Battle Audio Mix, Distant Gunfire & Silent Melee SFX (`mod/sounds.txt`, `mod/skins.txt`, `mod/scripts.txt`)**:
   - **Footstep & Horse Priority/Volume Rebalance (`mod/sounds.txt`)**: Lowered overpowering footsteps (`snd_footstep_grass/wood/water`), all 11 `snd_footstep_horse*` sounds (previously `0x000030` = 100% volume!), and `snd_horse_walk/trot/canter/gallop/breath` (previously `pri=10–11`, higher than gunshots and melee!) down to `pri=1–2` and balanced volume `1–5` so they no longer drown out combat or starve FMOD channels.
   - **Firearms & Battlefield Volley Crackle (`mod/sounds.txt`, `mod/scripts.txt`)**: Raised all firearm/rocket/bomb shots (`snd_arquebus`, `snd_pistol_shot`, `snd_pistol_shot_1`, `snd_release_rifle`, `snd_release_crossbow_medium`, `snd_rocket`, `snd_rocket_boom`, `snd_incoming/outgoing_bomb_hit_ground`) to `0x000ff0` (`pri=15, vol=15`). Raised 2D distant gunfire crackle (`snd_release_crossbow_far`, `far1..11.wav`) from `0x000111` (`pri=1, vol=1` = 6% volume!) to `0x0006b1` (`sf_2d | pri=11 | vol=6`), decoupled it in `script_effects_musket` so all long guns trigger it 1-in-3 shots (`effects_musket/arquebus/rifle/shotgun/nun_gun/bomb`), and added a 1-in-5 crackle to `script_effects_pistol`.
   - **Melee Swings, Clashes & Combat Vocals (`mod/sounds.txt`, `mod/skins.txt`)**: Raised `snd_sword_swing` (`0x000320` -> `0x000c90`, `pri=9, vol=12`), `snd_sword_clash_1/2/3` (`pri=0 -> 10, vol=11`), weapon/shield/flesh impacts (`pri=9–10, vol=11–13`), `snd_man_hit` (`pri=2 -> 8`), `snd_man_grunt/grunt_long/yell/warcry/retreat/woman_yell` (`pri=7, vol=10–11`), and death/victory/chant vocals (`pri=8–10, vol=11–12`). Added missing `voice_grunt` (`2`), `voice_grunt_long` (`3`), and `voice_stun` (`7`) voice hooks on `woman`, `fallback_woman`, and `shastavi_woman` in `mod/skins.txt` (full 7-slot parity with `man`) so female characters have audible melee attack effort vocals instead of total silence.
   - **Missing/Misnamed Sound File Repairs (`mod/sounds.txt`)**: Cross-checked all 925 sample filenames against `Modules/Sayazn/Sounds` and base Warband `Sounds` and repaired **40 sounds** (35 of which were 100% silent!) with exact verified on-disk files while keeping `file_entries` cleanly deduplicated (`831` unique files, 0 missing) and preserving all sound IDs `0..231`:
     - `snd_sword_swing` (`weapon_swing_01..05.wav` missing -> `s_swordSwing.WAV`), `snd_gun_reload` (`sayazn_reload_1..5` missing `.wav` -> `sayazn_reload_1..5.wav`), `snd_hit_wood_wood` (`wood_on_wood_01..08.wav` -> `hit_wood_wood_1..4.wav`), `snd_incoming/outgoing_bullet_hit_ground` & `snd_outgoing_bolt_hit_ground` (`bullet_ric_01..08.wav` -> `incoming_bullet_hit_ground_1.wav` / `musketgroundhit*.wav`), all 9 `snd_put_back_*` sheathing sounds (`put_away_*` -> `put_back_*`), `snd_pull_bow` & `snd_reload_crossbow`, water jumps/splashes, thrown weapons/stones, `snd_horse_body_fall_begin` (`horse_fall_*` -> `horse_fall_b_01..03.wav`), `snd_footstep_horse`, `snd_gallop`, `snd_shield_hit_metal_metal` (`04` -> `4`), `snd_woman_die` (`die7.wav`/`woman_die_8.ogg` -> `woman_die_7..8.wav`), `snd_man_vocalise` (`man_yawn.wav` / `man_mumble.wavman_yawn.wav` -> `man_yawn_1.wav` + `man_mumble_1.wav`), `snd_gong`, `snd_quest_taken`/`concluded`, `snd_dummy_hit/destroyed`/`gourd_destroyed`, and `snd_amb_night` (`amb_night.mp3` -> `amb_cicada.mp3`).
   - **Audio Log Cleanup (`mod/sounds.txt`)**: Appended Warband 1.132+ hardcoded `snd_mp_arrow_hit_target` at index `232` (reusing `missile_flesh_01..08.wav`, zero shifts to IDs `0..231`), eliminating `WARNING: UNABLE TO MAP SOUND CODE: snd_mp_arrow_hit_target`.
2. **Endless Freelancer Routing / Pursuit Loop (`mod/scripts.txt`, `mod/menus.txt`)**:
   - **In-Battle Fleeing Count (`script_count_mission_casualties_from_agents`)**: Counted alive enemies actively fleeing on the field (`slot 15 == 1`) as routed in `$num_routed_enemies` / `p_routed_enemies` whenever `$g_battle_won == 1` (not only after they physically crossed the map border), while guarding dead-casualty counting with `(eq, :l14, 0)`. Previously, pressing `Tab` after `"The battle is over."` left fleeing enemies uncounted (`$num_routed_enemies == 0`), forcing repeated `10 -> 6 -> 3 -> 1` rematch rounds.
   - **Joined Battle Victory Check (`menu_join_battle`)**: Added `(this_or_next|le, $g_enemy_fit_for_battle, 0)` + `(le, $g_enemy_fit_for_battle, $num_routed_enemies)` (matching `menu_simple_encounter`) and set `$g_engaged_enemy = 1` in `mno_join_attack`.
   - **World-Map Routed Remnants (`script_add_routed_party`)**: Blocked defeated `pt_routed_warriors` parties (checked on both `$g_encountered_party_template` and `$g_enemy_party` for direct and Freelancer/joined battles) from recursively spawning new routed bands, counted actual non-hero troop headcount requiring `>= 5` survivors, and increased scatter spawn radius from `2` to `5` so survivors disperse clear of an enlisted Freelancer commander's immediate aggro bubble.
3. **Wilderness & Dungeon Captivity Fast-Forward Bug (`mod/scripts.txt`)**:
   - Fixed `script_stay_captive_for_hours` passing `time_speed = 0` to `(rest_for_hours, :l0, 0, 0)` -> `(rest_for_hours, :l0, 5, 0)` (matching Native Warband and every other active `rest_for_hours` call in the mod) so looter/wilderness captivity properly fast-forwards 18–30 hours before escape.

## Phase 11 Changelog (Polearm Close-Quarters Sidearms/AI & `rgl_log.txt` Cleanup)

1. **Upgraded Pikemen & Spearmen Close-Quarters Sidearms (`mod/troops.txt`)**:
   - Equipped all 49 upgraded/regular polearm-only infantry troops across every faction (Sayazn, Provinces, Qara-Shajan, Imaz/North/Great Ishtar, Qara-Kethem, Gashajin, Kasthind, Khaldim, Order of Sengahid, Kharisir, Mercenaries & Revolutionaries) with culturally matched 1H sidearms (`itm_arabian_sword_a/b/d`, `itm_scimitar`, `itm_sayazn_tulwar`, `itm_strange_short_sword`, `itm_sashud`, `itm_sayazn_kopis`, `itm_sayazn_long_dagger`, `itm_falchion`, `itm_butchering_knife`).
2. **Close-Quarters Polearm-to-Sidearm Switching AI (`mod/mission_templates.txt`)**:
   - Appended a lightweight `1.0s` spatial-grid trigger (`try_for_agents` radius query, O(1) per qualifying agent) across all 15 land, siege, and naval battle mission templates.
   - Unmounted, non-player, non-routing infantry carrying both a polearm (excluding banners/oars) and a melee sidearm automatically draw their 1H/2H sidearm (plus shield if carried) when a foot enemy closes within `2.6m` and no enemy cavalry is within `6.5m`, and switch back to their pike/spear when enemy cavalry rides within `6.5m` or no foot enemy remains within `4.2m` (never interrupts firearm/bow aiming).
3. **Dual-Deathcam Conflict, Bogus `"You were defeated."` Message & Fixed-Point Leak (`mod/mission_templates.txt`)**:
   - Removed the misleading red `"You were defeated."` message from the `$deathcam_on` activation trigger across all 27 MTs (previously fired 1s after knockout even while the player's troops were still fighting and winning).
   - Appended `(set_fixed_point_multiplier, 100)` to all 81 `$deathcam_on` triggers so `set_fixed_point_multiplier, 10000` never leaks into other battle triggers.
   - Guarded Diplomacy's overlapping `$g_dplmc_cam_activated` per-frame camera trigger with `(eq, $deathcam_on, 0)` across all 10 dual-deathcam MTs and cleaned 9 duplicate camera-control hints so the two deathcams no longer fight over `mission_cam_set_position`.
4. **Startup `rgl_log.txt` Material, Particle & Collision Body Warnings (`mod/module.ini`, `mod/particle_systems.txt`, `mod/scene_props.txt`)**:
   - Added `load_resource = textures` right after `load_mod_resource = sayazn_textures` and `load_resource = materials` right after `load_mod_resource = sayazn_materials` in `mod/module.ini` so Sayazn retains 100% of its custom overrides (first-loaded wins) while restoring missing Native armor/particle fallback textures and materials (`mail_and_plate`, `light_mail_and_plate`, `mail_shirt_a`, `mail_long_surcoat`, `ground_rocks_a`, `prt_text`, `outer_terrain_tree`, `gray`).
   - Fixed `psys_fall_leafs_a` in `mod/particle_systems.txt` (`prt_mesh_yellow_leaf_a` -> `prt_mesh_leaf`).
   - Repaired all 12 missing collision bodies reported in `rgl_log.txt` (`spr_blossom_11_b` -> `bo_blossom_11_a`, `spr_blossom_5_a..d` -> `bo_blossom_10_c`, `spr_arena_block_j_a` -> `bo_arena_block_j`, `spr_tree_a01` -> `bo_new_tree_a`, `spr_pr_colour_corner_house` -> `bo_pr_house_block_a`, and `0` for `spr_arena_underway_a` / `spr_arena_circle_a` / `spr_rope_bridge_15m` / `spr_tree_shelter_a`).

## Phase 12 Changelog (Playtest Round 4 — Looter Retreat Exploit, Freelancer Re-Enlist & Microstutter Elimination)

1. **Looter Early-Escape Free-Victory Exploit & Riderless-Horse Defeat Fix (`mod/scripts.txt`, `mod/mission_templates.txt`)**:
   - **Static Scratch Party Bug (`script_party_count_members_with_full_health`)**: Fixed Warband's `(party_is_active, :l0)` check returning FALSE for all `pf_disabled` static scratch parties (`p_temp_party`..`p_freelancer_party_backup`, including `p_collective_enemy` and `p_collective_ally`) and leaving `reg0` stale from the previous call (which made a solo player retreating from looters read `p_collective_enemy` fit count = `0` and jump straight to `menu_total_victory`). Moved `(assign, reg0, 0)` before `(try_begin)` and accepted `(this_or_next|party_is_active, :l0)` / `(is_between, :l0, p_temp_party, p_zendar)`.
   - **Riderless Horse Counted as Living Ally (`mod/mission_templates.txt`)**: Inserted `(agent_is_human, :l1)` inside the `main_hero_fallen` living-ally loop across all 12 battle/siege/naval mission templates (`mst_lead_charge`, `mst_village_attack_bandits`, `mst_village_raid`, `mst_sea_battle`, `mst_besiege_inner_battle_castle`, `mst_besiege_inner_battle_town_center`, `mst_castle_attack_walls_defenders_sally`, `mst_quick_battle_battle`, `mst_quick_battle_siege`, `mst_quick_battle_sea`, `mst_naval_battle`, `mst_select_naval`) so a solo mounted player's horse no longer blocks defeat triggers.
2. **Freelancer Defeated Commander Re-Enlist Quest & XP Preservation (`mod/triggers.txt`, `mod/scripts.txt`, `mod/conversation.txt`)**:
   - **Commander Defeat Rejoin Quest (`triggers.txt` `T#36`)**: Instead of wiping `$freelancer_state = 0` on commander defeat (which forced re-enlisting from scratch and wiped promotion XP), `T#36` now transitions to `$freelancer_state = 2`, preserves rank (`$player_cur_troop`) and promotion XP baseline (`trp_player` slot `110`), starts the existing unused `qst_freelancer_captured` quest (`"Enlisted: Captured"`) with a 30-day rejoin timer (`slot 150 = 30`), stops resting (`rest_for_hours, 0, 0, 0`), and guards the jump to `menu_captivity_start_wilderness` on an active `$g_enemy_party`.
   - **Leave / Captured Countdown Fixes (`triggers.txt` `T#40`)**: Fixed the off-by-one `(is_between, :l0, 1, 5)` -> `1, 6` & `le 0` bug (which skipped day 5 and froze the timer forever), paused the countdown while the player is captive (`$g_player_is_captive == 1`), while the commander is captive (`slot 8 >= 0`), or while the commander has not yet raised a new active field party, and cleanly discharged without desertion penalty if the commander is exiled.
   - **Clean Re-Attachment & Quest Lifecycle (`scripts.txt`, `conversation.txt`)**: Updated `script_event_player_returns_vacation` to rebind `qst_freelancer_enlisted` slot `8` to the commander's newly spawned `$enlisted_party` and finish `qst_freelancer_captured`; updated `script_event_player_discharge` & `script_event_player_deserts` to close all active Freelancer quests; gated `dlg:2237` on an active commander field party; updated `dlg:3761` to clear `p_freelancer_party_backup`, resume interactive camping/following, and set `$g_leave_encounter = 1` on field encounters; fixed `"like_to_like_to"` typos in `dlg:2234`/`2235`.
3. **Battle & World-Map Microstutter Elimination (`mod/scripts.txt`, `mod/mission_templates.txt`, `mod/simple_triggers.txt`, `mod/triggers.txt`)**:
   - **Eliminated 1Hz Battle `O(N^2)` Stalls**:
     - `script_team_field_melee_tactics`: Replaced the nested `try_for_agents` inside `try_for_agents` (175,000+ inner passes/sec in large battles) with `O(1)` battlegroup-center checks (`pos54..56`) plus a `5.0m` spatial `(try_for_agents, :l22, 0, 500)` query for exact close-quarters distances and melee counts (`<1.5m`, `<3.5m`).
     - `script_form_infantry` & `script_form_cavalry`: Replaced 35× full-battlefield agent sweeps with a single-pass cache into `trp_temp_array_a`/`b`.
     - `script_apply_death_effect_on_courage_scores`: Initialized `pos0` to the fallen agent's position, switched to `100m` spatial `try_for_agents`, hoisted base courage delta out of the loop, and skipped opposite-side agents before distance checks.
     - Gated PBOD player-formation triggers (`lead_charge:T85`, `village_raid:T82`, `quick_battle_battle:T84`) on at least one active player formation so `script_store_battlegroup_data` isn't duplicated every second; pre-checked whether any musket square exists before scanning 50 slots per horseman (`1.1s -> 1.5s`, 10 MTs); fast-filtered wielded weapon type `{2, 3, 4}` in the Phase 11 polearm switcher before scanning inventory slots (`1.0s -> 1.5s`, 15 MTs).
   - **Eliminated Periodic World-Map AI Spikes**:
     - Staggered `ST#43` (which previously recalculated strengths, nearby strengths, and troop AI for all 98 walled centers + 205 lords in a single 7.0h frame) into 4 rolling slices every `1.79h` using unused `p_temp_party` slot `499`.
     - Tightened `trp_heroes_end` -> `trp_knight_1_1_wife` in `script_init_ai_calculation`, `script_party_calculate_and_set_nearby_friend_enemy_follower_strengths`, and `ST#43` (skips 181 non-lord wives/ladies on every scan).
     - Expanded `script_process_alarms` from 3 to 12 center buckets with `(party_is_active, :l5)` guard; hoisted lord strength out of the 170-village raid loop in `script_process_hero_ai` with cheap filters before village strength calls; applied coprime throttling on `ST#47/49/50/69/137/139/140` and `T#2`.

## Phase 13 Changelog (Playtest Round 5 — Unarmored Body Clipping, Looter Dialog Error & Skin Fallback)

1. **Unarmored Male Body Clipping Through Shirt (`mod/module.ini`)**:
   - Removed the conflicting Native `load_resource = body_meshes` line before `load_mod_resource = body_meshes` (and updated `apply_phase9_playtest2.py` to match).
   - Sayazn's `body_meshes.brf` uses a two-part multimesh (`man_body` skin + `man_body.1` light-blue shirt & trousers), whereas Native `CommonRes/body_meshes.brf` has only a wider single bare `man_body` mesh. Loading Native `body_meshes` first caused Warband to combine Native's muscular bare back with Sayazn's narrower `man_body.1` shirt, poking through unarmored characters' backs (and logging 40 `attempt to reregister mesh` warnings). Female armor proportions & clipping remain fixed via Phase 9's `mod/skins.txt` (`skf_use_morph_key_10 -> 0`).
2. **`dlga_looter_leader_1:looter_leader_2` Invalid Troop ID Error (`mod/conversation.txt`)**:
   - Fixed `SCRIPT ERROR ON OPCODE 2322: Invalid Troop ID: 6474864; LINE NO: 20` when encountering starting-quest Assassins/Looters after starting in a faction outside `fac_kingdom_1..6` (`fac_kingdom_3a`, `4a`, `4b`, `4c`, `7`, `8`, etc.) by replacing `DLG#295`'s `(eq, :l0, fac_kingdom_6)` check with an unconditional `(else_try)` fallback (matching the other 3 merchant lookups in the mod).
3. **Missing Male Face Indices in Sleeveless Armor Skin Helper (`mod/scripts.txt`)**:
   - Updated `script_cf_item_add_skin` to include missing male face texture indices `16` (`manface_black2`) and `17` (`manface_black3`) and replaced its unreachable duplicate `(eq, :l5, 5)` branch with an unconditional `(else_try)` fallback (`"man body colour 1"`, covering `18: manface_white1` and any other face index) so sleeveless/short-sleeved armor never resolves an empty skin-mesh name.

## Phase 14 Changelog (Under-Statted Troop Normalization & Troop Note Equipment Grid)

1. **Blank `Equipments:` Grid in Troop Tree Detail Viewer (`mod/presentations.txt`)**:
   - Fixed `prsnt_troop_note` (`T0` & `T1`) where clicking any troop in the Faction Troop Tree opened an empty 24×4 `Equipments:` grid because `prsnt_faction_troop_tree` passed `$temp` without populating `trp_temp_array_a`'s inventory.
   - Rewrote `prsnt_troop_note:T0` to scan `$temp`'s actual inventory (`0..capacity`), deduplicate carried items, and store them in `trp_temp_array_a` slots `200..295`, and updated both `T0` item mesh rendering and `T1` hover tooltips (`show_item_details`) to read from slots `200..295`.
2. **Under-Statted Regular Combat Troop Normalization (`mod/troops.txt`)**:
   - Normalized strictly-below-floor combat skills (`Ironflesh`, `Power Strike`, `Athletics`, `Riding`, `Shield`, `Power Draw`, `Power Throw`, `Horse Archery`) and carried-weapon proficiencies across **185 regular faction & mercenary combat troops** (`level >= 12`, excluding heroes, multiplayer troops, guards, messengers, merchants, walkers, custom regiments, and musicians/standard bearers).
   - Fixes copy-paste/template oversights such as `Kasthind Lancer` (L24: `PS 0, IF 0, Polearm 100` -> `PS 4, IF 3, Polearm 170`), `Citizen Guisarmer` (L15: `PS 0, IF 0, wp 100` -> `PS 2, IF 1, 1H/Polearm 120`), Zeldansir L25 elites (`PS 0, IF 1` -> `PS 4, IF 3`), Gashajin/Qormat cavalry (`PS 0, IF 0`), Qara-Shajan L30 elites (`PS 0, IF 0`), Qara-Kethem troops (`IF 0`), `Sayaznid`/`Provincial Heavy Infantry` (`PS 0`), and Revolutionary `New Model` L25–L40 troops (`PS 0, IF 0, wp 50–100`).
   - Strictly monotonic (`max(existing, floor)`): never lowers any existing stat and respects each troop's actual carried weapons, shields, and mount status.

## Phase 15 Changelog (Native Horse Riding Animations & Remaining Battle Performance)

1. **Bugged Horse Riding Animations for Males & Females (`mod/actions.txt`)**:
   - Replaced broken legacy Mount & Blade 1.011 `anim_human 10600..10815` entries on `ride_1`, `ride_2`, `ride_3`, `ride_4`, and `unused_human_anim_44` with verified Native Warband `anim_human_02` (`CommonRes/ani_human_mounted.brf`) frame ranges (`0..31`, `50..69`, `100..116`, `150..165`), fixing both the stiff full-gallop bug (`ride_4`) and broken riding poses across all paces for male and female riders.
2. **Remaining Battle Microstutter Optimizations (`mod/mission_templates.txt`, `mod/scripts.txt`)**:
   - Throttled PBOD/AI `script_field_tactics` triggers (`lead_charge:T68`, `village_raid:T65`, `quick_battle_battle:T67`) from `1.0s` -> `1.5s`, throttled the 10 musket close-quarters morale triggers (`T41`) from `1.0s` -> `1.5s` while hoisting `(store_mission_timer_a, :l1)` outside the agent loop, and throttled all 24 `script_update_order_panel_statistics_and_map` triggers from `0.1s` -> `0.25s`.
   - Collapsed the 3 full `try_for_agents` sweeps in `script_form_infantry`'s shield-wall branch (`eq :l3, 3`) into 1 single cached pass via `trp_temp_array_a`/`b`, guarded fallback sweeps 2 & 3 in `script_get_first_formation_member` (`eq :l2, 3`) on `(eq, :l4, -1)`, and trimmed per-shot musket/arquebus volley particle bursts (`6/5/5` -> `4/3/3`) to cut DX9 overdraw spikes during massed volleys.

## Phase 16 Changelog (Playtest Round 6 — RGL Crash, Bannermen, Horseback Weapons, Market Prices & Gunfire Audio)

1. **Town Street Exit RGL Crash (`mod/scripts.txt` — `script_cf_center_is_port`)**:
   - Fixed the `RGL ERROR: Unable to position party {!}enemies killed at (x, y)` CTD when pressing `Tab` to leave a town street scene: line 4 of `script_cf_center_is_port` had swapped arguments `(party_set_position, 8, p_temp_party)` instead of `(party_set_position, p_temp_party, 8)`, causing Warband to try to move party `#8` (`p_temp_killed` = `{!}enemies killed`) to leftover 3D town street coordinates in `pos1` (outside world-map bounds) upon returning to `menu_town`.
2. **Bannermen Close-Quarters Sidearms (`mod/troops.txt`, `mod/mission_templates.txt`)**: All 7 banner-only standard bearers now carry a culturally matched 1H sword, and the `itm_banner_yari*` exclusions were removed from the close-quarters sidearm switcher in all 15 battle MTs, so bannermen draw swords when enemies close within 2.6m (like pikemen).
3. **Horseback Weapon Flags (`mod/item_kinds1.txt`)**: Added missing horseback attack capabilities to 9 weapons (Battle Fork, Pitch Fork, Shortened Spear, melee javelins/jarids, Long Dagger, Infantry Sword, Hatchet, Hand Axe); added the `Can't use on horseback` stat-page tag to Long Axe & Long Awlpike, which have no mounted attacks.
4. **Market Price Normalization (`mod/item_kinds1.txt`)**: Re-priced 411 merchandise armors on smooth monotonic armor-value curves (helmets, body armor, boots, gloves) and fixed 14 horse/musket/shield/sword outliers.
5. **Gunfire Audio (`mod/sounds.txt`, `mod/scripts.txt`)**: Unmuted `snd_bullet_pass_by` (was volume 0), activated the unused 6-sample `med1..6.wav` mid-range crack (`snd_release_crossbow_medium`, 2D) and boosted the distant `far1..11.wav` roll (`snd_release_crossbow_far`, 2D). All 6 firearm effect scripts (`effects_musket/arquebus/rifle/pistol/shotgun/nun_gun`) now choose sound by camera distance: <30m close 3D shot (+50% mid crack on long guns), 30–85m mid crack on every long-gun shot, ≥85m distant roll on every long-gun shot (pistols at reduced odds), so whole firing lines are audible across the field.

## Known Binary-Asset / Engine Limitations (Untouched by `.txt` Patches)

These live inside compiled binary `.brf` meshes, `.sco` scene geometry, or the Warband engine itself and cannot be fixed purely in `.txt` module files:
- **Compiled `.brf` Geometry & Materials**: Floating facial hair (`Resource/beards.brf`), cross-culture armor clipping, and missing BRF-internal material/texture entries (note: lanky female body geometry and skinny feminine armor morph clipping are mitigated in Phase 9 via Native `CommonRes/body_meshes` load order + `skins.txt`).
- **Scene `.sco` Geometry**: Physical bridge/wall chokepoints and entry-point coordinates inside custom `.sco` files (mitigated by Phase 1 direct Guild Master & Village Elder menu access and Phase 9 siege reinforcement/wall-spawn rebalancing; star fort prison doors & city defense stall spawn geometry remain in `.sco`).
- **Hardcoded Reload Animations**: Engine-level Warband behaviors.