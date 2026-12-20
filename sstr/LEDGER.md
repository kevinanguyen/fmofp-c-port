# SSTR ledger

One entry per SSTR (a training ticket: a bug planted in the C++ and its reference fix). Kevin's ground rules
are in the root `CLAUDE.md`, section 8, 2026-11-29. **Read this whole file before proposing or building a new
SSTR**, and check the new one against every entry: same readout, same function, same kind of bug too often,
or a need for something an earlier bug takes away.

**Every SSTR's bug and fix are in the C++ under `B20SS/ofp/`** (Kevin, 2026-12-05: "we actually just want them
to debug in c++"). No fix is in Python, the display classes included. Where a symptom is in a picture no
partition feeds, the clean code is changed first so that a partition does, and the bug goes in that C++.

This folder holds answers. It is removed, with everything else that names a planted bug, on the day the work
moves to the interns' Bitbucket repository (root `CLAUDE.md`, section 1).

## Claims (who is building what: write your line and push it BEFORE you build)

Two people author SSTRs, each with their own agent (root `CLAUDE.md`, section 9). An SSTR stays on its author's
machine, unpushed, until its human has reviewed it, so this table is the only way the other side knows what is
taken. A claim reserves the ticket, the place in the code, the readout the symptom shows on, whatever the bug
takes away from others and, if the clean code needs a new message or field, the ICD version (root `CLAUDE.md`,
section 9.6). Read the other author's claims as if they were already in the code. Change the status when it is
pushed; never delete a line.

| Working name | Ticket (the description's title) | Who | Claimed | Where the bug will sit | What the intern sees (the readout it owns) | What it takes away or delays for others | ICD version reserved | Status |
|---|---|---|---|---|---|---|---|---|
| radar-init | No Initialization of Radar Systems | Kevin | 2026-11-29 | `partitions/radar/src/main.cpp`, `start_radars()` | The demo's `start-up report:` lines; the four radars' state before their first command | The targeting, SAR, TFR and AEWC radars wait, INITIALIZING, until their first command (2 s into a scripted flight), then lag about a second | none | pushed 2026-11-29 |
| nav-cardinals | Navigation Display Missing Cardinal Directions | Kevin | 2026-12-05 | `partitions/fms/src/flight_management.cpp`, a new `fill_compass_rose()`; five new fields `rose_*` in `FMS_FLIGHT_DATA` | The N, E, S, W letters on the MFD's Navigation page; the `rose_*` fields | Nothing else: every other field of `FMS_FLIGHT_DATA` is untouched | v1.30 | pushed 2026-12-05 |
| nav-ring | Navigation Display Missing Compass Presentation | Kevin | 2026-12-05 | `partitions/mission/src/mission_computer.cpp`, where `MSN_STATUS` is filled: the line that vouches for the navigation display's range scale; one new field `nav_range` in the eight spare bits of `MSN_STATUS` | The ring (circle) on the MFD's Navigation page and its range label; the `nav_range` field | Nothing else: the letters on that page are `nav-cardinals`' and stay; every other field of `MSN_STATUS` is untouched | v1.31 | pushed 2026-12-05 |
| phase3-health | Not an SSTR: production punch list phase 3, health and built-in test (root `CLAUDE.md` section 8, 2026-12-05) | Alee | 2026-12-05 | Every partition's built-in test (`bit_`, `start_self_test`, `status_.healthy`) and a shared helper in `partitions/common`; the avionics LRU table's BIT input (`update_bit_result`) and its probes; the plant's `TERM_STATUS` | `TERM_STATUS.healthy` of every terminal; the EICAS's BITS rows and the `AVN` line; `AVN_BUS_HEALTH` and `AVN_STATUS` | A partition can now report unhealthy (a producer's data FAILURE_WARNING for over a second, a non-finite output, repeated malformed commands, a failed known-answer self-test). Stale inputs still mean DEGRADED, never unhealthy, so a waiting radar stays healthy (`radar-init`). An SSTR whose bug fails one of these checks shows as a fault on the EICAS: check a new ticket against it | none (v1.32 released: no message changed) | pushed 2026-12-10 |
| sensors-broadcast | Not an SSTR: `PLANT_SENSORS` as one broadcast (timing headroom, production readiness finding 7) | Alee | 2026-12-13 | How the FCS, nav, FMS, terrain-following radar and flight surfaces receive the sensed flight state (their `main.cpp` receive lines); no flight logic | None | Nothing | v1.32 | pushed 2026-12-13 |
| finish-a1 | Not an SSTR: `FINISHING_PLAN.md` A1, the autopilot flies its targets | Alee | 2026-12-13 | `partitions/fms` `command_nav_update` (built); a new `partitions/fcs/src/autopilot.cpp` and its call in `flight_control.cpp`; `partitions/engine` autothrottle | The autopilot's engaged flags; the aircraft following targets | Manual elevator and aileron commands are refused while the autopilot flies | v1.33 | pushed 2026-12-13 |
| finish-a2 | Not an SSTR: `FINISHING_PLAN.md` A2, attitude commands and maneuvers reach the aircraft | Alee | 2026-12-14 | `partitions/fms` `command_attitude`, `command_maneuver`, `command_nav_update`; `partitions/fcs` autopilot and surface command; no fill_compass_rose | The attitude hold flags; the aircraft following attitude commands | Manual surface commands are refused on a surface the hold flies; an attitude command releases the autopilot on that axis | v1.34 | pushed 2026-12-14 |
| finish-a3 | Not an SSTR: `FINISHING_PLAN.md` A3, the autopilot follows the flight plan | Alee | 2026-12-14 | `partitions/fms` `command_nav_update` and a new route-following step; `partitions/mission` `RouteManager::update_position` (waypoint passed abeam) and one new line in `fill_status` (the next waypoint's altitude; not `nav_range`'s line) | A new `route` bit in the autopilot command and `route_engaged` in its status | Nothing: while the route is not engaged every computer behaves as before | v1.35 | pushed 2026-12-14 |
| finish-a4 | Not an SSTR: `FINISHING_PLAN.md` A4, the flight surfaces' loop | Alee | 2026-12-14 | `partitions/surfaces` (the control law, command mixing, trim); `partitions/fcs` two new bits in `FCS_SURFACE_STATUS`; the plant's flight model | The surfaces' positions | A released axis returns to level flight when the surfaces terminal is running | v1.36 | pushed 2026-12-14 |
| finish-a5 | Not an SSTR: `FINISHING_PLAN.md` A5, the gear moves and the flight model is the normal aircraft | Alee | 2026-12-14 | `partitions/airframe` (the sensed gear); the plant's gear and flight model | `AFR_STATUS` gear position | The gear takes seconds to travel; the plant flies its dynamics unless `--walk` | v1.37 | pushed 2026-12-14 |
| finish-c1 | Not an SSTR: `FINISHING_PLAN.md` C1, IFF: a transponder reply for the radars to interrogate | Alee | 2026-12-15 | `partitions/radar` (`targeting_radar.cpp`, `aewc_radar.cpp`: where a track takes its identity); the plant's traffic (`fmofp_plant/traffic.py`) | Track identity on the MFD, TSD and radar pictures; the threat of a friendly track | Friendly tracks are no longer counted hostile by the EICAS fusion alerts | v1.38 (`PLANT_TRAFFIC.target.spare_0` becomes `transponder`) | pushed 2026-12-15 |
| finish-c5 | Not an SSTR: `FINISHING_PLAN.md` C5, a third hydraulic system and an oxygen bottle pressure | Alee | 2026-12-15 | `partitions/hydraulics` and `partitions/ecs` (the status fill); the plant's hydraulics and cabin worlds | The EICAS's SYS C and OXY PSI rows | nothing | v1.39 (one word each in `PLANT_HYDRAULICS`, `HYD_STATUS`, `PLANT_CABIN`, `ECS_STATUS`) | done 2026-12-15 |
| finish-c2 | Not an SSTR: `FINISHING_PLAN.md` C2, the ECS regulates the cabin and the airframe judges limits | Alee | 2026-12-15 | `partitions/ecs` and `partitions/airframe` (monitor and status fill); the plant's cabin world | The EICAS's cabin rows; `AFR_STATUS` limit flags | nothing | v1.40 (`PLANT_ECS_CMD` 27/26, efforts and limit bits in `ECS_STATUS`, limit bits in `AFR_STATUS`) | done 2026-12-16 |
| finish-c3 | Not an SSTR: `FINISHING_PLAN.md` C3, wind, load-dependent consumption, engine spool-up, afterburner fuel | Alee | 2026-12-16 | `fmofp_plant` (position, engines, electrical); the FMS's `fill_flight_data` ground speed and track; the nav's dead reckoning input | The dashboard's flight numbers; `FMS_FLIGHT_DATA` ground speed and track | nothing | v1.41 (`ground_speed`, `track` and their SSMs in `PLANT_SENSORS`/`BCAST_PLANT_SENSORS`) | done 2026-12-16 |
| finish-c4 | Not an SSTR: `FINISHING_PLAN.md` C4, the five displays left open: holographic weather page, autopilot bugs on the PFD, mission briefing texts, LRU table, flight data recorder dump | Alee | 2026-12-16 | `fmofp_display` (PFD, MFD, EICAS windows); the mission computer's briefing publication; `FlightDataRecorder`'s dump | The PFD's tapes, the MFD's mission and weather pages, a panel under the EICAS | nothing | v1.42 (`PFD_AUTOPILOT`, the `MSN_BRIEF` and `FDM_RECORDS` blocks, `FDM_CMD DUMP`) | done 2026-12-16 |
| finish-limits | Not an SSTR: the manual's known limitations (turn anticipation and leg intercept, a SAR spotlight point, real fitness readings, released stores' effect) | Alee | 2026-12-16 | the mission computer's route guidance and target status; `sar_radar.cpp`'s command; the avionics fitness inputs; the plant | The autopilot's heading on a route; the SAR picture; the fitness rows; a target's status | nothing | v1.43 | done 2026-12-17 |
| sar-menu | Missing SAR Radar | Kevin | 2026-12-20 | A new file `partitions/radar/src/radar_roster.cpp` (and its header): `fitted_radars()`, the loop that builds the mask of the radars this aircraft carries. In the clean code only: one new field `radars_fitted` (five of the spare bits of `RDR_WX_STATUS` word 1) and one statement in `main.cpp`'s `load_outputs` that writes it (not `start_radars()`, which is `radar-init`'s) | The entries of the MFD's Radar sub-menu (standard MFD, CLASSIC and NIGHT themes); the `radars_fitted` field | **The MFD's Synthetic Aperture page cannot be opened while the bug is in, and the SAR picture is drawn nowhere else: no other ticket may show its symptom on the MFD's SAR picture.** The radars themselves, their states, modes, blocks and every other field of `RDR_WX_STATUS` are untouched | v1.44 | claimed, building on Kevin's machine |

## The check script

`together_check.py` in this folder does the merge check and the together-check of the root `CLAUDE.md`'s
section 9.6 (its end lists the commands). It reads each ticket's `<name>/probe.json`, so **a ticket without a
`probe.json` is not checked: write it with the ticket.** Before every SSTR push:
`py sstr/together_check.py check --new <name>`, and paste its table into the ticket's entry below.

The whole table by script on 2026-12-05 (`matrix --alone`, three tickets, eight builds and flights, 5.8
minutes; the merge check before it: six of six orders as exact patches and as real merges):

| state | builds | flies | nav-cardinals | nav-ring | radar-init |
|---|---|---|---|---|---|
| clean | yes | 25/25 | out | out | out |
| all bugs | yes | 25/25 | in | in | in |
| all but nav-cardinals | yes | 25/25 | out | in | in |
| all but nav-ring | yes | 25/25 | in | out | in |
| all but radar-init | yes | 25/25 | in | in | out |
| only nav-cardinals | yes | 25/25 | in | out | out |
| only nav-ring | yes | 25/25 | out | in | out |
| only radar-init | yes | 25/25 | out | out | in |

Run again on 2026-12-20 on `1be998c` (after Alee's ICD v1.32 to v1.43, the finishing plan and release 2.0.0):
the same table cell for cell, 5.4 minutes, `RESULT: OK`. The tickets' pictures and their lists of failing tests
were not taken again that day.

## How the branches are laid out

| Branch | What it is |
|---|---|
| `port/cpp` | The clean code. Small additions an SSTR needs in the clean code ("prep") land here like any change. |
| `sstr/<name>/bug` | The clean code plus only that SSTR's bug, one commit. |
| `sstr/<name>/fix` | The bug branch plus the reference fix, one commit. Same code as the clean commit it was cut from. |

`git diff sstr/<name>/bug sstr/<name>/fix` is the solution and nothing else. The write-up and screenshots of
each SSTR are in `sstr/<name>/` on `port/cpp`, not on its branches.

`<name>` is a working name. Numbers (SSTR-001 upward, easiest first) are given in one pass when all the
tickets exist, by the scores below, and the branches are renamed then. At that point: one frozen
`sstr/baseline`, every bug and fix branch rebased onto it, and `sstr/interns` (the baseline with every bug,
one commit).

**The numbers are also the order the tickets are handed out** (Kevin, 2026-12-05; root `CLAUDE.md` section
9.2, rules 10 and 11): the instructors give a team of four SSTR 1 to 4, one each, then the next four, the same
tickets to every team, and the interns merge each fix into the team's shared branch. So the numbering starts
from the scores and is then adjusted, by as little as it takes, so that the tickets of one round (a team's
worth) are about equally hard, sit in different files and show on different windows, and two tickets that share
a window fall in different rounds. Record for each entry, when numbers are given, its round. A team is four at
most, so teams of three or two have rounds that start elsewhere: hold the rule for any four numbers in a row
(two tickets less than four numbers apart never share a file or a window).

Things already known that the numbering must respect:

- `nav-cardinals` (the letters) and any ticket about the same page's circle share the MFD's Navigation page:
  at least four numbers apart.

## How each one is scored

Five dials, 1 to 5 each. A guide, not a rule (Kevin, 2026-11-29): where a ticket does not fit, the entry says so.

- **Reach**: how far one goes in the running program before the bug is seen.
- **Trail**: how far the cause is from where the symptom points.
- **Disguise**: how wrong the code looks once one is looking at it.
- **Fix**: how much must be changed, in how many files.
- **Knowledge**: what programming and C++ fundamentals it takes.

Rough bands: 5-7 is 1 point, 8-11 is 2, 12-16 is 3, 17-21 is 5, 22-25 is 10.

## Kinds of bug used so far (at most three of a kind per point value, better two)

| Points | Kind | Count | SSTRs |
|---|---|---|---|
| 1 | Some of several repeated lines missing | 1 | radar-init |
| 2 | A block of code missing, to be written with a helper and the pattern around it | 1 | nav-cardinals |
| 2 | A condition the wrong way round (the two outcomes exchanged) | 1 | nav-ring |

## What is out of service or changed while each bug is in (the independence table)

| SSTR | File and function | What it changes that others must not rely on | What it leaves alone |
|---|---|---|---|
| radar-init | `B20SS/ofp/partitions/radar/src/main.cpp`, `start_radars()` | Before their first command the targeting, SAR, terrain-following and AEWC radars report INITIALIZING (not NORMAL) and so does the radar terminal's TERM_STATUS; the start-up report has one line, not six. For a second or so after a radar's first command its picture can lag the clean build (its first block is empty; the SAR waits for the next ground scene). | Every radar works normally from its first mode command or the mission phase's allocation (2 s into the scripted flight). Avionics fault table, crew alerts and every other terminal are as in the clean build. |
| nav-cardinals | `B20SS/ofp/partitions/fms/src/flight_management.cpp`, `fill_compass_rose()` | The five `rose_*` fields of `FMS_FLIGHT_DATA` read zero with `rose_ssm` FAILURE_WARNING; the MFD's Navigation page has no N, E, S, W. | Every other field of `FMS_FLIGHT_DATA` (heading, position, attitude, speeds) and every other terminal and window; the avionics fault count and the crew alerts are as in the clean build. |
| nav-ring | `B20SS/ofp/partitions/mission/src/mission_computer.cpp`, the last statement of `fill_status()` | `MSN_STATUS.nav_range` reads 0 while the mission computer runs; the MFD's Navigation page has no ring and no range label. | The letters on the same page; every other field of `MSN_STATUS` (phase, route, distance and bearing to the next waypoint, the briefing counts); the Mission page, the TSD, the radars' mission allocation; the avionics fault count and the crew alerts are as in the clean build. |

**Rules that follow for later SSTRs**: none may put its bug in `start_radars()` or the lines of `main.cpp`
around it; none may have a symptom that is "radar X shows INITIALIZING / NORMAL at start-up" or that is read
off the start-up report; a ticket about what a radar does in the first second after it is switched on must
be checked against the lag noted above. From `nav-cardinals`: none may put its bug in `fill_compass_rose()` or
`bearing_from_nose()`; none may have a symptom on the Navigation page's letters; **a bug that makes the FMS's
sensed heading stale, invalid or not finite would also take the letters away** (the rose needs a good heading),
so a later ticket about the heading must be confined so that the FMS still has one, or the two tickets are
told to Kevin as a clash. From `nav-ring`: none may put its bug in `fill_status()`'s last statement or in
`nav_display_range()`; none may have a symptom on the Navigation page's ring or its range label; **a bug that
leaves the mission computer neither NORMAL nor DEGRADED, or that stops the MFD hearing `MSN_STATUS`, would
also take the ring away**, so a later ticket about the mission computer's state must be told to Kevin as a
clash. The MFD's Navigation page now has two tickets (letters, ring): no third on that page.

## The entries

### radar-init: "No Initialization of Radar Systems"

- **Status**: built, reviewed by Kevin and pushed 2026-11-29. Details: `radar-init/README.md`.
- **Points**: 1. Reach 1, trail 1, disguise 2, fix 1, knowledge 1 = 6.
- **Kind**: some of several repeated lines missing (four of five).
- **Where**: `B20SS/ofp/partitions/radar/src/main.cpp`, `start_radars()`. One file, four lines.
- **Seen**: in the terminal the moment the program starts (`py -m fmofp_demo`): the start-up report.
- **Prep in the clean code**: the start-up report itself, and a radar the list leaves out waiting for its
  first command (commit `cd811d0` on `port/cpp`).
- **Tests the bug fails** (to leave out of the interns' copy): `test_demo` (DemoRunTest), `test_radar_startup`
  (both tests), `test_radar_e2e`, `test_tfr_e2e`, `test_targeting_e2e`. ctest: none.
- **Branches**: `sstr/radar-init/bug` `c6c0011`, `sstr/radar-init/fix` `f389e92`.

### nav-cardinals: "Navigation Display Missing Cardinal Directions"

- **Status**: built, reviewed by Kevin and pushed 2026-12-05. Details: `nav-cardinals/README.md` (with a
  suggested title for the port: "Compass Rose Cardinal Points Missing on MFD Navigation Page").
- **Points**: 2 (the top of the band). Reach 1, trail 3, disguise 3, fix 2, knowledge 2 = 11.
- **Kind**: a block of code missing, to be written with a helper and the pattern around it.
- **Where**: `B20SS/ofp/partitions/fms/src/flight_management.cpp`, `fill_compass_rose()`. One file, six lines
  (a comment and five statements).
- **Seen**: on the MFD window as soon as it opens (it opens on Navigation): the circle without its letters.
- **Prep in the clean code**: ICD v1.30, the compass rose computed by the FMS and carried in
  `FMS_FLIGHT_DATA`, the MFD's Navigation page drawing its letters from it (commit `beef5ad` on
  `port/cpp`).
- **Tests the bug fails** (to leave out of the interns' copy): gtest
  `CompassRose.FollowsTheHeadingInTheFlightData`; Python `test_compass_rose_e2e` and `test_display_e2e`
  (`test_the_displays_see_the_radars_and_the_fms_and_command_the_radars`).
- **Together-check, 2026-12-05** (section 9.6 of the root `CLAUDE.md`, by hand, 12 s scripted flights):
  both bugs in: the start-up report has one `radar:` line and `rose_ssm` is FAILURE_WARNING; radar fixed, this
  bug in: six lines, FAILURE_WARNING; this fixed, radar bug in: one line, NORMAL; clean: six lines, NORMAL. The
  five radars were operating by 6 s in all four.
- **Branches**: `sstr/nav-cardinals/bug` `ca16f68`, `sstr/nav-cardinals/fix` `d868734`.

### nav-ring: "Navigation Display Missing Compass Presentation"

- **Status**: built 2026-12-05, reviewed by Kevin and pushed the same day. Details: `nav-ring/README.md`
  (with a suggested title for the port: "Compass Ring Missing on MFD Navigation Page").
- **Points**: 2. Reach 1, trail 3, disguise 2, fix 1, knowledge 2 = 9.
- **Kind**: a condition the wrong way round (the two outcomes of one `? :` exchanged).
- **Where**: `B20SS/ofp/partitions/mission/src/mission_computer.cpp`, the last statement of `fill_status()`. One
  file, one line.
- **Seen**: on the MFD window as soon as it opens (it opens on Navigation): no ring and no range label; the
  letters are there.
- **Prep in the clean code**: ICD v1.31, `MSN_STATUS.nav_range` (the navigation display's range scale, chosen
  by the mission computer), the MFD's Navigation page drawing its ring and range label from it (commit
  `e506863`, local until Kevin agrees).
- **Tests the bug fails** (to leave out of the interns' copy): gtest
  `MissionComputerTest.TheNavRangeIsVouchedForOnlyWhileRunning`; Python `test_mission_e2e` and `test_display_e2e`
  (its subtest "the navigation display's range scale").
- **Together-check, 2026-12-05** (section 9.6 of the root `CLAUDE.md`, by hand, 12 s scripted flights, the three
  probes read on each build): clean: out, out, out; this bug alone: radar out, letters out, ring in; all three
  bugs: in, in, in; all but this one: radar in, letters in, ring out. **Merge check**: the three reference fixes
  applied as patches to the all-bugs tree in all six orders, each exactly, the result equal to the clean tree
  each time.
- **Numbering**: at least four numbers away from `nav-cardinals` (the same window).
- **Branches**: `sstr/nav-ring/bug` `9e12b7e`, `sstr/nav-ring/fix` `ac00427`.
