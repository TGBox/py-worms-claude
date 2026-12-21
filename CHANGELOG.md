# Changelog

## SemVer v2.0.0

- 2026-12-21 (57d363c): chore(release): v2.0.0

## SemVer v1.4.0

- 2026-12-21 (d29e56d): docs(plan): record phase 15 decisions
- 2026-12-21 (3b0964a): docs(adr): add ADR-0015 LAN lockstep over the match commands
- 2026-12-21 (045f993): docs(readme): explain LAN games, ports and net-sim
- 2026-12-21 (e88e8e6): test(net): let net-sim run over real TCP connections on localhost (--tcp)
- 2026-12-21 (6c2cbd4): test(lan): play a LAN match through the real lobbies and scenes
- 2026-12-21 (7d1cf86): feat(menu): add LAN-Spiel to the main menu
- 2026-12-21 (e71f5ed): feat(lan): add LAN menu, lobbies for host and client and the lockstep match scene
- 2026-12-21 (b4d71b4): feat(net): send the map checksum so clients notice a different map
- 2026-12-21 (2ae6652): feat(net): find LAN games by UDP broadcast announcements
- 2026-12-21 (89cc7ce): test(net): add net-sim (host and two clients with latency) and LAN tests
- 2026-12-21 (94be9a2): feat(net): add client that joins, follows the driver and opens the match
- 2026-12-21 (6a07d80): feat(net): add host with lobby, frame relay, checksum comparison and rejoin
- 2026-12-21 (afc9c77): feat(net): add lockstep session over the recorded match commands
- 2026-12-21 (f2b4cf6): feat(net): add non-blocking TCP and in-memory connections
- 2026-12-21 (a979428): feat(net): add LAN protocol messages, checks and compatibility test
- 2026-12-21 (8985260): fix: keep the package version in sync with pyproject (1.4.0)
- 2026-12-21 (934a0f9): chore(release): v1.4.0

## SemVer v1.3.0

- 2026-12-21 (5fdb2ec): docs(plan): record phase 14 decisions and add ADR-0014
- 2026-12-21 (4ad84fa): feat(mods): name skipped weapons of inactive mods at match start
- 2026-12-21 (e82f92a): docs(mods): generate the mod guide from the parameter rules (uv run mod-docs)
- 2026-12-21 (a3341cb): feat(lab): measure mod weapons, also in spawned workers
- 2026-12-21 (b88d65a): feat(mods): add workshop screen to switch mods on and off
- 2026-12-21 (4ba8e1f): feat(mods): store the mod fingerprint in records and turn files (version 2)
- 2026-12-21 (3ce4635): feat(mods): add example mod Feuerwerk-Paket and load mod icons from their folder
- 2026-12-21 (b7e7dcd): feat(mods): load, check and activate weapon mods with namespaced keys and a fingerprint
- 2026-12-21 (2649914): feat(weapons): derive allowed parameters per behavior from the catalog
- 2026-12-21 (d5a02b9): chore(release): v1.3.0

## SemVer v1.2.0

- 2026-12-21 (27c74f1): docs(plan): record phase 13 decisions
- 2026-12-21 (1e80a3c): docs(adr): add ADR-0013 terrain collapse
- 2026-12-21 (317b8f4): test(core): replays with terrain collapse match on both backends
- 2026-12-21 (e05a91e): feat(bench): measure with terrain collapse (--collapse)
- 2026-12-21 (51f63f9): perf(core): find loose chunks depth first with reused buffers and cached seed rings
- 2026-12-21 (6b8c6a0): feat(ai): expert AI aims at spots that cut the ground under enemies loose
- 2026-12-21 (20eb449): fix(schemes): list the new collapse option and party rule in Standard
- 2026-12-21 (cd1ebf3): feat(rules): add party rule Bröselboden (loose chunks fall for one round)
- 2026-12-21 (d19d985): feat(schemes): add scheme Erdrutsch with full terrain collapse
- 2026-12-21 (20237aa): feat(audio): rumble when a chunk lands
- 2026-12-21 (00b60e5): feat(render): draw falling chunks and keep their texture where they land
- 2026-12-21 (5fcd4ad): feat(core): cut loose chunks out after craters and let them fall, land, hurt and sink
- 2026-12-21 (1c4c123): feat(scheme): add terrain collapse option (aus, klein, voll)
- 2026-12-21 (193da5f): feat(core): find loose terrain chunks in Python and Rust (kernel version 6)
- 2026-12-21 (682ae32): chore(release): v1.2.0

## SemVer v1.1.1

- 2026-12-21 (3547fc5): docs(plan): record phase 12 decisions and add ADR-0012
- 2026-12-21 (48c3849): docs(balance): add tournament and lab reports for 1.2
- 2026-12-21 (fc14a95): fix(tournament): keep version numbers in report file names
- 2026-12-21 (fa31ef3): feat(lab): leave joke weapons out of the damage corridor
- 2026-12-21 (084ee10): fix(tournament): keep tools out of the damage corridor and version numbers in lab file names
- 2026-12-21 (c610c10): fix(weapons): tune uzi, shotgun, mortar and sheep with the standard tournament
- 2026-12-21 (8d4f2d8): style(ai): format personality table
- 2026-12-21 (2dd491a): fix(weapons): rebalance shotgun, mortar, molotov and sniper after the lab
- 2026-12-21 (3473598): feat(lab): judge walkers as situational and pair the laser sight with the shotgun
- 2026-12-21 (3eca9d1): fix(ai): detect ledges while the walk step is still building up
- 2026-12-21 (73dc514): fix(ai): steer the rocket sheep to the enemy and keep fliers clear of the ground
- 2026-12-21 (04dc6b1): feat(lab): add balance lab that measures every weapon on purpose
- 2026-12-21 (07767df): feat(ai): personalities prefer odd weapons, cover and heavy hits
- 2026-12-21 (ee989d3): feat(ai): plan tools, turn modifiers and special weapons before the shot
- 2026-12-21 (1d57f59): fix(ai): rate shots by hit chance and melee by knockback outcome
- 2026-12-21 (496c9f6): chore(release): v1.1.1

## SemVer v1.1.0

- 2026-12-21 (212fb1c): docs(plan): record phase 11 decisions and profile
- 2026-12-21 (1fb4b19): docs(readme): add benchmark usage and reference machine measurements
- 2026-12-21 (39b1671): fix(main): report smoke test results without console streams in windowed builds
- 2026-12-21 (c6dcb51): ci: build the Windows exe and smoke-test it without Python
- 2026-12-21 (57ccaa1): feat(main): add --smoke option that runs the menu and an AI match and exits
- 2026-12-21 (83d10f1): perf(render): skip drawing worms and labels outside the camera view
- 2026-12-21 (f4032cb): feat(bench): add headless benchmark with four scenarios and JSON output
- 2026-12-21 (70e5c4a): fix(core): find spawn points for 8 teams x 8 worms on crowded maps
- 2026-12-21 (f10264e): docs: add implementation plan 1.1 -> 2.0 (phases 11-15)
- 2026-12-10 (a09bfb2): Merge pull request #11 from TGBox/menu-design
- 2026-12-10 (68f768c): fix: fix menu screen design and layout

## SemVer v1.0.1

- 2026-12-10 (a9b5190): Merge pull request #10 from TGBox/icon-rework
- 2026-12-10 (613393c): feat: recreate all weapon icons in the inventory

## SemVer v1.0.0

- 2026-12-10 (11c55ea): Merge pull request #9 from TGBox/claude-goal-run
- 2026-12-10 (837a8d8): feat: mega upgrades by claude

## SemVer v0.5.0

- 2026-12-09 (bb34f05): Merge pull request #8 from TGBox/develop
- 2026-12-09 (9a140ff): feat: claude feature run

## SemVer v0.4.0

- 2026-12-09 (9f49365): feat: update large claude run

## SemVer v0.3.5

- 2026-11-01 (641faee): Merge pull request #7 from TGBox/develop
- 2026-11-01 (0e414f4): Merge pull request #6 from TGBox/master
- 2026-11-01 (3046a41): fix: update ci.yml to run tests for the rust kernel, as well

## SemVer v0.3.4

- 2026-11-01 (84b5306): Merge pull request #5 from TGBox/develop
- 2026-11-01 (b9e0f7a): breaking(core): rewrite physics engine in rust to avoid performance issues down the road, fix: adjust README, implementation plan and agent rules

## SemVer v0.3.3

- 2026-10-31 (a5bafca): Merge pull request #4 from TGBox/develop
- 2026-10-31 (5da605c): Merge pull request #3 from TGBox/master
- 2026-10-31 (26e997c): feat: implement phase 1 - feat: add high jump and back jump, add collision and worm crawling animations, update enemy ai decision making - possible change of core physics calculation might be needed for more complex weapons and interactions!

## SemVer v0.3.2

- 2026-10-31 (f0b1ac2): Merge pull request #2 from TGBox/develop
- 2026-10-31 (d7b4806): feat: implement phase 0 - dependency changes, ai logic, body collisions, seed generation

## SemVer v0.3.1

- 2026-10-31 (1e99606): feat: update roadmap for the upcoming implementation

## SemVer v0.3.0

- 2026-10-31 (d969867): Merge pull request #1 from TGBox/develop
- 2026-10-31 (3245615): feat: add first draft

## SemVer v0.1.0

- 2026-10-30 (2ea5163): initial commit
