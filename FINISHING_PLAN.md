# Finishing FMOFP 2.0.0

**The goal** (Alee, 2026-12-13): "Production means a finished product with fully functioning code based on the user
manual and anything else applicable to a Flight Management Operating Flight Program."

The port moved the old Python to C++ faithfully, faults included. Finishing means the functions work, not that they
match the old Python. This list is what stands between the code and that goal, in the order proposed. Sizes are in
the units of `CLAUDE.md` section 2 (about half a day each at the port's pace); they are estimates.

Sources: the user manual, the old application's manual (the statement of what it was meant to do), the ICD README
sections 2 (faults kept) and 12 (backlog), and the code.

## A. The aircraft does what the flight management system says (first: this is the heart of an FMS)

| # | Today | Finished | Size |
|---|---|---|---|
| A1 | ~~Autopilot targets are stored and reported; nothing steers~~ | **Done 2026-12-13** (ICD v1.33): the autopilot flies them through the flight control computer and the autothrottle | 2 |
| A2 | ~~Attitude commands and maneuvers change the FMS's own numbers; the aircraft does not move~~ | **Done 2026-12-14** (ICD v1.34): held and flown by the flight control computer until released | 1 |
| A3 | ~~The route is only measured (distance, time to go)~~ | **Done 2026-12-14** (ICD v1.35): the autopilot flies it waypoint to waypoint, with their altitudes | 1.5 |
| A4 | ~~The flight surfaces terminal's control laws push the wrong way and nothing flies its positions~~ | **Done 2026-12-14** (ICD v1.36): signs corrected, the plant flies the measured surfaces, trim moves them | 1.5 |
| A5 | ~~The gear is commanded but never moves; the flight model is opt-in (`--dynamics`)~~ | **Done 2026-12-14** (ICD v1.37): the gear travels and is sensed; the plant flies its dynamics unless `--walk` | 1 |

## B. Results that are wrong today (faults kept from the Python)

| # | Fault | Size |
|---|---|---|
| B1 | ~~SAR change detector masks what it should report (no guard cells)~~ **Done 2026-12-15**: a 21 x 21 guard inside a 31 x 31 window; a ship that moved is reported as two edges | 0.5 |
| B2 | ~~AEWC radar range equation mixes dBW and dBm: nothing beyond about 40 km is detected~~ **Done 2026-12-15**: watts are taken to dBm before the floor is subtracted | 0.5 |
| B3 | ~~Fitness check is an equality: 99 % load reads OK~~ **Done 2026-12-15**: at or above a threshold grades; the placeholder memory reading is 70 | 0.25 |
| B4 | ~~Infrared and LIDAR points: LIDAR has no bearing and never merges with a track~~ **Done 2026-12-15**: a LIDAR point's bearing is its azimuth, so it merges by bearing like the others | 0.25 |
| B5 | ~~A software data load records one of its three components; the periodic test stores results twice~~ **Done 2026-12-15**: a load applies every component it names; each periodic test stores only its own results | 0.25 |
| B6 | ~~Display faults: MFD ENGINE page unreachable, terrain page shows "CLEAR" as health in red, TSD panel floods red, Mach overlaps the speed tape~~ **Done 2026-12-15**: repaired from the port's side in `fmofp_display/display_repairs.py`; the frozen files stay | 1 |

## C. Functions that are missing

| # | Missing | Size |
|---|---|---|
| C1 | ~~IFF: every track is UNKNOWN, so nothing is ever friendly~~ **Done 2026-12-15** (ICD v1.38): the plant's aircraft carry a transponder reply and the radars take a track's identity from it | 1 |
| C2 | ~~Environmental control regulates nothing; the airframe judges no limit~~ **Done 2026-12-16** (ICD v1.40): the ECS's efforts steer the plant's cabin, and the ECS and airframe judge limits | 1 |
| C3 | ~~Wind; an electrical load that depends on what is switched on; engine spool-up; afterburner fuel~~ **Done 2026-12-16** (ICD v1.41): the plant flies in a wind, its engines spool and burn afterburner fuel, its loads draw power | 1.5 |
| C4 | ~~Displays for data that has none: holographic weather page, autopilot bugs on the PFD, mission briefing texts, LRU table, recorder dump~~ **Done 2026-12-16** (ICD v1.42): the SAR change regions are boxed, the holographic MFD draws the weather, the PFD marks the autopilot's targets, the TSD prints the briefing, the EICAS window lists the LRUs, the prompt's `fdr` dumps the recorder | 2 |
| C5 | ~~Third hydraulic system and oxygen pressure, whose EICAS rows read unknown~~ **Done 2026-12-15** (ICD v1.39): the plant's utility system and oxygen bottle fill SYS C and OXY PSI | 0.5 |

## D. Release

| # | Item | Size |
|---|---|---|
| D1 | ~~A minimum machine specification, and an hour-long soak on it~~ **Done 2026-12-16**: the tested machine is in the manual's Getting Started; no program grew in the hour | 0.5 |
| D2 | ~~The manual rewritten for what A to C change~~ **Done 2026-12-16** | 1 |
| D3 | ~~Agreement to the GPL~~ **Dropped 2026-12-16**: the project stays proprietary (Alee) | none |
| D4 | ~~Tag and publish 2.0.0~~ **Tagged 2026-12-16** (`v2.0.0`); no GitHub release published | 0.25 |

Total: about 18 units.

## How each fix is done

One at a time, as the port was: code, tests, ICD, manual and `CLAUDE.md` together, the gate green, one commit.
Where a fix departs from the old Python, the oracle test keeps comparing everything else and asserts the new
behaviour, and the ICD README's section 2 records it. A change to the ICD claims its version in `sstr/LEDGER.md`
first. The three training tickets' places are left mergeable (`py sstr/together_check.py merge`).

## What this changes for the intern program

The faults in section B and much of C were going to be intern tickets (`ofp/docs/TICKETS.md`). Fixed, they are not
available for that. The planted-fault tickets in `sstr/` are unaffected. Kevin should know before B starts.
