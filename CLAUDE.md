# FMOFP Python-to-C++ port: the shared working file

**Read this whole file before doing anything else in this repository.** Two people take
turns on this fork, Kevin (the owner, GitHub `kevinanguyen`) and Alee (GitHub `TubAleeLo`,
who also owns the upstream repository this fork came from), each driving Claude (Fable 5.2)
in their own sessions, on their own machines, at different times. This file is how one
session hands the work to the next. It is checked in on branch `port/cpp`, Claude Code
loads it automatically, and **the copy on disk is only as current as the last `git pull`**,
so the first thing every session does is pull (section 0). The last thing every session
does is update this file and push it with the work (section 0.4). A session that does not
push is invisible to the other person; a session that does not pull may redo or undo their
work.

Section numbers are anchors both agents rely on: add to sections, do not renumber them.
Sections 7 and 8 are append-only.

Contents: 0 session protocol · 1 current state · 2 the units (progress meter, with the open
units' details) · 3 how a unit is ported · 4 rules · 5 machines, tools, commands · 6 gotchas
· 7 unit log · 8 decisions · 9 SSTR authoring (how either agent builds a training ticket; at the
end of the file).

---

## 0. Session protocol (mandatory for both agents)

### 0.1 Start of every session, before reading code or answering anything about the project

1. `git status --short` must print nothing. If it does not, report it to your human and do
   not stash, reset or commit it blindly: it may be the other person's unfinished work on a
   shared machine, or your own from a session that died.
2. `git fetch origin && git fetch upstream`, then `git checkout port/cpp`, then
   `git pull --ff-only origin port/cpp`. If the pull is not a fast-forward, someone committed
   locally without pushing: stop and ask.
3. If the pull changed this file (`git diff --stat ORIG_HEAD HEAD -- CLAUDE.md` prints a
   line), **read this file again in full**: the copy Claude Code loaded at session start is
   stale.
4. Read section 1 (current state) and the last entries of section 7 (unit log). Look for any
   unit marked `IN PROGRESS` or any `wip/` branch named in section 1: that is the other
   person's open work.
5. `git log --oneline HEAD..upstream/main`: if it prints anything, Alee's upstream has
   moved; apply the merge rule (section 4.4) before starting a unit.
6. On a machine's first session: do the setup of section 5 and run `bash B20SS/verify.sh`
   until it is green before changing anything. Then say so in section 7.

### 0.2 Claim a unit before building it

Set the unit's status in the section 2 table to `IN PROGRESS (<name>, <date>)`, commit that
one-line change ("Claim unit N: <name>") and push. It costs a minute and keeps the two of you
from porting the same subsystem. If a unit is already claimed by the other person and the
claim is less than two days old, take another unit or ask your human. A claim older than that
with no `wip/` branch and no log entry is stale: say so in section 7 and take the unit.

### 0.3 While working

One unit at a time, done to the standard of section 3: code, tests, ICD, docs and this file
together. Do not start a second unit in the same commit. Record decisions as they are made
(section 8), not at the end.

### 0.4 End of every turn that changed anything (that is, after every prompt)

1. **Update this file**: section 1 (current state block), the unit's row in section 2, a
   section 7 entry (what was done, how, warnings and lessons, files, tests, numbers), new
   gotchas in section 6, any decision in section 8, and the details of an open unit if you
   learned something about it.
2. **Verify**: `bash B20SS/verify.sh` (section 5.5) must be green. For a change that touches
   only documents, the `icd` step is enough. Never push red to `port/cpp`.
3. **Commit and push**: `git add` the files you changed (never `git add -A` without reading
   `git status`), commit with a message in the style of section 4.6, then
   `git push origin port/cpp`. If the push is rejected, `git pull --rebase origin port/cpp`,
   re-run `verify.sh` if any code conflicted, push again. Never force-push `port/cpp`.
4. **Tell your human** in plain words: what was done, the commit id, the conversion
   percentage with the time left (section 4.7), what is next, and the one decision they must
   make, if any.

A turn that changed nothing in the repository (a question answered) needs no commit: say so.
A decision made in conversation **is** a change: write it in section 8 and push.

Unfinished work never stays on `port/cpp`. If a unit cannot be brought to green before the
session ends, commit it on a branch `wip/<unit>` (tests may be red there), push that branch,
and record in section 1 and section 7 what works, what does not, and the next step. Either
person may continue it in their next session; when it is green it is rebased onto
`port/cpp` (one commit) and the `wip/` branch deleted.

### 0.5 Never

- Never push to `upstream` (TubAleeLo/fmofp, Alee's repository). Keep its push URL disabled:
  `git remote set-url --push upstream DISABLED`.
- Never force-push or rewrite history on `port/cpp`.
- Never edit the frozen Python under `B20SS/FMOFP/`. The C++ is measured against that Python. (Unit 29,
  2026-11-12, was the one sanctioned edit: it cut the old messaging out of it. Upstream no longer merges,
  section 4.4.)
- Never commit build directories, logs, databases or anything under `B20SS/logs/`.
- Never put the other person's or your own secrets, tokens or passwords anywhere in the
  repository, including this file.
- Never delete or rewrite entries of sections 7 and 8; append corrections.

---

## 1. Current state (rewrite this block; keep it short and exact)

- **2026-12-13: the goal is now a finished product** (Alee, section 8): the next work is `FINISHING_PLAN.md`, one item at a time, A before B. Release 2.0.0 (the licence: see 2026-12-16 below).
- **2026-12-13 (later): finishing plan A1 done, ICD v1.33** (the autopilot flies heading, altitude, vertical speed and
  airspeed; 166 message definitions, 56 relays).
- **2026-12-14: finishing plan A2 done, ICD v1.34** (attitude commands and maneuvers are flown and held until released;
  167 message definitions, 57 relays). Next then: A3.
- **2026-12-14: finishing plan A3 done, ICD v1.35** (`do autopilot route=1` flies the flight plan; 168 message
  definitions, 58 relays). Next then: A4.
- **2026-12-14: finishing plan A4 done, ICD v1.36** (the flight surfaces in the loop; 170 message definitions, 60
  relays). Next then: A5.
- **2026-12-14: finishing plan A5 done, ICD v1.37** (the gear travels and is sensed; the plant flies its dynamics
  unless `--walk`; 171 message definitions, 61 relays). Group A is complete. **The next ICD change takes v1.38.**
  Next: group B (tell Kevin first: it changes faults kept for intern tickets).
- **2026-12-15: finishing plan B1 done, no ICD change (still v1.37)**: the SAR change detector has guard cells and
  reports a moving ship. Alee said to start group B on 2026-12-15; **Kevin has not been told** (the plan asks that he be
  before B starts). **The next ICD change takes v1.38.** Next: B2 to B6.
- **2026-12-15 (later): finishing plan B2 done, no ICD change (still v1.37)**: the AEWC radar's range equation takes
  watts to dBm (30 dB), so aircraft out to about 250 km are detected, not 40. Kevin still has not been told. Next: B3 to B6.
- **2026-12-15 (later): finishing plan B3 done, no ICD change (still v1.37)**: the avionics fitness check grades at or above
  a threshold. **`ofp/docs/TICKETS.md`'s example ticket OFP-001 is that fault: it is repaired, so the example no longer
  reproduces.** Next: B4 to B6.
- **2026-12-15 (later): finishing plan B4 done, no ICD change (still v1.37)**: a LIDAR point's bearing is its azimuth, so LIDAR
  contacts merge by bearing and the contact table no longer fills with a hundred bearingless points. Kevin still has not been
  told. Next: B5 and B6.
- **2026-12-15 (later): finishing plan B5 done, no ICD change (still v1.37)**: a software data load applies every component it
  names, and each periodic test stores only its own results (`pbit_comm_stored` reads 3, was 5). Kevin still has not been told. Next: B6.
- **2026-12-15 (later): finishing plan B6 done, no ICD change (still v1.37). Group B is complete.** The four display faults are
  repaired from the port's side (`fmofp_display/display_repairs.py`): the MFD's ENGINE page is in the menu, the terrain page's health
  is NORMAL not the clearance level, the TSD's metrics panel is no longer flooded red, the PFD's Mach number is beside the speed box.
  **Kevin still has not been told group B was done.** Next: group C, one item at a time.
- **2026-12-15 (later): finishing plan C1 done, ICD v1.38** (IFF: the plant's aircraft carry a transponder reply and the radars
  take a track's identity from it; no message added; 171 message definitions, 61 relays). **The next ICD change takes v1.39.**
  Next: C2 to C5.
- **2026-12-15 (later): finishing plan C5 done, ICD v1.39** (the plant's utility hydraulic system and oxygen bottle fill the EICAS's SYS C and OXY PSI rows; 171 message definitions, 61 relays). **The next ICD change takes v1.40.** Next: C2 to C4.
- **2026-12-16: finishing plan C2 done, ICD v1.40** (the ECS regulates the plant's cabin, the ECS and the airframe judge limits; 172 message definitions, 62 relays). **The next ICD change takes v1.41.** Next: C3, C4.
- **2026-12-16 (later): finishing plan C3 done, ICD v1.41** (the plant flies in a wind and `PLANT_SENSORS` carries the ground speed and track; its engines spool up and burn afterburner fuel; its electrical loads follow what is switched on; 172 message definitions, 62 relays). **The next ICD change takes v1.42.** Next: C4.
- **2026-12-16 (later): finishing plan C4 partly done, no ICD change (still v1.41)**: the MFD's SAR page boxes the significant change regions (the ship that moved is two boxes). The other five displays of C4 (holographic weather page, autopilot bugs on the PFD, mission briefing texts, LRU table, recorder dump) are not done. **The next ICD change takes v1.42.** Group C is otherwise complete.
- **2026-12-16 (later): finishing plan C4 done, ICD v1.42; group C is complete** (PFD autopilot bugs, briefing texts on the TSD, holographic weather page, LRU panel under the EICAS, `fdr` recorder dump; 173 message definitions, 63 relays). **The next ICD change takes v1.43.** Kevin has not been told groups B and C were done. Next: group D, not started.
- **2026-12-16: finishing plan D1 and D2 done** (tested machine and hour soak; manual brought up to groups A to C;
  `RELEASE_NOTES_2.0.0.md` drafted). **The GPL was dropped the same day** (Alee, section 8): the project is proprietary
  again, D3 is gone, and D4 (tag 2.0.0, hand it to the interns) waits only on Alee's word. No ICD change (next is still v1.43).
- **2026-12-16: 2.0.0 is tagged** (`v2.0.0` on `b8949a5`, pushed, CI green). No GitHub release or archive is published.
  The finishing plan is done. Open: PyQt6's licence for copies handed outside the organisation.
- **2026-12-17: the manual's smaller known limits are closed (ICD v1.43)**: holographic heading bug, MAIN BUS LO with no
  generator, turn anticipation and leg intercept, a SAR spotlight point, fitness readings from the plant, a released
  store's crater. Not built: HUD, inertial system, weapon system and fire control radar. **The next ICD change takes
  v1.44.** The `v2.0.0` tag has a fault for the SSTRs: `nav-ring`'s bug patch does not apply to it (repaired after).
- **2026-12-18: route editing and the flaky tests repaired** (no ICD change; the next still takes v1.44): removing a
  waypoint no longer skips a leg; the recorder writes from a thread of its own; section 7. Unit 39 (macOS, Luciano
  Lawson) is on `luciano-lawson`, not merged: it merges cleanly, CI has not run on it and `verify.sh` does not know macOS.
- **2026-12-20 (Kevin's agent): Kevin has now been told that groups B and C were done** (the lines above that say he
  has not are older than this one). The three SSTRs were flown on `1be998c` with the check script: every probe as
  expected (section 7). No SSTR is in review; Kevin's fourth description is awaited. The next ICD change still takes v1.44.
- **2026-12-20 (later): the fourth SSTR, `sar-menu` ("Missing SAR Radar"), is claimed by Kevin and ICD v1.44 is
  reserved for it** (`sstr/LEDGER.md`'s claims table, section 8). It is being built on Kevin's machine and is not
  on `origin` until his review. **The next ICD change after it takes v1.45.** Its place: a new
  `partitions/radar/src/radar_roster.cpp`; in the clean code five spare bits of `RDR_WX_STATUS` and one statement
  in the radar computer's `load_outputs`.
- **Branch** `port/cpp` on `origin` = github.com/kevinanguyen/fmofp-c-port (renamed from
  `fmofp` on 2026-11-04; the old URL redirects, new clones use the new name). HEAD: see
  `git log -1`. Last milestone: `c78d4af` unit 28 scenario engine + debug CLI, ICD v1.23 (2026-11-10, section 7; CI run
  42941262908 all ten jobs green). Before it: `6497634` unit 17 avionics, ICD v1.20
  (2026-11-10, section 7; landed after v1.22; CI run 42925246480 all ten jobs green), `888eafe` unit 20 small
  utilities, ICD v1.22 (2026-11-10, section 7; CI run 42900090742 green), `337820b` unit 19 flight surfaces, ICD
  v1.21 (2026-11-10, CI run 42885140093, section 7), `a63556e` unit 16 power management, ICD v1.19 (2026-11-08; CI
  run 42507980864 all ten jobs green), `c4057ed` (unit 15 sensor management, ICD v1.18; CI run 42439181347 all ten
  jobs green), `d718e09` (unit 18 defensive systems, ICD v1.17; CI run 42435137866: eight green, `linux-gcc` red on
  one unanswered poll in the display e2e on the slow runner, the same code green on the next run, the Linux 3.13
  Python leg red on the flaky `test_weather_radar_live`), `782078f` (the rename and Alee), `8d67afd` (this file and
  `B20SS/verify.sh`), `d82173f` (merge of upstream/main `4c25f52`), `051e57d` (mission computer + comms, ICD v1.16).
- **ICD** v1.32 since 2026-12-13 (the sensed flight state is one broadcast, `BCAST_PLANT_SENSORS`; `FMS_FLIGHT_MODE_CMD` at 12/13; 164 message definitions, 54 relays, worst frame 7512 us; **the next change takes v1.33**). v1.31 since `nav-ring`'s clean-code addition of 2026-12-05 (below). v1.30 is `nav-cardinals`' clean-code addition of the same day (the FMS's compass rose: `rose_ssm` and
  `rose_north`, `rose_east`, `rose_south`, `rose_west` in `FMS_FLIGHT_DATA`, 21 words to 25; no message, relay or
  listener added; **RT 13, the MFD, has no free receive subaddress left**, so anything new for the MFD rides in a
  message it already hears). v1.30 was reviewed and pushed on 2026-12-05. **v1.31 is `nav-ring`'s**
  (`MSN_STATUS.nav_range`, the navigation display's range scale, in that message's eight spare bits; nothing
  added), reviewed and pushed on 2026-12-05 too; **the next change
  takes v1.32** (claim it in `sstr/LEDGER.md`'s claims table or here before using it). `B20SS/icd/fmofp_icd.xml`: 28 terminals, 168 message definitions
  (218 after per-terminal expansion), 58 message relays (15 broadcast), 24 block streams (12 layouts, 12 relayed
  copies), 9 mode codes, 89/89 legacy types mapped. The bus controller has a **command port** at `port_base + 34`
  since v1.23 (ICD README section 7): a client queues a receive transaction and is acknowledged with the
  controller's frame count; `fmofp_bus/command_port.py` is the Python client, `fmofp_bus/bus_view.py` the picture
  of the bus both clients use. Since v1.24 (the repairs of 2026-11-14, no message changed) the port also
  **numbers the clients' commands** (a numbered command, frame type 6: `cmd_seq` 101 to 200 per destination,
  counted by the controller for all clients) and **gives each client its own copy of the monitor stream** (a
  monitor request, frame type 7: up to four listeners beside the fixed monitor port, three seconds a request);
  a view's frame count is the controller's own. v1.25 adds the crew alerting terminal (RT 26, unit 31), v1.26 the stores management terminal (RT 28, unit 32), v1.27
  what the holographic PFD and MFD read (unit 34: the fuel and the warning contacts to the PFD, the stores to the MFD),
  v1.28 the FCS's commanded deflections to the plant (`PLANT_FCS_SURFACES`, unit 36), v1.29 the mission briefing
  (`MSN_BRIEF_CMD`, `MSN_STATUS` at 8 words) and the radar computer following the mission phase (unit 37).
- **C++ partitions (processes)**: FCS (RT 5), nav (RT 7), FMS (RT 12), radar computer
  (RT 9: weather, terrain-following, targeting + track fusion, AEWC, synthetic aperture),
  engine management (RT 3), mission computer (RT 6), communications (RT 2), defensive
  systems (RT 22), sensor management (RT 10), power management (RT 8), flight surfaces
  (RT 21), environmental control (RT 4), hydraulics (RT 19), airframe systems (RT 20), flight
  data monitoring (RT 23), avionics (RT 1: LRU health, built-in tests, fitness, software
  configuration), crew alerting (RT 26: the EICAS's warning, caution and advisory list, unit 31), stores
  management (RT 28: the SMS's stations, master arm, release and jettison, unit 32); the bus
  controller `fmofp_bc`, which also writes `AVN_BUS_HEALTH` for RT 1 once
  a second and takes the clients' commands on its command port (`--no-command-port` closes it); tools
  `fmofp_nav_tool`, `fmofp_radar_tool`, `fmofp_engine_tool`, `fmofp_mission_tool`, `fmofp_defensive_tool`,
  `fmofp_sensor_tool`, `fmofp_power_tool`, `fmofp_surfaces_tool`, `fmofp_utilities_tool`,
  `fmofp_avionics_tool`, `fmofp_cas_tool`, `fmofp_stores_tool` (stdin oracles for the Python tests).
- **Python test equipment on the bus**: the plant `py -m fmofp_plant` (RT 27: the aircraft's
  random-walk flight state, or with `--dynamics` (the demo's, unit 36) upstream's flight dynamics flown by the FCS's
  commanded deflections, GPS pseudoranges, weather, terrain, two engines, air traffic, the
  ground scene, the RF environment, the ESM intercepts, the sensor scans, the electrical
  readings, the cabin, the hydraulic pressures, the airframe gauges; since v1.23 it takes the scenario engine's
  injections, an aircraft into its traffic and a storm cell into its sky); six display terminals
  `py -m fmofp_display radar|pfd|mfd|eicas|tsd|sms` (RT 15, 11, 13, 14, 16, 17), each an unchanged FMOFP display
  class fed from the bus through `fmofp_display/*_feed.py`, in the theme `--theme classic|modern|night` asks for
  (unit 34: MODERN builds the holographic PFD and MFD, fed by `fmofp_display/holographic.py`); the one-command
  demo `py -m fmofp_demo` (`--theme` too); **the scenario
  engine** `py -m fmofp_scenario FILE [--speed S]` (`fmofp_scenario/`: the frozen `Interfaces/scenarios/*.xml` fired
  as bus commands through the command port, timed by the bus frame) and **the debug CLI** `py -m fmofp_cli [-c CMD]`
  (`fmofp_cli/`: `terminals`, `status`, `msg` from the monitor, `send ID field=value` of any ICD command, the
  `scenario` commands, since unit 33 `tables` / `table NAME [N]`, since unit 35 `do NAME` (upstream's canned
  messages by name), `mode DAY|NIGHT|NVG` (every display) and `test SUITE` (the port's tests in a child process)); **the data recorder** `py -m fmofp_recorder`
  (`fmofp_recorder/`: upstream's services' SQLite tables written from a copy of the monitor stream into
  `logs/recorder/`; `py -m fmofp_demo --record` runs it beside the demo); the bus library `fmofp_bus` with
  generated `fmofp_bus/icd/`.
- **Load**: 25 terminals, 111 scheduled messages, worst minor frame 8784 us of the 10000 us budget since v1.29 (the
  schedule's estimate; 23 terminals and 8612 us before unit 31). On Alee's machine after unit 32 (2026-11-18,
  optimised build): a 45 s headless demo, 2250 frames, 1 overrun, 25/25 answering. The numbers below are from
  before unit 31. The real-time demo, thirty seconds headless with the scripted events, 1500 frames, 23/23
  answering: on Alee's machine 26-42 overruns before unit 30's first part and, after it (2026-11-11), 0-9 on the
  debug build (seven runs: 7, 1, 7, 0, 6, 4, 9) and 0-6 on the optimised build (1, 5, 6, 1, 0, 0, and one run of 91
  in which 69 frames started late and every terminal was slow at once: the machine, section 7). Kevin's machine,
  before that part: 2-3 overruns with 23 terminals (13 right after the gate), 0 with 22; after it, with the
  optimised build (2026-11-11, section 7): three runs, 1500 frames each, 0 overruns in all three, worst frame 11.5, 9.5 and 9.7 ms (24-26 ms on the debug build the day before), 23/23 answering, 19 scripted commands sent; after unit 29 (2026-11-14, section 7): four runs, 0 overruns in each, worst frame 7.6-8.3 ms, every terminal's worst answer under 1.8 ms; after the repairs of that day, the machine hours into builds: four runs, 0 overruns in each, worst frame 11.7-14.9 ms. **That rise was the machine that afternoon, not the repairs** (measured 2026-11-17, section 7): the code before the repairs and each step after them, flown in turn with two fixed plant seeds, thirty flights: 0 overruns in every one, the five versions' median worst frame 6.8 to 7.6 ms (7.0 before the repairs, 7.4 at the head), the radar computer's mean answer 40 us and its worst 1.0 to 1.6 ms for every version; the one flight flown while the desktop was busy read 18.9 ms. `fmofp_bc --report` now says which terminal held each overrun frame up (section
  5.5).
- **Tests**: Python 400 OK and 372 gtests with `nav-ring`'s range ring (pushed 2026-12-05); 397 and 370 with
  the compass rose of 2026-12-05 (393 and 368 after Alee's punch
  list phase 1; 390 since the radar start-up report of 2026-11-29; 388 before; `fmofp_bus/tests`, about 75 s on Kevin's machine, 90 s on Alee's); C++
  ctest 2/2 (355 hand-written gtests + generated ICD round-trip tests) on the debug build and on the optimised
  one, cppcheck clean; the whole Python suite also passes against the optimised build (`PRESET=<preset>-release
  bash B20SS/verify.sh cpp py load`); line coverage of the flight code 93.8 %, every module (bus, osal, bc, each
  partition) at 86 % or more against a floor of 80 % (`cmake --build --preset coverage`); `test_timing.py` holds
  every partition's mean answer to the bus under 4 ms (measured 0.05-0.6 ms) and the schedule's estimate under
  9500 us (8612). CI (`.github/workflows/ci.yml` job `cpp`: linux-gcc, linux-asan, linux-gcc-release and, since
  unit 30 part 2, coverage; and Alee's eight Python legs).
- **Meter**: 37.5 of 37.5 units = **100 %** (section 2): units 35 (the prompt), 36 (flight dynamics), 37 (the
  mission phase and briefing) on 2026-11-21 and 38 (the user manual) on 2026-11-22 are done. Units 1-30 were done on 2026-11-12; units 31 (the
  EICAS's crew alert rules to C++) and 32 (a stores management computer for the SMS) on 2026-11-18; unit 33
  (data recording, the punch list's item 2) and unit 34 (the display themes and the holographic PFD and MFD, the
  punch list's item 3) on 2026-11-21. Every unit is DONE or STRUCK. The punch list of
  2026-11-21 (section 7) had items 2 to 7 in the meter as units 33 to 38, all done; item 1 is Kevin's. What comes next is not in the number: the intern-ticket authoring phase, which starts with
  the five open questions at the end of `ofp/docs/TICKETS.md`.
- **The old Python application is retired** (unit 29, 2026-11-12, section 7): `FMOFP/local_messaging/`,
  `FMOFP/MIL_STD_1553B/`, `Interfaces/userInterface/messaging/`, `Interfaces/predefinedMessages/`, the boot
  modules of `core/` (`system_manager`, `initializer`, `baseStartUp`, `systemsStartUp`), `SystemStart.py`, the
  messengers and completion handlers, the old CLI and loop prevention, and their tests are deleted: 263 files,
  about 99,000 lines. What is left under `B20SS/FMOFP/` (282 Python files, about 84,000 lines) is the subsystems'
  logic the oracle tests run, the display classes, `core/event_driven_communication.py`, `storage/`, `Utils/`
  and 18 legacy suites (`FMOFP/Tests/run_all_tests.py`, all green). **`py FMOFP/Main.py` starts the demo**
  (`fmofp_demo`). The old bus's message table lives on as `B20SS/icd/legacy/message_schemas.py` (the ICD
  tool's legacy check reads it).
- **Upstream**: merged through `4c25f52` (2026-11-02), and **the line is cut since unit 29**: later
  `TubAleeLo/fmofp` commits touch files this branch deleted or cut, so they are no longer merged (section 4.4).
  Port baseline for the ported logic stays `0ab9236` (Alee's freeze, 2026-10-10).
- **Branches on the fork since 2026-11-29** (Kevin, sections 7 and 8): `port/cpp` (the working branch, as before),
  `main` (the default branch: fast-forwarded to `port/cpp` that day, it had been the Python of 2026-09-29; it does
  not follow by itself, so whoever wants it current pushes `port/cpp` onto it again, fast-forward only) and
  `port/flight-sim` (Dclothier's, the third contributor: a flight simulator view for the interns; created
  2026-11-18 at `c55ff8c`; since 2026-12-03 its own plan and units are `FLIGHT_SIM.md` on that branch, outside this
  file's meter (section 8); not ours to touch). Derek's machine is set up and green (section 7, 2026-12-03). **Deleted that day**: `bug/SSTR-001` to
  `-007` and `intern-canonical`, the Python-era training tickets; a `git bundle` of them is on Kevin's machine
  only (`.claude/archive/sstr-python-era/`, outside the repository). Wherever this file still says those branches
  are on the fork, or that item 1 of the punch list waits on Kevin, this line is the newer one. **Next, Kevin's
  own work**: new SSTRs written against the C++, graded 1, 2, 3 and 5 story points (perhaps one of 10). **His
  ground rules for them are section 8's entry of 2026-11-29 ("the SSTR ground rules")**: read it before touching
  an SSTR. Each SSTR's bug and its proposed solution go on branches of this fork (Kevin: the fork being public is
  no concern). Subagents: section 4.9 (Opus 5.5 only, a four-part brief). Kevin agreed with the rubric and the
  branch layout of section 7 on 2026-11-29 **as a working guide, not a fixed rule** (section 8): score each SSTR
  with it, and bend it when a description calls for it, saying so. There is no SSTR-000 (the old demo
  bug is dropped, section 8). **First description received 2026-11-29, "No Initialization of Radar Systems"**:
  **built 2026-11-29 as `radar-init`** (1 point; Kevin's way: only the weather radar is brought online at
  start-up, the fix adds the other four lines in `partitions/radar/src/main.cpp`). **The SSTRs' own records are
  `sstr/LEDGER.md` (read it before proposing or building any SSTR) and `sstr/<name>/README.md`** with the
  screenshots; the code is on `sstr/<name>/bug` and `sstr/<name>/fix`. **Kevin's standing rule (section 8):
  nothing of an SSTR is pushed until he has been told the bug, its file and its solution and has seen the
  expected and actual pictures.** `radar-init` had that review and was pushed on 2026-11-29 (Kevin: "very well
  done! go ahead and push"). For a later SSTR: unpushed commits on Kevin's local `port/cpp` and local
  `sstr/<name>/` branches that `git ls-remote --heads origin "sstr/*"` does not show mean its review is still
  open; a session that has not had Kevin's word must not push, reset or rebase them. **Second description
  received 2026-11-29, "Navigation Display Missing Cardinal Directions"** (the MFD's Navigation page without its
  N, E, S, W): the page is static Python today. **Kevin decided on 2026-12-05 that every SSTR is debugged in
  C++ (section 8): no SSTR's fix is in Python.** So this one is being built the C++ way under the working name
  `nav-cardinals`: the FMS computes a compass rose, carried in `FMS_FLIGHT_DATA` (five new fields, ICD v1.30
  reserved: the MFD has no free receive subaddress for a message of its own), the MFD window draws the letters
  from it, and the fault is planted in the FMS's C++. **Built, reviewed by Kevin and pushed on 2026-12-05**
  (the clean addition `beef5ad` on `port/cpp`, `sstr/nav-cardinals/bug` `ca16f68`, `sstr/nav-cardinals/fix`
  `d868734`, the write-up and pictures in `sstr/nav-cardinals/`; 2 points). **The together-check script exists since 2026-12-05: `sstr/together_check.py`, read from each
  ticket's `sstr/<name>/probe.json` (section 9.6's end): `py sstr/together_check.py check --new <name>` before
  every SSTR push.**
  **Third description received 2026-12-05, "Navigation Display Missing Compass Presentation"** (the MFD's
  Navigation page with neither its circle nor its letters): **it clashes with `nav-cardinals`** (the same page;
  the letters are that ticket's) and the circle is fixed Python drawing with no C++ behind it. **Kevin chose
  its own ticket ("Separate ring ticket", section 8): claimed as `nav-ring`, ICD v1.31 reserved**: the circle
  becomes the navigation display's range ring, its scale chosen by the mission computer and carried in
  `MSN_STATUS`'s spare bits; the fault goes in the mission computer's C++. **Built, reviewed by Kevin and
  pushed on 2026-12-05** (the clean addition `e506863` on `port/cpp`, `sstr/nav-ring/bug` `9e12b7e`,
  `sstr/nav-ring/fix` `ac00427`, the write-up and pictures in `sstr/nav-ring/`; 2 points). **Three SSTRs exist
  (`radar-init`, `nav-cardinals`, `nav-ring`); no SSTR is in review on Kevin's machine. The MFD's Navigation
  page has its two tickets: no third one on that page. The next ICD change takes v1.32.** **Since 2026-12-05 Alee authors SSTRs too,
  with his own agent: section 9 is the method for both agents, and the claims table at the head of
  `sstr/LEDGER.md` says who is building what, where, and with which ICD version. Claim before you build.**
- **For the day the SSTRs move to the interns' Bitbucket repository** (Kevin, 2026-11-29; nothing to do before
  then, and none of it applies to this GitHub fork, where bugs, fixes and tests all stay in the open): (1) the
  tests give the answers away: a planted bug makes a named gtest or Python test fail, so what the interns get
  must leave out every test a planted bug fails (list them per SSTR as each is written: the `sstr/NNN/bug`
  branch's failing tests are that list); (2) the interns' copy is one commit with no history, or `git log -p`
  shows each bug; (3) it carries no `sstr/*/fix` branch and no write-up; (4) this file, the ICD README's notes
  and anything else that names a planted bug is checked before it goes; (5) decide then whether the frozen
  Python logic the C++ was translated from goes along (it is a line-for-line reference for ported logic); (6)
  the `sstr/` folder (the ledger, each SSTR's write-up and pictures) does not go, and each entry of
  `sstr/LEDGER.md` lists the tests its bug fails; (7) the interns work three or four to a shared parent branch
  and merge each finished ticket into it (Kevin, 2026-12-05, section 9.2 rule 10): the held-back tests are the
  instructors' acceptance check once a parent branch has every fix (it should then equal the clean code), and
  the expected and actual pictures of tickets that share a window are taken from the all-bugs build.
- **2026-12-05 (Alee's agent, section 7)**: upstream's C24.1 fixed in the C++ FMS (empty `FMS_ATTITUDE_CMD` and
  `FMS_NAV_UPDATE_CMD` now `REJECTED_INVALID`; ICD README section 2), and `PRODUCTION_READINESS.md`, an analysis of
  what the port needs before a production release, put to both humans. Its first two findings are theirs to
  answer: what "production" means here, and the license. **Production work since (same day, section 7)**: the
  punch list built from that analysis stays on Alee's machine (`PRODUCTION_PUNCH_LIST.md`, not committed: its
  phases 1-8 are quick fixes, CI and tests, health and BIT, reliability and operations, packaging and release,
  documents, product functions if "product" is chosen, the release gate; its phase 0 is the humans' decisions).
  Phase 1, the quick fixes, is done (Q1-Q9). **Phase 2, CI and tests, is done**, C4 included since Alee's answer
  of 2026-12-05 (**the gate now builds and tests the optimised preset too**: `verify.sh`'s `release` step, section
  5.4; `verify.sh fast` leaves it out): the end-to-end tests de-flaked (`fmofp_bc --strict-allow`,
  `_support.STRICT`), fuzz targets (`ofp/fuzz/`), a soak test (`py -m fmofp_demo.soak`), CI jobs `windows`,
  `port-python` and `fuzz`, the port's Python coverage floor (83 %, `pyproject.toml`), failing tests named as
  annotations (`.github/scripts/run_port_suite.sh`). **The first 60-minute soak found a leak in the radar display
  window** (432 MB to 1,578 MB in an hour; everything else flat): phase 4's to fix (section 7). **Phase 3, health
  and built-in test, is done** (H1-H4, 2026-12-10, section 7): a partition's built-in test can fail, and a failure
  reaches the EICAS. H5, the fitness check, waits on the humans: it is `TICKETS.md`'s example ticket OFP-001.
  The phase needed no ICD change, so **v1.32 is free again**. **Phase 4, first part (2026-12-10, section 7)**: the radar
  window's colour tables are pruned (the hour-long soak's growth: cause found, no new soak flown yet) and a partition exits
  with code 3 after 30 s with no controller (`FMOFP_BUS_LOST_S`, 0 = off). Phase 4's rest: restarting a dead partition, a
  terminal that resynchronises when the controller restarts, timing headroom, the command port's access.
- **Open work / claims**: none; no `wip/` branch. **CI**: `linux-asan` was red on its Build step from unit 37
  (`2fbc4b0`) to unit 38 (`314431a`), every other job green; repaired 2026-11-23 (section 7). **Waiting on the humans, outside the
  meter**: (1) the ticket format: `ofp/docs/TICKETS.md` is still marked DRAFT, with five questions for Alee and
  Kevin at its end (how interns submit work, hints, planted-fault tickets, the level scale, the SSTR tickets as
  a model); tickets live as issues on this fork (Alee, section 8). (2) **Kevin: issues are switched off on the
  fork: turn them on (Settings > General > Features > Issues) and create the label `intern-ticket`.** (3)
  **Kevin: unit 29 (`49314b2`) was Alee's decision alone; it is one commit, read section 7's entry and say if
  anything should come back.** (4) *Done 2026-12-05*: the release build is a leg of `verify.sh` (Alee's answer,
  section 8; Kevin may overrule). (5) *Done 2026-11-14*: the demo after unit 29, measured on Kevin's idle machine with the optimised
  build: four runs of 1500 frames, 0 overruns in each (section 7). Kevin's agent put items 1 to 4 to Kevin on
  2026-11-14 with its review of unit 29 on his machine (section 7: the gate green on both builds, the legacy
  suites and the coverage floors too, nothing found that should come back); his answers are awaited. **Put to
  Kevin again on 2026-11-17, in plain words, each with his agent's recommendation** (section 7's last entry):
  accept unit 29; the instructor branches saved to a file on his machine and deleted from the public fork, then
  issues switched on and the label made (the agent can do all three once he says yes: they are his repository's
  settings and a deletion); the optimised build as a leg of the gate (about a minute and a half more); and an
  answer proposed for each of the five ticket questions. (6) *Done 2026-11-17*: the worst frame after the
  repairs is explained (the Load line above). Backlog,
  nobody's yet: the ICD README's section 12. Last session: Alee's, 2026-11-21/22 (units 35 to 38: the prompt, flight dynamics, the mission phase and
  briefing, the user manual rewritten); before that, the same day, Alee's (the fork compared with upstream: a
  punch list of seven items, section 7; then unit 33, data recording, and unit 34, display variants, done); before it Alee's, 2026-11-18 (Kevin's
  `d334684` checked on his machine; units 31, crew alerting, and 32, stores management, added and done); before it Kevin's, 2026-11-17 (Alee's repair checked, the worst frame explained, a
  first-start failure repaired, section 7).
  **Repaired 2026-11-17**: `py -m fmofp_demo` failed on its first start on a fresh clone (the frozen logger's
  folder, raced for by six display programs: seven first starts of seven on new checkouts); the display programs
  make the folder first (`fmofp_display.app.bootstrap`, ICD README section 2, section 7).
  **Found by that analysis, for both humans**: the instructor branches `bug/SSTR-001` to `-007` (each an
  "INSTRUCTOR-ONLY" commit naming the planted bug and its fix, whose own message says it "MUST NOT be
  included in ... any intern-visible repository") are on this fork, which is public and is the chosen
  intern tracker (section 7). Alee's machine rebuilt the optimised preset and ran both gates and the lint on the repairs on 2026-11-16
  (section 7: all green; its demo timing not measurable that day).
- **Repaired 2026-11-14, all five** (Kevin: "fix them all", section 8): what his agent's test of the finished
  port found that day. Three commits, each green here and on CI, ICD v1.24, the meter unmoved: `2cc2a22` the
  clients (a, b, c), `9780f87` the rain area (e), `bd228a4` the radar window (d) (section 7 has an entry for
  each). No claim is open. **A sixth, found while repairing, is repaired too** (Alee: "Yes, repair it", 2026-11-16,
  section 8): a radar window command used to stand on its subaddress for good, so the radar took it again
  after any scripted or client command to the same radar; the display now withdraws it after a second
  (`cmd_seq` 0) and numbers 1 to 100 (ICD README sections 2 and 5, section 7). The five as they were found. In unit 28's clients, Kevin's agent's own work:
  (a) `py -m fmofp_cli` and
  `py -m fmofp_scenario` cannot start beside `py -m fmofp_demo` (exit 2): the demo's dashboard holds the one
  monitor port, so the usage the documents give works only against a bus started without the dashboard, which
  is what the tests do; (b) every new client program numbers its commands from 201 and a terminal ignores a
  number equal to the last it accepted, so a command repeated from a new prompt, or a second scenario's first
  command to a terminal, is acknowledged and dropped; (c) `fmofp_cli -c` runs its commands at the first sync,
  before it has seen the bus ("11 terminals", no status). From the frozen Python, as written: (d) the radar
  window repaints in 7 to 30 s once the weather radar is on (the weather display draws every particle once per
  item), so its buttons answer only between repaints; (e) the plant's rain area grows without limit (15 dBZ at
  the start, over 100 after a minute, the field's 512 after about 140 s), which pegs the weather radar's
  maximum and puts a saturated mass on the weather picture.
- **Lint**: `lint: OK (41 flight sources, no finding)` with clang-tidy 23.1 on Alee's machine, and green on CI's
  older clang-tidy (run 43121089010). If a later run of the `Lint (clang-tidy)` step finds something, fix the
  code or the check list in `ofp/.clang-tidy`, not the step.
- **Known red in CI that is not ours**: Alee's `test_weather_radar_live` is flaky on the
  Windows and 3.12 Python legs (again on the Windows 3.13 leg of run 41932029106, the Linux 3.13
  leg of 42435137866, the Windows 3.13 leg of 42729856922, the Linux 3.14 leg of 42931963850 and the Linux 3.10
  leg of 43325183135). **That test was deleted with the old stack in unit 29** (it is not among the 18 legacy
  suites), so this red cannot recur; the `cpp` jobs are the ones that judge the port.
- **Known flaky in our own `cpp` job**: the display e2e runs the bus under `--strict` with
  seven Python terminals; the slow Linux runner answered one poll late in run 42435137866
  (worst frame 48 ms, exit 1, the next run of the same code green). Its poll timeout is 40 ms
  since unit 15; if it reds again, rerun the job before suspecting the code. The demo test
  (`test_demo.DemoRunTest`) was red once the same way (run 42728027159: 17 overruns in 400 frames
  on the runner, the 7 s radio event not yet on the last dashboard line of an 8 s run); it runs
  ten seconds since 2026-11-09. Every terminal added makes the runner's real-time demo harder
  (23 terminals since unit 17; unit 28 added none): unit 30 should give CI a lighter whole-aircraft check or a
  longer window. Unit 28's scenario e2e runs the controller free-running with four Python terminals under
  `--strict`, like the other e2e tests; its two scenarios take about 10 s together.

---

## 2. The units (progress meter)

Percentage = done weight / 37.5. Weights are rough equal-effort units; change one only with
a reason written in section 8. Status values: `open`, `IN PROGRESS (<name>, <date>)`,
`DONE <date>` (with the section 7 entry), `STRUCK <date>` (with the decision in section 8).

| # | Unit | Weight | Status |
|---|---|---|---|
| 1 | Bus core: words, RemoteTerminal, bus controller, transport, OSAL | 2 | DONE 2026-10-10 |
| 2 | ICD + C++/Python generators + checks | 1 | DONE 2026-10-10 |
| 3 | Python bus library + plant framework + monitor | 1 | DONE 2026-10-10 |
| 4 | FCS partition (RT 5) | 1 | DONE 2026-10-10 |
| 5 | Nav partition (RT 7) | 1 | DONE 2026-10-11 |
| 6 | FMS partition (RT 12) | 1.5 | DONE 2026-10-11 |
| 7 | Weather radar (RT 9) | 2 | DONE 2026-10-11 |
| 8 | Terrain-following radar | 1 | DONE 2026-10-25 |
| 9 | Engine management (RT 3) | 1 | DONE 2026-10-25 |
| 10 | Targeting radar + track fusion | 1.5 | DONE 2026-11-01 |
| 11 | AEWC radar | 1 | DONE 2026-11-01 |
| 12 | SAR radar | 1 | DONE 2026-11-01 |
| 13 | Mission computer (RT 6) | 1 | DONE 2026-11-02 |
| 14 | Communications (RT 2) | 0.5 | DONE 2026-11-02 |
| 15 | Sensor management (RT 10) | 0.75 | DONE 2026-11-08 |
| 16 | Power management (RT 8) | 0.75 | DONE 2026-11-08 |
| 17 | Avionics: LRU health + BIT + fitness + SW configuration (RT 1) | 1 | DONE 2026-11-10 |
| 18 | Defensive systems (RT 22) | 0.5 | DONE 2026-11-07 |
| 19 | Flight surfaces (RT 21) | 0.5 | DONE 2026-11-10 |
| 20 | Small utilities: ECS (RT 4), hydraulics (RT 19), airframe (RT 20), flight data monitoring (RT 23) | 1 | DONE 2026-11-10 |
| 21 | Radar display + PFD on the bus | 1.5 | DONE 2026-10-25 |
| 22 | MFD on the bus | 1 | DONE 2026-10-25 |
| 23 | Broadcast relays | 0.5 | DONE 2026-10-25 |
| 24 | EICAS on the bus | 0.5 | DONE 2026-11-01 |
| 25 | TSD on the bus | 0.5 | DONE 2026-11-01 |
| 26 | SMS on the bus | 0.5 | DONE 2026-11-02 |
| 27 | HUD on the bus | 0.5 | STRUCK 2026-11-02 (the Python HUD is an empty placeholder; removed from the total) |
| 28 | Scenario engine + debug CLI on the bus | 1.5 | DONE 2026-11-10 |
| 29 | Retire the old Python messaging stack and the radar bridge | 1 | DONE 2026-11-12 |
| 30 | Hardening: release build, timing checks, coverage targets, MISRA-subset lint, intern docs | 1.5 | DONE 2026-11-12 (the ticket format a draft, its questions carried to the ticket phase: section 8) |
| 31 | Crew alerting: the EICAS's alert rules to C++ (a new terminal, RT 26) | 1 | DONE 2026-11-18 |
| 32 | Stores management computer for the SMS (a new terminal, RT 28) | 1 | DONE 2026-11-18 |
| 33 | Data recording: the Python services' SQLite tables written from the bus, and the prompt's table commands | 1 | DONE 2026-11-21 |
| 34 | Display themes and the holographic PFD and MFD, fed from the bus | 1.5 | DONE 2026-11-21 |
| 35 | The prompt: upstream's canned messages as named shortcuts, the test suites, one mode for every display | 0.5 | DONE 2026-11-21 |
| 36 | Flight dynamics in the plant: an aircraft that answers its controls, the surfaces' loop closed | 1.5 | DONE 2026-11-21 (flown by the FCS's commands; the surfaces terminal's loop is a ticket: section 2.36) |
| 37 | Mission phase driving the radars; the mission's objectives, rules of engagement and intelligence | 0.5 | DONE 2026-11-21 |
| 38 | The user manual rewritten for the bus, the C++ and the demo | 1 | DONE 2026-11-22 |
| 39 | Native macOS build and verification support | 0.5 | IN PROGRESS (Copilot, 2026-12-15) |

**Done: 37.5 / 37.5 = 100 %.** Open: none.

### 2.35 The prompt, 0.5

DONE 2026-11-21 (section 7), as planned below.

Added 2026-11-21 (Alee, section 8), the punch list's item 4. Upstream's prompt (`Utils/debug/userCLI.py`, deleted in
unit 29) had `send` (a radar, then status or a mode change, by menu), `test` (a menu of nine suites run against the
live program: precipitation and VIL, the FMS, the flight control system, the canned messages, each radar in all its
modes) and `status`; `Interfaces/predefinedMessages` built canned requests for the five radars (mode change,
precipitation, VIL, echo top, elevation, track, lock, sector scan, imagery), the FMS (attitude, navigation,
maneuver) and the FCS (control surface, flight mode, autopilot), each a free-form dictionary. The port's prompt has
`send ID field=value`, which reaches all of them by field and none by name. Plan: `do NAME [args]` (and `do` to list
them): each canned command a named shortcut to its ICD command message (`do wx SURVEILLANCE 200`, `do tgt-lock 3`,
`do attitude roll=10`, `do surface AILERON 5`), the requests for data named after the message to read; `mode
DAY|NIGHT|NVG [display ...]`, the six displays' own mode commands at once; `test [SUITE|list|all]`, the port's
test modules for each of upstream's nine suites (and the rest), run in a child process against the built
binaries; the demo's `--mode` (the displays' mode commands among its scripted events). No C++, no ICD change.

### 2.36 Flight dynamics in the plant, 1.5

DONE 2026-11-21 (section 7, ICD v1.28), as Alee chose below.

Added 2026-11-21 (Alee, section 8), the punch list's item 5. Upstream's FMS carried a flight-control package nothing
ran (`attitude_calculator`, `control_surface_manager`, `flight_dynamics_processor`, `flight_control_system`, 1,773
lines): an aircraft that answers its controls. The plant's flight state is a random walk today (section 6), so the
surfaces' positions and the FCS's surface commands move nothing (ICD README section 12). Plan, to be scoped before
the claim: that package as the plant's aircraft model (world, not flight logic), driven by the flight surfaces'
positions and the engines' thrust, its attitude, airspeed and altitude published as `PLANT_SENSORS` is today; the
random walk kept as a plant option so seeded flights and the tests that hold a quantity still work.

Scoped 2026-11-21, before the claim: the plan's loop cannot close through the flight surfaces terminal. Its
positions are documented trailing edge down positive (`FSF_POSITIONS`), and under that convention the laws ported
from FlightSurfaceService push the wrong way on both axes: elevator = -0.8 x pitch raises a raised nose further,
right aileron = -0.5 x roll rolls a right roll further. The Python never closed the loop, so nothing showed it.
Alee chose (section 8): the plant flies upstream's `FlightDynamicsProcessor` (its simplified response, the one
path the class runs) from the flight control computer's commanded deflections, `FCS_SURFACE_STATUS` relayed to the
plant (aileron + rolls right, elevator + nose up, rudder + nose right, percent of travel), with the kinematics the
class leaves out (the turn of a banked aircraft, the climb of a pitched one, the speed the engines' thrust holds)
as plant world; the surfaces terminal stays as ported and its reversed signs are an ICD README section 2 finding;
the random walk stays the plant's default and the demo flies the dynamics (`--dynamics`).
### 2.37 Mission phase and mission data, 0.5

DONE 2026-11-21 (section 7, ICD v1.29), as Alee chose below.

Added 2026-11-21 (Alee, section 8), the punch list's item 6. Upstream's radar management had a mission-phase
allocation (`update_mission_phase`) and the mission service objectives, rules of engagement and intelligence; nothing
called either. Plan, to be scoped before the claim: the mission computer's phase driving the radars' modes as that
allocation says, and the objectives, rules of engagement and intelligence as `MSN_CMD` commands and `MSN_STATUS`
fields; both new behaviour with the Python's rules, recorded in the ICD README section 2.

Scoped 2026-11-21, before the claim: there is little behind either. `radarControl.update_mission_phase` reads the
radar package's own flight phases (PRE_FLIGHT, TAKEOFF, CLIMB, CRUISE, DESCENT, APPROACH, LANDING, POST_FLIGHT),
not the mission computer's (PLANNING, INGRESS, OBJECTIVE, EGRESS, COMPLETE), and configures only three of them:
TAKEOFF and APPROACH the airport set (weather SURVEILLANCE, TFR TERRAIN_FOLLOWING, targeting, SAR and AEWC
STANDBY), CRUISE the en-route set (weather SURVEILLANCE, TFR TERRAIN_FOLLOWING, targeting SEARCH, SAR STRIPMAP,
AEWC SEARCH); nothing called it. MissionControl's `set_objectives` and `set_roe` copy a list of strings and
`update_intelligence` merges a dictionary; nothing reads any of them. Alee chose to build all of it (section 8):
the radar computer follows the mission phase through a mapping onto those configurations (INGRESS, OBJECTIVE and
EGRESS en route, COMPLETE the airport set, PLANNING none), applied when the configuration changes; the briefing as
`MSN_BRIEF_CMD` (one entry a command, up to 8 of each) with the counts in `MSN_STATUS`. ICD v1.29.
### 2.38 The user manual, 1

Added 2026-11-21 (Alee, section 8), the punch list's item 7. `B20SS/FMOFP_User_Manual/` (17 chapters) and
`FMOFP/docs/` describe the Python application and its deleted messaging. Plan: rewrite the 13 stale chapters for the
bus, the C++ partitions, the displays, the demo, the prompt, the scenario engine and the recorder, every command in
them run before it is written; retire `FMOFP/docs`' Messaging and Threads pages.

Scoped 2026-11-22, at the claim: all seventeen files (10,600 lines) describe the single Python application, its
MIL-STD-1553B library, its messengers and its old CLI; the radar and display chapters describe the display classes
the port still embeds, but their data paths and procedures are the deleted ones. The rewrite keeps the seventeen
file names (the TOC and any link stay valid) and replaces their contents.

DONE 2026-11-22 (section 7): the seventeen chapters rewritten (about 1,470 lines in place of 10,600), the
prompt's commands of chapters 10 and 12 run against a flying aircraft before they were written down;
`FMOFP/docs/Threads.md` and `FMOFP/docs/Messaging/` deleted (`FMOFP/docs/Displays/` stays: the display code's
design notes, still true of the classes the port embeds).

### 2.34 Display themes and holographic variants, 1.5

DONE 2026-11-21 (section 7, ICD v1.27), as planned below, with three findings of the work: the MFD's tactical
picture is the targeting and AEWC radars' tracks (the MFD cannot hear the fused tracks: its own receive
subaddresses are their broadcast numbers); its weather radar page is crossed out, not fed (the embedded holographic
weather display empties its own data at every repaint); the fixed values of seven frozen panel methods are
replaced by rebuilding those methods from the frozen source at import, each replacement counted.

Added 2026-11-21 (Alee, section 8), the punch list's item 3. Upstream chose a display's look by theme
(`visual/theme_manager.py`: CLASSIC, MODERN, NIGHT; their colours, fonts and gradients, which the standard displays
read) and its class by the theme's `display_types` (MODERN: the holographic PFD and MFD) through
`pfd_display_factory` and `mfd_display_factory`. Scoping found the variants were not live upstream: the
holographic PFD has no data feed and upstream's own factory refuses it (`PROVIDES_FLIGHT_DATA = False`: it would
show fixed values as if live); the holographic MFD draws an empty tactical picture and a fixed system status
(fuel 85), its comments asking for a real track source to write `tactical_data`; the futuristic PFD and MFD were
built by nothing; the HUD factory builds an empty `BaseDisplay` either way (unit 27 struck it). So the weight is
1.5, not the punch list's 1-1.5 for a switch. Plan: `--theme classic|modern|night` for the display programs and
the demo (the theme manager's theme; MODERN builds the holographic PFD and MFD, as upstream's factories meant);
the holographic MFD's targets, friendlies, threats, waypoints, system status, radio channels and weapons from
what the bus carries (the fused tracks, the radar warning contacts, the mission plan, the terminals' statuses,
the stores computer); the holographic PFD's flight numbers from the FMS's flight data, with the standard
displays' invalid-data marking over the picture whenever that data is stale, so it never shows a fixed value as
live. The frozen files are not edited (subclasses in `fmofp_display`, as `make_eicas` does). Render tests per
theme and variant; feed tests for every builder.

### 2.33 Data recording, 1

DONE 2026-11-21 (section 7), as planned below. Added the same day (Alee, section 8), the punch list's item 2 (section 7, 2026-11-21). Upstream's services wrote
their state into SQLite (`storage/DBM.py`, the databases named in `dbConfig.xml`) and the old CLI listed and
showed the tables (`list_tables`, `get_table`); the port stores nothing. Scoped from upstream's code: the tables
the running services wrote are `comms_data` (CommsService, 1 Hz, a row each for the radio, the satcom and the
data link, `communication_data.db`), `defensive_events` (DefensiveService, on each auto flare, manual chaff,
manual flare and ECM mode change, `default.db`), `ecu_data` (the ECU, 2 Hz), `fcs_data` (the flight control
computer, 10 Hz) and `surface_data` (the flight surfaces, 50 Hz) in `flight_control_data.db`, `mission_data`
(MissionService, 1 Hz, `mission_data.db`), `pms_data` (power management, 1 Hz, `power_data.db`) and the fuel
system's `fuel_tanks`, `engines` and `fuel_lines` (`default.db`). Never written upstream, so not recorded:
`satcom_data`, `radio_data`, `datalink_data` (their classes asked for a database system, `comms`, that
`dbConfig.xml` does not configure, and nothing built them); the radar's precipitation, VIL and echo-top tables,
the FMS's attitude, navigation, tactical and velocity tables and the display command tables, written by the old
messaging's request services (deleted in unit 29). Plan: a Python client `fmofp_recorder` on the monitor
stream (a subscriber, beside the demo) that builds each row from what the bus carries, with the display feeds'
dictionaries where they exist (already held to the frozen Python), writes the same schemas into the same database
files under an output folder (`logs/recorder/` by default), at the Python's rates counted in bus frames; and
`tables` / `table NAME [N]` in the prompt. No C++ and no ICD change (the C++ partitions do no file I/O by rule).

### 2.32 Stores management (RT 28), 1

DONE 2026-11-18 (section 7, ICD v1.26), as planned below, the partition named `stores` (`ofp/partitions/stores`,
`fmofp_stores`) to keep it apart from the SMS display program. Added the same day (Alee, section 8), from the ICD
README's section 12 ("a stores management computer for the
SMS"). The frozen `sms.py` has no armament system behind it: the eleven stations are `_build_default_loadout()`,
the display's own table; master arm follows the FMS's weapons state (ARMED, READY as TRAIN, else SAFE); the load
and the armed count are computed from the table (`weight x max(qty, 1)` over the stores not EMPTY, EXPENDED or
JETTISONED); the release and delivery modes and the selected station are constants nothing changes. Plan: a
stores management partition (RT 28; 24 and 25 are the gate tests' stubs) holds that table,
ports the master-arm rule and the two sums as written, and adds, as new behaviour with no Python behind it, the
commands the backlog item names: select a station, the release and delivery modes, arm and safe a station,
release from the selected station (only with master arm ARMED and the station ARMED: SINGLE one store, RIPPLE
two, SALVO the rest; EXPENDED at none) and jettison (every store left goes, JETTISONED). `SMS_STATUS` carries
the modes, the sums and one word per station; it reaches the SMS display alone by relay, and the window draws
the computer's table in place of its own. The signature strip (the display's invented RCS and IR sines) is not
part of the unit.

### 2.31 Crew alerting (RT 26), 1

DONE 2026-11-18 (section 7, ICD v1.25). Added the same day (Alee, section 8). The plan below is what was built, with the two departures it named (ICD README section 2).
The frozen `eicas.py` decides the crew's alert list itself, in the display
process: `_compute_alerts` (engine, fuel, hydraulic, electrical, the maximum-thrust advisory), the GCAS and
performance rows `_poll_data` appends, `_compute_defensive_alerts`, `_compute_sensor_alerts` and
`_compute_weather_alerts`: 59 alerts, each a fixed text and severity, some with a number in the text. Plan: a
crew alerting partition (`ofp/partitions/cas`, RT 26, free) hears what the rules read (the broadcasts the EICAS
hears, and its own relays of DEF_STATUS, SNS_STATUS, PWR_STATUS and HYD_STATUS), decides the list in the
Python's order and publishes it as `CAS_ALERTS` (one bit an alert, the numbers the texts carry), relayed to the
EICAS alone; the display window draws that list instead of computing its own (the frozen file not edited).
Oracle: the frozen methods, called on a stand-in `self`, beside `fmofp_cas_tool`. Departures to weigh: the HYD A
and B rows judge the hydraulics terminal's pressures (the display judges its own g-load model, re-applied too
late in the bus window); what the window shows while the alert computer is silent.

The terminal addresses are fixed in the ICD's terminal table (`fmofp_icd.xml`, `<terminals>`):
RT 1 avionics, 2 comms, 3 engine, 4 ECS, 5 FCS, 6 mission, 7 nav, 8 power, 9 radar, 10 sensor
management, 11 PFD, 12 FMS, 13 MFD, 14 EICAS, 15 radar display, 16 TSD, 17 SMS, 18 HUD
(unused), 19 hydraulics, 20 airframe, 21 flight surfaces, 22 defensive, 23 flight data
monitoring, 27 plant, 31 broadcast. Free: 24-26, 28-30.

### 2.15 Sensor management (RT 10), 0.75

DONE 2026-11-08 (section 7, ICD v1.18). The plan that stood here became the ICD README's
v1.18 paragraph and its section 2 rows. As planned: the detections are the plant's
(`PLANT_SENSOR_SCAN`, and `PLANT_ESM` relayed a second time as `SNS_ESM`), the EICAS counts the
fused tracks from the block it already hears, `SNS_STATUS` is the EICAS's own relay (RT 14
SA 3), and there is no contacts block (nothing draws the contacts; `fmofp_sensor_tool` reads the
table for the oracle). One choice beyond the plan: a sensor switched off by `SNS_CMD` leaves
the fusion too (the Python's fusion had its own always-on managers, a path nothing exercised).

### 2.16 Power management (RT 8), 0.75

DONE 2026-11-08 (section 7, ICD v1.19). The plan that stood here became the ICD README's
v1.19 paragraph and its section 2 rows. As planned: the six random draws are the plant's
(`PLANT_ELECTRICAL` at 1 Hz in the Python's order), the bookkeeping is RT 8, `PWR_STATUS`
carries `monitor()`'s snapshot and is the EICAS's own relay (RT 14 SA 4). Beyond the plan:
`set_generator_output`, dead in the Python (the next draw overwrote it), holds the plant's
generator (`PWR_GEN_CMD` → `PLANT_GEN_CMD`) until released; `PWR_CMD` also carries the
component classes' manual controls nothing called (emergency power, APU, engine start, HVAC,
dissipation unit); the EICAS's two generator rows show the one generator and its essential bus
row the 28 V auxiliary bus; the mission equipment batteries stay off the bus.

### 2.17 Avionics: LRU health, built-in test, FM fitness, software configuration (RT 1), 1

DONE 2026-11-10 (section 7, ICD v1.20, landed after v1.22). The plan that stood here became the ICD
README's v1.20 paragraph and its section 2 rows. As planned: the bus controller writes a bus-health
message for RT 1 once a second (`AVN_BUS_HEALTH`, from its poll statistics and each terminal's
`TERM_STATUS`), and RT 1 derives the LRU table from it, applies the forced faults, runs the three
built-in test families, the fitness rule and the software configuration, and publishes `AVN_STATUS`
(the EICAS's own relay, RT 14 SA 8). Changed from the plan: the report is nine masks of one bit per
terminal, not a word per terminal (the ICD tool has no repeated groups); there is no `AVN_LRU` block
(nothing draws the LRUs: three slot masks in `AVN_STATUS` instead); `AVN_CMD` names an LRU by a
key of up to 24 characters, resolved in C++ as `resolve_lru_id` did, so unit 28's scenario engine
sends `failureScenario.xml`'s `<system>` values as written (`fmofp_bus/avionics.py` `key_fields`);
a key that names no LRU declares an entry (four slots). Almost all of this was dead in the Python
(the monitor never started, the tests never run, the EICAS wrote PASS without reading a result):
the quirks kept and the two departures (no random probe fault; the monitor and the power-on test
do run) are Alee's choices of 2026-11-09 (section 8).

### 2.18 Defensive systems (RT 22), 0.5

DONE 2026-11-07 (section 7, ICD v1.17). The plan that stood here became the ICD README's
v1.17 paragraph and its section 2 rows. Two things changed from the plan: `DEF_STATUS` has one
consumer (the TSD draws only the contacts), so it is the EICAS's own relay `EICAS_DEF_STATUS`
(RT 14 SA 1) and only the contacts block is broadcast (`BCAST_DEF_RWR_CONTACTS`, 31/16-17, up
to 64 contacts); and the Python's fused-track branch turned out to be dead (it called
properties as methods), so the port computes the contacts the Python meant to make and the
oracle records the Python's behaviour. The scenario engine's threat injection is `DEF_CMD`
`INJECT_THREAT`, ready for unit 28.

### 2.19 Flight surfaces (RT 21), 0.5

DONE 2026-11-10 (section 7, ICD v1.21). The plan that stood here assumed the Python service followed
the flight control computer's commanded deflections; it follows the sensed roll, pitch and angle of
attack (the FCC's data dictionary, which is `PLANT_SENSORS` on the bus) and nothing read its positions,
so the port takes `PLANT_SENSORS` by relay (`FSF_SENSORS`, the producer's fifth: the relay limit went to
six), publishes `FSF_POSITIONS` with no consumer (the monitor, the dashboard, the recorder to come) and
leaves `FCS_SURFACE_STATUS` alone; closing the loop is backlog (ICD README section 12). `FSF_CMD` carries
`set_flaps`, `set_speedbrake`, `set_rudder` and `set_trim`.

### 2.20 Small utilities, 1 (ECS RT 4, hydraulics RT 19, airframe RT 20, flight data monitoring RT 23)

DONE 2026-11-10 (section 7, ICD v1.22). The plan that stood here overstated the Python: none of the four
classes had a sensor source (the plant invents the cabin, the two hydraulic systems' pressures and the three
airframe gauges, `fmofp_plant/utilities.py`), the hydraulics had one system and a backup (not A/B/C) and compared
a constant 2800 psi for equality with its thresholds (judged at-or-under here), asmConfig.xml has no limits (the
readings are reported, not judged), the gear's "deploy every tick" was already gone from the frozen tree (the
FMS's gear command drives it now, when it changes), and the recorder logged 123 for every parameter (it records
the FDR's three config parameters from the FMS flight data). The EICAS's SYS A/B and CAB TEMP / CAB ALT rows
fill; SYS C and OXY PSI have no system behind them and stay unknown (ICD README section 2).

### 2.28 Scenario engine + debug CLI on the bus, 1.5

DONE 2026-11-10 (section 7, ICD v1.23). The plan that stood here became the ICD README's v1.23 paragraph, its
section 2 rows and its section 7 command-port paragraph. As planned: both stay Python and are clients of the bus; the
bus controller got a command port (`port_base + 34`, frame types 4 and 5) through which a client queues an aperiodic
receive transaction and is acknowledged with the controller's frame count; the engine reads the frozen XML as
`scenarioEngine._parse` did and fires waypoints and phases as `MSN_CMD`, threats as `DEF_CMD INJECT_THREAT`, failures
as `AVN_CMD` with `key_fields`, and radar contacts and weather cells as injections into the plant
(`PLANT_INJECT_CONTACT` into the traffic, `PLANT_INJECT_WEATHER` into the sky, where the radars find them); both
scenario files run end to end over the bus in `test_scenario_e2e.py`. The CLI is a prompt over the monitor port and
the command port (`terminals`, `status`, `msgs`, `msg`, `send ID field=value`, `scenario`). Changed from the plan:
the engine's clock is the bus frame, not wall time (a `--speed` factor runs a scenario fast for a test); `--script`
stayed and the command port was added beside it rather than replacing it; the demo did not change (it keeps its
scripted events; `py -m fmofp_scenario` runs beside it). Backlog (ICD README section 12): the recorder's dump to the
CLI, the plant's all-zero TERM_STATUS.

### 2.29 Retire the old Python messaging stack and the radar bridge, 1

Delete what the bus replaced: `B20SS/FMOFP/local_messaging/` (about 38,700 lines),
the Python bus `B20SS/FMOFP/MIL_STD_1553B/` (19,300), `radar_to_display_bridge.py` (695),
the display-side mirror `Interfaces/userInterface/messaging/`, the per-subsystem message
handlers and messengers, their tests under `FMOFP/Tests/`, and the wiring in
`core/system_manager.py` / `Main.py` that starts the Python subsystems now running in C++.
Decide with the humans what `py FMOFP/Main.py` becomes (the demo launcher already is the
aircraft). Both CI files change (Alee's Python jobs test the deleted stack). **Do this unit
last among the port units**: Alee's upstream still edits these files every week, so after
this unit upstream merges will conflict and the merge rule (section 4.4) stops the pulling;
tell both humans that the upstream line is cut from then on.

Scoped 2026-11-12 (section 7), before any deletion; **the plan above is too simple**. The port still imports 59
frozen modules directly (the oracle tests, the display processes, the scenario parser) and 165 with everything
they import; 22 of those 165 import the three packages to be deleted (`local_messaging`, `MIL_STD_1553B`,
`Interfaces/userInterface/messaging`: 176 modules together). Which 22: the five radars (`weather_radar`,
`tfr_radar`, `targeting_radar`, `aewc_radar`, `sar_radar`: the 1553 library and the display bridge), the radar
messenger and its handlers, `fuelControl`, `flight_control_system`, the FMS and FCS completion handlers,
`fms_message_processor`, `missionControl`, `scenarioEngine`, `core/event_driven_communication`, and on the
display side `mfd.py`, `mode_node`, `display_tree_manager`, the radar data coordinator and the weather display's
message adapter. At import time alone those need 59 of the 176 modules (23,400 lines: `RT_socket`, `BC_socket`,
`message_schemas`, `metadata_codec`, `MessageRoutingService`, `RadarMessageHandler`, the message
configurations); through imports inside functions, 121 (60,000 lines). So deleting the stacks breaks the oracle
tests and the displays unless one of these is chosen, by the humans:
(a) **cut the imports out of the 22 frozen modules** (an edit of the frozen Python, which this unit is the one
place for), delete all 176 modules and their tests, the oracles then proving the cut changed no logic;
(b) delete only what nothing kept reaches at import time (about 117 modules, 37,000 lines) and keep a 59-module
residue, with function-level imports left to fail if ever called;
(c) delete nothing: `Main.py` becomes the demo launcher and the old stack is left, marked retired.
Also not needed by the port and not in the three packages: about 140 modules (the Python services' own
messengers, `predefinedMessages`, `Utils/message_loop_prevention`, the old `Systems/comms`), and `FMOFP/Tests`
(51 files, 17,000 lines), which both CI files' Python legs run (`ci_test_boot_smoke.py`, `run_all_tests.py`).
The scripts that measured this are in the session scratchpad (`scope29.py`, `scope29b.py`: static, by `ast`);
rewrite them rather than look for them.

DONE 2026-11-12 (section 7), by way (a), Alee's choice (section 8). What the scoping did not see and the work
did: `radar_mode_converter` (in a deleted package, so its imports had not been followed) needs the display's
`display_radar_enums`, which the first plan deleted and the work restored; four files of pure data were moved,
not deleted (section 7); the cascade (anything not needed by the port that imported something deleted) took 68
more modules, the whole Python boot path among them. The cut in the kept modules is the same everywhere: the
methods that received or sent a message on the old bus are gone (`receive_message*`, `_handle_*`, `_send_*`),
the logic the oracles run is untouched.

### 2.30 Hardening, 1.5

A release preset (every preset builds Debug `-O0` today, demo binaries included); a timing
test that asserts each partition's step time and the schedule's worst frame against the
budget; gcovr thresholds per partition in CI; a MISRA-subset lint (cppcheck's misra addon,
or clang-tidy on the Linux job); the FMOFP loggers at WARNING in the display processes (the
MFD log grows 2 MB per three minutes); the intern documents: how to build, run and debug one
partition under gdb, the architecture page, the ticket format. Cheap backlog items from the
ICD README section 12 can ride along (a plant whose airspeed answers the thrust, engine
spool-up).

First job (added 2026-11-10 after unit 17 landed): the real-time demo's overruns with 23 terminals (section 1:
2 in 1500 frames on Kevin's machine with the events on, 21-36 on Alee's). Candidates, cheapest first:
`AVN_STATUS` at 1 Hz instead of 5 (its content changes once a second); `PLANT_SENSORS` as one broadcast
instead of five 50 Hz relays (about 1 ms of every minor frame, ICD README section 12); the display terminals'
poll answering (Python processes on a loaded machine); the controller's response timeout and what it does
with a late answer. The timing test of this unit then pins what was gained.

First job done 2026-11-11 (section 7). What it found, in the order tried: `AVN_STATUS` at 1 Hz did not help
(46-55 overruns against 26-42: reverted, the status stays at 5 Hz). The controller's new timing report
(`--report`: per terminal the mean and worst answer and the overrun frames it was slowest in; the overrun
frames that merely started late) then named the MFD's Python terminal: each completed SAR image cost its one
loop 10.7 ms of bit-by-bit CRC, 6 ms of decoding and 2.4 ms of pickling between two answers. The CRC is
`binascii.crc_hqx` now (0.2 ms), which also serves the plant's block publishers. Next the radar computer, 6-28 ms
to answer at worst at `-O0`: the optimised presets (`windows-ucrt64-release`, `linux-gcc-release`, `-O2 -g`) bring
it to 4-6 ms and the demo flies them when built. Not done, in case the reference machine still overruns: the
SAR image's 6 ms decode and 2.4 ms pickle moved out of the display terminal's helper process into the window's
(forward the raw words, decode on read); `PLANT_SENSORS` as one broadcast; the plant's own worst answers (4-21
ms, a Python process). The timing test of this unit should pin: the release build's per-terminal worst answer
in a free-running whole-aircraft run, and the schedule's estimate.

Part 2 done 2026-11-11 (section 7): the display programs drop the display code's INFO and DEBUG lines
(`logging.disable(logging.INFO)` in `fmofp_display.app.main`, `--verbose` keeps them: the MFD's log for the
thirty-second demo went from 520 KB to 6 KB); `test_timing.py` (the partitions and the plant free running under
the controller with the demo's first sixteen seconds of events: each partition's mean answer, the schedule's
estimate); the `coverage` target holds every module to a floor of 80 % of its lines
(`ofp/cmake/coverage_check.py`) and CI runs it; `ofp/docs/ARCHITECTURE.md`. Still open: the MISRA-subset lint
(clang-tidy with a `.clang-tidy` chosen from the rules of `ofp/CLAUDE.md`: no recursion, no heap, no unchecked
narrowing; cppcheck's `misra.py` is MISRA C and reports `nullptr` as an unknown variable on this code),
`ofp/docs/DEBUGGING.md` (build, run and step one partition under gdb: write it with gdb at hand, every command
run), the ticket format (`ofp/docs/TICKETS.md`, once the humans say what a ticket must carry), and the release
build as the gate's second leg in `verify.sh` if the humans want it there (today it is a command, section 5.4).

Part 3 done 2026-11-11 (section 7): the lint is `ofp/.clang-tidy` (each check beside the rule of `ofp/CLAUDE.md`
it holds, and the three `bugprone` checks left out with the reason), `ofp/osal/.clang-tidy` (the sockets API's
`sockaddr*` casts), `ofp/cmake/lint.py` (the flight sources from the compile database, less the mains and the
tools) and the `lint` target, in CI on the `linux-gcc` leg; its findings, in six files, are all fixed in the
code, none silenced. `ofp/docs/DEBUGGING.md` is the guide: a unit test, the stdin tool and a partition on the bus
under gdb. Still open: the ticket format, and the release build as a gate leg, both the humans'.

Part 4, 2026-11-12 (section 7): `ofp/docs/TICKETS.md` is a **draft** of the ticket format, written at Alee's
asking for both humans to review: where tickets come from (the ICD README's sections 2 and 12, the tools'
floors, planted faults), the eleven fields a ticket carries, what done means for every ticket, how an oracle
test is split when a ticket departs from the Python, one ticket written out (OFP-001, the fitness check), and
six open questions (where tickets live, hints, planted-fault tickets, how interns submit, the level scale, the
SSTR tickets as a model). The unit is done when the humans have answered them and the DRAFT box is removed.

DONE 2026-11-12 by Alee's decision (section 8): the unit closes with the format as a draft. Everything else
in the unit is built and in CI (the optimised build, the timing test, the coverage floors, the lint, the
architecture page, the debugging guide). The first question is answered (tracker issues on this fork); the
other five, and the DRAFT box, belong to the ticket-authoring phase that follows the port.

---

## 3. How a unit is ported (the pattern every done unit followed)

1. **Scope the Python in full.** Read the module(s), the config XML beside them, and every
   consumer (grep the displays and the other Systems for the getter). Write down, before
   designing: which parts are *world* (random walks, invented readings, generated detections,
   wall-clock sines) and which are *flight logic* (rules, thresholds, state machines, filters,
   bookkeeping); every quirk and defect you find; what each display actually reads (keys and
   units, not what the docstring says).
2. **World goes to the plant, logic goes to C++.** The plant (`B20SS/fmofp_plant/`) owns
   everything the real aircraft would measure; the partition owns everything the real
   computer would decide. The ported logic is translated step for step from the Python,
   including its quirks, unless the quirk makes the function unusable (then depart, and
   record the departure in `B20SS/icd/README.md` section 2 with the evidence). Improvements
   go to the README's section 12 backlog, not into the port.
3. **Design the bus interface in the ICD first** (`B20SS/icd/fmofp_icd.xml`): the
   terminal's status message and mode command (SA 10 by convention), its inputs (relays of
   plant or other terminals' messages, or broadcast listeners), its commands (aperiodic, with
   `cmd_seq`), blocks for anything over 32 words (`<block>` with a `<header>` and
   `<section>`s using `id=`). Apply the rules of section 4.2. Run
   `py icd/tools/icd_tool.py check`, bump the minor version, regenerate (`gen-py`,
   `render`), update the README: a section 1 paragraph for the version, section 2 rows for
   every departure from the Python, the "Added in vX" table, section 12, the revision row.
4. **Plant side** if any world moved: `fmofp_plant/<thing>.py` with its own seeded
   generator (`seed ^ a constant`, so earlier seeded flights do not change), `plant.py`
   publishing it at its rate and reading any command the partition sends back, CLI flags,
   `fmofp_bus/tests/test_plant_<thing>.py`.
5. **C++ partition**: `B20SS/ofp/partitions/<name>/{include/fmofp/<name>/<name>.hpp,
   src/<name>.cpp, src/main.cpp, tools/<name>_tool.cpp}` modelled on `partitions/comms`
   (the smallest) or `partitions/mission` (with a block and a tool); `partitions/
   CMakeLists.txt`; `tests/<name>_test.cpp` and `tests/CMakeLists.txt`; the counts in
   `tests/icd_messages_test.cpp` (`kIcdMinor`, messages, relays). Rules: `B20SS/ofp/
   CLAUDE.md`. The stdin tool exists so the Python oracle test can drive the C++ logic with
   the frozen Python's own inputs and compare outputs.
6. **Python side**: `fmofp_display/systems_feed.py` (stand-ins returning the dictionaries
   the display reads; omit a field until it is valid rather than inventing one),
   `fmofp_display/app.py` (which terminal receives which messages and blocks, with
   `accept_broadcast` for RT 31), `fmofp_demo/demo.py` (`PARTITIONS`, `NAMES`, a dashboard
   line, an event in time order with `cmd_seq` 201 or above, the banner), tests:
   `test_messages.py` counts and listeners, `test_display_feeds.py`, `test_display_render.py`
   (offscreen Qt), `test_display_e2e.py` (the whole aircraft, every terminal),
   `test_demo.py`, `test_<name>_oracle.py`, `test_<name>_e2e.py` (its own `PORT_BASE`, at
   most 65000, distinct from every other test's), the env var in `fmofp_bus/tests/
   _support.py` and in **both** CI files (`.github/workflows/ci.yml`, `bitbucket-pipelines.yml`),
   and `B20SS/verify.sh` `export_binaries` if a new binary or tool exists.
7. **Docs**: `B20SS/ofp/README.md` (the partition list, the command lines, the tests
   paragraph), the ICD README, this file (sections 1, 2, 7, 6, 8).
8. **Verify**: `bash B20SS/verify.sh` green; a headless demo run
   (`py -m fmofp_demo --headless --seconds 30`, from `B20SS/`) with 0 overruns; the load line
   under budget with margin.
9. **Commit, push, record** (section 0.4). One commit per unit, in the style of the
   existing ones (`git log` on `port/cpp` shows twenty).

---

## 4. Rules

### 4.1 Architecture

- The bus is the only link between programs: 16-bit words on a simulated MIL-STD-1553B over
  UDP on 127.0.0.1 (`port_base` + RT for terminals, +32 the controller, +33 the monitor).
  No shared memory, files or sockets of any other kind between partitions.
- One process per subsystem (a *partition*), one per display, the bus controller its own
  process and the master clock: a 20 ms minor frame, 50 per major frame; terminals step on
  the controller's synchronise mode code (MC17), never on their own clocks.
- The displays stay Python (PyQt6, unchanged FMOFP classes, fed from the bus). The scenario
  engine, the CLI, the plant and the tests stay Python. Everything that decides something
  about the aircraft is C++17 under `B20SS/ofp/`.
- The Python under `B20SS/FMOFP/` is frozen at Alee's `0ab9236` for the logic being ported;
  the C++ is measured against it by oracle tests that import the frozen modules. Upstream
  merges (section 4.4) are allowed only when they do not change that logic.
- The ICD is ours to evolve (Kevin's decision, 2026-10-10: no approval loop; since 2026-11-04
  Alee is the second contributor, so "ours" means the two of them). Whoever is working
  decides, implements, records it in the ICD README section 2, and tells both humans.

### 4.2 Bus and ICD rules (the tool enforces most; know them anyway)

- Rates: 50, 25, 10, 5, 1 Hz or aperiodic. The controller refuses a schedule whose worst
  minor frame exceeds 10000 us; the load model charges a relay as one RT-to-RT transfer per
  consumer. Check the load line (`verify.sh load`) after every ICD change.
- **One consumer, its own relay** (v1.15): a stream with exactly one listener is relayed
  into that listener's own receive subaddress; RT 31 (broadcast) only for two or more
  listeners. A listener's own receive subaddresses must be broadcast numbers it never
  listens to (one receive buffer per SA); `check_broadcasts` refuses the collision. Free
  broadcast SAs after v1.17: 12 (not for the MFD), 20, 21, 30.
- Terminals store a broadcast only on subaddresses they `accept_broadcast`; everything else
  on RT 31 is ignored and counted.
- Blocks: 31 payload words per 32-word segment, descriptor + segments, CRC-16/CCITT-FALSE,
  version 1-255 (never 0). A block of n segments polled at rate r must be republished no more
  often than every 2n frames at 25 Hz and 5n frames at 10 Hz (the collector needs every
  segment once per version). `bus::BlockPublisher` must be `init(storage, capacity)`-ed
  before its first `publish`, or the descriptor reads zeros.
- Validity: every measured value carries a 2-bit SSM (0 = FAILURE_WARNING is the fail-safe
  zero; NO_COMPUTED_DATA for unknown or stale); staleness is counted in frames by the
  receiver. Commands carry an 8-bit `cmd_seq`; 0 means "no command"; the terminal reports
  the last accepted sequence and a rejected bit.
- Enums must define value 0 and fit in 8 bits; scaled fields give `lsb` as a fraction and a
  range; a plain unsigned field may not carry min/max without an lsb; block sections use
  `id=`. Message, relay and block counts are pinned in `icd_messages_test.cpp` and
  `test_messages.py`: update both with the ICD.
- Subaddress conventions: 29 TERM_STATUS/TERM_CMD on every terminal, 31 mode codes, 10 the
  terminal's status + mode command, radars on 1-5, displays' own status at 11-17; otherwise
  the next free number in the terminal's table.

### 4.3 C++ rules

`B20SS/ofp/CLAUDE.md` is binding (no heap after init, no exceptions, `[[nodiscard]]
Status`, `-Werror` with conversion warnings, cppcheck clean, tests for every module). Lessons
cppcheck taught: never name a local or parameter after a member accessor (`config`, `stats`,
`worst`, `mode`, `track`, `count`); prefer `std::find_if` / `count_if` / `fill` to raw search
loops; pointers to data you do not modify are `const`; a decoded record with no enum field
needs `(void)` on its decode status; `*_test.cpp` is suppressed (cppcheck cannot parse
`TEST(`). Shifts of promoted narrow integers trip `-Wsign-conversion` only under UBSan:
`static_cast<unsigned>` first. Large objects (the 4 MB radar volume) are `static` in
`main`, never stack temporaries. `layout_of` messages are composition (a `payload`
member), not inheritance.

### 4.4 Upstream (Alee's TubAleeLo/fmofp): merge when clean, otherwise report

**Since unit 29 (2026-11-12) upstream is no longer merged.** `port/cpp` deleted the packages upstream still
edits and cut the modules that used them, so every upstream commit now conflicts or re-adds dead code. Still
`git fetch upstream` each session and report what moved (`git log --oneline HEAD..upstream/main`): a change
to a subsystem's *logic* upstream is news the humans may want ported by hand. The procedure below is how it
was done until then.

Every session: `git fetch upstream`; `git log --oneline HEAD..upstream/main`. If there is
anything: `git diff --name-only $(git merge-base HEAD upstream/main) upstream/main`, and for
every file in the **mirrored set** (ICD sources: `rtAddressConfig.xml`, `message_schemas.py`,
`metadata_codec.py`, `radar_enums.py`, `messageRateConfig.xml`, `command_registry.xml`;
the modules the C++ was translated from; the modules the oracle tests import, listed by
`grep -h "from FMOFP" B20SS/fmofp_bus/tests/*.py B20SS/fmofp_display/*.py`; the display
classes the display processes embed) read the diff with `git diff -w`. Then
`git merge-tree --write-tree HEAD upstream/main` for conflicts. If conflict-free and the
mirrored files changed only in plumbing (imports, logging, comments, formatting): `git
merge --no-commit --no-ff upstream/main`, `bash B20SS/verify.sh icd py` (the oracle tests
arbitrate; run `cpp` too if anything under `ofp/` or `icd/` moved), commit the merge with a
message naming the upstream commit and what was checked, push. Otherwise `git merge
--abort`, and tell your human which files interfere; the baseline then stays where it is.
Never push to upstream.

### 4.5 The Python's quirks

Keep them as written and document them; they are the intern tickets of the future. Every
departure is a row in the ICD README section 2 with the reason and the evidence (an oracle
test that proves the Python's behaviour, where possible). Examples already recorded: the
storm-cell tracker that deletes every cell it creates, the SAR change detector that masks
its own detections, the AEWC radar equation mixing dBW and dBm, the mission route's ETEs
always at 450 kt, the SMS station table painted with the wrong brush.

### 4.6 Commits and CI

- One unit per commit, after `verify.sh` is green. Message: a one-line title naming the
  unit and the ICD version, then paragraphs saying what moved where, what the port settles
  about the Python, what the displays and the demo gained, and the tests, with numbers. End
  with the attribution line the harness gives you (`Co-Authored-By: Claude Fable 5.2
  <noreply@anthropic.com>` today).
- Both CI files are edited together (`.github/workflows/ci.yml` and
  `bitbucket-pipelines.yml`): the env vars for new binaries, the apt packages.
- After a push, note the CI run (`gh run list --repo kevinanguyen/fmofp-c-port --branch port/cpp
  --limit 3`; the `gh` binary on Windows is at `C:\Program Files\GitHub CLI\gh.exe` and
  needs `--repo`). Record the result in section 7 when it lands (next session is fine).
- Warnings like `LF will be replaced by CRLF` on commit are harmless (`-c
  core.safecrlf=false` silences them).

### 4.7 Reporting to the humans

Plain words, short, no jargon without a gloss (Kevin asked what a "port" and an "ICD" are:
explain such words the first time). Lead with what was done and whether it is verified;
give the commit id; **always give the conversion percentage from section 2 and the
estimated time to 100 % with the pace it rests on**; end with the one decision the human
has to make, if any. Report failures as failures with the output; never say "done" for a
step that was skipped.

### 4.8 Tooling rules for Claude on Windows (learned the hard way)

- Python is `py` (the launcher), never `python` (the Store shim). Install nothing globally
  without saying so.
- The C++ toolchain is MSYS2 UCRT64 at `C:\msys64`; it is not on the Windows PATH on
  Kevin's machine. `verify.sh` handles it; for anything else run
  `MSYSTEM=UCRT64 /c/msys64/usr/bin/bash.exe -lc 'cd <dir> && <command>'` or put
  `C:\msys64\ucrt64\bin` first on PATH (the test executables need its DLLs).
- **Never put a script in a Bash command body**: no heredocs (`<<'EOF'`), no inline Python
  with quotes, backslashes or escape sequences, no commit message inline. Write the file
  with the Write tool, then run `py file.py`, `bash file.sh` or `git commit -F file`. It has
  failed six times (length limits, apostrophes, doubled backslashes collapsed, escape
  sequences turned into newlines, variables lost in a backgrounded `&&` chain).
- PowerShell 5.1 mangles embedded quotes in native arguments: use the Bash tool for git,
  gh and the build.
- Python subprocesses want native paths in env vars on Windows (`K:/...`), not `/k/...`
  (`cygpath -m`). `taskkill /PID` gets path-converted under Git Bash (use PowerShell
  `Stop-Process -Id`); `wmic` is gone (`Get-CimInstance Win32_Process`).
- Scratch files, probes and patch scripts go in the session scratchpad, never in the
  repository.

### 4.9 Subagents (Kevin, 2026-11-29)

- Work on this project is built out with subagents, and every subagent runs on **Opus 5.5**: pass
  `model: "opus"` on every Agent call. **Never Fable for a subagent**, which also rules out the `fork` agent
  type (a fork always runs on the session's own model).
- Before launching a subagent, its brief states four things:
  - **Goal**: what to do and what finished looks like.
  - **Scope**: the relevant files or sources, and what it may change.
  - **Context**: what we already know and what has been tried.
  - **Return**: a short result with the evidence and the checks performed.
- A subagent's report is a claim, not proof: check its result (the diff, the test output) before recording it
  here or telling a human it is done. A subagent follows sections 0.5 and 4.8 like any session and does not
  commit or push unless its brief says so.

---

## 5. Machines, tools, commands

### 5.1 Clone and remotes (once per machine)

```bash
git clone https://github.com/kevinanguyen/fmofp-c-port.git
cd fmofp-c-port
git checkout port/cpp
git remote add upstream https://github.com/TubAleeLo/fmofp.git
git remote set-url --push upstream DISABLED
git config user.name "<your name>" && git config user.email "<your email>"
```

Alee has write access to `kevinanguyen/fmofp-c-port` (collaborator invitation sent by Kevin
on 2026-11-04; it must be accepted on GitHub before the first push). The disabled `upstream`
push URL applies to Alee's clone of this fork too: port work reaches `TubAleeLo/fmofp` only
when both humans decide so (unit 29 is where that comes up). Anyone without write access
works on a fork of the fork and opens pull requests into `port/cpp`; the protocol's "push"
then means "push and open the PR".

### 5.2 Windows toolchain

Python 3.10 or newer from python.org with the `py` launcher, then
`py -m pip install -r B20SS/requirements.txt` (PyQt6 6.8.1, numpy, scipy, qasync, click).
MSYS2 (`winget install MSYS2.MSYS2`), then in the **UCRT64** shell (`C:\msys64\ucrt64.exe`):

```bash
pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-cmake mingw-w64-ucrt-x86_64-ninja mingw-w64-ucrt-x86_64-gtest mingw-w64-ucrt-x86_64-cppcheck mingw-w64-ucrt-x86_64-gcovr
```

Versions that are known to work: g++ 16.2, cmake 4.4, ninja 1.13, gtest 1.18, cppcheck 2.21,
gcovr 8.6. No sanitizers on MinGW: CI's `linux-asan` job covers that. For the lint and the debugger (unit 30):
`pacman -S --needed mingw-w64-ucrt-x86_64-clang-tools-extra mingw-w64-ucrt-x86_64-gdb` (clang-tidy 23.1, gdb 18.1;
about 1 GB with clang; without clang-tidy the `lint` target does not exist and the gate does not miss it).
On Linux: `apt-get install clang-tidy gdb`. Optional: GitHub CLI
(`winget install GitHub.cli`, then `gh auth login`).

### 5.3 Linux (what CI installs)

```bash
sudo apt-get install -y g++ cmake ninja-build libgtest-dev cppcheck gcovr python3 python3-numpy python3-scipy python3-pyqt6 libgl1 libegl1 libxkbcommon0 libfontconfig1 libdbus-1-3 libglib2.0-0
```

`verify.sh` picks `linux-gcc`; `PRESET=linux-asan bash B20SS/verify.sh cpp` runs the
sanitizer build. The Qt tests render offscreen (`QT_QPA_PLATFORM=offscreen`, set by the
script).

### 5.4 Build, test, verify

```bash
bash B20SS/verify.sh            # lint (ruff), icd, cpp (configure + build + ctest + cppcheck), py (408 tests), load, release
bash B20SS/verify.sh fast       # the same without the release step
bash B20SS/verify.sh icd py     # any subset, in order
```

The `lint` step (since 2026-12-18) is `ruff check B20SS`, as CI runs it; a machine without ruff skips it and the last
line says so (`py -m pip install ruff`).

The `release` step (punch list C4, since 2026-12-05) builds `<preset>-release`, runs its ctest and the whole Python
suite again against it: about two and a half minutes more here once the preset is configured. Every ctest of the
gate runs once more when it fails, and says which gtests failed first (the two real-time controller tests, right
after a build on a busy machine: section 6); a failure that comes back fails the gate. Never edit `verify.sh` while
a gate runs: bash reads the script as it goes (one run reported a bus-load failure under a line that was in budget).

Coverage (unit 30): `cmake --preset coverage && cmake --build --preset coverage` from `B20SS/ofp/` runs the unit
tests instrumented and prints one line per module with its floor (80 %); it fails when a module is under.

The lint (unit 30): `cmake --build build/<preset> --target lint` from `B20SS/ofp/` (clang-tidy over the flight
code, about 20 s; `ofp/.clang-tidy` lists the checks). It is not a step of `verify.sh` (Kevin's machine may not
have clang-tidy): run it after touching C++ if you have it; CI runs it either way.

The optimised build (unit 30): `cmake --preset windows-ucrt64-release && cmake --build --preset
windows-ucrt64-release` from `B20SS/ofp/` (`linux-gcc-release` on Linux), into `build/<preset>-release/`; the
demo uses it when it exists, and the gate's `release` step keeps it current. The plain presets stay Debug `-O0`:
the gate's first build, and the ones to debug.

By hand, from `B20SS/ofp/` in a UCRT64 shell or on Linux: `cmake --preset <preset>`,
`cmake --build --preset <preset>`, `ctest --preset <preset>`, `cmake --build build/<preset>
--target cppcheck`, `cmake --preset coverage && cmake --build --preset coverage`. The
Python suite by hand needs the `FMOFP_*` environment variables pointing at the binaries
(`verify.sh` shows which; `fmofp_bus/tests/_support.py` documents them); one test module:
`py -m unittest fmofp_bus.tests.test_mission_e2e` from `B20SS/` with those variables set.
`py icd/tools/icd_tool.py check|render|gen-py|gen-cpp` from `B20SS/`.

### 5.5 Running the aircraft

From `B20SS/`: `py -m fmofp_demo` starts the plant, every C++ partition, the six display
windows and the bus controller, prints one dashboard line per second and drives the scripted
events; Ctrl-C stops everything. Options: `--seconds S`, `--headless`, `--no-displays`,
`--no-events`, `--hold heading=0,speed=450`, `--seed N`, `--port-base N`, `--build DIR`, `--walk` (the plant's random walk instead
of the flight dynamics, unit 36).
Logs in `B20SS/logs/demo/` (ignored by git; the display programs log warnings and errors only, `py -m fmofp_display mfd --verbose` for everything). `B20SS/ofp/README.md` has the per-process
command lines, `fmofp_bc --schedule --rt ...` prints the schedule and its load, and
`fmofp_bc --report` the per-terminal statistics and, when it stops, where the frames' time went (unit 30: `bc: timing: overruns_late_start` and, per terminal, `mean_response_us`, `worst_response_us`, `overruns_slowest`; the demo's `logs/demo/bc.log` has them).

With the aircraft running, from `B20SS/`: `py -m fmofp_scenario FMOFP/Interfaces/scenarios/trainingScenario.xml
[--speed 10] [--port-base N]` runs a frozen scenario against it through the bus controller's command port, one
line per event; `py -m fmofp_cli [--port-base N] [-c CMD]` is the debug prompt (`help` lists its commands:
`terminals`, `status RT`, `msg ID`, `send ID field=value ...`, `scenario load|start|stop|status`, `tables`,
`table NAME [N]`, `do NAME ...`, `mode DAY|NIGHT|NVG`, `test SUITE|list`). `py -m fmofp_demo --mode night` sends
every display its lighting mode at 0.5 s. `py -m fmofp_recorder [--port-base N] [--out DIR]` records upstream's database tables from
the bus beside it (or `py -m fmofp_demo --record`); the prompt reads them back.

### 5.6 Where things are

`B20SS/icd/` the ICD (XML source of truth, `README.md` conventions and decisions, generated
`ICD_TABLES.md`, `tools/icd_tool.py`). `B20SS/ofp/` the C++ (`bus/`, `bc/`, `osal/`,
`partitions/<name>/`, `tests/`, `CLAUDE.md` rules, `README.md`). `B20SS/fmofp_bus/` the
Python bus library and all port tests (`tests/`). `B20SS/fmofp_plant/` the plant.
`B20SS/fmofp_display/` the display terminals and feeds. `B20SS/fmofp_demo/` the launcher.
`B20SS/FMOFP/` what is kept of the frozen Python application: `Systems/` (the logic the oracles run),
`Interfaces/` (the display classes, the scenario files), `Main.py` (starts `fmofp_demo`), `Tests/` (18
legacy suites; `PLANNING.md` beside it is history). `B20SS/icd/legacy/` the old bus's message table. `B20SS/verify.sh` the gate.

---

## 6. Gotchas and lessons (add yours; keep each to a line or two)

Bus and C++
- A `BlockPublisher` without `init(storage, capacity)` publishes a descriptor of zeros and
  no error (cost 25 minutes once).
- `fmofp_bc` rejects `--port-base` above 65000; every e2e test owns a distinct base
  (grep `PORT_BASE` in `fmofp_bus/tests` before choosing one).
- A bus-controller run with Python terminals needs `--timeout-ms 20` (40 for the busiest
  tests under the full suite): a Python plant answers several polls per frame.
- A 1 Hz TERM_STATUS needs a window of at least 50 frames in a test, a 5 Hz message at
  least 10; count frames from the MC17 syncs on the monitor.
- The gate tests' stub terminals must not use an RT that has messages now (RT 2 became
  comms: the stubs moved to RT 4).
  RT 1 is the avionics terminal since v1.20 and RT 4 the ECS since v1.22: the stubs are at the free
  addresses 24 and 25, in `bus_controller_test.cpp`, `schedule_test.cpp` and `test_bus_integration.py`.
- The controller's bus-health report (`AVN_BUS_HEALTH`) says nothing before the first major frame is done
  (epoch 0): a test of anything RT 1 derives from it needs frames 0-49 for the first poll of every terminal,
  up to 50 more for the report's 1 Hz slot, and 10 for `AVN_STATUS`: assert from frame 110.
- A message whose producer is the controller is a periodic `dir="R"` message with no relay: the schedule
  gives it a receive slot and the controller sends what `set_receive_data` stored (zeros until then).
- The load model: the fourteen-terminal aircraft sits at 6908 us; a 25 Hz block costs
  roughly a quarter of a frame per segment; before adding a 50 Hz message check the line.
- A custom CMake target that runs ctest must `add_dependencies` on the test executables;
- Shell scripts are committed with LF line endings (.gitattributes forces it); if bash on Windows complains about a stray carriage return in verify.sh, run git add --renormalize B20SS/verify.sh and check the file out again.
  run test executables from the UCRT64 shell or with its `bin` on PATH (DLLs).
- The radar display's particle animation in the same process as a bus terminal starved the
  terminal (overruns): display terminals run in a helper process (`TerminalProcess`) and
  `cancel_join_thread()` their queue so a killed window leaves no orphan.
- Track tables age out after 15 frames without a report: tests that step many frames must
  re-feed the traffic each frame.

Python tests and displays
- A memory leak is not fixed until a soak says so. The frozen weather display's spatial grid keeps every particle
  ever inserted; unit tests of the tables one guessed at pass while the window still grows (2026-12-13).
- An e2e test counts what its monitor received: a reader that decodes while a free-running bus runs loses records
  when Python is slow (coverage, a slow runner). `read_until` collects first and decodes after (2026-12-13); a
  frame count a few short of the run's is lost records before it is a bus fault.
- Oracle tools print `ok` for `*_clear` commands: consume every answer in the order asked.
- The fake terminal of the feed tests stores unquantised values; a 1/16-LSB field compares
  with the quantised value, not the float you stored.
- Demo events must be in time order (a test checks); event sequence numbers start at 201 so
  the radar window's own numbering (from 1) never collides.
- The TSD paints every pixel of its panels: compare pictures, not lit-pixel counts.
- Offscreen Qt renders glyphs as boxes; layout and colours are still testable. Two display
  processes sharing the FMOFP log file name print a harmless `WinError 32`.
- `assertAlmostEqual(a, b, "msg")`: the third positional is `places`; use `msg=`.
- `install_system_sources()` must run before `mfd.py` is imported; the shared test process
  needs `uninstall_system_sources()` in a `finally`.
- The plant's airspeed is a random walk that ignores thrust (test aircraft, not an engine
  model): the autothrottle winds to full power in the demo by design.
- An oracle's fake clock must start far from zero (1000.0): a Python service whose "last
  time" starts at 0.0 (the epoch) compares against it, and a clock near zero invents a
  cooldown the real program never had (cost one failing oracle run in unit 18).
- `dict.get(key, random.uniform(...))` draws every time: the default is evaluated before the
  lookup. A `random` patched for an oracle must answer those draws too (match on arguments).
- Before porting a branch, check how it calls what it reads: `DefensiveService` called
  `FusedTrack.bearing_deg()` on a property, so its fusion branch never ran in the Python.
- An oracle tool answers from the live table when the Python's getter read live state, not
  from the last published block (`refresh_contacts()` in `fmofp_defensive_tool`).
- `to_dict()` can hand out a live list (`corroborated_by`): an oracle snapshot taken from it
  changes with later merges. Deep-copy snapshots.
- A Python service reports a switched input at its next poll (`get_data()` is the last
  update's snapshot): compare after an update, not right after the switch.
- An attribute named like an existing method (`PlantModel.sensors()`) shadows it silently and
  the method's callers crash later: `self.scan_world`, not `self.sensors`.
- A Python service's `get_data()` dictionary is the last loop pass's snapshot: a manual control
  changes the components, not the dictionary, until the next pass (the power oracle compares
  `pms_data` only right after a `monitor()`).
- A plant command sent at frame f is applied at the plant's next model step, and a 1 Hz reading
  is relayed within the second: the power e2e's generator hold at frame 100 shows in
  `PWR_STATUS` between 150 and 200, and its release at 250 misses the step at 250 (three
  readings at zero, not two); window the assertions on the trough, not on a count of steps.
- An `epoch` field that starts at 0 cannot say "no reading": `PLANT_ELECTRICAL`'s cycles 1-255
  and 0 is the plant without the model, which the terminal ignores.
- The ICD tool has no 32-bit unsigned field (a double-word field must be `sint` with an `lsb`) and no
  repeated group or character type in a message: a 32-bit mask is two 16-bit words (`_hi`, `_lo`), a number
  like a data load's id a `sint` with `lsb="1"`, text two characters a word (`fmofp_bus/avionics.py`).
- A stand-in module in `sys.modules` answers `from a.b.c import f` without importing `a` or `a.b`: how the
  avionics oracle replaces the five subsystems `_probe_system` imports (`mock.patch.dict(sys.modules, ...)`).
- When two units land out of order, take the other side's ICD XML and generated files whole
  (`git checkout --ours` in a rebase) and re-apply your own additions with the script that made them: the
  conflict blocks interleave both units' enums and a union of them is not well-formed XML.
- A producer may be relayed to six consumers (`MAX_RELAYS_PER_SOURCE` in `icd_tool.py` = `kMaxRelaysPerMessage`
  in `bc/schedule.hpp`; four until v1.21): `PLANT_SENSORS` has five. Past six, make the stream a broadcast.
- An oracle tool's `status` command must print live accessors when the oracle drives a loop's halves: the status
  message is filled by the frame (`step()`), not by the halves (cost one failed run in unit 19).
- Demo events go into `default_events()` in time order (a test checks): insert after the earlier event, not
  before the later one.
- Sign conventions bite: FlightSurfaceService puts the LEFT aileron at minus the aileron command, so a right
  roll (positive) gives it the positive command.
- The bus gate tests' stub terminals must sit at addresses with no messages: RT 24 and 25 since unit 20 (RT 4
  became the ECS; RT 1 is Alee's avionics). Free: 24-26, 28-30.
- A frozen display class with its own stand-in model (the EICAS's g-load hydraulics) and a terminal feeding the
  same rows fight at their two timers: subclass the display in the window's factory and re-apply the terminal's
  readings right after its poll (`app.make_eicas`), rather than edit the frozen file.
- An oracle tool that drives a class's method directly (not the frame) needs the method to store what the frame
  would have stored first (`EcsControl::monitor` keeps the readings its `data` line prints).
- An `inspect.getsource` quirk assertion must strip comment lines: the frozen airframe loop names
  `control_landing_gear` only in a comment.
- The plant's 1 Hz readings step first at frame 50 and are relayed within the second: a terminal that reads them
  is NORMAL by frame 110, not 60 (window the first e2e checks on 110-150).
- A double-word ICD field (`word="6-7" bits="31-0"`) must be `type="sint"` with an lsb; `FDM_STATUS.last_frame`
  counts 31 bits of frames (1.4 years).
- A `threading.Thread` subclass must not name an attribute `_stop`: `Thread._stop()` is a method and `join()` calls it
  (`BusView`; one failed run in unit 28).
- A partition kept alive across two controller runs sees the frame count restart at 0: its frame-based cooldowns and
  expiries freeze (`frame < last_dispense_` in the defensive terminal reads as cooling). An e2e test that runs the
  controller twice restarts the partitions between runs (`test_scenario_e2e.py`).
- The controller polls a plant message for its relay whether or not the consumer is on the bus (`status plant` in the
  CLI shows every plant message with RT 27 alone). The plant's own TERM_STATUS is zeros: it fills none.
- The ICD's `<enums>` tail is `avionics_command` since unit 17 landed: anchor a patch script on `</enums>`, not on the
  last value of the last enum you wrote.
- The command port answers when the controller polls it, once a frame: a client's `send` returns after up to one frame
  (20 ms real time); an engine step with several due events takes one frame per event.
- `fmofp_bc`'s closing statistics are read by most e2e tests only after it exits, through a pipe Windows makes
  4 KB long: with 23 terminals they are about 2.6 KB. Twenty-three more lines hung the display e2e for forty
  minutes (the controller blocked writing, the test blocked waiting for its exit) and left 30 processes behind:
  anything new the controller prints at exit goes behind `--report`, which only the demo passes (to a file).
- A hung e2e test leaves its children: before rerunning, list them (`Get-CimInstance Win32_Process`, names
  `fmofp_*` and `python` with `spawn_main` or `unittest`) and stop them, or the next run finds its ports taken.
- "plant port in use?" with no process on the port: Windows reserves blocks of a hundred UDP ports at boot
  (`netsh int ipv4 show excludedportrange protocol=udp`), different on each machine and restart. Every test's
  `PORT_BASE` is `free_port_base(N)` since unit 30 (`_support.py`): N when a bus can be bound there, else just
  below it. New tests do the same; `fmofp_demo`'s default 51000 is not protected (`--port-base`).
- Measure the real-time demo on an idle machine, several runs, with `logs/demo/bc.log`'s timing lines: a game
  running gave 262-326 overruns for code that gives 26-42; a run where `overruns_late_start` is most of the
  overruns and every terminal's worst answer is tens of ms is the machine, not the bus.
- Python on the bus: anything the terminal's one loop does between two polls delays its answer. Time it
  (`time.perf_counter` around the suspect, in a scratch script) before changing the ICD to lighten the load.
- An optimised build can warn where `-O0` does not and can change floating-point results: `-Werror` and the
  oracle tests are the check, so run the Python suite against the release build after touching the C++.
- cppcheck's MISRA addon (`--addon=misra`, found only by its full path under MSYS2) is MISRA C: on this C++ it
  reports `misra-config` for `nullptr` and every template parameter and checks nothing. A MISRA-style lint of the
  C++ is clang-tidy's job.
- gcovr stops on GCC bug 68080 (a counter read while a test's terminal thread runs comes out negative):
  `--gcov-ignore-parse-errors=negative_hits.warn_once_per_file`, in the `coverage` target since unit 30.
- FMOFP's `SysLogger` sets the root logger to DEBUG when first imported, so a level set before it is undone;
  `logging.disable(logging.INFO)` is the process-wide threshold above every logger's own.
- A coverage floor per module finds what a total hides: at 92.6 % overall the flight data recorder was at
  77 % and the partitions' shared socket loop at 73 % (their mode command, self test and error paths untested).
- A timing assertion on a desktop holds a mean, not a worst case: one answer is as slow as the machine's worst
  moment (17 ms from a partition whose mean was 0.19 ms, in a run where nothing was wrong).
- A tolerance counted in frames in a free-running test is a tolerance on the build's speed: `test_scenario_e2e`
  allowed an acknowledgement 5 frames after the engine's decision and failed two runs in three against the
  optimised build (9 and 11 frames: the frames are a millisecond or two there). It allows 25 since unit 30 part 3.
- clang-tidy reads GCC's compile line: it needs `--extra-arg=-Wno-unknown-warning-option` for GCC-only warning
  flags (`cmake/lint.py` passes it), and from Git Bash a scratch path must reach MSYS2 as `C:/...`, not `/tmp/...`.
- What the lint found that `-Wconversion` and cppcheck had not: `20 * 1000 * 1000` multiplied as `int` before it
  widened to 64 bits, a `char` promoted with its sign into a bus word, the C macro `INFINITY` (a float narrowed
  through a macro), two implicit 64-to-32-bit narrowings in the socket timeouts. Write the type at the literal.
- gdb: `fmofp_bc` refuses `--timeout-ms` above 1000 (it prints its usage and exits, and the partition under gdb
  waits for ever); a partition that exits at once under gdb could not bind its port; `watch` without `-l` dies
  with the function's scope. A batch gdb run in a script wants `timeout 60` in front of it.
- A module is "kept" or "not needed" only as far as the import walk went: imports of a module in a package
  about to be deleted are not followed, so when one of its files is moved instead, walk *its* imports
  (`radar_mode_converter` wanted `display_radar_enums`, deleted by the first plan, inside a `try: ... except
  ImportError` that would have hidden the loss).
- ruff does not report an import of a module that does not exist, nor a call to a method that was removed
  (`self._send_x()`): after deleting code, grep for every deleted name as well as linting (F821 finds only
  names, F401 the imports the cut left unused: `ruff check --fix` removes those).
- The frozen Python mixes line endings and has whitespace-only lines: edit it with a script that reads and
  writes with `newline=""`, matches `\r?\n`, states how many matches it expects and compiles the result
  before writing; remove whole methods by `ast` line ranges, not by hand.
- `fmofp_display/app.py` had already been switching the MFD's old radar handler off
  (`mfd_module.get_radar_message_handler = lambda: None`): look in the port for a monkey-patch of anything you
  are about to delete from the frozen code.
- The legacy runner (`FMOFP/Tests/run_all_tests.py`) takes its suites from a list in the file: a deleted test
  must leave the list too, or the runner fails on a missing module.
- `BusControllerGate.RealTimeFramesHoldTwentyMillisecondsWithoutOverruns` and
  `BusController.AQueuedCommandReachesTheTerminalNextFrame` are real-time unit tests: run right after a full
  rebuild on a busy machine they failed once on Alee's (2 overruns, a 36.6 ms frame, a 21.7 ms late wake;
  `run_frames` status 7) and passed four times in a row minutes later. Rerun `ctest` before reading the code.
- Two senders on one command subaddress need a number range each and a command that does not stand: a
  receiver compares with the last number only. The displays withdraw their commands after fifty bus frames,
  counted from the synchronise word (not from their own loop, which a free-running bus outruns).
  `test_display_command_e2e` fails with the withdrawal switched off: keep it that way when it changes.
- A partition that hears a broadcast at subaddress 10 cannot take its mode command at 10 (one receive buffer
  per subaddress): the crew alerting terminal hears the flight envelope at 31/10, so `CAS_MODE_CMD` is SA 11.
- An oracle of a display's methods needs no QApplication when the methods touch no Qt: call them unbound on a
  `SimpleNamespace` holding the attributes they read (`EICASDisplay._compute_alerts(fake, thrust)`,
  `GCAS._evaluate(None, ...)`).
- An alert bit named like a count field collides in the ICD tool (`rwr_high_priority`): name the bit for the
  alert (`rwr_high_pri_threats`).
- gtest's `EXPECT_EQ(a, b)` takes no third argument: a message goes in with `<< "..."` (one failed build in
  unit 32).
- A random oracle run of commands that are mostly refused compares one table over and over: count the distinct
  states it reached and bias the generator toward the commands that change the state (`test_stores_oracle`).
- A SQLite connection belongs to the thread that opened it unless it is opened with `check_same_thread=False`:
  the recorder opens in one thread and writes from its loop's (one failed e2e run in unit 33).
- A fake bus for the display feeds stores a consumer's message (an `Eicas...` or `Bcast...` copy) under its
  producer's class, as the monitor sees the producer's transmit; a relayed block class names its layout by
  `LAYOUT` (`fmofp_recorder.view.producer_class`, `producer_block`).
- The real-time demo cannot be judged while a game runs on Alee's machine (again: 6-33 overruns in four runs
  with one running, late starts and 20-40 ms worst answers from C++ partitions and Python terminals alike).
- The fixed monitor port (`port_base + 33`) has one listener, and `py -m fmofp_demo` binds it for its
  dashboard. Anything else that wants the bus beside the demo opens `Monitor(port_base, subscribe=True)` (or a
  `BusView`, which does): the controller copies the stream to it (v1.24). A plain `Monitor(port_base)` in a
  scratch script still fails beside the demo, and still works in a test that builds its own bus.
- A terminal takes a command as new only when its `cmd_seq` differs from the last one it accepted
  (`bus::CommandSequence`), whoever sent it. Senders on one subaddress must not count alike: the displays count
  from 1, the demo's script from 201, the controller numbers its clients' commands from 101 to 200 (v1.24;
  until then every `CommandClient` started at 201 and two client programs in a row lost a command). An
  acknowledgement from the command port means "queued", never "acted on": a test of a command checks the
  terminal.
- A subscriber must keep reading: its request holds three seconds at the controller and `Monitor.read` repeats
  it every second (ten times a second until the first is granted, so a view opened before the controller
  catches its first frames).
- After a change under `ofp/`, build the optimised preset again as well as the debug one: the demo flies
  `build/<preset>-release/` when it exists, and `verify.sh` builds only the debug preset. A stale controller
  beside new Python clients answers MALFORMED to their numbered commands and never serves a monitor request.
- The gate takes a little over five minutes on Kevin's machine when it is quiet, three and a half of them
  cppcheck; a full debug build from nothing is 22 s and a full optimised one 87 s (measured 2026-11-17). On
  2026-11-14 the gate after the ICD bump outlasted a ten-minute tool timeout, which this file blamed on the
  rebuild ("about eight minutes"): it was the machine that afternoon. Run the gate in the background and read
  its output file.
- A test that reads one changing thing twice (a block's contacts by two getters) reads it twice together and
  again if the two differ: a slow CI runner's Python terminal is still working through its socket after the
  controller has stopped (`test_display_e2e`, run 43642043228: 34 != 49 on a documents-only commit).
- A picture of a live display window without touching the repository: run `fmofp_display.app.main` from a
  scratch script with `app.QApplication` replaced by a subclass that arms `QTimer.singleShot(ms,
  Qt.TimerType.PreciseTimer, ...)` grabs (`QWidget.grab().save`) before `exec()`. Coarse timers do not fire in
  the radar window. The MFD builds a radar picture only in its click handler: `QTest.mouseClick` on the menu,
  not `current_page = RADAR`.
- Before blaming the bus for a sluggish window, time its `paintEvent`, and before guessing why, profile it:
  `cProfile` over twenty seconds of the radar window put 85 % of a repaint in one line of the frozen
  `_draw_particles`, `particle['grid_id'] in visible_ids` on a list of six thousand ids, where the eye had
  blamed the drawing. The frozen method ran once per storm cell, precipitation reading and VIL reading, each
  time over every particle of the type; `fmofp_display/weather_fast.py` has replaced it in the display
  programs since v1.24 (`FMOFP_FROZEN_PARTICLES=1` brings the frozen drawing back).
- A picture that depends on being painted n times over keeps its look when one pass is painted into an image
  and the image laid down n times: "over" is associative. `test_weather_fast` holds such a repair against the
  frozen method pixel for pixel, which is what made it safe to replace frozen display code from outside.
- To lay a device-pixel image down one for one under any screen scale and painter transform: world transform
  `T(origin) * deviceTransform.inverted() * worldTransform`, then `drawImage` at (0.25, 0.25), so that a
  rounding error cannot move it a pixel. The image is painted through `deviceTransform * T(-origin)`.
- The weather display makes every reading's particles anew at each scan: `radar_feed` names the readings by
  scan and version, and the frozen display makes particles for any name it has not seen. Some ten thousand
  particles are alive, three generations deep; its own bookkeeping of them (0.27 s an animation step) is what
  is left of the radar window's time (ICD README section 12).
- The frozen `StratiformArea.update` adds `3 sin(age/600)` to its stored intensity at every call (and decays
  the stored value at every call near its end); the plant's area has kept the reflectivity it was made with
  since v1.24 (`base_intensity`). A comparison of the plant's weather with the frozen class steps both and
  leaves the area's intensity out: `test_plant_weather` holds the two apart on purpose.
- The demo's worst frame says how quiet the machine was, not how fast the code is: it is the first second's
  busiest frame (5.3 ms on Kevin's machine) plus the largest hiccup of the flight, a millisecond or two on a
  quiet machine and ten with the desktop in use (the Claude app streaming a reply was enough for 18.9 ms). To
  compare two versions, fly them in turn in the same hour with a fixed plant seed (`--seed`: without it every
  flight has another sky and other traffic), several flights each, and compare the medians and the terminals'
  mean answers. Never compare a morning's flights with an afternoon's.
- Scratch checkouts for such a comparison: `git worktree add --detach <scratchpad>/t1 <commit>`, the demo from
  its `B20SS` with `--build <the main tree's optimised build>` when the C++ did not change between the two (or
  built in the worktree) and `--log-dir`; `git worktree remove --force` after. A worktree is a fresh clone as
  far as the programs can tell, which is how the next line was found.
- A fresh clone has no `FMOFP/logs` (git ignores it) and the frozen logger asks for the folder and then makes
  it: six display programs at once lost that race on every first start of a new checkout (seven of seven).
  `fmofp_display.app.bootstrap` makes it first. It does not reproduce with a new `FMOFP_DATA_DIR` or with the
  `__pycache__` folders removed (ten good starts of ten without the repair): only a checkout made a moment
  before brings the programs to that line together. Prove a first-start repair on a new worktree.
- A frozen method's fixed values can be replaced without copying the method: parse the frozen file, replace the
  list assignments and string constants in that method's syntax tree with calls to the subclass
  (`self._bus_rows(key)`), compile it with a copy of the frozen module's globals and set it on the subclass
  (`fmofp_display.holographic.rewrite_methods`). Count every replacement and refuse to build when one is not found,
  or a change of the frozen file brings the fixed value back in silence. Not for methods that call `super()`.
- The frozen theme manager (`visual/theme_manager.py`) is a process-wide singleton: a test that sets MODERN must set
  CLASSIC back (`tearDown`), or every later display built in that process is holographic.
- `int(...)` cannot be made to print `--`: a placeholder for an unknown number the frozen code formats with
  `f"{x}%"` is an `int` subclass with `__format__` (`holographic.Unknown`), and frozen code that calls `int(x)` on it
  gets its value, so such a field must be left out (no track without the aircraft's altitude), not faked.
- Never run `py -3.14 -` (or any interpreter reading a script from stdin) in a Bash command, not even with
  `< /dev/null` in front of another command: it hung the tool for two minutes twice (section 4.8).
- A radar command with a range, clearance or resolution of 0 encodes CLAMPED (the field's minimum): the prompt's
  shortcuts start from the radar window's values (200 km, 1000 ft, 1 m) and an argument overrides them.
- Two Python classes that never ran together can each be right alone and wrong together: upstream's
  FlightDynamicsProcessor pitches the nose down for a positive elevator against its own comment, and the flight
  surfaces' ported laws push the wrong way under their message's documented convention. Before closing a loop
  between ported pieces, write down each one's sign convention and check the loop's sign on paper (unit 36).
- A setting made inside a partition (the radars' mission allocation, unit 37) must not use a command number: the
  ranges 1-100, 101-200 and 201-255 all belong to senders on the bus. Split the command into its number check and
  its apply step (`apply_mode`) and call the apply step.
- The mission computer is NORMAL only while it hears the FMS's flight data: an end-to-end test of anything that
  follows its state needs the plant, the FCS, nav and the FMS beside it (`test_mission_briefing`).
- A shortcut that names a mode must be checked against the terminal's own rule for it, not only encoded:
  `do tgt-lock` sent the targeting radar's LOCK mode, which takes no lock (a lock is taken in TARGET_TRACK);
  the shortcut test checked the encoding and passed. Found while writing the manual (unit 38).
- The `linux-asan` job's compile errors can be reproduced on Windows: MinGW GCC cannot link the sanitizers,
  but it compiles with `-fsanitize=undefined`, and that is where the extra `-Wconversion` findings come from.
  Take each command from `build/windows-ucrt64/compile_commands.json`, add the flag, write the object to `NUL`
  (a scratch script did all 117 sources in a few minutes). CI's logs need a GitHub login; the Actions API's
  job list (step names, no login) says which step failed.

- CI's cppcheck is 2.19 (2026-12-13), older than the local 2.21 and 2.22, and flags a local named like any function
  (`ok`, an accessor) that they pass: its finding shows only in the job log. To read it without a login, push a
  scratch `port/<name>` whose step publishes its output as an `::error::` annotation, then delete it.
- A test that reads a `TerminalProcess` after the bus has stopped calls `_support.settle(terminal, frames)` first:
  its helper is still handing the run over, and one read can end at an earlier frame (the display e2e's CI reds).
- Pinning a flaky test to one core proves little. Force the suspected cause instead (a sleep in the commit, the
  helpers suspended for 0.3 s) and compare the numbers with CI's: the old code must fail the same way.

Working on this machine (Kevin's)
- `.claude/CLAUDE.md` in Kevin's clone is a private pointer to this file; the root file is
  the shared one. Do not create a second working file.
- MSYS2's `bin` holds its own `python.exe` (3.14, no PyQt6): never put it above the
  python.org install on PATH; `py` is unaffected.
- `core.autocrlf` is true here. The generated ICD files used to read as changed after `verify.sh icd`; the
  `eol=lf` rule in `.gitattributes` (2026-12-05, punch list Q4) ended it on every machine once the five files are
  checked out again (delete them and `git checkout --` them, once).
- A pull that deletes a package removes its tracked files only: after unit 29 the folders of
  `FMOFP/local_messaging`, `FMOFP/MIL_STD_1553B`, `Interfaces/userInterface/messaging`, `Utils/debug` and
  `Utils/message_loop_prevention` are still on disk with `__pycache__` in them, and a bare
  `import FMOFP.local_messaging` succeeds as an empty namespace package. Nothing kept imports those names; the
  folders can go (ask the machine's owner first: it is a deletion).
- No clang-tidy here (gdb 18.1 and gcovr are installed): the `lint` target does not exist on this machine and
  CI's `Lint (clang-tidy)` step is the check.

Working on Alee's machine
- `py` defaults to the free-threaded `python3.14t` there, which PyQt6 6.8.1 cannot load: the
  requirements are installed into the regular 3.14 (and 3.10). `verify.sh` finds `py -3.14` by itself since
  2026-12-05; by hand, `py -3.14 ...`.
- The clone is a worktree of a repository whose remotes were renamed: `origin` is the fork,
  `bitbucket` is Alee's private Bitbucket copy, `upstream` is push-disabled. Push only to
  `origin`.
- `verify.sh icd` used to report the four `fmofp_bus/icd` files and `ICD_TABLES.md` as changed on a
  CRLF checkout; ended by the `eol=lf` rule of 2026-12-05 (Kevin's machine's line above). If they still
  show, check the files out again once; never `git restore` a real regeneration (2026-11-18).
- `sed -i` under Git Bash rewrites a CRLF file with LF endings: git shows only the real change (and warns
  `LF will be replaced by CRLF`), but the Edit tool then wants the file read again.
- A rebase in this OneDrive worktree can end with `could not remove ... rebase-merge`: the rebase is done;
  remove the empty directory under `.git/worktrees/<name>/` by hand.

SSTR authoring (what the program shows, and what a planted bug can and cannot do)
- The demo starts every partition with `--quiet` (`fmofp_demo/demo.py`): each C++ partition's log in
  `logs/demo/` is empty, the radar computer's start line and its once-a-second line (each radar's state and mode)
  among them. What a user sees of the radars at launch is the dashboard (`WX NONE | TFR off | TGT off | AEWC off |
  SAR off`), the radar window's status line (`SAR NORMAL NONE`) and the prompt's `status radar`.
- A radar's state does not survive a command: `apply_mode` writes the requested state whatever the present one
  is, and the mission phase INGRESS (the demo's script, frame 80) allocates all five radars before the first
  scripted radar command (frame 100). A radar "stuck" INITIALIZING or FAILURE is healed within two seconds of a
  scripted flight and by any click in the radar window. A lasting start-up fault needs a guard in the clean code.
- A radar whose `init()` is never called sits in STANDBY (the enum's value 0) and half works after its first
  command (its change detector and first empty block never set up): silent, like the uninitialised
  `BlockPublisher`.
- The avionics table has one LRU for all five radars (`RDR-1`, RT 9 as a whole): a planted radar fault that makes
  RT 9's TERM_STATUS not healthy, DEGRADED or FAILURE shows on the EICAS and in `AVN n/11 faults` for every
  intern. INITIALIZING and healthy reads NOMINAL (`derive_health`): `radar-init` relies on that.
- To plant a fault that takes something away without blocking the other tickets, let the thing wait instead of
  die: `radar-init`'s four radars are not stepped until their first mode command, then run as if started
  (`stepped()` in the radar computer's `main.cpp`). Say in the ledger what still differs after the wake (a
  woken radar's first block is empty; the SAR waits for the next scene).
- A partition's stdout is a file under the demo: a line printed at start-up needs `fflush(stdout)` or it appears
  at exit. The demo echoes the partitions' logs once, before its first dashboard line (`startup_report`).
- The list of tests a planted bug fails comes from running the whole Python suite on a worktree of the bug
  branch with its own optimised build; do not fly evidence flights while that build compiles (56 and 600
  overruns in two "clean" flights, set aside and flown again).
- A picture of terminal text for a ticket: paint the captured lines into a `QImage` under a `QGuiApplication`
  (not the offscreen platform, which draws boxes); `sstr1/render/render.py` in that session's scratchpad was 6 tool
  calls of a subagent. Say that it is an image of captured text, not a photograph of a window.
- The Python-era SSTRs are in the bundle (section 1) with their commit messages: `git bundle list-heads`, then
  `git show <hash>` while the objects are still in this clone. The old SSTR-001 was this same ticket, 1 point:
  `"sar_radar"` commented out of the radar roster, SAR chosen as the least connected radar. The old set, likely
  to come back as Kevin's descriptions: 001 the radar roster; 002 the MFD Navigation page's cardinal points
  (`points = []` in `mfd.py` `draw_nav_page`); 003 the same page's compass circle (`compass_rect = QRectF()`);
  004 the SAR entry absent from the MFD's radar sub-menu; 005 the heading indicator never drawn on the PFD; 006
  the PFD's airspeed fallback nested in the gradient branch; 007 the PFD's altitude tape anchored beyond the
  right edge. All but 001 were faults in the display classes' own drawing.
- The MFD's Navigation page (`mfd.py` `draw_nav_page`, the page the window opens on) reads nothing: a title, a
  circle and four fixed letters. No bus value can change it, and `test_display_render` would not notice the
  letters missing (it counts lit pixels). A display ticket with a C++ cause first needs the picture to depend on
  something a partition computes, through a subclass in `fmofp_display` (`holographic.rewrite_methods` replaces a
  frozen method's fixed list without copying the method).
- **RT 13, the MFD, has no free receive subaddress** (found building `nav-cardinals`): 1 to 29 are all its own
  receive messages or broadcasts it hears, and the four free broadcast numbers are its own too. Something new
  for the MFD goes into a message it already hears (the compass rose is five fields of `FMS_FLIGHT_DATA`). Before
  designing a new message for a display, list the terminal's used subaddresses with `icd_tool.load`.
- Planting "the block is missing" in C++ without a warning giving it away: the helper the block calls is a
  non-static function declared in a header (no unused-function warning, cppcheck silent), and the block uses
  members directly, not a local it alone reads (no unused variable). A message rebuilt from zero every frame
  (`d = icd::FmsFlightData{}`) makes the missing block read as the fail-safe zero on every frame, never a stale
  NORMAL: check that before relying on it.
- `py -m fmofp_demo --no-displays` leaves the display terminals out of the controller's list, so broadcasts
  never reach a display started by hand beside it. For a picture of one real window, run the whole demo
  headless but for that display's program and start the window yourself (`sstr2/bus_without_mfd.py` and
  `shoot.py` in that session's scratchpad; the grab needs a `if __name__ == "__main__":` guard under spawn).
- A commit made for the working file while a builder has the main tree on its branch: a scratch worktree at a
  detached `origin/port/cpp`, `git push origin HEAD:port/cpp`, then `git branch -f port/cpp <new>` (only while
  the main tree is not on `port/cpp`). The builder's local branches are rebased onto it afterwards
  (`git rebase --onto`), their code unchanged.
- A message with spare bits takes a new field without growing: `nav-ring`'s `nav_range` is `MSN_STATUS`'s
  eight spare bits, so no word, relay or load changed. Look for a `spare_N` in a message the display already
  hears before adding words.
- Gating part of a frozen method without copying it: `holographic.rewrite_methods`' "guards" kind wraps the
  statements from one assignment up to another in `if self.<test>():` and can append a call inside the test
  (`nav_rose.NAV_REWRITES`: the ring's two statements, then the range label). It refuses unless the run is the
  expected number of statements in one block. Variables the rest of the method needs (`center`, `radius`) must
  be assigned outside the guarded run.
- A status struct that is not rebuilt each frame can still be safe from stale values: `MissionComputer::
  fill_status()` writes every field on every call and runs at the end of every `step()`, `init()` and
  `reset()`. Ask the builder which of the two it is before planting "the field is never vouched for".
- The merge check on a CRLF checkout: `git apply --cached --check` against the index, not the working files
  (the worktree's line endings make an exact patch look fuzzy).
- Two tickets on one window: take three pictures at review, expected, this bug alone, and every bug in. The
  last is what the interns' code shows and was Kevin's original "actual" for `nav-ring`.
- Any combination of bugs without a cherry-pick or a branch: apply the bug patches to a temporary index
  (`GIT_INDEX_FILE`, `git read-tree`, `git apply --cached`, `git write-tree`), make the tree a commit with
  `git commit-tree` (no branch points at it) and check that commit out in one scratch worktree. Switching
  states there by `git checkout --detach` rewrites only the changed files, so one optimised build serves every
  state (131 s the first, 5 s each after). `sstr/together_check.py` works this way.
- How interns' merges are tried without a working tree: `git merge-tree --write-tree A B` (git 2.38 or newer)
  prints the merged tree and exits 1 on a conflict; `git commit-tree` with two parents makes it the next
  merge's side.
- The older SSTR bug branches were cut from older clean commits: a check against today's clean code applies
  each ticket's bug as a patch (`git diff <bug>^ <bug>`), never the branch's tree.

- cppcheck 2.22 (MSYS2's on 2026-11-17) reports `shadowFunction` where 2.21 did not: `set_bit(const BitWord& bit)`
  beside the accessor `bit()` in `remote_terminal.hpp` failed the gate on a new machine. Same rule as section 4.3:
  the parameter is `word` (2026-12-03).

Working on Derek's machine (Windows 11, set up 2026-11-17)
- Python 3.13.17 from python.org by winget (`Python.Python.3.13`), the requirements in its user site. The `py`
  launcher is `%LOCALAPPDATA%\Programs\Python\Launcher\py.exe`, on the PATH of shells started after the install
  only: in an older Git Bash, `export PATH="/c/Users/dpclo/AppData/Local/Programs/Python/Launcher:$PATH"` before
  `verify.sh`, or it falls back to `python3`, the Store shim.
- MSYS2 by winget (`MSYS2.MSYS2`), section 5.2's packages: g++ 16.2, cmake 4.5, ninja 1.13.2, gtest 1.18,
  **cppcheck 2.22**, gcovr 8.8. No clang-tidy or gdb yet. The clone sits under OneDrive, in a path with spaces.
- `.vs/` (Visual Studio's) is in the clone and ignored by git: leave it.
- `core.autocrlf` is true: the generated ICD files' false "modified" is ended by `.gitattributes` since 2026-12-05
  (check the five files out again once).
- Windows reserves UDP port ranges for Hyper-V, WSL and Docker (`netsh int ipv4 show excludedportrange
  protocol=udp`), and they can move at a reboot. On Alee's machine on 2026-12-05, 58041-58140 was taken, and the
  five `Udp.*` gtests (fixed ports 58101 and 58102) failed to bind. Since then (punch list Q1, Q2): the `Udp`
  tests bind port 0 (`UdpSocket::local_port()`), the bus controller's and the socket loop's gtests take their base
  from `ofp/tests/free_port_base.hpp` (the C++ twin of `_support.free_port_base`), and `py -m fmofp_demo` checks
  its 34 ports before it starts anything and suggests a free `--port-base`. A new C++ test that binds a fixed
  port does the same.
- Every commit relinks every bus program: `fmofp/version.hpp` carries the commit (`--version`, punch list Q9). On
  Windows a running demo or soak holds its `.exe` files, so a build beside it fails to link (`FAILED: [code=1]
  bc/fmofp_bc.exe`): stop the aircraft first, or give the soak its own build (`--build`).
- CI's logs need a signed-in client; a job's annotations do not. The port's suite runs through
  `.github/scripts/run_port_suite.sh`, which names each failing test and its error line as an annotation: read
  them at `https://api.github.com/repos/kevinanguyen/fmofp-c-port/check-runs/<job id>/annotations` (the job ids
  from `.../actions/runs/<run id>/jobs`). To prove a CI change before `port/cpp` sees it, push the branch to a
  scratch `port/<name>` (the workflow runs on `port/**`), then delete it.
- coverage.py's tracing makes Python several times slower while a free-running bus does not slow down: a
  tolerance counted in frames widens under coverage (`test_scenario_e2e`'s `ACK_FRAMES`: 45 frames seen there).
- `verify.sh` picks its own Python since 2026-12-05 (punch list Q5): `PYTHON` if set, else the first of `py`,
  `py -3.14` ... `py -3.10`, `python3` that imports PyQt6, numpy and scipy; it prints which. `PY_PYTHON=...` in
  front of it, as this file used to say, is no longer needed (it still steers `py`).

---

## 7. Unit log (append-only; newest at the bottom)

Format for new entries: `### <date> - unit N <name> - <commit> - by <name's agent>`, then
*What*, *How*, *Warnings / lessons*, *Files*, *Tests and numbers*. Entries for the units
done before this file existed are condensed from the private session notes.

### 2026-10-10 - units 1, 2, 3 bus core, ICD generators, Python bus library - f61c569..8755ed3, 8490842
- *What*: the simulated bus in C++ (`ofp/bus`: words, command and status words, framing,
  `RemoteTerminal` with per-SA buffers, status latches and mode codes 2/3/6/7/8/16/17/18/19;
  `ofp/osal`: absolute-deadline clock and UDP for win32/posix; `ofp/bc`: `Schedule` with
  phase spreading and the load estimate, `BusController` = MC17 sync, scheduled slots,
  aperiodic queue, per-RT stats, latest-data table, monitor copy; `fmofp_bc`, `fmofp_rt_stub`),
  the ICD (`icd/fmofp_icd.xml`, `icd_tool.py check|render|gen-cpp|gen-py`, generated
  enums/messages/blocks headers and modules with round-trip tests), the Python twin
  (`fmofp_bus`: status, word, transport, remote_terminal, rt_process, monitor).
- *How*: the ICD was drafted from `rtAddressConfig.xml` + `message_schemas.py` (89 legacy
  types mapped), Alee answered ten questions (UDP 51000, big-endian, UCRT64, BC own process,
  one process per subsystem and per display, freeze the Python, true heading), then Kevin
  took the ICD over. Gate: 150 frames with two stubs, 0 overruns, worst frame 285 us.
- *Warnings*: Windows UDP needs `SIO_UDP_CONNRESET` off or a dead peer's ICMP breaks
  `recvfrom`; the BC's latest-data table is 80 KB (keep the controller static); Python
  `encode_scaled` uses llround semantics, not `round()`; the old Python codec cannot encode
  radar modes (documented in the ICD README section 10; Alee: leave it).

### 2026-10-10 - unit 4 FCS - d5b8061 (ICD v1.1)
- *What*: `ofp/partitions/fcs`: GCAS (`_evaluate` decision for decision: PULL UP vs <= -4000
  and alt < 2000, SINK RATE, TERRAIN clearance < 500, ALT LOW < 200) and the performance
  monitor's envelope (g 9, AoA 25, roll 60, pitch 45, VS 6000; fuel efficiency), the mode and
  surface commands with fmsControl's clamps, state INITIALIZING/NORMAL/DEGRADED on stale
  sensors (3 frames). The Python FCC itself was a random-walk plant, so it became the plant
  (`fmofp_plant`, RT 27, `PLANT_SENSORS` 50 Hz relayed as `FCS_SENSORS`).
- *How*: oracle test `test_fcs_e2e.py` runs the frozen `GCAS()._evaluate` beside the real
  processes over the real bus (six scenarios).
- *Warnings*: the Python GCAS's terrain clearance import named a function that does not
  exist, so its TERRAIN alert never fired (the port gets clearance from the TFR, unit 8);
  outputs after init are all-zero FAILURE_WARNING, NO_COMPUTED_DATA once stepped without data.

### 2026-10-11 - unit 5 nav - (ICD v1.2 with unit 6)
- *What*: `ofp/partitions/nav`: the 12-satellite constellation, pseudoranges, WLS solver
  (max 8 iterations, tolerance 0.01 m, weights sin^2(el) + 0.01, 4x4 elimination with partial
  pivot), Bowring ECEF to WGS84, the per-axis scalar Kalman fusion, dead reckoning; `PLANT_GPS`
  (1 Hz, epoch + visible mask + 12 pseudoranges as 32-bit words), `NAV_SOLUTION` 10 Hz.
- *How*: `fmofp_nav_tool` (stdin) lets `test_nav_oracle.py` compare WLS/Bowring/fusion/
  visibility with the frozen Python; `test_nav_e2e.py` over the bus.
- *Warnings*: from the Python's INS start point (Tinker AFB) exactly four coplanar satellites
  are visible and the Python's solver is singular unless bootstrapped from the truth; the
  plant home is therefore 0 N 0 E (where the Python's fixes were really made). A Bancroft
  closed form seeds the WLS. The Python re-noised the pseudoranges every WLS iteration (the
  plant draws the noise once per epoch); the INS was noise with no consumer (not carried).
  The plant refreshes the GPS message every walk step so a fix polled late in the second is
  current.

### 2026-10-11 - unit 6 FMS - 5a42ffe (ICD v1.2)
- *What*: `ofp/partitions/fms`: flight-mode profiles (NORMAL/COMBAT/STEALTH/TRAINING/
  EMERGENCY limits), `update_attitude` envelope limiting with its warnings, thrust and gear
  (`set_thrust`: afterburner can never light through it, kept), autopilot targets, maneuvers
  (BARREL_ROLL not implemented, as in the Python), Mach, energy state, energy
  maneuverability; messages FMS_FLIGHT_DATA 10 Hz (replaces the FMS_DATA block), FMS_STATUS,
  FMS_ATTITUDE_STATUS, FMS_NAV_UPDATE_STATUS, FMS_CONTROL_CMD/STATUS, FMS_ENERGY, inputs by
  relay (FCS attitude, sensors, nav solution). `fmofp_bc --script FILE` ("frame rt sa words")
  queues aperiodic commands for tests.
- *How*: `test_fms_e2e.py`: eleven scripted commands; the oracle is the frozen `FMSControl`
  in-process with its attitude dict reset to the measured zeros before each command.
- *Warnings*: the Python's dead-reckoning rates were always zero (a ground-speed key the FMS
  never wrote); the port uses airspeed as ground speed (no wind model yet, backlog). On Linux
  the monitor socket overflowed when a test drained it only after the run: `Monitor.
  read_until()` reads while the BC runs.

### 2026-10-11 - unit 7 weather radar - 13cbcb9, 87ee524 (ICD v1.3)
- *What*: `ofp/partitions/radar` (weather_model, weather_products, weather_radar): the
  360 x el x 200 reflectivity volume, cells and stratiform areas, clutter, VIL and
  precipitation products with `round_to_sigfigs(3)`, storm-cell analysis, wind shear and
  turbulence processors; scans of 60 frames; products as the first block transfer
  (`RDR_WX_PRODUCTS`, 548 words, header + six sections). The weather world moved to the plant
  (`fmofp_plant/weather.py`, `PLANT_WEATHER`). Block transport in both libraries
  (`ofp/bus/block.*`, `fmofp_bus/block.py`).
- *How*: `fmofp_radar_tool` + `test_weather_oracle.py` compare every stage with the frozen
  generators and processors; texture noise is a hash (seed, az, el, r) so the oracle can
  turn it off.
- *Warnings*: the Python's storm-cell tracker deletes every new cell in the call that created
  it (no cell ever reached a display); the precipitation generator does not round azimuths
  before radians but VIL does (both mirrored); scipy's `uniform_filter1d` running sum has a
  specific order (`tmp += line[i+2] - line[i-1]` with reflect padding); numpy's label order
  is raster order of the first pixel; the 4 MB volume must be static. Shifts of promoted
  narrow integers trip `-Wsign-conversion` only under UBSan (cast first).

### 2026-10-25 - unit 8 terrain-following radar - af838a4, 019c8f8 (ICD v1.4)
- *What*: TFR in the same radar process: clearance levels CLEAR/LOW/CAUTION/PULL_UP (600/300/
  150 m) with a latching master, the path optimiser with the set clearance (30-5000 ft),
  terrain warnings; the terrain moved to the plant (`fmofp_plant/terrain.py`: hills =
  1000 + 500 sin(n/1000) cos(e/2500) + 200 sin(n/300 + e/700) plus two ripples; `PLANT_TERRAIN`
  block 100 samples over 10 km ahead, 10 Hz); block relays and receive blocks in the ICD;
  `FCS_TERRAIN` gives GCAS its clearance (the Python never could).
- *Warnings*: the Python assessed every profile at a fixed 1000 m altitude and never called
  `update_speed`; `PLANT_TERRAIN` later went to 25 Hz with a 5 Hz profile when the load
  needed it (rule: n segments need 2n frames at 25 Hz). BC runs with Python terminals need
  `--timeout-ms 20`.

### 2026-10-25 - unit 21 radar display + PFD on the bus - 5abb03a, f7c9b41, 1838cc4 (ICD v1.5)
- *What*: `fmofp_display` (`terminal.py` DisplayTerminal, `radar_feed.py`, `flight_feed.py`,
  `app.py`): the unchanged `WeatherRadarDisplay`, `TFRRadarDisplay` and
  `PrimaryFlightDisplay` fed from the bus; the radar display is the radars' control panel
  (its commands on SA 20-24; the MFD commands nothing); `cmd_seq` 0 = no command; the BC
  retries a silent transaction once.
- *Warnings*: positions are true nm at the radar's range (the Python drew a fixed 40 nm
  frame); the TFR display raises on a None clearance (feed passes 0.0/UNKNOWN); Qt tests on
  CI need the apt packages of section 5.3.

### 2026-10-25 - unit 22 MFD on the bus - 3848ef6 (ICD v1.6)
- *What*: `systems_feed.py` stand-in modules (PEP 562 `__getattr__`) for every getter
  `mfd.py` imports inside its pages; the embedded radar displays through the plain factory;
  the radar product blocks moved to 25 Hz with least-loaded phase assignment (the 50 Hz copies
  had hit 10352 us).
- *Warnings*: `install_system_sources()` before importing `mfd.py`; the MFD's ENGINE page is
  unreachable in the Python; new schedule phases exposed timing assumptions in two tests
  (fixed properly: the plant's GPS refresh, the radar e2e's first scan with weather).

### 2026-10-25 - unit 23 broadcast relays - 181b39e (ICD v1.7)
- *What*: RT 31 broadcasts with `listeners`, `accept_broadcast` in both terminal libraries
  (before it, any terminal stored any broadcast on any SA), `check_broadcasts` collision
  rule, the BC schedules a broadcast relay when any listener is present; the per-display
  copies removed. Load 8136 -> 7056 us with eight terminals.

### 2026-10-25 - unit 9 engine management - fe8cdc9 (ICD v1.8)
- *What*: `ofp/partitions/engine`: `ThrustManager` (PI autothrottle kp .5 ki .05, asymmetry),
  `FuelSystem` (tanks ML/MR/C, burn from measured flow, the Center top-up policy, transfers,
  low/critical/leak), `EngineManagement` (FMS lever drives both engines, ENG_CMD); the ECU's
  engine model (N1/N2/EGT/flow/oil/vibration formulas with its noise order) moved to the
  plant (`fmofp_plant/engine.py`, `PLANT_ENGINE`, reads `PLANT_THRUST_CMD`). First subsystems
  that listen to broadcasts (engine hears FMS flight data, FCS hears engine status).
- *Warnings*: the Python had three unconnected thrust numbers and tanks that never moved;
  `replaces=` in the ICD must name a legacy type that exists; a FuelSystem test that drains a
  main must keep the Center at or below 5000 kg or the policy refills it.

### 2026-11-01 - demo launcher and display helper processes - e9336ec, 54b4656
- *What*: `py -m fmofp_demo` (Kevin's "see it work" command): starts everything, dashboard
  line per second, scripted events, logs in `logs/demo/`; `TerminalProcess` runs each display
  terminal in a helper process (the weather widget's particle animation had starved the bus
  thread: 416 overruns), `cancel_join_thread()` so a killed window leaves no orphan helper.
- *Numbers*: 180 s run for Kevin: 9000 frames, 0 overruns, worst 6.9 ms, 9/9 answering.

### 2026-11-01 - unit 24 EICAS on the bus - fc50fdd (ICD v1.9)
- *What*: RT 14 listens to seven broadcasts; `SystemsFeed` answers the ten getters
  `eicas.py` polls; `RDR_WX_SCAN.max_shear` added; engine readings through
  `set_engine_readings`.
- *Warnings*: `_compute_alerts(None)` raises (the profile power is always given); the alert
  list grades the thrust model's EGT, not the measured one (kept, asserted). Hydraulics C,
  electrical and ECS rows stay UNKNOWN until units 16 and 20.

### 2026-11-01 - unit 10 targeting radar + track fusion - 226f3c3 (ICD v1.10)
- *What*: `target_processing` (signature analysis, stealth Bayes, threat rule),
  `targeting_radar` (12-track table, gate 1000 m, drop after 15 frames, lock), `track_fusion`
  (epochs every 25 frames, greedy clusters within 500 m, confidence 1 - prod(1 - w)); the air
  traffic moved to the plant (`fmofp_plant/traffic.py`, `PLANT_TRAFFIC`). `PLANT_TERRAIN` to
  25 Hz for the load.
- *Warnings*: a 4-segment block polled at 25 Hz needs a source at 5 Hz or slower; libm-fragile
  tie cases between two reference RCS values are not testable.

### 2026-11-01 - unit 25 TSD on the bus - 26a14f6, bb08383 (ICD v1.11)
- *What*: RT 16 with the fused tracks block, FMS data and energy; the MFD targeting page and
  the radar window's targeting controls. The feed maps the radar's class names into the
  display's symbol vocabulary (the Python's never matched: every target was a '?').

### 2026-11-01 - unit 11 AEWC radar - a3a9521, 680f358, 2a59729 (ICD v1.12)
- *What*: AEWC radar in the radar process (radar equation kept as written: dBW/dBm mix,
  SNR 0 beyond about 40 km; sectors from EAST counter-clockwise; ECM assessment; priorities);
  reports join the fusion (weight 0.7). One display-class fix (`aewc_radar_display.py`
  `_draw_target` arity: every conventional target raised). Load model: a relay costs one
  RT-to-RT transfer per consumer (11 terminals 9712 -> 6368 us).

### 2026-11-01 - unit 12 SAR radar - 499272a (ICD v1.13)
- *What*: strip imaging 2 km right of track at 64 x 64 on the bus (2075-word block every
  150 frames), the change detector step for step (log floor, 11 x 11 box filter with scipy's
  order, mean + 3 sigma, erode/dilate, 4-connected labels, regions); the ground scene moved
  to the plant (`fmofp_plant/ground.py`, `PLANT_GROUND`); the MFD SAR page decodes a PGM.
- *Warnings*: the Python's CFAR has no guard cells, so any compact change masks itself (the
  moving ship is never reported) and scipy's running-sum residue reports unchanged ground as
  CHANGE: both reproduced exactly and documented (a future intern ticket). Images every 3 s
  exceed the display's staleness window: the feed keeps the last image.

### 2026-11-02 - unit 26 SMS on the bus - 8e1eb62 (ICD v1.14)
- *What*: RT 17 listens to `BCAST_FMS_STATUS` only; the stations, release modes and signature
  are the display's own (no armament system exists in the Python: a stores computer is
  backlog). Quirk kept: the station table paints with the last icon's brush.
- *Decision*: the HUD (unit 27) is an empty placeholder in the Python; Kevin struck it.

### 2026-11-02 - one consumer, its own relay - ec755a9 (ICD v1.15)
- *What*: the broadcast map was full; single-consumer streams (targeting, AEWC and SAR
  pictures to the MFD; energy to the TSD) became the consumers' own relays, freeing seven SAs.

### 2026-11-02 - units 13 + 14 mission computer + communications - 051e57d (ICD v1.16)
- *What*: `ofp/partitions/mission` (`RouteManager`, `Targeting`, `OrderOfBattle`,
  `MissionComputer`: route progress, ETEs, target insertion, threat deviation, the target
  status machine with quadratic decay, the plan block every 75-150 frames) and
  `ofp/partitions/comms` (`CommsComputer`: radio active above 20 % field, satcom connected
  when the plant's satellite is in view, data link active iff connected, COM_CMD clamps); the
  RF environment moved to the plant (`fmofp_plant/rf.py`, `PLANT_RF`). MFD comms and mission
  pages, TSD route and contacts, demo events (14 terminals).
- *Warnings*: the Python's second route (`MissionPlanningSystem`) was write-only; its
  position guard against (0, 0) and a misspelled ground-speed key made every ETE 450 kt;
  `insert_target` on an empty route deadlocked the service (the port appends). Test slips
  worth remembering: ids keep counting across `clear()`; a LOST target keeps decaying; unit
  ids count across affiliations.
- *CI*: run 41569356013 all ten jobs green.

### 2026-11-04 - upstream merge d82173f; this file and verify.sh - by Kevin's agent
- *What*: merged upstream/main `4c25f52` (six commits of 2026-11-02: lint sweep, logging,
  dead-code removal; 253 files, conflict-free; every mirrored module changed only by removed
  unused imports and plain strings; full suite 186 OK on the merged tree). Created this
  shared working file for the two-person workflow, `B20SS/verify.sh` as the one gate, and
  retired the private `.claude/CLAUDE.md` to a pointer (its notes are archived on Kevin's
  machine).
- *Numbers*: meter unchanged, 21 / 29.5 = 71 %.

### 2026-11-04 - repository renamed, Alee joins, CI of the two file commits - by Kevin's agent
- *What*: Kevin renamed the fork `kevinanguyen/fmofp` to `kevinanguyen/fmofp-c-port` and
  invited Alee (GitHub `TubAleeLo`, the upstream owner) as a collaborator with write access
  (invitation pending acceptance when this was written). The local `origin` URL, this file
  (preamble, sections 1, 4.1, 4.6, 5.1) and Kevin's private pointer file carry the new name;
  GitHub redirects the old one. No code changed.
- *CI*: `8d67afd` run 41931935765 all ten jobs green; `e325d00` run 41932029106 nine green,
  the Windows 3.13 Python leg red on `FMOFP.Tests.test_weather_radar_live` only (Alee's
  flaky live test, section 1), both `cpp` jobs green.
- *Numbers*: meter unchanged, 21 / 29.5 = 71 %.

### 2026-11-07 - unit 18 defensive systems (RT 22) - ICD v1.17 - by Kevin's agent
- *What*: `ofp/partitions/defensive` (`DefensiveSystems`: the radar warning receiver's
  64-contact table from the hostile fused tracks heard by broadcast and the plant's ESM
  intercepts, THREAT_DB by class, 10 s expiry, the automatic two-flare salvo on a hostile
  priority-1 contact with its 3 s cooldown, manual chaff and flares, the ECM mode, the
  scenario threat injection; `fmofp_defensive_tool`). The ESM detections moved to the plant
  (`fmofp_plant/esm.py`, `PLANT_ESM`: a set of 0-5 signals every 25 frames in the Python's
  draw order, then a range per signal). ICD v1.17: `DEF_STATUS` → `EICAS_DEF_STATUS` (one
  consumer), `DEF_MODE_CMD`, `DEF_CMD`, `DEF_ESM`, the `DEF_RWR_CONTACTS` block (9 segments
  at 25 Hz, republished every 25 frames) → `BCAST_DEF_RWR_CONTACTS` 31/16-17 (EICAS, TSD);
  RT 22 a listener of `BCAST_RDR_FUSED_TRACKS`. EICAS countermeasures panel and alerts, TSD
  threat ring, demo `DEF` line and three events (a SAM on the receiver at 18 s with the
  salvos that follow, ECM ACTIVE at 19 s, chaff at 45 s).
- *How*: oracle `test_defensive_oracle.py` runs the frozen `DefensiveService` (database and
  sensors blocked, `time` and `random.uniform` patched, fake tracks answering the calls it
  makes) beside the tool over a 12 s scenario; `test_defensive_e2e.py` (port base 53000)
  runs plant + radar + defensive + the EICAS's and TSD's bus halves under the real
  controller; `test_plant_esm.py` checks the plant's draws against `ESMSensor.detect`; the
  feed, render, display e2e, demo and message-count tests extended; 10 gtests.
- *Warnings / lessons*: the Python's fusion branch was dead (`track.bearing_deg()` on a
  property: TypeError swallowed), so the Python's RWR only ever showed ESM intercepts and
  scenario injections; THREAT_DB's SAM entries match no radar class, so no fused track
  reaches priority 1 and only an injected threat fires the auto-dispenser (kept; ICD README
  section 2). A manual flare request with an empty dispenser restarts the cooldown (kept).
  The Python's table was unbounded (about 50 live intercepts): the block holds 64 and counts
  refusals. The oracle's clock must start far from 0 and its patched `random.uniform` must
  answer the `dict.get` default draw (section 6). A 1 Hz TERM_STATUS needs a 50-frame window
  (again). The demo's worst measured frame is 19-22 ms at start-up (the Python terminals
  starting); the schedule estimate is 7332 us.
- *Files*: `ofp/partitions/defensive/{include/fmofp/defensive/defensive_systems.hpp,
  src/defensive_systems.cpp, src/main.cpp, tools/defensive_tool.cpp}`,
  `ofp/tests/defensive_systems_test.cpp`, `fmofp_plant/esm.py`, `fmofp_display/
  systems_feed.py` (`rwr_contact_dict`, `defensive_data`, `rwr_contacts`, the `DEF` status
  text), `fmofp_display/app.py`, `fmofp_demo/demo.py`, `icd/fmofp_icd.xml` + README +
  generated files, `verify.sh`, both CI files, `_support.py`, the tests.
- *Tests and numbers*: Python 196 OK (was 186), ctest 2/2 (249 gtests), cppcheck clean; load
  82 messages for 15 terminals, worst minor frame 7332 us (was 6908 for 14); headless demo
  30 s: 1500 frames, 0 overruns (a first run: 2), 15/15 answering; meter 21.5 / 29.5 = 73 %.

### 2026-11-08 - unit 15 sensor management (RT 10) - ICD v1.18 - by Kevin's agent
- *What*: `ofp/partitions/sensor` (`SensorManagement`: the six sensors' on/off states and
  SensorService's health rule; SensorDataFusion's contact table, 192 entries in insertion
  order, every radar, LIDAR, infrared and ESM detection merged into the first contact within
  5 degrees of bearing or appended, corroboration and FUSED, the missing kinematics filled,
  8 s expiry, the id counter; `fmofp_sensor_tool`). The sensors' scans moved to the plant
  (`fmofp_plant/sensors.py`, the `PLANT_SENSOR_SCAN` block: the two radars, the LIDAR and the
  two infrared sensors, a set every 10 frames in the managers' draw order) and `PLANT_ESM`
  steps every 10 frames (the fusion's 5 Hz; the defensive terminal takes the latest set per
  update). ICD v1.18: `SNS_STATUS` → `EICAS_SNS_STATUS` (RT 14 SA 3), `SNS_MODE_CMD`, `SNS_CMD`,
  `SNS_ESM` (a second relay of `PLANT_ESM`), `SNS_SCAN` (a block relay). The EICAS SENSORS rows
  (health; the fused tracks counted from the block it already hears), demo `SNS` line and two
  events (LIDAR off at 48 s, on at 58 s). Unit 18's CI result recorded in section 1.
- *How*: `test_sensor_oracle.py` runs the frozen `SensorService` and `SensorDataFusion` on fake
  managers beside the tool (`time` patched, `SensorContact` subclassed so new contacts take
  the fake clock, snapshots deep-copied); `test_sensor_e2e.py` (port base 53500) runs plant +
  sensor + the EICAS's bus half with sensors switched off and on under the real controller;
  `test_plant_sensors.py` checks the plant's scans against the managers' sensors draw for
  draw; feed, render, display e2e, demo and message-count tests extended; 9 gtests.
- *Warnings / lessons*: the Python's fusion owned its own always-on sensor managers beside the
  service's (deactivating a sensor, which nothing called, would not have stopped the fusion):
  one set of states in the port (ICD README section 2). LIDAR points carry `azimuth` and the
  fusion reads `angle`: no bearing, never merge, about a hundred live LIDAR contacts (kept).
  `to_dict()` hands out the live `corroborated_by` list (deep-copy oracle snapshots); a service
  reports a switched sensor at its next poll (compare after an update); an attribute named
  like a method (`PlantModel.sensors`) shadows it (section 6). The display e2e's poll timeout
  went from 20 to 40 ms after unit 18's CI red (one unanswered poll on the slow runner).
- *Files*: `ofp/partitions/sensor/{include/fmofp/sensor/sensor_management.hpp,
  src/sensor_management.cpp, src/main.cpp, tools/sensor_tool.cpp}`,
  `ofp/tests/sensor_management_test.cpp`, `fmofp_plant/sensors.py`, `fmofp_plant/plant.py`,
  `fmofp_display/systems_feed.py` (`sensor_data`, the `SNS` status text), `fmofp_display/app.py`,
  `fmofp_demo/demo.py`, `icd/fmofp_icd.xml` + README + generated files, `verify.sh`, both CI
  files, `_support.py`, the tests.
- *Tests and numbers*: Python 205 OK (was 196), ctest 2/2 (258 gtests), cppcheck clean;
  load 86 messages for 16 terminals, worst minor frame 7884 us (was 7332 for 15);
  headless demo 30 s: 1500 frames, 0 overruns, 16/16 answering; meter
  22.25 / 29.5 = 75 %.

### 2026-11-08 - protocol check; CI of unit 15 recorded - by Kevin's agent
- *What*: section 0.1 run on Kevin's machine: tree clean, `origin/port/cpp` = local `c4057ed`,
  no `wip/` branches, no pull requests, upstream/main still `4c25f52` (nothing to merge). Alee
  is in the collaborator list with write access (no pending invitation) and has not pushed.
  No code changed.
- *CI*: `c4057ed` run 42439181347 all ten jobs green (the claim `98bb051`, run 42436742888,
  green too), consistent with unit 18's `linux-gcc` red being the display e2e's timing on the
  slow runner; the 40 ms poll timeout stays.
- *Numbers*: meter unchanged, 22.25 / 29.5 = 75 %.

### 2026-11-08 - unit 16 power management (RT 8) - ICD v1.19 - by Kevin's agent
- *What*: `ofp/partitions/power` (`PowerManagement`: PowerManagementSystem's 1 Hz bookkeeping
  over the plant's reading: the balance as current on the 24 V main battery (charged by a
  surplus, discharged by a deficit), the APU battery charged at a quarter, the emergency
  battery's 8 A critical load while the emergency mode is on, 6 W per kW of consumption into
  the coolant loop with its fan controller, the cabin's HVAC; `Battery` and its four kinds,
  `ActiveDissipationUnit`, `CoolingSystem`, `HvacSystem`; `fmofp_power_tool`). The six random
  draws moved to the plant (`fmofp_plant/electrical.py`, `PLANT_ELECTRICAL` at 1 Hz, epoch
  1-255, the generator held where `PLANT_GEN_CMD` says). ICD v1.19: `PWR_STATUS` →
  `EICAS_PWR_STATUS` (RT 14 SA 4), `PWR_MODE_CMD`, `PWR_CMD` (fourteen commands),
  `PWR_GEN_CMD` → `PLANT_GEN_CMD`, `PLANT_ELECTRICAL` → `PWR_ELECTRICAL`; enums
  `thermal_status`, `power_command`. The EICAS's ELECTRICAL rows fill in (`system_readings()`
  through `set_system_readings`), a `PWR` status text and demo line, three demo events (the
  generator off at 52 s, back at 61 s, the emergency power on at 80 s).
- *How*: `test_power_oracle.py` runs the frozen `PowerManagementSystem` (its `random` answering
  the staged reading by range, its `DatabaseManager` a mock) beside the tool second for second
  to nine places (the same arithmetic in the same order), plus the manual controls and a quirk
  test; `test_power_e2e.py` (port base 54500) runs plant + power + the EICAS's bus half under
  the real controller with the generator held at zero and released, the emergency power on, a
  setpoint moved and an empty command rejected; `test_plant_electrical.py` checks the plant's
  draws against the Python's; feed, render, display e2e, demo and message tests extended;
  14 gtests.
- *Warnings / lessons*: `set_generator_output` was dead (the next second's draw overwrote it):
  departed, it holds the plant's generator (README section 2). The bus voltages are draws
  independent of the generator, so a generator at zero shows GEN FAIL but never MAIN BUS LO
  (backlog). The coolant settles near 40 C under the Python's 6 W/kW: WARNING and CRITICAL need
  the dissipation unit off. The oracle's `pms_data` cross-check must follow a `monitor()`
  (section 6); the e2e's hold lasts three readings, not two (section 6). The XML's `<revision>`
  elements stop at 1.8: versions since are in the README's table only.
- *Files*: `ofp/partitions/power/{include/fmofp/power/power_management.hpp,
  src/power_management.cpp, src/main.cpp, tools/power_tool.cpp}`,
  `ofp/tests/power_management_test.cpp`, `fmofp_plant/electrical.py`, `fmofp_plant/plant.py`,
  `fmofp_display/systems_feed.py` (`power_data`, `system_readings`, the `PWR` text),
  `fmofp_display/app.py`, `fmofp_demo/demo.py`, `icd/fmofp_icd.xml` + README + generated
  files, `ofp/README.md`, `verify.sh`, both CI files, `_support.py`, the tests.
- *Tests and numbers*: Python 217 OK (was 205), ctest 2/2 (272 gtests), cppcheck clean;
  load 90 messages for 17 terminals, worst minor frame 8128 us (was 7884 for 16); headless
  demo 30 s: 1500 frames, 0 overruns, 17/17 answering; meter 23 / 29.5 = 78 %.

### 2026-11-09 - first session on Alee's machine; CI of unit 16 recorded - by Alee's agent
- *What*: section 0.1 step 6 on Alee's Windows 10 machine. Setup of section 5: the
  requirements into python.org 3.14 (PyQt6 6.8.1, numpy 2.5, scipy 1.18, qasync, click),
  MSYS2 by winget with g++ 16.2, cmake 4.4.5, ninja 1.13.2, cppcheck 2.21, gtest and gcovr in
  UCRT64; remotes as section 5.1 (`upstream` push-disabled). No code changed.
- *How*: `PY_PYTHON=3.14 bash B20SS/verify.sh` from a clean `port/cpp` at `a63556e`.
- *Warnings / lessons*: the default `py` there is free-threaded 3.14t (PyQt6 cannot load);
  the first MSYS2 login shell exits after the core update (run pacman again); the regenerated
  ICD files differ only in line endings on a CRLF checkout (section 6). `gh` is not installed:
  CI read from the public Actions API.
- *CI*: `a63556e` (unit 16) run 42507980864 all ten jobs green; the claim `2dc221c` run
  42503903851 green; the working-file commit `76df0c3` run 42501800996 nine green, `linux-gcc`
  red (a documents-only commit, so the known display e2e timing on the slow runner; the next
  two runs green).
- *Tests and numbers*: verify OK (icd cpp py load): ctest 2/2, cppcheck clean, Python 217 OK
  in 51 s, load 90 messages for 17 terminals, worst minor frame 8128 us, the same numbers as
  Kevin's machine. Meter unchanged, 23 / 29.5 = 78 %.

### 2026-11-09 - protocol check; Alee's first runs recorded; the demo test runs ten seconds - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, the pull brought Alee's two commits (`3e2dc89` his
  machine's setup entry, `d5aa844` the claim of unit 17), this file re-read, upstream/main still `4c25f52`.
  Unit 17 is Alee's (claimed 2026-11-09): Kevin's next unit is 19 or 20. One test changed: the demo test runs
  ten seconds instead of eight.
- *Why*: Alee's claim run 42728027159 (a documents-only commit) was red on `linux-gcc` in `test_demo`: the
  dashboard's `COM 243.000` (the radio event at 7 s) appears from the t=8 s line, which the slow runner (17
  overruns in 400 frames, worst frame 28 ms) did not print before the 8 s run ended; ten seconds leave the
  line two chances. The Python 3.10 leg of the same run was red on Alee's flaky `test_weather_radar_live`.
- *CI*: Alee's `3e2dc89` run 42727864521 all ten jobs green; `d5aa844` run 42728027159 eight green, the two
  reds above. Unit 16's `a63556e` run 42507980864 all ten green (recorded by Alee).
- *Numbers*: meter unchanged, 23 / 29.5 = 78 %.

### 2026-11-10 - protocol check; CI of 65eacdc recorded; Alee's wip branch for unit 17 - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, `port/cpp` unchanged at `65eacdc` (local = origin),
  upstream/main still `4c25f52`, no pull requests. New on origin: `wip/unit17-avionics` (`95f6fca`, Alee,
  2026-11-09, on top of `d5aa844`, 34 files, +4192 lines) with no change to this file, so the branch's state
  is in its commit message; recorded here and in section 1. No code changed.
- *Alee's branch, in his words*: done and passing on his machine: ICD v1.20 (`AVN_STATUS` →
  `EICAS_AVN_STATUS` 14/6, `AVN_MODE_CMD`, `AVN_CMD`, `AVN_BUS_HEALTH` written by the bus controller once a
  second; five enums; 126 messages, 43 relays); the bus controller's `BusHealthReporter` and
  `set_receive_data`; `ofp/partitions/avionics` (LRU monitor with forced faults, built-in tests, FM fitness,
  software configuration) with `fmofp_avionics_tool`; C++ build clean, ctest 2/2, cppcheck clean; load 93
  messages for 18 terminals, worst frame 7944 us; `test_avionics_oracle.py` (15 tests) and
  `test_avionics_e2e.py` (2 tests; port base 55500, free) pass; feed, app, demo, `verify.sh`, both CI files
  and `_support.py` wired. Not done: `test_display_feeds/render/e2e` not extended for the avionics terminal
  (the display e2e still lists 17 terminals), the full Python suite and the headless demo not run since the
  wiring, the ICD README, `ofp/README.md` and this file's sections 1, 2, 6, 7, 8 not written.
- *Checked here*: `git merge-tree --write-tree port/cpp origin/wip/unit17-avionics` reports no conflict (his
  `test_demo.py` hunks and the ten-second change of `65eacdc` do not overlap). CI does not run on `wip/**`
  (the workflow triggers on `main` and `port/**`), so the branch has no run; its first run comes when it
  lands on `port/cpp`.
- *CI*: `65eacdc` run 42729856922 nine green, the Windows 3.13 Python leg red on Alee's flaky
  `test_weather_radar_live` only; both `cpp` jobs green, so the ten-second demo test held on the runner.
- *Numbers*: meter unchanged, 23 / 29.5 = 78 %.

### 2026-11-10 - unit 19 flight surfaces (RT 21) - ICD v1.21 - by Kevin's agent
- *What*: `ofp/partitions/surfaces` (`FlightSurfaces`: FlightSurfaceService's ten surfaces, each a `Surface`
  moved toward its command by at most its slew rate x 0.02 s a frame within its limits; the loop's sync from
  the sensed roll, pitch and angle of attack (aileron = clamp(-0.5 roll, +-25) with the left aileron at minus
  it, elevator = clamp(-0.8 pitch, +-30), the slats out above 8 degrees of AoA) and the manual controls
  set_flaps (the 0/5/15/30 detents, ties to the lower), set_speedbrake (0.6 deg per %, 0-60), set_rudder (+-30),
  set_trim (+-10, bookkeeping); `fmofp_surfaces_tool`). Nothing moved to the plant: the service invented
  nothing, it read the flight control computer's data dictionary, which is PLANT_SENSORS on the bus. ICD v1.21
  (v1.20 is Alee's unit 17 on its branch): `FSF_STATUS` (5 Hz), `FSF_MODE_CMD`, `FSF_SENSORS` (PLANT_SENSORS'
  fifth relay), `FSF_CMD`, `FSF_POSITIONS` (10 Hz, no consumer: the monitor and the dashboard read it); enums
  `surface_command`, `trim_axis`; the per-producer relay limit 4 -> 6 (`icd_tool.py MAX_RELAYS_PER_SOURCE`,
  `bc/schedule.hpp kMaxRelaysPerMessage`). Demo `FSF` line and four events (flaps 15 at 42 s, speedbrake 50 %
  at 47 s, flaps up at 68 s, speedbrake in at 69 s). No display reads the surfaces: no feed change.
- *How*: `test_surfaces_oracle.py` runs the frozen `FlightSurfaceService` (its flight control computer a stand-in
  answering the staged roll, pitch and AoA, its database a mock) beside the tool pass for pass to 12 places (the
  same arithmetic in the same order), with the controls and their clamps, plus a quirk test; `test_surfaces_e2e.py`
  (port base 52500) runs the plant with roll 20 / pitch 5 / AoA 10 held and the partition under the real
  controller with flaps, speedbrake, rudder and trim commanded; display e2e, demo and message tests extended;
  12 gtests.
- *Warnings / lessons*: the section 2.19 plan assumed the service followed the FCS's commanded deflections
  (`FCS_SURFACE_STATUS`); it follows the sensed attitude, and the FCC's surface commands move nothing, in the
  Python as on the bus (ICD README section 2; closing the loop is backlog). The sign convention cost one failed
  oracle run: a right roll (positive) gives the LEFT aileron the positive command. An oracle tool's `status` line
  must read live state when the oracle drives the loop's halves (`fill_outputs` runs in the frame, not in the
  halves). Demo events must be inserted in time order (a test checks; one failed run). PLANT_SENSORS had four
  relays, the limit: FSF_SENSORS is the fifth, so the limit is six now; a broadcast would save about 1 ms a frame
  (README section 12). Alee's `wip/unit17-avionics` touches the same wiring anchors (the counts, the RT lists,
  `verify.sh`, both CI files, the demo tables, the ICD tails): his rebase will conflict there; keep both
  additions and regenerate (131 messages, 44 relays, 19 terminals).
- *Files*: `ofp/partitions/surfaces/{include/fmofp/surfaces/flight_surfaces.hpp, src/flight_surfaces.cpp,
  src/main.cpp, tools/surfaces_tool.cpp}`, `ofp/tests/flight_surfaces_test.cpp`,
  `ofp/bc/include/fmofp/bc/schedule.hpp`, `icd/tools/icd_tool.py`, `icd/fmofp_icd.xml` + README + generated
  files, `fmofp_demo/demo.py`, `ofp/README.md`, `verify.sh`, both CI files, `_support.py`, the tests.
- *Tests and numbers*: Python 221 OK (was 217), ctest 2/2 (284 gtests, was 272), cppcheck clean; load 93
  messages for 18 terminals, worst minor frame 8348 us (was 8128 for 17); headless demo 30 s: 1500 frames,
  0 overruns, 18/18 answering; meter 23.5 / 29.5 = 80 %.

### 2026-11-10 - unit 20 small utilities (RT 4, 19, 20, 23) - ICD v1.22 - by Kevin's agent
- *What*: four partitions: `ofp/partitions/ecs` (`EcsControl`: ECSControl's 2 Hz monitor_ecs over a cabin
  reading: the three threshold checks that only logged, as flags; the oxygen generator's +0.1 % a pass to 23; the
  climate's copy of the temperature; the sub-components' manual controls), `ofp/partitions/hydraulics`
  (`HydraulicController`: monitor_pressure over hydrConfig.xml's thresholds, at-or-under where the Python
  compared a constant 2800 for equality; the backup switch on CRITICAL, for good, and by hand),
  `ofp/partitions/airframe` (`AirframeManager`: asmConfig.xml's three sensors reported unjudged, there being no
  limits in the config; the gear state from the FMS's gear command when it changes and from AFR_CMD),
  `ofp/partitions/fdm` (`FlightDataRecorder`: the FDR's three parameters (frame, altitude, airspeed) from
  BCAST_FMS_FLIGHT_DATA into a ring of 512 every 25 frames; the two cards and eject_storage); one shared stdin
  tool `fmofp_utilities_tool`. The readings moved to the plant (`fmofp_plant/utilities.py`: `PLANT_CABIN` 2 Hz,
  `PLANT_HYDRAULICS` and `PLANT_AIRFRAME` 1 Hz; slow walks, gauges following g and altitude, all holdable). ICD
  v1.22: 21 messages, 6 relays, 7 enums; `HYD_STATUS` -> `EICAS_HYD_STATUS` (14/6), `ECS_STATUS` ->
  `EICAS_ECS_STATUS` (14/7); RT 23 a listener of 31/25; `FMS_CONTROL_STATUS`'s second relay (`AFR_FMS_CONTROL`).
  The EICAS's SYS A/B rows (the primary and backup pressures; C stays unknown) and CAB TEMP / CAB ALT rows (the
  pressure altitude of the cabin pressure; OXY PSI stays unknown) fill through `set_system_readings`; the
  display's own g-load model of A/B is overridden right after each poll (`app.make_eicas` subclasses the
  display). Demo: a systems line (HYD / ECS / gear / FDR) and five events (backup hydraulics at 56 s, oxygen rate
  at 62 s, gear down at 72 s and up at 78 s through the FMS, the CVR card ejected at 83 s). The gate tests' stub
  terminals moved to RT 24 and 25.
- *How*: `test_utilities_oracle.py` runs the four frozen classes beside the tool (the ECS pass for pass with its
  logger captured for the three checks; the hydraulics config and backup; the gear state machine and sensor
  table; the recorder's tables and ejection) and four quirk tests; `test_utilities_e2e.py` (port base 56500)
  runs the plant (hydraulic pressure and cabin held), the four partitions, the FCS and the FMS under the real
  controller with the gear commanded through the FMS and by hand, the backup switched in, a card ejected twice,
  and reads the EICAS's bus half; `test_plant_utilities.py`; feed, render, display e2e, demo and message tests
  extended; 20 gtests.
- *Warnings / lessons*: the section 2.20 plan overstated the Python: no A/B/C hydraulics (one system and a
  backup), no limits in asmConfig.xml, the gear "deploy every tick" already gone from the frozen tree (a comment
  remains), the FDM's "other parameters" a comment. The EICAS's own g-load hydraulics model would have fought the
  terminal's readings at two timers: the window's factory subclasses the display and re-applies the readings
  after each poll (section 6). cppcheck's shadow rule hit twice (`command` and `backup_psi` as parameters). A
  double-word ICD field must be signed. The 1 Hz readings reach a terminal by frame 110 at the earliest
  (section 6). The real-time demo with 22 terminals: 0 overruns here; CI's runner is the open question
  (section 1).
- *Files*: `ofp/partitions/{ecs,hydraulics,airframe,fdm}/{include,src}`, `ofp/partitions/utilities_tool/`,
  `ofp/tests/{ecs_control,hydraulic_controller,airframe_manager,flight_data_recorder}_test.cpp`,
  `ofp/tests/{bus_controller,schedule}_test.cpp` (stub addresses), `fmofp_plant/utilities.py`,
  `fmofp_plant/plant.py`, `fmofp_display/systems_feed.py`, `fmofp_display/app.py`, `fmofp_demo/demo.py`,
  `icd/fmofp_icd.xml` + README + generated files, `ofp/README.md`, `verify.sh`, both CI files, `_support.py`,
  the tests.
- *CI*: unit 19's `337820b` run 42885140093 all ten jobs green; the claim `6b5e5d6` run 42887030618 green.
- *Tests and numbers*: Python 239 OK (was 221), ctest 2/2 (304 gtests, was 284), cppcheck clean; load 104
  messages for 22 terminals, worst minor frame 8492 us (was 8348 for 18); headless demo 30 s: 1500 frames,
  0 overruns, 22/22 answering; meter 24.5 / 29.5 = 83 %.

### 2026-11-10 - unit 17 avionics (RT 1) - ICD v1.20 - by Alee's agent
- *What*: `ofp/partitions/avionics` (`Avionics` around four ported classes: `LruMonitor`, LRUStatusMonitor's
  table of the catalogue's eleven LRUs, `_derive_health`, `resolve_lru_id`, the forced faults with their
  scenario-declared entries (four slots), `overall_health`, `get_faults`; `BuiltInTest`, the power-on self
  test, `PeriodicBIT.run_due` by its intervals and `InitiatedBIT.run_all` over bitsConfig.xml's tables;
  `FmFitness.check_thresholds` and `handle_redundancy`; `SoftwareConfig`, swcmConfig.xml's versions and data
  loads; `fmofp_avionics_tool`). The bus controller writes `AVN_BUS_HEALTH` for RT 1 once a second
  (`ofp/bc`: `BusHealthReporter` in `bus_health.{hpp,cpp}`, `BusController::set_receive_data`, three lines in
  `main.cpp`): nine masks of one bit per terminal from its poll statistics and each terminal's last
  `TERM_STATUS`. ICD v1.20 (inside v1.22's file): `AVN_STATUS` (18 words, 5 Hz) -> `EICAS_AVN_STATUS` (RT 14
  SA 8), `AVN_MODE_CMD`, `AVN_BUS_HEALTH` (19 words, 1 Hz, a receive message with no relay), `AVN_CMD` (16
  words, the key as characters); enums `lru_health`, `bit_status`, `fitness_status`, `fitness_component`,
  `avionics_command`. The EICAS's BITS rows are the power-on results (`SystemsFeed.bit_results()`, set by
  `EicasWindow.tick()`), an `AVN` status text and demo line, three demo events (a failure forced on the flight
  control computer at 24 s, cleared at 42 s, an initiated test at 57 s). `fmofp_bus/avionics.py`
  (`key_fields`, `key_text`).
- *How*: scoped 2026-11-09 (the five modules, four config files, every caller), designed with Alee, built on
  `wip/unit17-avionics` when the session ran out, rebased over units 19 and 20 on 2026-11-10 and finished.
  `test_avionics_oracle.py` (15 tests) runs the frozen `LRUstatus.py`, `builtInTesting.py`, `bitControl.py`,
  `fmStatus.py` and `swConfigure.py` beside the tool: every subsystem they reached into is a stand-in that
  answers what the bus view says of its terminal (accessors replaced on the unstarted monitor, the probe's five
  modules replaced in `sys.modules`, `time` and `random` patched in `builtInTesting`, the fitness logger
  captured). `test_avionics_e2e.py` (port base 55500) runs plant + FCS + avionics + the EICAS's bus half under
  the real controller with seven scripted commands, and a second run without the plant in which the FCS's
  DEGRADED reaches FCC-1, GCAS-1 and PERF-1. Feed, render, display e2e, demo and message tests extended; 14
  gtests for the partition and one for the controller's report.
- *What the Python was*: nearly all dead. `LRUStatusMonitor` was never started (only the scenario engine's
  `force_fault` touched it); nothing ran the built-in tests outside the file's `__main__`; the EICAS wrote
  "<id>: PASS" for each self test without reading a result; `check_thresholds` compares with `==` on fixed
  metrics and only logs; `PeriodicBIT` stores the earlier tests' results under the later test; the data load
  parser keeps the first component of each load; `update_bit_result` has no caller. All kept and in the oracle
  except two departures (ICD README section 2): the probe's random 1 % fault is gone, and the monitor and the
  power-on test do run.
- *Warnings / lessons*: the first bus-health report must wait for the first major frame, or the power-on test
  judges a bus nobody has answered on yet (found while planning the e2e, before any test showed it). The plant
  leaves `TERM_STATUS.healthy` at 0. RT 1 can no longer be a blank stub (three tests moved to RT 24). The
  rebase: Kevin's `EICAS_HYD_STATUS` had taken RT 14 SA 6, so `EICAS_AVN_STATUS` moved to SA 8; the ICD XML's
  conflict blocks interleaved both units' enums, so his file was taken whole and the additions re-applied by
  script (section 6). cppcheck: three locals named after accessors (`lru`, `view`, `bit`), two raw search
  loops, one struct without initializers. An inline heredoc in a Bash command hung on stdin once (section
  4.8 stands).
- *The demo on this machine*: `py -m fmofp_demo --headless --seconds 30`, 23/23 answering on every line, `AVN
  NOMINAL 0/11 faults` and `AVN FAULT 1/11 faults (1 forced)` after the 24 s event; **not** 0 overruns: 21,
  31, 32 and 36 in four runs of 1500 frames (worst frame 39-62 ms), spread about one a second. Measured against
  it: the same demo without the avionics partition and its events (Kevin's 22 terminals, his events) overran
  9, 24 and 18 times on this machine (worst 28-36 ms); with `--no-events` both are 0 (worst 14 and 16 ms). So
  this machine does not hold the real-time demo once the radars are on, with or without unit 17, and unit 17's
  share (one more process, three scheduled messages, five more transactions a second into the EICAS's Python
  terminal) adds to it. The demo test does not assert overruns. Not resolved here: Kevin's machine, where 22
  terminals ran with 0, is the reference; if 23 overrun there too, `AVN_STATUS` at 1 Hz instead of 5 is the
  first thing to try (its content changes once a second).
- *Files*: `ofp/partitions/avionics/{include/fmofp/avionics/avionics.hpp, src/avionics.cpp, src/main.cpp,
  tools/avionics_tool.cpp}`, `ofp/bc/{include/fmofp/bc/bus_health.hpp, include/fmofp/bc/bus_controller.hpp,
  src/bus_health.cpp, src/bus_controller.cpp, src/main.cpp, CMakeLists.txt}`, `ofp/partitions/CMakeLists.txt`,
  `ofp/tests/{avionics_test.cpp, bus_controller_test.cpp, schedule_test.cpp, icd_messages_test.cpp,
  CMakeLists.txt}`, `fmofp_bus/avionics.py`, `fmofp_display/systems_feed.py` (`avionics_data`, `bit_results`,
  the `AVN` text), `fmofp_display/app.py`, `fmofp_demo/demo.py`, `icd/fmofp_icd.xml` + README + generated
  files, `ofp/README.md`, `verify.sh`, both CI files, `_support.py`, the tests (`test_avionics_oracle.py`,
  `test_avionics_e2e.py`, `test_bus_integration.py`, `test_display_feeds.py`, `test_display_render.py`,
  `test_display_e2e.py`, `test_demo.py`, `test_messages.py`).
- *CI*: `888eafe` (unit 20) run 42900090742 green, read from the public Actions API.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 261 OK (was 239), ctest 2/2 (319 gtests),
  cppcheck clean; load 107 messages for 23 terminals, worst minor frame 8612 us (was 8492 for 22); meter
  25.5 / 29.5 = 86 %.

### 2026-11-10 - check after unit 17 landed; the 23-terminal demo measured on Kevin's machine - by Kevin's agent
- *What*: section 0.1 on Kevin's machine after Alee's push: the pull brought `6497634` (unit 17, rebased onto
  `888eafe`, one commit, as the protocol asks; the `wip/unit17-avionics` branch is gone on GitHub, the stale
  remote-tracking ref here pruned with `git fetch --prune`), this file re-read, upstream/main still `4c25f52`.
  No code changed.
- *Checked here*: `bash B20SS/verify.sh` on `6497634`: OK (icd cpp py load), Python 261 OK in 50 s, ctest 2/2
  (319 gtests), cppcheck clean, load 107 messages for 23 terminals, worst minor frame 8612 us, the same numbers
  as Alee's. The headless demo, 30 s, 23 terminals: with the scripted events 1500 frames, 2 overruns, worst
  frame 24.5 ms, 23/23 answering; with `--no-events` 0 overruns, worst 13.6 ms. The reference machine held 22
  terminals at 0 overruns the same day: the margin is gone, as Alee suspected, though far from his 21-36.
  Unit 28 adds no terminal (the scenario engine and the CLI are clients of the controller); the timing work
  goes to unit 30 (section 2.30).
- *CI*: `6497634` run 42925246480 all ten jobs green; `888eafe` (unit 20) run 42900090742 green (recorded by
  Alee).
- *Numbers*: meter unchanged, 25.5 / 29.5 = 86 %.

### 2026-11-10 - unit 28 scenario engine + debug CLI on the bus - ICD v1.23 - by Kevin's agent
- *What*: the bus controller's **command port** (`ofp/bc/command_port.{hpp,cpp}`: a UDP port at `port_base + 34`
  drained once a frame, at most 16 datagrams, the aperiodic queue's depth; a frame of type 4 carries the command
  word the client wants sent, a receive to RT 1-30 SA 1-30 with the data count, and the data words; the controller
  queues the transaction (`queue_receive`) and answers a type-5 frame with the command word, a status code and its
  frame count; `--no-command-port` leaves it closed; frame types 4 and 5 in both transports). `fmofp_bus/
  command_port.py` (`CommandClient`: `send(message, rt=None)` numbers `cmd_seq` from 201 per destination,
  `send_words`, `send_command_word`; `Acknowledgement`) and `fmofp_bus/bus_view.py` (`BusView`: a monitor thread with
  the frame count from the syncs, the latest decoded message of every kind, each terminal's TERM_STATUS and last
  answer; the terminal names). **The scenario engine** `fmofp_scenario/` (`scenario.py`: the XML parsed as
  `scenarioEngine._parse` did and sorted by time; `engine.py`: `Translator` turns each event into the ICD command its
  injector amounted to, `ScenarioEngine` fires by bus frame at a speed factor, `run(view)` until complete or the bus
  stalls; `__main__.py`: `py -m fmofp_scenario FILE --speed S`, one line per event with the acknowledgement). **The
  debug CLI** `fmofp_cli/` (`cli.py`: `DebugCli` with `frame`, `terminals`, `status`, `msgs`, `msg`, `send ID
  field=value` (fields typed from the dataclass defaults, enums by name or number, `rt=N` for TERM_CMD), `scenario
  load|events|start|stop|status`; `__main__.py`: the prompt and `-c`). ICD v1.23: the plant's `PLANT_INJECT_CONTACT`
  (27/21: an aircraft into the traffic, `TrafficWorld.inject`: the same id moves it, a thirteenth replaces the
  farthest generated) and `PLANT_INJECT_WEATHER` (27/22: a storm cell into the sky at the bearing and range of the
  offset, placed in its lifecycle at the reflectivity asked, `WeatherWorld.inject` with a generator of its own so a
  seeded sky is not moved); enum `weather_category`; the plant's `take_injections()` and `injections` counter.
- *How*: `test_scenario_oracle.py` holds the parser beside the frozen `ScenarioEngine` (both files, and a quirk XML
  through both `_parse`s), checks every translation of both scenarios and the injectors' defaults, and the engine's
  frame clock with a fake client and views; `test_scenario_e2e.py` (port base 58500) runs plant + mission + defensive
  + avionics + the EICAS's and TSD's bus halves under the real controller, the training scenario at speed 100 (its
  510 s in 255 frames) and the failure scenario at speed 50, fresh partitions per scenario, and reads MSN_STATUS (3
  waypoints, COMPLETE), DEF_STATUS (the contact, the salvo), AVN_STATUS (4 forced faults, 14 LRUs) and the plant's
  injections; `test_command_port.py` (57500: a Python RT 24 under the real controller: queued, acknowledged,
  refused, malformed, `--no-command-port`; the client alone); `test_cli.py` (the parsing and output on a fake bus;
  59500: the CLI against the controller and the plant with a three-event scenario); `test_plant_injections.py`; one
  gtest (`TheCommandPortQueuesWhatAClientSendsAndAnswers`). ICD README: the v1.23 paragraph, five section 2 rows,
  the section 7 command-port paragraph, the v1.23 table, section 12, the revision row; `ofp/README.md`: the port and
  the two commands.
- *What the Python was*: the engine fired into live objects on a wall-clock thread polling every 100 ms: a radar's
  `current_targets` table (past the radar's detection), the display bridge (past the weather radar), the RWR's
  table, the mission service, the LRU monitor's `force_fault`. The parser's quirks are kept (`"1e3"` and `"false"`
  stay text, so `bool("false")` is stealth). The CLI's `test` suites are the port's tests; `test_1553b` is the bus.
- *Warnings / lessons*: a `Thread` subclass attribute named `_stop` breaks `join()` (section 6; one failed run). A
  partition kept alive while the controller restarts its frame count at 0 freezes its frame-based cooldown (the
  defensive terminal's `frame < last_dispense_`): the e2e restarts the partitions per scenario (section 6; one
  failed run). The controller polls a plant message for its relay even without the consumer present (the CLI shows
  every plant message with RT 27 alone). The plant's TERM_STATUS is zeros (it fills none; README section 12). The
  ICD's `<enums>` tail is Alee's `avionics_command` now (anchor patch scripts on `</enums>`; one failed patch). The
  scenario's units were never defined (its table had no reader): x/y are taken as km east/north, vx/vy/vz as m/s
  (README section 2). An injected cell drifts with the wind from the frame it lands in (a test tolerance). The
  demo did not change: run `py -m fmofp_scenario` beside `py -m fmofp_demo`.
- *Files*: `ofp/bc/{include/fmofp/bc/command_port.hpp, src/command_port.cpp, src/main.cpp, CMakeLists.txt}`,
  `ofp/bus/{include/fmofp/bus/transport.hpp, src/transport.cpp}`, `ofp/tests/{bus_controller,icd_messages}_test.cpp`,
  `fmofp_bus/{command_port.py, bus_view.py, transport.py, rt_process.py}`, `fmofp_scenario/{__init__,scenario,engine,
  __main__}.py`, `fmofp_cli/{__init__,cli,__main__}.py`, `fmofp_plant/{plant.py, traffic.py, weather.py}`,
  `icd/fmofp_icd.xml` + README + generated files, `ofp/README.md`, the tests (`test_command_port.py`,
  `test_plant_injections.py`, `test_scenario_oracle.py`, `test_scenario_e2e.py`, `test_cli.py`, `test_messages.py`).
- *Tests and numbers*: Python 291 OK (was 261), ctest 2/2 (320 gtests, was 319), cppcheck clean; load
  unchanged (107 messages for 23 terminals, worst minor frame 8612 us: the injections are aperiodic); headless demo
  30 s with the command port open: 1500 frames, 3 overruns (worst frame 26.3 ms) on the idle machine and 13 in a run started right after the gate (worst 24.7 ms), 23/23 answering in both, the command port idle (received=0); meter 27 / 29.5 = 92 %.

### 2026-11-10 - unit 28 pushed; CI of 821a857 and eb2cb92 recorded - by Kevin's agent
- *What*: unit 28 landed as `c78d4af` (the entry above) and was pushed; its CI run 42941262908 landed all ten jobs
  green (recorded at the end of the same session). `821a857` (the check after unit 17 landed) run 42931018335 all
  ten jobs green; `eb2cb92` (the claim of unit 28, a documents-only commit) run 42931963850 nine green, the Linux
  Python 3.14 leg red on Alee's flaky `test_weather_radar_live` only ("a mode set against policy is applied first"),
  both `cpp` jobs green. No code changed.
- *Numbers*: meter 27 / 29.5 = 92 %.

### 2026-11-11 - unit 30 hardening, part 1: the real-time demo's overruns - by Alee's agent
- *What*: the unit's first job (section 2.30). (1) `fmofp_bc` measures where its frames' time goes
  (`TerminalStats`: `worst_response_ns`, `total_response_ns`, `overruns_slowest`; `BcStats`:
  `overruns_late_start`, `worst_wake_late_ns`), printed with `--report` when it stops. (2) The block CRC in
  `fmofp_bus/block.py` is `binascii.crc_hqx` (the bit-by-bit loop stays in `test_block.py` as the reference).
  (3) Optimised presets `windows-ucrt64-release` and `linux-gcc-release` (RelWithDebInfo, `-O2 -g`); the demo's
  `default_build_dir()` prefers `build/<preset>-release/` once its controller exists; CI builds and unit-tests
  `linux-gcc-release` (both CI files). (4) `_support.free_port_base(N)` for every test's `PORT_BASE` (23 test
  modules; `test_support.py`).
- *How it went*: the first candidate, `AVN_STATUS` at 1 Hz, was tried alone and measured: 46, 54, 55 overruns
  against 39, 26, 42 the same hour: reverted. The timing report then showed the MFD terminal (RT 13) as the slowest
  answer in 13 of 30 overrun frames, worst answer 19 ms, with every C++ partition at 0.1 ms on average; timing the
  terminal's work on a SAR image in a scratch script gave CRC 10.7 ms, decode 6.0 ms, pickle 2.4 ms. After the CRC
  fix the MFD was blamed for none, and the radar computer (RT 9) for most of what was left (worst answer 6-28 ms
  at `-O0`); the optimised build brings that to 4-6 ms.
- *Numbers, Alee's machine, 30 s headless with events, 1500 frames, 23/23 answering*: before, 39, 26, 42 (30 with
  the report on); CRC fix, debug build: 18, 16, 7, then 7, 1, 7, 0, 6, 4, 9; CRC fix, optimised build: 1, 5, 91, 6,
  1, 0, 0. The 91 had `overruns_late_start=69`, `worst_wake_late_us=49440` and worst answers of 39-49 ms from the
  FCS, the radar and the plant alike: the machine stalled (it runs a browser and OneDrive beside the bus, 24-49 %
  CPU when "idle"). With a game running nothing can be measured: 262-326 overruns before any change, and 165-216
  on the finished code when the game was started again before the last four runs (50-69 late starts each), so the
  finished code's own numbers are the seven runs above, taken before the timing lines went behind `--report` (a
  change to what is printed at exit, not to the frame).
- *Warnings / lessons*: the timing lines first printed unconditionally and hung `test_display_e2e`: the test
  reads the controller's output after it exits, the 23 extra lines overflowed Windows' 4 KB pipe, the controller
  blocked in `printf` and the test waited for it for forty minutes, leaving 30 processes that had to be stopped by
  hand (section 6; they print with `--report` only now). The same day Windows had reserved UDP 55967-56066, on
  `test_nav_e2e`'s 56000: "plant port in use?" with nothing on the port, on both builds; hence `free_port_base`
  (the test runs at 55900 here today). The optimised build compiled under `-Werror` without a change, and the
  whole Python suite passes against it: no oracle moved.
- *Not done* (section 2.30): the SAR image's decode and pickle still run in the display terminal's helper process
  (8 ms every 3 s); the plant's worst answers are 4-21 ms; `PLANT_SENSORS` is still five relays. Kevin's machine has
  not flown the optimised build.
- *Files*: `ofp/bc/{include/fmofp/bc/bus_controller.hpp, src/bus_controller.cpp, src/main.cpp}`,
  `ofp/CMakePresets.json`, `ofp/tests/bus_controller_test.cpp`, `ofp/README.md`, `fmofp_bus/block.py`,
  `fmofp_demo/demo.py`, `fmofp_bus/tests/{_support.py, test_support.py, test_block.py, test_demo.py}` and the 23
  test modules' `PORT_BASE` lines, both CI files, this file.
- *CI*: to be recorded (the first run of `linux-gcc-release`, on the runner's GCC, which is older than 16.2: if it
  warns where this one does not, fix the code, not the flags).
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on the debug build and `cpp py load` on the optimised one:
  Python 298 OK (was 291: `test_support.py` 5, one in `test_block.py`, one in `test_demo.py`), ctest 2/2
  on both (320 gtests), cppcheck clean, load unchanged (107 messages for 23 terminals, 8612 us). Meter unchanged,
  27 / 29.5 = 92 % (unit 30 is in progress).

### 2026-11-11 - check after unit 30 part 1 landed; the optimised build flown on Kevin's machine - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, the pull brought Alee's `f4ee9e3` (the claim of unit 30) and
  `fb32655` (part 1: 37 files), this file re-read in full, upstream/main still `4c25f52`, no `wip/` branch, no pull
  request. Unit 30 is Alee's (claimed 2026-11-11, landing in parts) and unit 29 is last by design (section 2.29):
  nothing to claim on this side today. No code changed.
- *Checked here*: `bash B20SS/verify.sh` on `fb32655` (the debug build): OK (icd cpp py load): ctest 2/2 (320 gtests), cppcheck clean, Python 298 OK in 63 s, load 107 messages for 23 terminals, worst minor frame 8612 us, the same numbers as Alee's. The optimised build, which
  this machine had not flown: `cmake --preset windows-ucrt64-release && cmake --build --preset
  windows-ucrt64-release` from `B20SS/ofp/`, then `PRESET=windows-ucrt64-release bash B20SS/verify.sh cpp py load`:
  OK (cpp py load): the preset configured and built under -Werror without a change, ctest 2/2 (320 gtests), cppcheck clean, the whole Python suite 298 OK in 62 s against the optimised binaries, load unchanged. The headless demo, 30 s, 23 terminals, the scripted events on, now flying the optimised build
  (the launcher found `build/windows-ucrt64-release/`): three runs, 1500 frames each, 0 overruns in all three, worst frame 11.5, 9.5 and 9.7 ms (24-26 ms on the debug build the day before), 23/23 answering, 19 scripted commands sent. The controller's timing lines
  (`logs/demo/bc.log`): overruns_late_start=0, worst_wake_late_us 1139-1698; every terminal overruns_slowest=0; the C++ partitions answer in 54-84 us on average with worst answers of 0.3-1.4 ms (the radar computer 62 us, worst 1.4 ms), the plant in 108 us (worst 1.4 ms), the display terminals in 108-450 us (the MFD 108 us, worst 1.3 ms; the TSD and the SMS the slowest at 345-450 us): the machine that gave 2-3 overruns a day earlier gives none. Before part 1 this machine gave 2-3 overruns in 1500 frames (13 in a run
  right after the gate).
- *CI*: `fb32655` run 43106860923 all eleven jobs green, the first `linux-gcc-release` job among them (1m48s: the
  runner's older GCC warned nowhere, so nothing to fix); `f4ee9e3` (the claim, a documents-only commit) run
  43045647662 red on `linux-gcc` only, in its "Install toolchain" step after 40 min 56 s (an apt hang on the runner,
  before any step of ours ran), its Lint job green.
- *Numbers*: meter unchanged, 27 / 29.5 = 92 % (unit 30 in progress).

### 2026-11-11 - unit 30 hardening, part 2: logs, the timing test, coverage floors, the architecture page - by Alee's agent
- *What*: (1) `fmofp_display.app.quiet_fmofp_logging()`, called by the display programs' `main` unless `--verbose`:
  the frozen display code's INFO and DEBUG lines are dropped in those processes (the MFD's radar data coordinator
  logged every item it drew). (2) `fmofp_bus/tests/test_timing.py` (port base 64500): the sixteen partitions and
  the plant under the real controller, free running, with the demo's events of its first sixteen seconds (all five
  radars on, the mission, the radio); from the controller's `--report` it holds each partition's mean answer under
  4000 us and the schedule's estimate under 9500 us of the 10000, and checks every terminal answered every poll.
  (3) The `coverage` target: gcovr over the bus, the OSAL, the controller and every partition's logic (the mains,
  the stdin tools, the stub and the generated code left out), then `ofp/cmake/coverage_check.py` holds each module
  to `OFP_COVERAGE_FLOOR` (80 %) of its lines, `OFP_COVERAGE_FLOORS` for a module with a stated reason; a `coverage`
  test preset; CI runs it (both CI files). The target's filter list had stopped at the engine: eleven partitions
  were not in the report. (4) Unit tests where the floor found none: `rt_process_test.cpp` (the shared socket loop:
  a bad address, junk bytes, a frame of the wrong kind, a command for another terminal), and the mode command, the
  self test and the way back from DEGRADED of the flight data recorder, the hydraulics and the sensor terminal
  (with an ESM set of five, which no unit test had fed). (5) `ofp/docs/ARCHITECTURE.md`, the intern's first page.
- *Numbers*: the MFD's log for a thirty-second demo 520 KB -> 6 KB (54 warnings kept), the radar display's 71 KB ->
  26 KB. Timing test, mean answer in us, debug / optimised build: radar 161 / 79, FCS 129 / 63, recorder 609 / 75,
  the others 75-208 / 50-187; plant 168 / 124; the run takes 4-7 s. Coverage: 92.6 % of lines before the new tests
  with `partitions/fdm` at 77.1 % and `partitions/common` at 73.3 %; after, 93.8 % (7936 of 8461 lines, 79 % of
  branches), the lowest modules `partitions/ecs` 86.8 %, `partitions/common` 89.1 %, `osal` 89.2 %; sensor 81.0 ->
  97.3 %, hydraulics 82.2 -> 96.3 %, recorder 100 %.
- *Warnings / lessons*: cppcheck's MISRA addon cannot read C++ (section 6): the lint was not done, clang-tidy is
  not installed here and is a few hundred MB with clang; left for a human's yes. gcovr needed
  `--gcov-ignore-parse-errors` for GCC bug 68080. The ticket format was not written: nothing in the repository
  says what a ticket carries (the SSTR tickets are not in it), and inventing one is the humans' call. The debugging
  guide was not written: gdb is not installed here and a guide of untested commands is worse than none.
- *CI*: part 1's and the claim's runs are recorded in Kevin's entry above. One addition to it: the claim's run
  43045647662 was red on every Linux job, the six Python legs' "Install system dependencies" as well as the two
  `cpp` jobs' "Install toolchain" (the public Actions API lists them): the runner's apt, not the commit. This
  part's run is to be recorded (the first `coverage` job on the runner's gcov: if a module reads under 80 % there
  and not here, the count differs by GCC version; the lowest module here has seven points of margin).
- *Files*: `fmofp_display/app.py`, `fmofp_bus/tests/{test_timing.py, test_display_render.py}`,
  `ofp/CMakeLists.txt`, `ofp/CMakePresets.json`, `ofp/cmake/coverage_check.py`, `ofp/tests/{rt_process_test.cpp,
  flight_data_recorder_test.cpp, hydraulic_controller_test.cpp, sensor_management_test.cpp, CMakeLists.txt}`,
  `ofp/docs/ARCHITECTURE.md`, `ofp/README.md`, both CI files, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on the debug build and `cpp py load` on the optimised one:
  Python 303 OK (was 298: `test_timing.py` 4, one in `test_display_render.py`), ctest 2/2 on both (325
  gtests, was 320), cppcheck clean, load unchanged (107 messages for 23 terminals, 8612 us); `cmake --build
  --preset coverage` OK. Meter unchanged, 27 / 29.5 = 92 % (unit 30 is in progress).

### 2026-11-11 - unit 30 hardening, part 3: the MISRA-subset lint and the debugging guide - by Alee's agent
- *What*: (1) The lint: `ofp/.clang-tidy` (no recursion; no malloc or owning raw pointers; no union access,
  reinterpret, const or C-style casts; narrowing conversions; uninitialised variables and members; no goto; signed
  bitwise; switch paths; explicit constructors; braces; unchecked C results; float loop counters; and `bugprone-*`
  less `branch-clone`, `easily-swappable-parameters` and `exception-escape`, each with its reason in the file),
  every finding an error; `ofp/osal/.clang-tidy` lets the operating system layer make the sockets API's
  `sockaddr*` casts; `ofp/cmake/lint.py` takes the flight sources from the compile database (bus, osal, bc, each
  partition's `src/`, less `main.cpp`, the stdin tools and the stub) and runs clang-tidy over them in parallel;
  the `lint` target; a `Lint (clang-tidy)` step on CI's `linux-gcc` leg and in the Bitbucket file. (2) What it
  found, fixed in the code: `kMinorFramePeriodNs` multiplied as `int` before widening (`schedule.hpp`); the socket
  timeouts' 64-to-32-bit narrowing (`udp_win32.cpp`, `udp_posix.cpp`); characters promoted with their sign into
  bus words and words shifted as `int` (`mission_computer.cpp`); a `size_t` narrowed into a 16-bit count
  (`sar_radar.cpp`); the C macro `INFINITY` (`weather_products.cpp`, now `std::numeric_limits`). No value changed:
  the oracle tests pass on both builds. (3) `ofp/docs/DEBUGGING.md`: a unit test under gdb (break, step, print,
  watch), the stdin tool with a command file, a partition on the bus with `fmofp_bc` polling it (conditional
  breakpoints on the frame, what a stopped terminal does to the bus), and a table of what goes wrong. (4)
  `test_scenario_e2e`'s acknowledgement tolerance, 5 frames to 25.
- *How*: Alee said yes to installing clang-tidy (23.1.5, with clang) and gdb (18.1) in MSYS2. cppcheck's MISRA
  addon had been tried in part 2 and cannot read C++. The check list started from the rules of `ofp/CLAUDE.md`
  and lost only checks whose findings were all the same non-defect. Every command of the guide was run with the
  comms partition, the power tool and the unit tests, and the output in it is what gdb printed.
- *Warnings / lessons*: the lint has run only on this machine's clang-tidy 23; CI installs Ubuntu's (older): its
  first run is the test of the check list there, and of the two Linux-only files (`clock_posix.cpp`,
  `udp_posix.cpp`), read by eye here. The lint is not in `verify.sh`: Kevin's machine has no clang-tidy, and the
  gate must stay runnable on both. The scenario test failed two runs in three against the optimised build before
  its tolerance changed (section 6): it had passed there the day before, so "green once" on a free-running test
  is not "green". Under gdb the first live run ended at once with an odd exit code (the port was held by an
  earlier experiment) and the second waited for ever (the controller refused `--timeout-ms 2000`): both are in
  the guide's table. The stuck gdb and partition were stopped by hand.
- *CI*: `cbc1fc1` (part 2) run 43114870513 all green, the first `coverage` job included (the runner's gcov
  agreed with the floors); `34479ad` (Kevin's check) run 43114263529 all green. This part's run is to be
  recorded.
- *Files*: `ofp/.clang-tidy`, `ofp/osal/.clang-tidy`, `ofp/cmake/lint.py`, `ofp/CMakeLists.txt`,
  `ofp/bc/include/fmofp/bc/schedule.hpp`, `ofp/osal/src/{udp_win32,udp_posix}.cpp`,
  `ofp/partitions/mission/src/mission_computer.cpp`, `ofp/partitions/radar/src/{sar_radar,weather_products}.cpp`,
  `ofp/docs/DEBUGGING.md`, `ofp/README.md`, `fmofp_bus/tests/test_scenario_e2e.py`, both CI files, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on the debug build; on the optimised one `cpp` and `load`
  OK and the Python suite 303 OK three runs in a row after the tolerance change; ctest 2/2 on both (325 gtests),
  cppcheck clean, `lint: OK (41 flight sources, no finding)` in about 20 s. Meter unchanged, 27 / 29.5 = 92 %
  (unit 30 is in progress: the ticket format is left).

### 2026-11-12 - unit 30 hardening, part 4: a draft of the ticket format; CI of part 3 - by Alee's agent
- *What*: section 0.1 first: tree clean, nothing new on `origin` since `66be6ef`, upstream/main still `4c25f52`,
  no `wip/` branch. Then, at Alee's "Draft a format": `ofp/docs/TICKETS.md`, marked DRAFT (section 2.30 says
  what is in it), and a line for it in `ofp/README.md`. No code changed.
- *How*: the format is built on what the port already keeps: the ICD README's section 2 rows are the defect
  tickets, its section 12 the feature tickets. The written-out ticket (the fitness check's equality, unit 17)
  was run through `fmofp_avionics_tool` before it was written (`fitness 99 99` is OK, `90 10` CRITICAL, `80 10`
  WARNING, `81 10` OK).
- *Warnings / lessons*: running the example found what memory had wrong: the terminal's placeholder readings
  are processor 75 and memory 80 against a memory warning threshold of 75, so fixing the comparison turns all
  three components to WARNING on the bus for good; the ticket says so. A ticket's "what happens now" must be
  pasted output. Nothing in the format is decided: the six questions at its end are the humans'.
- *CI*: `66be6ef` (part 3) run 43121089010 all twelve jobs green, the first `Lint (clang-tidy)` step among them:
  Ubuntu's older clang-tidy knew every check and found nothing, the two Linux-only OSAL files included.
- *Files*: `ofp/docs/TICKETS.md`, `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 27 / 29.5 = 92 % (unit 30 in
  progress until the draft is settled).

### 2026-11-12 - tickets are tracker issues; the issue template - by Alee's agent
- *What*: Alee answered the draft's first question: tickets are issues on the tracker (section 8).
  `.github/ISSUE_TEMPLATE/intern-ticket.md` lays out the format's fields (label `intern-ticket`);
  `ofp/docs/TICKETS.md` says so in its section 2 and marks question 1 answered. No code changed.
- *Warnings*: the fork has issues switched off (`has_issues: false` from the public API; GitHub's default for a
  fork), so the template shows nowhere until Kevin turns them on (Settings > General > Features > Issues) or
  the humans pick another tracker. The agent did not and may not change repository settings. The template has
  not been seen rendered for the same reason. The `intern-ticket` label must be created on the tracker once.
- *CI*: `a3f01c4` (the draft) run 43325183135 was in progress when this was written.
- *Files*: `.github/ISSUE_TEMPLATE/intern-ticket.md`, `ofp/docs/TICKETS.md`, this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 27 / 29.5 = 92 %.

### 2026-11-12 - the tracker is the fork's GitHub - by Alee's agent
- *What*: Alee chose the fork's GitHub issues as the tracker (section 8); `ofp/docs/TICKETS.md` and section 1
  say so, with Kevin's one step (switch issues on, create the label). No code changed.
- *CI*: `a3f01c4` run 43325183135 and `a81228e` run 43325725130 (both documents only) were still in progress
  when this was written: to be recorded.
- *Files*: `ofp/docs/TICKETS.md`, this file.
- *Tests and numbers*: `verify.sh icd` OK. Meter unchanged, 27 / 29.5 = 92 %.

### 2026-11-12 - back to finishing the port: unit 29 scoped, not started - by Alee's agent
- *What*: Alee: finish the project before the questions of how interns submit work. The ticket draft's five
  open questions are parked (section 8). Unit 29 scoped by reading the imports (section 2.29): no file deleted,
  no unit claimed, no code changed.
- *How*: two scratch scripts walk every `import` with `ast` from the port's six packages into `B20SS/FMOFP`,
  transitively, and report where the kept modules reach into the three packages to be deleted, at module top
  level and inside functions.
- *Warnings / lessons*: the 2.29 plan ("delete what the bus replaced") assumed the frozen modules the oracles
  import stand alone. They do not: the radars import the 1553 library and the display bridge at the top of the
  file, so `import weather_radar` runs `RT_socket`, `message_schemas` and `MessageRoutingService`. Unit 29 is
  either an edit of 22 frozen modules or a partial deletion, and needs the humans' choice before a claim. The
  count is static: it does not see `importlib` or string imports (the oracle tests are the real check).
- *CI*: `6cd419c` run 43326244745 and `a81228e` run 43325725130 all green. `a3f01c4` (the draft, documents only)
  run 43325183135 red on the Linux Python 3.10 leg's "Run full test suite" (Alee's suite; which test was not
  read: the commit touched no code and the next two runs of the same tree are green), the `cpp` jobs green.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 27 / 29.5 = 92 %.

### 2026-11-12 - unit 29 retire the old Python messaging stack - by Alee's agent
- *What*: deleted `FMOFP/local_messaging/`, `FMOFP/MIL_STD_1553B/`, `Interfaces/userInterface/messaging/`
  (176 modules), and with them everything not needed by the port that imported them, to a fixpoint (68 more):
  `Interfaces/predefinedMessages/`, `core/system_manager.py`, `initializer.py`, `baseStartUp.py`,
  `systemsStartUp.py`, `SystemStart.py`, the old `Main.py`, `Utils/debug/` (the old CLI),
  `Utils/message_loop_prevention/`, `Utils/partitions/`, `universal_message_extractor`,
  `message_format_adapter`, the radar handlers and `radar_message_extractor`, the display manager and the
  display-side radar data handler and event manager, and 27 legacy suites. Also deleted, kept by the port only
  because logic modules imported them: `radarMessenger`, the radar, FMS and FCS completion handlers,
  `data_response_sender`, `fmsMessenger`, `fms_messaging/address_utils`, `fms_message_processor`. 263 files,
  about 99,000 lines. **Moved, not deleted** (pure data the kept code reads): `message_schemas.py` to
  `B20SS/icd/legacy/` (`icd_tool.py`'s `LEGACY_SCHEMAS`), `radar_display_modes.py` and
  `radar_mode_converter.py` to `Interfaces/userInterface/displays/radar/`, `display_message_types.py` to
  `Interfaces/userInterface/displays/`.
- *The cut in the kept modules* (the frozen Python's one sanctioned edit): the five radars lost
  `receive_message*`, every `_handle_*` and `_send_*`, `_extract_mode_value_from_data`, the completion notice
  in `set_mode` (its `send_completion` and `request_id` parameters stay, unused) and, in the weather radar,
  the four pushes into the display bridge (a debug line says what was computed); `radarControl` no longer
  starts a messenger (`radar_messenger` is None; the radars only store it); `flight_control_system` and
  `flightManagementSystem` lost their message entry points and the completion handler (`set_messenger` and
  `send_orientation_data` stay, duck-typed); the event bus lost its 1553-message branches; `fuelControl` its
  `ScheduleMessage`, `send_fuel_status` and `receive_message`; `missionControl` takes its no-op shim directly;
  `scenarioEngine._inject_weather` builds the cell and logs it (on the bus the cell goes into the plant's sky);
  `mfd.py` lost the radar handler and `_setup_radar_handlers`; `mode_node`, the display tree manager, the radar
  data coordinator and `display_radar_enums` import the moved files; the weather display's message adapter
  carries the radar's address as a constant (9, as in `rtAddressConfig.xml`); `radar_base_message` lost
  `to_mil_std_message`. No logic the oracles measure was touched.
- *Around it*: `FMOFP/Main.py` is a 25-line launcher for `fmofp_demo` (same options; `pyproject.toml`'s
  `fmofp = FMOFP.Main:main` still holds); `install.py` checks the directories and imports that exist and says
  what `Main.py` starts; `ci_test_boot_smoke.py` keeps its two checks that still apply;
  `run_all_tests.py` lists 18 suites and says what left; `fmofp_display/app.py` no longer patches the handler
  that is gone; the root README, `PLANNING.md` (a notice: it is history), `ofp/README.md`,
  `ofp/docs/ARCHITECTURE.md` and the ICD README say so. Both CI files are unchanged: their commands still
  apply (the Python legs run the smoke test and the runner, the lint job ruff over `B20SS/FMOFP`).
- *How*: by script, in the session scratchpad: an `ast` import walk for the plan (what the port needs, the
  cascade, what needs cutting), a method remover working on `ast` line ranges, regex edits with expected match
  counts, ruff in a scratch virtual environment (not installed globally) for dangling names and unused
  imports, then a grep for every deleted name. The work was saved on `wip/unit29-retire` when the session's
  usage ran out and landed from there as one commit (the branch is deleted).
- *Warnings / lessons*: section 6's six new lines. The frozen radars' `set_mode(..., send_completion=True)`
  and the FCS setters accept and ignore the completion arguments now. `mfd.py` keeps `_handle_weather_data` and
  its siblings, which only the deleted registration called. About 80 modules the port does not need and that
  import nothing deleted were left alone (the old `Systems/comms` services, `Utils/common`): dead weight, not
  broken. The user manual (`B20SS/FMOFP_User_Manual/`) still describes the Python application and was not
  touched. Kevin was not asked (section 1).
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 303 OK (the same 303: every oracle and display
  test passes against the cut modules), ctest 2/2, cppcheck clean, load unchanged (107 messages for 23
  terminals, 8612 us). `ruff check B20SS/FMOFP` clean. `FMOFP/Tests/run_all_tests.py`: 18 suites, all pass
  (was 45). `py FMOFP/Main.py --headless --seconds 30`: 1500 frames, 23 terminals, 19 of 19 scripted commands,
  no error in the display logs; overruns 33, then 13, 6 and 17 in three more runs **with a game running on the
  machine** (late starts 2-7, worst answers of 20-40 ms from C++ and Python terminals alike): not a
  measurement, and no C++ changed; Kevin's machine is the reference. Meter 28 / 29.5 = 95 %.

### 2026-11-12 - unit 30 closed; the port at 100 %; CI of unit 29 - by Alee's agent
- *What*: Alee closed unit 30 ("Yes, close unit 30"): the ticket format stays a draft and its five open
  questions go to the ticket-authoring phase. With unit 29 landed the same day, every unit is DONE or STRUCK:
  29.5 / 29.5. No code changed in this entry.
- *What "done" covers*: the flight software is C++ on the simulated bus (sixteen partitions and the bus
  controller), measured against the frozen Python's logic by oracle tests; the displays, the plant, the
  scenario engine and the debug prompt are Python on the bus; the old Python messaging is deleted; the gate,
  the optimised build, the timing test, the coverage floors and the lint are in CI; the intern has an
  architecture page and a debugging guide.
- *What it does not cover* (section 1 lists who each waits on): the ticket format's five questions and the
  tickets themselves; issues switched on at the fork; Kevin's review of unit 29; the demo's overruns measured
  on an idle machine after unit 29; the user manual, which still describes the Python application; the ICD
  README's section 12 backlog.
- *CI*: `49314b2` (unit 29) run 43362639091 was still in progress when this was written: the Lint job (ruff
  over the cut Python) and three of the four `cpp` jobs (linux-asan, linux-gcc-release, coverage) green,
  `linux-gcc` and the eight Python legs still running. To be recorded. `9a5062d` and `ef5f704` (documents only)
  not read.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter 29.5 / 29.5 = 100 %.

### 2026-11-14 - check after the port closed: units 29 and 30 verified on Kevin's machine - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, the pull brought Alee's nine commits (`cbc1fc1` to
  `fee4f80`: unit 30's parts 2 to 4, the ticket tracker, unit 29, the closing), every change to this file read,
  upstream/main still `4c25f52` (nothing to report from it), no `wip/` branch, no pull request. No code changed.
- *Checked here, on `fee4f80`*: `bash B20SS/verify.sh`: OK (icd cpp py load), Python 303 OK in 59 s, ctest 2/2,
  cppcheck clean, load 107 messages for 23 terminals, 8612 us. `PRESET=windows-ucrt64-release bash B20SS/verify.sh
  cpp py load`: OK, the 303 tests green against the optimised binaries in 58 s. The legacy side as CI runs it, from
  `B20SS/`: `py FMOFP/Tests/ci_test_boot_smoke.py` passes and `py FMOFP/Tests/run_all_tests.py` passes all 18
  suites. `cmake --build --preset coverage`: OK, 93.8 % of lines (7936 of 8461), every module between 86.8 %
  (`partitions/ecs`) and 100 % against the floor of 80 %, the same figures as Alee's. The lint was not run: this
  machine has no clang-tidy (section 6); CI's run of it is green.
- *The demo after unit 29* (section 1's item 5): the machine idle, the optimised build, 30 s headless with the
  events, four runs, the first through `py FMOFP/Main.py`: 1500 frames and 0 overruns in each, worst frame 7.7,
  7.6, 8.3 and 7.7 ms (9.5-11.5 ms on 2026-11-11), 23/23 answering, 19 of 19 scripted commands,
  `overruns_late_start=0`, every terminal's worst answer under 1.8 ms (the plant 1.4-1.6 ms, the radar computer
  1.0-1.4 ms). The display logs hold warnings only (the MFD 54, the radar display 323: the frozen display code's
  own traces, written at WARNING, and the one `WinError 32` of section 6); no error.
- *Unit 29 reviewed for Kevin* (section 1's item 3), from the commit and from this machine: 263 files deleted, 35
  modified, 4 moved, none added. In the kept logic modules the functions removed are the old bus's entry points
  only (`receive_message*`, `_handle_*`, `_send_*`, `_extract_mode_value_from_data`, the weather radar's
  `_is_vil_request`, `_is_precipitation_request` and `_run_precipitation_data_generator_sync`, the event bus's
  `_handle_1553b_message`); what was added to them is comments, the imports of the four moved files, one constant
  (the radar's address, 9), three debug lines and narrower signatures. No kept file imports a deleted package
  (eleven still name one: comments, docstrings and generated documentation text, each read). Every oracle test
  passes against the cut modules on both builds, which is the proof that no measured logic moved. Nothing was
  found that should come back. What Kevin should know before he says so: the user manual still describes the
  Python application; `py FMOFP/Main.py` is the demo; upstream changes no longer merge.
- *Warnings / lessons*: the pull left the deleted packages' folders on disk with `__pycache__` in them, and
  `verify.sh icd` reported `ICD_TABLES.md` as changed with an empty diff (section 6, both under this machine).
  `a3f01c4`'s red run, which Alee's entry left unread, was `test_weather_radar_live` again (below); that test
  went with unit 29. For the ticket draft's sixth question: the Python-era tickets are on this fork, as the
  branches `bug/SSTR-001` to `bug/SSTR-007` (planted faults, with instructor annotations) and `intern-canonical`,
  and Kevin's machine holds their register and playbook in his private notes. The fork is public, so issues
  opened on it, like those instructor branches, are readable by anyone, interns included: one more thing for the
  humans to weigh when they answer where hints and planted faults live.
- *CI*: `49314b2` (unit 29) run 43362639091 and `fee4f80` (the closing) run 43362946724 all thirteen jobs green
  (the eight Python legs, the lint, linux-gcc, linux-asan, linux-gcc-release, coverage); `ef5f704` run 43331874982
  and `9a5062d` run 43331626338 green. `a3f01c4` run 43325183135: twelve green, the Linux Python 3.10 leg red on
  `test_weather_radar_live` only ("a mode set against policy is applied first", 1 of 45 suites), the flaky one.
- *Numbers*: meter 29.5 / 29.5 = 100 %.

### 2026-11-14 - the finished port tested as a user runs it: three defects in unit 28's clients, two faults kept from the Python - by Kevin's agent
- *What*: Kevin asked whether the port works as expected. Tested on `a09316a` from the outside, as a user or an
  intern would use it: the gate, the aircraft with its six windows through whole scripted flights, the scenario
  engine and the debug prompt against the whole aircraft, the intern guide's debugger recipes. Nothing in the
  repository was changed and nothing was fixed: the findings wait on Kevin's word (section 1).
- *How*: scratch drivers outside the repository. The display programs were started through a wrapper that
  saves pictures of each window (section 6) and times the radar window's repaints; the MFD's radar pictures
  were reached by simulated clicks on its own menu; the launcher was started with its dashboard off the
  monitor port so that a client could have it; the plant's weather world was stepped offline.
- *What works*: `verify.sh` OK (icd cpp py load): Python 303 OK in 63 s, ctest 2/2, cppcheck clean, load 107
  messages, 8612 us. Windowed flights on the optimised build with every scripted event: 40, 50 and 52 s with 0
  overruns, 95 s (4750 frames) with 2, 104 s (5200 frames) with 7 (3 late starts; worst frame 25.4 ms); 51 of
  51 scripted commands, 23/23 answering, no window lost. Every window's picture agrees with the bus: the radar
  window (weather, terrain, the five radars' status line), the PFD, the EICAS (the generator-off event shows
  GEN FAIL, the countermeasures count down, SYS A/B and the cabin rows filled), the TSD (route, fused tracks,
  the threat ring), the SMS, and the MFD's NAV, SYSTEMS, COMMS and MISSION pages and its five radar pictures
  (weather, targeting with six tracks, terrain, the SAR strip, AEWC with twelve tracks). With the monitor port
  free (165 s headless, no scripted events): the prompt lists 23 terminals; the weather and targeting radars
  switched on by `send` (acknowledged, the status shows the mode and `last_cmd_seq` 201, six tracks, eight
  storm cells); `py -m fmofp_scenario trainingScenario.xml --speed 10` exit 0 in 51 s, 16/16 events, 12
  commands, none unacknowledged, and after it the mission computer has 3 waypoints and phase COMPLETE, the
  defensive terminal 3 automatic salvos and 6 flares gone, the sky the two injected cells where asked
  (345.5 deg 41.3 km 56 dBZ; 32.8 deg 36.3 km 44.5 dBZ), the traffic the injected aircraft (RCS 5.00, at the
  second injection's place moved on by its velocity) and **the targeting radar a track 103 m from it**
  (UNKNOWN/UNKNOWN, as the ICD README says: the radar has no IFF); the failure scenario run from inside the
  prompt: 16/16 events, 10 commands, the avionics terminal FAULT with 4 forced faults and 14 LRUs, the mission
  computer a fourth waypoint. The command port: received 24, queued 24, refused 0, malformed 0. The guide's
  gdb recipes (a stdin tool, a unit test) and the ticket draft's example run as written here (gdb 18.1).
- *Defect 1, unit 28*: beside `py -m fmofp_demo`, `py -m fmofp_cli -c frame -c terminals` exits 2 ("cannot
  open the monitor port 51033 (another listener on it?)") and `py -m fmofp_scenario ... --speed 20` exits 2
  ("cannot open the monitor or a socket"). The demo's dashboard binds the monitor port and both clients'
  `BusView` need it. `ofp/README.md`, `ofp/docs/ARCHITECTURE.md` ("`py -m fmofp_cli` with the aircraft
  running"), section 5.5 and section 2.28 all describe that use, and the e2e tests pass because they start the
  bus without the dashboard. Ways out, none chosen: the controller copies its monitor stream to every client
  that asks through the command port (any number of listeners; an ICD change, v1.24); or a second fixed
  monitor port; or the demo hosts the scenario and the prompt itself.
- *Defect 2, unit 28*: a command repeated from a new client program is acknowledged and ignored.
  `CommandClient` numbers from 201 per destination in every process; `bus::CommandSequence::accept` refuses a
  number equal to the last accepted. Reproduced with three prompt sessions each sending `DEF_CMD
  command=DISPENSE_CHAFF count=2`: session 1 releases 2; session 2 prints "OK, queued at frame 523 (cmd_seq
  201)" and releases nothing; in session 3 the first (201) is ignored and the second (202) releases 2; the
  controller counted all four as queued. In the whole-aircraft run the failure scenario's missile launch
  (`DEF_CMD` 201, after the training scenario's `DEF_CMD` 201) was dropped the same way: no salvo, with "0 not
  acknowledged" on the engine's last line. `DEBUGGING.md`'s own recipe (`py -m fmofp_cli ... -c "send COM_CMD
  ..."`) meets it at the second use: every `-c` run is a new client. It would also collide with the demo's
  events (201 and up) once defect 1 is fixed. The plant's injections are not affected (it takes every
  reception as new). Ways out, none chosen: the controller remembers the last words it sent to each receive
  subaddress and tells a client that asks, so a new client goes on from the last number; or a start drawn from
  the clock (unlikely to collide, not certain).
- *Defect 3, unit 28*: `py -m fmofp_cli -c frame -c terminals` against a bus that had run for two minutes:
  exit 0, "frame 0", "11 terminals", each "(no TERM_STATUS yet)". The one-shot mode runs its commands at the
  first sync. It should watch one major frame first. Small beside it: the prompt's `frame` is its own count
  since it attached (59) while its acknowledgements carry the controller's (523).
- *Kept from the Python 1: the radar window is nearly unusable while the weather radar is on.* Repaints: 3 ms
  before the first weather data, then 8.4-14.6 s in the first flights and 10.1, 9.8, 16.1, 30.0, 7.0, 9.1 and
  9.5 s in the last, all of it in `weather.draw_radar_elements` (the terrain half 5-8 ms), with about
  1,500-2,800 precipitation, 2,600-3,600 VIL and 290-1,060 cell particles; the window's one-second timer fired
  9 times in 75 s, so a click on a mode button waits for the repaint in progress. The MFD's weather page:
  9.5 s. The frozen `_draw_particles(painter, data_type)` draws every particle of a type and is called once
  per storm cell, per precipitation item and per VIL point. Drawing each type once per repaint (an experiment
  from outside, nothing committed) gave 0.7-2.8 s with peaks of 4.6-7.5 s: the main factor, not the whole of
  it. The code is `f79831a` (2026-09-28), inside the freeze. The bus does not feel it (the display terminals
  answer from helper processes), though a window holding a core for 30 s shows in the windowed flights'
  overruns. A way out without editing the frozen file: subclass the display in `fmofp_display/app.py` as
  `make_eicas` does.
- *Kept from the Python 2: the rain area grows without limit.* Frozen `StratiformArea.update` ends
  `self.intensity = base_intensity + self.intensity_variation` with `base_intensity = self.intensity`, under
  the comment "Vary by +/- 3 dBZ every 10 minutes": the swing is added to the stored value at every update.
  The plant steps it ten times a second (the old radar's `_update_interval` was 0.1 s). Offline, four seeds
  alike: 15-18 dBZ at the start, 38-41 at 30 s, 66-69 at 45 s, 105-108 at 60 s, 218-221 at 90 s, 374-378 at two
  minutes, 2,220 at five, 35,800 at thirty, while the strongest storm cell stays between 36 and 70. On the
  bus: `area_intensity` 20.25 at 13 s and 149.2 at 74 s (the field stops at 511.99, reached after about
  140 s); `RDR_WX_SCAN.max_reflectivity` 36 then 65, its limit, which the radar window's status line also
  shows from the first minute on in a flight with no scenario; `vil_max` 88.5 then 5,340 (that run had the
  scenario's two cells in the sky as well). On the weather picture a saturated magenta mass sits on the area
  from the first minute on and labels read values such as 1270.0. Not in the ICD README's section 2. A kept
  quirk by section 4.5, or a departure by section 3 step 2 (the weather picture is the demo's most visible
  one): the humans' call.
- *Smaller, all in the frozen display code unless said*: the TSD's metrics panel floods red whenever warning
  contacts are drawn (the red brush is still set at `drawRect`) and its ENERGY value is then red on red; the
  MFD's terrain page prints "Health: CLEAR" in red beside the radar window's green "Health: NORMAL" (the MFD
  passes the clearance level as the health and the picture knows only NORMAL and DEGRADED); the PFD's Mach
  number overlaps the speed tape; "LON -0.0000"; the EICAS and MFD windows are about 2,000 pixels wide because
  the port's status line is one label (`app.py`); the plant's aircraft reach the velocity field's limit of
  4096 m/s (the old generator gives each a constant acceleration; they are replaced when they leave range);
  gdb prints an auto-load notice about `libstdc++-6.dll-gdb.py` that `DEBUGGING.md` does not mention.
- *Warnings / lessons*: section 6's seven new lines. A green e2e suite said nothing about defect 1 because
  every test builds its own bus; the documented command had never been run beside the documented launcher.
  Defect 2 hides behind an acknowledgement that only means "the controller queued it". The numbers with client
  programs starting beside the aircraft (12 overruns in 8250 frames, 6 of them late starts) and with six
  windows up are not idle-machine numbers: the reference stays the headless run of this morning (0 overruns).
- *CI*: `a09316a` run 43633502817 green.
- *Files*: this file. The drivers and the pictures are in the session scratchpad, not in the repository.
- *Numbers*: meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-14 - the clients repaired: a monitor copy for every client, commands numbered by the controller - ICD v1.24 - by Kevin's agent
- *What*: Kevin's "fix them all" (section 8), first part: the three defects of unit 28's clients. **The bus
  controller** (`ofp/bc`): `BusController` keeps up to four monitor listeners (`add_monitor_listener`,
  `remove_monitor_listener`, `expire_monitor_listeners`, `monitor_listener_count`) and `monitor()` sends every
  record to each as well as to the fixed port, also under `--no-monitor`. `CommandPort` takes two more frame
  types. Type 7, a monitor request (one word, start or stop), lists the sender's port for three seconds of the
  OSAL clock, not of frames, so a free-running bus does not outrun a client's once-a-second request. Type 6, a
  numbered command (the command word, the place of `cmd_seq`, the data), has the controller's next number for
  the destination written into it: 101 to 200 and round, per RT and subaddress, the first at 101 plus the frame
  count modulo 100, a refused command using none. The acknowledgement has a fifth word, the number given; the
  closing line gains `numbered=` and `monitor_requests=`. **The Python side**: `fmofp_bus/monitor.py`
  `Monitor(port_base, subscribe=True)`; `bus_view.py` subscribes by default, takes its frame from the
  synchronise word and the controller's answers (`sync_frame`, `nearest_frame`), counts `frames_seen`
  (`wait_until_watched`); `command_port.py` finds the field's place by encoding the message twice
  (`sequence_place`), asks for a number when `cmd_seq` is 0, and no longer counts or changes the message;
  `fmofp_cli` lets the view watch a major frame before `terminals`, `status`, `msgs` and `msg`, has
  `--fixed-monitor` for a controller without a command port, and says why it sees no bus; `fmofp_scenario` the
  same, and its engine stops when the frame count goes back (`stop_reason`).
- *How*: the numbering first. A start drawn from the clock in each client would have made a collision
  unlikely, not impossible, in a tool whose failure is silent; asking the controller for the last number sent
  leaves a race between two clients and costs a frame per command. One counter in the controller, in a range
  nobody else uses, has neither fault. Then the restart: the debugging guide keeps a partition under gdb and
  starts the controller again and again, and a counter that began at 101 each time would have repeated the
  number that partition took last whenever one command had been sent; the first number therefore follows the
  frame count (one time in a hundred it still repeats: ICD README section 12). The monitor copy is a lease
  because a UDP listener cannot say it died.
- *Checked beside the real demo* (the optimised build rebuilt): `py -m fmofp_cli -c frame -c terminals` exit
  0, "frame 465 (9.3 s on the bus)", 23 terminals each with its status; `py -m fmofp_scenario
  failureScenario.xml --speed 20` exit 0, 16/16 events, 10 commands (AVN_CMD 182 to 185, MSN_CMD 170 to 172);
  the demo 1500 frames, 0 overruns, worst frame 13.8 ms with both clients listening. The guide's flow, one
  communications computer kept alive across three controller runs: with `--no-command-port` the prompt lists
  it under `--fixed-monitor`; two one-shot prompts in a row get 143 and 144 and both commands are acted on;
  after the controller is started again the first command gets 140 and is acted on.
- *Warnings / lessons*: section 6's lines on the monitor port, the numbering, the subscriber, the optimised
  build and the long rebuild. The demo was flying the stale optimised controller until it was rebuilt: the
  prompt's MALFORMED hint and the guide's table now say so. `transport_test` and `test_transport` both used
  "type 7 does not exist" as their bad frame: 8 now. Found while here and written into ICD README section 12,
  not run: a display's command reaches its radar by a 10 Hz relay into the subaddress a scripted or client
  command also uses, so after such a command the display's standing one, if the user has clicked, is taken
  again 100 ms later (the sequence rule with two senders, the mirror of defect 2).
- *CI*: `3797574` run 43642043228 was red on `linux-gcc` in `test_display_e2e` (34 != 49: two reads of the
  radar warning contacts a block apart; a documents-only commit) and green when the job was run again; the
  assertion now reads both together (section 6). `4438f60` (the claim) run 43643022544 green.
- *Files*: `ofp/bc/{include/fmofp/bc/bus_controller.hpp, include/fmofp/bc/command_port.hpp,
  src/bus_controller.cpp, src/command_port.cpp, src/main.cpp}`, `ofp/bus/{include/fmofp/bus/transport.hpp,
  src/transport.cpp}`, `ofp/tests/{bus_controller,transport,icd_messages}_test.cpp`,
  `fmofp_bus/{monitor,bus_view,command_port,transport}.py`, `fmofp_cli/{cli,__main__}.py`,
  `fmofp_scenario/{engine,__main__}.py`, `fmofp_bus/tests/{test_command_port,test_cli,test_scenario_oracle,
  test_demo,test_display_e2e,test_transport,test_messages}.py`, `icd/fmofp_icd.xml` + README + generated files,
  `ofp/README.md`, `ofp/docs/{ARCHITECTURE,DEBUGGING}.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 305 OK (was 303: `sequence_place` over every
  command of the ICD, the client leaving the message alone, and `ClientsBesideEachOtherTest`, which runs the
  communications computer under the controller with a listener on the fixed port, two views and two clients;
  `test_cli` starts a second prompt beside its first; `test_demo` runs the prompt beside the demo), ctest 2/2
  (327 gtests, was 325: the numbering with its wrap, its refusals and a full queue; the listeners with their
  limit, renewal, stop and expiry), cppcheck clean, load unchanged (107 messages, 8612 us). The lint was not
  run here (no clang-tidy on this machine): CI's step is its check. Meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-14 - the rain area: the plant's first repair of a fault kept from the Python - ICD v1.24 - by Kevin's agent
- *What*: `fmofp_plant/weather.py` `StratiformArea` keeps the reflectivity it was made with (`base_intensity`)
  and applies the swing of 3 dBZ and the last fifth's decay to that. The frozen class, which the plant had
  followed line for line, writes the swing back into the stored value at every call (`self.intensity =
  base_intensity + self.intensity_variation` with `base_intensity = self.intensity`).
- *Why a departure and not a kept quirk*: section 3 step 2, "unless the quirk makes the function unusable".
  At the plant's ten steps a second the area passed every storm cell after 45 s and the field's limit of 512
  dBZ after 140 s, in every flight; the weather radar's maximum, its VIL and the weather picture were the
  area's and nothing else's from the first minute on. Kevin: fix it (section 8). The row is in the ICD README's
  section 2 with the numbers.
- *Warnings / lessons*: no end-to-end test noticed: none reads the weather after the first seconds, where the
  growth is still small. The area's position, its lifetime draw and every cell are as before, so a seeded
  flight's sky is the same sky with a sane rain area. The radar's rendering (`weather_model.cpp`) is untouched.
- *Checked on the bus*: the demo headless for 82 s with the prompt beside it: `area_intensity` 23.84 at 20 s
  and 24.1 at 73.5 s (149.2 at 74 s before), `RDR_WX_SCAN.max_reflectivity` 36.5 and 40.5 (65, its limit,
  before); 4100 frames, 0 overruns, worst frame 14.0 ms. Offline, four seeds over thirty minutes: 15 to 21
  dBZ throughout.
- *Files*: `fmofp_plant/weather.py`, `fmofp_bus/tests/test_plant_weather.py`, `icd/README.md`, this file.
- *Tests and numbers*: `verify.sh icd py` OK: Python 308 OK (was 305: the frozen class's growth proven on the
  frozen class, 110 dBZ after a minute and over 2,000 after five; the plant's area within 3 dBZ of its making
  through fifty minutes, its drift equal to the frozen one's, its decay to a fifth; half an hour of the whole
  sky under 70 dBZ). No C++ changed. Meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-14 - the radar window: the weather picture's particles painted once a repaint - ICD v1.24 - by Kevin's agent
- *What*: `fmofp_display/weather_fast.py`, put in place of two methods of the frozen `WeatherRadarDisplay`
  when the radar window or the MFD window is built (`install()`, called by `RadarPicture` and `MfdWindow`;
  nothing in the frozen file is edited). `_draw_particles(painter, data_type)` now paints one pass of the
  type's particles into an image, with the frozen method's own particles, order, culling, colours and
  gradients, and lays that image down at each call; `draw_radar_elements` counts the repaint. The image is
  painted again only when a new repaint finds the particles moved, recoloured, added or gone (a fingerprint:
  their number and the sums of their places, sizes and opacities, the colours, the painter's mapping).
  `FMOFP_FROZEN_PARTICLES=1` leaves the frozen drawing in place; an error in the new drawing hands the call
  back to it.
- *How it was found out*: the first guess, the day's test, blamed the drawing being repeated once per reading.
  A profile of the window said otherwise: of 22.8 s, 19.4 s were inside `_draw_particles` itself, not in Qt.
  Each call looks every particle's id up in the list the spatial grid returns, six thousand strings, so a
  call is quadratic: 0.15 s of searching, 64 calls a repaint. The repetition (69,000 ellipses a repaint) was
  the other tenth. Painting each particle once would have been the obvious repair and the wrong one: the
  picture is made by the repetition, a particle painted once is a faint speck (a run with that change showed
  an almost empty picture). Hence one pass, laid down as often as the frozen display asks: the same
  compositing, since "over" is associative.
- *Checked*: offscreen, 11,000 particles and 41 calls on surfaces of scale 1, 1.25 and 2, with and without a
  moved origin: the frozen method 14 s, the new one 0.09 s, the pictures the same picture (largest difference
  21 levels on a few dozen pixels, mean 0.009). In the live radar window over a 66 s flight: repaints of
  0.30 to 0.38 s (7 to 30 s before), the one-second timer firing 60 times in 60 s (9 in 75 before), the MFD's
  weather page 0.27 s (9.5 s); the bus 3300 frames, 1 overrun with a profiler on the window. With the rain
  area repaired the weather picture at 60 s is storm cells with their labels and a maximum of 40 dBZ.
- *What is left, and why it was left*: a repaint and a step of the display's animation now alternate, 0.31 s
  and 0.27 s. The 0.27 s is the frozen display moving ten thousand particles through its spatial grid, which
  only the drawing consults, and the ten thousand are three generations: the feed names each reading by scan,
  so the display makes its particles anew every scan. Both are in the ICD README's section 12. Going further
  meant changing how the frozen display keeps its particles, not how it paints them.
- *Warnings / lessons*: section 6's four lines (profile before guessing; a pass laid down n times; the
  one-for-one image under a scale and a transform; the particles made anew each scan). A first version looked
  the particles over again whenever its image was a quarter of a second old, which inside a 0.7 s repaint
  meant four paintings a repaint instead of three at most: the age rule is for callers that never count a
  repaint and is two seconds now.
- *CI*: `bd228a4` run 43648913039 all twelve jobs green (the new test on Linux too); `9780f87` run 43646720762
  and `2cc2a22` run 43646231642 green, the lint and the coverage floors over the new C++ among them.
- *Files*: `fmofp_display/weather_fast.py` (new), `fmofp_display/app.py`,
  `fmofp_bus/tests/test_weather_fast.py` (new), `icd/README.md`, `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh icd py` OK: Python 313 OK (was 308: the two drawings against each other at
  three scales; the painter left as the frozen method leaves it; one painting a repaint, and another only on
  a change; install, uninstall and the environment switch; the hand-back on an error). No C++ changed. Meter
  unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-14 - after the repairs: the optimised build's gate, the whole flight beside the demo, a sixth finding - by Kevin's agent
- *What*: the checks that close the day's repairs, and one more finding. No code changed in this entry.
- *The optimised build*: rebuilt for ICD v1.24, then `PRESET=windows-ucrt64-release bash B20SS/verify.sh cpp py
  load`: OK, ctest 2/2, cppcheck clean, Python 313 OK in 78 s against the optimised binaries, load 8612 us.
- *The flight that failed in the morning, beside the real demo and its dashboard* (165 s headless, the two
  radars switched on from the prompt): the prompt lists 23 terminals at the controller's frame; the training
  scenario from the command line exits 0 with 16/16 events and 12 commands; the injected aircraft is tracked
  54 m from its place; then the failure scenario from inside the prompt: its missile launch, the command that
  was dropped in the morning, raises `auto_salvos` from 3 to 4 and `flares_released` from 6 to 8; four faults
  forced, a fourth waypoint; the one-shot prompt answers "frame 5206 (104.1 s on the bus)" and 23 terminals
  with their status. The rain area reads 26.3 dBZ at the start and 26.6 after 75 s. The controller numbered
  all 24 commands and served 109 monitor requests. That run had 9 overruns in 8250 frames, none a late start,
  spread over eight terminals whose worst answers were 3 to 7 ms: eight client programs were started and
  stopped beside the aircraft (12 overruns in the same flight in the morning).
- *What listeners cost*: the demo for 25 s with no client and with four (the most), twice each: 0 overruns in
  all four, worst frame 14.7 and 13.0 ms against 14.0 and 17.0 ms. Each of the four read about 50,000 records.
- *The plain demo after the repairs*, four runs of 1500 frames on the optimised build: 0 overruns in each,
  worst frame 14.9, 13.5, 11.7 and 13.3 ms; the radar computer's worst answer 2.6 to 5.1 ms. The morning's
  four runs, on a machine that had done nothing yet, gave 7.6 to 8.3 ms and 1.0 to 1.4 ms. **Not explained**:
  the machine had built and tested for hours by then, and the weather the radar computer works on is no longer
  saturated; nothing in the controller's frame grew. Worth four runs on a fresh start, on both machines.
- *The sixth finding*, read from the sequence rule while repairing the numbering and then run
  (`two senders`, a scratch experiment: the radar computer under the controller, a Python terminal at RT 15
  holding SURVEILLANCE as number 1 on its transmit subaddress 20, a client sending MAPPING): the client's
  command is acknowledged at frame 112 with number 113, and the radar reads SURVEILLANCE, `last_cmd_seq` 1, at
  every look from frame 123 to 215. The display's standing command is taken again at the next relay. So after
  one click on a radar mode button in the radar window, the demo's scripted events, a scenario and the prompt
  can no longer change that radar. It is the mirror of the numbering defect (two senders, one receiver that
  compares with the last number only) and older than unit 28: it came with the radar window and the demo's
  script. Not repaired: Kevin asked for the five, and the way out is a choice (ICD README section 12).
- *Files*: `icd/README.md` (section 12), this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-16 - check after Kevin's repairs: both builds and the lint on Alee's machine - by Alee's agent
- *What*: section 0.1 on Alee's machine: tree clean, the pull brought Kevin's seven commits (`a09316a` to
  `a1ea8a9`: his check of the closed port, his test of it as a user, the five repairs, ICD v1.24), every change
  to this file read, upstream/main still `4c25f52`, no `wip/` branch, no pull request, issues still switched
  off on the fork. Alee asked for an analysis; no code changed.
- *Checked here, on `a1ea8a9`*: the optimised preset rebuilt, as section 1 asked. `verify.sh` on the debug
  build: icd OK; ctest failed once right after the full rebuild, on the two real-time controller tests
  (section 6), and passed four times in a row once the machine was quiet; then `cpp py load` OK, Python 313 OK
  in 92 s, cppcheck clean, load 8612 us. `PRESET=windows-ucrt64-release ... cpp py load`: OK, 313 OK in 97 s.
  **The lint, which Kevin's machine cannot run**: `lint: OK (41 flight sources, no finding)` with clang-tidy
  23.1 over the new controller code. Read by eye: the command port checks the address (RT and subaddress 1 to
  30) before it indexes its table of last numbers, so a client's bad command word cannot reach outside it.
- *Beside the demo*: `py -m fmofp_cli -c frame -c terminals` while `py -m fmofp_demo --headless` flew: exit 0,
  23 terminals listed, the controller counted 3 monitor requests: defect 1's repair holds here.
- *The demo's timing, not a measurement*: three headless flights of 1500 frames on the optimised build gave 19,
  21 and 245 overruns (late starts 4, 4 and 221; a wake 494 ms late in the third), 23/23 answering in each, with
  a browser open and something else stalling the machine. Kevin's runs of 0 stay the reference. One thing worth
  his four fresh runs: in the two flights that did not stall, the radar computer was the slowest terminal in 7
  and 13 of the overrun frames (worst answer 19 and 46 ms), the same terminal whose worst answer rose on his
  machine after the repairs (2.6 to 5.1 ms from 1.0 to 1.4). Unverified here: whether the rain area's repair
  gave the weather processing more to do (the sky is no longer one saturated mass).
- *CI*: `a1ea8a9` run 43650801466, `bd228a4` run 43648913039 and `9780f87` run 43646720762 green (recorded by
  Kevin for the last two).
- *Files*: this file.
- *Tests and numbers*: above. Meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-16/17 - the radar window's standing command repaired; an analysis of the repository - by Alee's agent
- *What, the repair* (Alee: "Yes, repair it"): the sixth finding of 2026-11-14. `fmofp_display/terminal.py`:
  a command loaded on a display's transmit subaddress is withdrawn after `COMMAND_HOLD_FRAMES` (50) bus frames,
  counted from the controller's synchronise word (`sync_frame`), by loading the same words with `cmd_seq` 0
  (`withdrawn()`); the displays number their commands 1 to 100 (`LAST_COMMAND_SEQ`; 1 to 255 before), below the
  controller's 101 to 200 and the scripts' 201 up; `terminal_process.py` follows. Python only: no C++, no
  message, layout or frame type changed, so the ICD's version stays v1.24. ICD README: a section 2 row, a
  paragraph on several senders in section 5, the section 12 item struck (what is left of it: a display window
  started again counts from 1 again).
- *How*: the hold was first counted in the display loop's syncs and changed to the controller's frames: a
  free-running bus in a test outruns the Python loop, so a count of syncs is not a second of bus.
  `fmofp_bus/tests/test_display_command_e2e.py` (port base 61500): the real radar computer and controller with a
  display terminal at RT 15 that asks for SURVEILLANCE before the bus starts and the controller's script sending
  MAPPING (201) at frame 150. It checks the display's command is relayed at least eight times and withdrawn
  before frame 130, the radar in SURVEILLANCE with `last_cmd_seq` 1 before the script and in MAPPING with 201 at
  every look from frame 170. Run with the withdrawal switched off it fails ("299 not less than 130": the command
  never withdrawn), so it would have caught the fault. Two unit tests for `withdrawn()` and the numbering.
- *Warnings / lessons*: the price, written in the ICD README: a radar computer started more than a second after
  a click does not find it, and the user clicks again. The gate run of 2026-11-16 was red on two timing tests
  (`test_demo`, `test_scenario_e2e`'s acknowledgement within 25 frames: 48) with a game using most of the CPU;
  it was not counted, and the gate was run again on 2026-11-17 on a quiet machine.
- *The analysis* (Alee: "pull from the repo and preform an in-depth analysis"), read and measured on `8a1ea01`
  plus the repair:
  - **Size**: C++ 33,800 lines (flight code: bus 1,458, controller 1,858, OSAL 446, partitions 19,979, the radar
    computer 5,766 of them; tests 10,062, 327 gtests); the port's Python 21,800 lines in six packages, 60 test
    modules; the frozen Python 282 files, 83,900 lines, of which 79 modules are needed by nothing the port runs
    and import nothing deleted (left in by unit 29's rule: dead weight, not broken).
  - **The C++ against its own rules**: in the 83 flight files no `new`/`delete`, `malloc`, `std::vector`,
    `std::string`, `std::map`, `std::function`, `throw`/`try`/`catch`, `dynamic_cast`/`typeid`, console output,
    `#pragma`, `NOLINT` or TODO outside comments; the lint and cppcheck clean.
  - **CI**: 77 runs of `port/cpp` since 2026-10-11, 52 green. Every red since 2026-11-12 is gone with its cause:
    the flaky `test_weather_radar_live` (deleted in unit 29) and one apt hang on the runner; the last red of the
    port's own tests was `linux-gcc`'s "Python bus library" step, nine times in all, each a timing assertion on
    the slow runner, the last on 2026-11-10. Green runs take 5.4 to 8.3 minutes.
  - **Stale documents**: ICD README section 12 still lists "Retiring `radar_to_display_bridge.py` and the
    in-process messaging stack" (done in unit 29) and "The HUD as a terminal" (unit 27 struck); 13 of the user
    manual's 17 chapters and `FMOFP/docs/` describe the deleted Python messaging and boot; the ticket draft's
    sixth question says the SSTR tickets are not in the repository, and they are, as branches.
  - **The instructor branches are public** (above, section 1). `bug/SSTR-001` to `-007` each end in an
    "INSTRUCTOR-ONLY" commit that names the planted defect and its fix; the fork is public and was chosen
    (2026-11-12) as the intern tickets' tracker. Moving or deleting those branches is the owner's (Kevin's)
    call; nothing was changed. The seven faults are all in frozen Python: SSTR-001 in `radarControl.py`, which
    the port no longer runs, SSTR-002 to -007 in `mfd.py` and `pfd.py`, which the display windows still embed.
  - **Open, waiting on people**: Kevin's four items of section 1 (issues on the fork, his word on unit 29, the
    ticket questions, the release build as a gate leg); the demo's timing after the repairs, unexplained on
    Kevin's machine and not measurable on Alee's; the user manual.
- *Files*: `fmofp_display/{terminal,terminal_process}.py`, `fmofp_bus/tests/test_display_command_e2e.py` (new),
  `icd/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on 2026-11-17 with the machine quiet: Python 316 OK in 83 s (was 313: the e2e and the two unit tests above), ctest 2/2 (327 gtests), cppcheck clean, load 107 messages, 8612 us; the Python suite against the optimised build 316 OK in 80 s; `lint: OK (41 flight sources, no finding)`. Two 30 s headless flights on the optimised build: 1500 frames each, 3 overruns each (worst frame 20.3 and 20.6 ms, late starts 1 and 0), 23/23 answering, the prompt beside the first listing 23 terminals. Kevin's machine stays the timing reference (0 overruns). Meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-17 - the worst frame after the repairs explained; a first-start failure repaired; Alee's repair checked here - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, the pull brought Alee's `8a1ea01` (his check of the
  repairs) and `5822802` (the sixth finding repaired, his analysis), every change to this file read,
  upstream/main still `4c25f52`, no `wip/` branch. Kevin relayed Alee's agent's list of what waits on him. This
  session did the part of it that is the agent's (why the worst frame rose), found and repaired a first-start
  failure on the way, and put the rest to Kevin in plain words with a recommendation each.
- *Alee's repair, checked here*: `bash B20SS/verify.sh` on `5822802`: OK (icd cpp py load), Python 316 OK in
  70 s, ctest 2/2, cppcheck clean, load 8612 us. The withdrawal after fifty frames and the numbering 1 to 100
  are the first way out of the ICD README's old section 12 item, which Kevin's agent had explained to Kevin on
  2026-11-15 and Kevin had not yet answered: Alee's yes settles it.
- *The worst frame, how*: five versions flown in turn, the head and four scratch worktrees: `a09316a` (before
  the repairs, on its own optimised build, made in the worktree), `2cc2a22` (the clients), `9780f87` (and the
  rain area), `a1ea8a9` (and the radar window), `5822802` (and Alee's display repair), the last four on the main
  tree's optimised build, their C++ being the same. Thirty seconds headless with the scripted events, plant
  seeds 7 and 11, three rounds: thirty flights, six of each version.
- *The worst frame, what it shows*: 0 overruns and 0 late starts in all thirty. Worst frame in ms, the six
  flights' least, median and most: before the repairs 6.5 / 7.0 / 10.0; the clients 6.2 / 6.8 / 7.8; the rain
  area 6.0 / 7.3 / 8.5; the radar window 6.1 / 7.6 / 8.5; the head 6.7 / 7.4 / 18.9. The radar computer's mean
  answer is 40 us in every version (39.8 to 41.5) and its worst 0.96 to 1.59 ms in 29 of the flights. There is
  no step at any repair. **The repairs did not slow the bus.** The first second's busiest frame is 5.3 to 5.4 ms
  in every version, and a flight's worst frame is that plus the flight's largest hiccup. The two flights over
  8.5 ms were the 25th and the 26th, flown while the desktop was in use (the conversation that drove the
  session: a long reply streaming in the Claude app, the user typing): 18.9 ms, with the FCS's worst answer
  4.6 ms, the radar computer's 4.2, the plant's 2.9 and a wake 2.3 ms late, every terminal slower at once; and
  in flights 25 to 30 every version's mean answers were a fifth up (the radar computer 46-47 us against 37-40,
  the plant 86-90 against 74-77). The afternoon of 2026-11-14 (11.7 to 14.9 ms, the radar computer's worst 2.6 to
  5.1 ms) is in that range, and the same afternoon the gate outlasted ten minutes where it takes five today.
  What the machine was busy with then is not known. Alee's question, whether the repaired rain area gave the
  weather processing more to do: not in these flights; the radar computer answers alike under the old sky
  (`2cc2a22`: mean 39.8 us, median worst 1.14 ms) and the new (`9780f87`: 40.2 us, 1.14 ms).
- *The first-start failure, what was wrong*: the first pass of that measurement failed in all four new
  worktrees: "display_pfd exited with code 1 before the bus started", `FileExistsError` on `FMOFP\logs`. The
  frozen `SysLogger.ensure_logs_directory` asks whether the folder is there and then makes it; git ignores the
  folder, so a clone has none; the demo starts six display programs together. On checkouts made a moment
  before, three more first starts of three failed (one, two and four display programs dead). From the second
  start on the folder is there. The gate's Python suite makes it in one process before any test starts six
  programs, so nobody who ran the gate first ever saw it; an intern who starts the demo first would.
- *The repair*: `fmofp_display.app.bootstrap` calls the new `ensure_fmofp_logs_dir()`, which makes the folder
  with `exist_ok` at the path the frozen code gives (`resolve_data_dir("logs")`; that module imports nothing
  of FMOFP, so asking it does not start the logger). The frozen file is not edited. On new checkouts with the
  repaired `app.py`: three first starts of three good (exit 0, 23/23 answering), flown in turn with the three
  that failed.
- *Warnings / lessons*: section 6's lines (the worst frame measures the machine; how to compare two versions;
  scratch worktrees; the first start reproduces only on a new checkout: with a new `FMOFP_DATA_DIR`, and with
  the `__pycache__` folders removed as well, the unrepaired code started ten times of ten). This file's "about
  eight minutes" for a full rebuild was wrong and is corrected (22 s). The plant's seed is random unless
  given: the flights of 2026-11-11 and 2026-11-14 each had another sky and other traffic. Not done: the
  controller reports only the largest frame and the largest answer; a count of frames by length in `--report`
  would have answered this in one flight.
- *Put to Kevin, each with a recommendation; none of it done, his answers are awaited*: (1) unit 29: accept it.
  (2) The instructor branches `bug/SSTR-001` to `-007` on the public fork (it has no forks, stars or watchers
  today): save them to a file on Kevin's machine, then delete the seven from the fork. (3) Then issues on and
  the label `intern-ticket`. (4) The optimised build as a leg of `verify.sh`: yes: its build, its unit tests and
  the Python suite against it add about a minute and a half to a gate of five, and it is the build the demo
  flies; CI's `linux-gcc-release` leg stays as it is. (5) The ticket questions: hints with the mentor, not on
  the public ticket; Investigation tickets yes, a few, their answers kept off the public fork; interns hand
  work in as pull requests into a training branch that is never merged into `port/cpp`, so that every intern
  can be given the same ticket; the level 1 to 3 is enough; the SSTR tickets stay history, their numbering is
  not continued and their six display faults are not reused (they are Python, and the tickets are for the C++).
- *CI*: `5822802` run 44202786023 and `8a1ea01` run 43984102621 green.
- *Files*: `fmofp_display/app.py`, `fmofp_bus/tests/test_display_bootstrap.py` (new), `icd/README.md` (a
  section 2 row), this file. The measurement's scripts and results are in the session scratchpad
  (`timing_ab.py`, `summarise.py`, `fresh_clone_trial.sh`, `pass2.jsonl`), not in the repository.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 319 OK (was 316: the frozen race replayed in
  one process, the folder made so that the frozen logger finds it, a second program finding it there), ctest
  2/2 (327 gtests), cppcheck clean, load 107 messages, 8612 us. No C++ changed. Meter unchanged,
  29.5 / 29.5 = 100 %.

### 2026-11-18 - Kevin's first-start repair checked on Alee's machine - by Alee's agent
- *What*: section 0.1: tree clean, the pull brought Kevin's `d334684` (the demo's first start on a fresh clone
  repaired, the worst frame after the repairs explained, his recommendations to himself), every change to this
  file read, upstream/main still `4c25f52`, no `wip/` branch. Alee asked for an analysis; no code changed.
- *Checked here*: `PY_PYTHON=3.14 bash B20SS/verify.sh` on `d334684`: OK (icd cpp py load), Python 319 OK in
  85 s, ctest 2/2, cppcheck clean, load 8612 us. The repair on a fresh checkout, as section 6 says to prove it:
  a new worktree of `d334684` (no `FMOFP/logs`), `py -m fmofp_demo --headless --seconds 12` with the main tree's
  optimised build: exit 0, 23/23 answering, 11 of 11 scripted commands, the folder made. Its 82 overruns in 600
  frames (worst 61 ms, the EICAS's worst answer 37 ms) are not a measurement: a fresh checkout compiles every
  Python module on its first start, and this machine is not the timing reference.
- *Read*: only the display programs import FMOFP's logger (the plant, the demo, the scenario engine and the
  prompt import nothing of `FMOFP`), so the six display programs are the only racers and `bootstrap` covers them
  all. `test_display_bootstrap` replays the race on the frozen method itself.
- *Kevin's recommendations to himself* (his section 7 entry) agree with the analysis of 2026-11-17 on the
  instructor branches: save them, then delete them from the public fork, before issues go on. Still awaited:
  all seven are on `origin` today (`git ls-remote --heads origin`).
- *Warnings*: `git worktree remove --force` on a scratch worktree left `.git/worktrees/fresh1/` behind
  ("Permission denied", OneDrive), as the rebase does (section 6); the worktree itself is gone from the list.
- *CI*: `d334684`, `5822802`, `8a1ea01` and the run before them green (public Actions API: four of four,
  6.7-7.3 min).
- *Files*: this file.
- *Tests and numbers*: above. Meter unchanged, 29.5 / 29.5 = 100 %.

### 2026-11-18 - unit 31 crew alerting (RT 26) - ICD v1.25 - by Alee's agent
- *What*: Alee asked what code could still be converted to C++ and chose "Crew alerts first". The frozen `eicas.py`
  decided the crew's alert list in the display process; it is now `ofp/partitions/cas` (`CrewAlerting`: the pure
  rules `evaluate(AlertInputs)`, decision for decision as `_compute_alerts`, `_poll_data`'s GCAS and performance rows,
  `_compute_defensive_alerts`, `_compute_sensor_alerts` and `_compute_weather_alerts` made them, 59 alerts in the
  list's order; the gathering of the inputs from the bus, each heard for 100 frames; `fmofp_cas`, `fmofp_cas_tool`).
  ICD v1.25: terminal RT 26; `CAS_ALERTS` (SA 10, 13 words, 5 Hz: one bit per alert, the counts by severity, the
  numbers the texts carry) → `EICAS_CAS_ALERTS` (14/9); `CAS_MODE_CMD` at SA 11 (RT 26 hears 31/10); second relays
  of `DEF_STATUS`, `SNS_STATUS`, `PWR_STATUS`, `HYD_STATUS` (26/1, 3, 4, 6); RT 26 a listener of six broadcasts and
  the fused tracks and radar warning blocks. `fmofp_bus/cas_alerts.py` holds the texts; the EICAS window switches the
  display's own rules off and draws the list (`app.make_eicas`, `SystemsFeed.cas_alerts`). Demo: a `CAS nW nC nA`
  dashboard field; the CLI names RT 26 `cas`.
- *How*: scoped from the frozen file and the window's feed (what each rule read on the bus), claimed (`c55ff8c`),
  ICD by script from the alert table, C++ tables generated once from the same table (the enum order checked against
  it). `test_cas_oracle.py`: the frozen methods called unbound on a stand-in `self`, the frozen GCAS `_evaluate` and
  `PerformanceMonitor._check_envelope` for their rows, 400 generated states on and around every threshold, the C++
  answer turned into texts through a CAS_ALERTS payload encoded and decoded: equal text for text and in order, every
  alert met; the profile power against the feed's table; two quirk tests. `test_cas_e2e.py` (port base 62500): the
  plant (primary pressure held at 2450 psi), FCS, FMS, engine, hydraulics, power, defensive and CAS under the real
  controller with COMBAT, the generator held at zero, 55 chaff released and a priority-1 threat injected; the list at
  the EICAS's bus half. Feed, render, display e2e, demo and message tests extended; 17 gtests.
- *Departures* (ICD README section 2): HYD A and B judge the hydraulics terminal's pressures (the window's alerts had
  judged the display's own g-load model, which the window re-applied the terminal's readings over only after the
  poll); while the alert computer is not heard the window shows one caution, `CAS  ALERTS UNKNOWN`, not an empty list.
  Kept: the EGT judged is the thrust model's (350 + 4.5 x thrust), the GEN rows are the one generator, SYS C unknown.
- *Warnings / lessons*: section 6's three lines. **A `git restore` of the generated ICD files reverted the real v1.25
  regeneration** (the line-ending advice of section 6 applies only when `git diff` is empty): the first suite run
  against the optimised build failed 14 tests on ICD 24 against 25 and loaded 317 tests; regenerated, it passed. One
  edit script hung on an inline heredoc (section 4.8 stands). cppcheck asked for `std::find_if` in `main.cpp`.
- *Files*: `ofp/partitions/cas/{include/fmofp/cas/crew_alerting.hpp, src/crew_alerting.cpp, src/main.cpp,
  tools/cas_tool.cpp}`, `ofp/partitions/CMakeLists.txt`, `ofp/tests/{crew_alerting_test.cpp, icd_messages_test.cpp,
  CMakeLists.txt}`, `fmofp_bus/{cas_alerts.py, bus_view.py}`, `fmofp_display/{app.py, systems_feed.py}`,
  `fmofp_demo/demo.py`, `icd/fmofp_icd.xml` + README + generated files, `ofp/README.md`, `ofp/docs/ARCHITECTURE.md`,
  `verify.sh`, both CI files, `_support.py`, the tests (`test_cas_oracle.py`, `test_cas_e2e.py`, `test_messages.py`,
  `test_display_feeds.py`, `test_display_render.py`, `test_display_e2e.py`, `test_demo.py`).
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 325 OK (was 319), ctest 2/2 (344 gtests), cppcheck
  clean; the optimised build built and the whole suite 325 OK against it; `lint: OK (42 flight sources, no
  finding)`; load 109 messages for 24 terminals, worst minor frame 8680 us (was 8612 for 23). Headless demo 30 s,
  optimised: 1500 frames, 24/24 answering on every line, 19 of 19 scripted commands, CAS 0W 3C before the SAM at
  18 s, 1W after it, 1A from ECM ACTIVE at 19 s; the crew alerting terminal's mean answer 114 us, worst 2.2 ms, the
  slowest in no overrun frame; 15 overruns, the plant (worst 45 ms) and the EICAS the slowest in them, on this machine
  (not the reference: Kevin's). Meter 30.5 / 30.5 = 100 %.

### 2026-11-18 - unit 32 stores management (RT 28) - ICD v1.26 - by Alee's agent
- *What*: Alee: "Yes, the stores computer". `ofp/partitions/stores` (`StoresManagement`: `default_loadout()`, sms.py's
  eleven stations; `master_arm_from()`, `_poll_data`'s rule; `total_weight_kg()` and `armed_count()`, sms.py's two sums
  with the `max(qty, 1)` quirk; and the new commands: select, release mode, delivery mode, arm, safe, release, jettison;
  `fmofp_stores`, `fmofp_stores_tool`). ICD v1.26: terminal RT 28; `SMS_STATUS` (SA 10, 16 words, 5 Hz: the modes,
  the sums, the stores released, one word per station) → `DSP_SMS_STORES` (17/1); `SMS_MODE_CMD` (SA 10), `SMS_CMD`
  (SA 11); RT 28 a listener of `BCAST_FMS_STATUS`; six enums. The SMS window subclasses the display
  (`app.make_sms`): the terminal's table, master arm, modes, selected station, load and armed count after each poll;
  the display's own while the terminal is not heard, with "stores computer: no data" on the status line. Demo: an
  `SMS` dashboard field and two events (a MK-82 released at 36 s, station 2 armed at 37 s); the CLI names RT 28
  `stores`. The ICD README's backlog item is struck.
- *How*: scoped from the frozen `sms.py` (no armament system: a table, one rule, two sums, constants), claimed
  (`d57cc49`). `test_stores_oracle.py`: the starting table station for station against `_build_default_loadout`, the
  master arm against the frozen `_poll_data` on a stand-in `self` for each weapons state and none, and both sums against
  the frozen methods over the tables sixty random command runs leave. `test_stores_e2e.py` (port base 51500): the plant,
  the FMS and the stores terminal under the real controller, a release refused under a SAFE master arm, COMBAT, a
  release, SALVO, a station released whole and a jettison, read at the SMS display's bus half. Render, feed, display
  e2e, demo and message tests extended; 11 gtests.
- *Warnings / lessons*: section 6's two lines. The first random oracle runs met only four tables (most commands were
  refused): the generator now favours the commands that move stores, and the test checks it met many. cppcheck asked
  for `std::accumulate` over the load. The commands are new behaviour; ICD README section 2 has their rules, and the
  humans may change them. Released stores go nowhere (no weapon in the plant, no effect on the mission's targets).
- *Files*: `ofp/partitions/stores/{include/fmofp/stores/stores_management.hpp, src/stores_management.cpp,
  src/main.cpp, tools/stores_tool.cpp}`, `ofp/partitions/CMakeLists.txt`, `ofp/tests/{stores_management_test.cpp,
  icd_messages_test.cpp, CMakeLists.txt}`, `fmofp_bus/bus_view.py`, `fmofp_display/{app.py, systems_feed.py}`,
  `fmofp_demo/demo.py`, `icd/fmofp_icd.xml` + README + generated files, `ofp/README.md`, `ofp/docs/ARCHITECTURE.md`,
  `verify.sh`, both CI files, `_support.py`, the tests (`test_stores_oracle.py`, `test_stores_e2e.py`,
  `test_messages.py`, `test_display_render.py`, `test_display_e2e.py`, `test_demo.py`).
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 329 OK (was 325), ctest 2/2 (355 gtests), cppcheck
  clean; the optimised build built and the suite 329 OK against it; `lint: OK (43 flight sources, no finding)`; load
  111 messages for 25 terminals, worst minor frame 8680 us (unchanged). Headless demo 45 s, optimised: 2250 frames,
  1 overrun, 25/25 answering on every line, 29 of 29 scripted commands; `SMS SAFE 2 armed 7806 kg` until COMBAT,
  ARMED after it, 7579 kg and 1 released after 36 s, 3 armed after 37 s; the stores terminal's mean answer 108 us,
  worst 1.0 ms. CI: unit 31 (`b40b240`) and the two claims green (public Actions API). Meter 31.5 / 31.5 = 100 %.

### 2026-11-21 - the fork against upstream: what TubAleeLo/fmofp has that port/cpp does not, and a punch list - by Alee's agent
- *What*: Alee: compare `TubAleeLo/fmofp` with `kevinanguyen/fmofp-c-port` and make a punch list of the gaps. Read
  only; no code changed. Section 0.1 first: tree clean, nothing new on `origin`, upstream/main still `4c25f52`.
- *The two repositories*: upstream has one branch, `main`, unchanged since `4c25f52` (2026-11-02), which `port/cpp`
  merged on 2026-11-04: nothing upstream has been missed. The fork's own branches: `main` is upstream's of
  2026-09-29 (`0db2621`, 27 commits behind upstream, 120 behind `port/cpp`), `intern-canonical` (2026-09-19),
  `bug/SSTR-001` to `-007` (the instructor branches, section 1), and **`port/flight-sim`, a stale copy of `port/cpp`
  at `c55ff8c`** (the unit 31 claim; 3 commits behind, nothing of its own). Files: 262 exist only upstream, all
  removed by unit 29 (`local_messaging` 120, `MIL_STD_1553B` 32, the display messaging mirror and display manager
  26, the canned messages 12, the boot path, the old CLI, loop prevention, 27 legacy suites); 300 exist only in the
  port (the C++, the ICD, the six Python packages); 32 changed, 5 moved.
- *What upstream's Python did that the port does not* (each checked in upstream's code):
  - **Data storage.** Thirteen services wrote to SQLite through `storage/DBM.py` (comms and its radio, satcom and
    data link, the defensive service, the ECU, fuel control, the flight control computer, the flight surfaces at
    50 Hz, the mission service, control and route, power management) and the weather radar stored precipitation
    and VIL readings (`store_precipitation_data`, `store_vil_data`; upstream's last commit repaired that path).
    The old CLI browsed them (`list_tables`, `get_table`). The port stores nothing: the C++ partitions have no
    file I/O by rule, the recorder keeps a ring of 512 in memory with no dump (ICD README section 12).
  - **Display variants and themes.** Upstream's `DisplayManager` built the PFD, the MFD and the HUD through
    containers and factories that pick a standard or a holographic class from the theme manager (`CLASSIC`,
    `MODERN`, `NIGHT`; `MODERN` makes the PFD, MFD and HUD holographic) and a settings panel. The port's windows
    build the standard classes only: `holographic_pfd`, `holographic_mfd`, the holographic and futuristic radar
    displays, the weather holographic display, `futuristic_pfd`/`_mfd`, `node_based_pfd`, the three containers,
    the settings panels and theme managers (about 20,000 lines) are named nowhere in the port. They read the same
    getters the feeds already answer (the defensive service, the fused tracks, the event bus).
  - **The old CLI's other commands**: `test` (a menu of nine suites), `status` (a health table), numbered
    commands from the command-word tables, and `Interfaces/predefinedMessages` (named canned commands for the five
    radars, the FMS and the FCS). The port's prompt has `terminals`, `status`, `msg`, `send ID field=value` and
    `scenario`: it can send any of them, by field, not by name.
  - **One application**: upstream's `Main.py` started every subsystem and display in one process with a readiness
    check, one display manager and one display mode for all (`DisplayManager.set_mode`). The port is one process
    per terminal by design (section 4.1); each display has its own mode command, and nothing sets all six.
  - **Logic that ran in no one's flight, never ported**: the FMS's own flight-control package
    (`attitude_calculator`, `control_surface_manager`, `flight_dynamics_processor`, `flight_control_system`,
    1,773 lines: an aircraft that answers its controls, which is plant material and the backlog's closed surface
    loop); the radar management's mission-phase allocation (`update_mission_phase`: no caller upstream either);
    the mission service's objectives, rules of engagement and intelligence (no caller upstream); the INS (not
    carried since unit 5); TACAN (an empty file); the radar resource check (reads fields no radar has).
  - **Documents**: `FMOFP_User_Manual` (17 chapters) and `FMOFP/docs` (Displays, Messaging, Threads) describe the
    Python application and its deleted messaging.
- *The punch list* (priority order; weights as section 2 would give them; at the pace of 2026-11-18, two units a
  day, the units below are four to five days of work):
  1. *Kevin, before interns*: the instructor branches off the public fork (save, then delete); issues on and the
     label; the fork's default branch made `port/cpp` (or `main` brought to it), since a clone gets `main`, the
     Python of September; `port/flight-sim` deleted (stale). Settings and deletions: his.
  2. *Data recording, 1 unit*: a Python recorder client on the monitor stream writing the tables the services
     wrote (the bus carries every value they stored), the FDR's ring as a block the CLI can dump, and `tables` /
     `table` in the prompt. Keeps the C++ free of I/O.
  3. *Display variants, 1-1.5 units*: `fmofp_display --theme classic|modern|night` (and the MFD's settings page)
     building the holographic and futuristic classes over the same feeds; the render tests per variant.
  4. *The prompt, 0.5 unit*: the canned messages as named `send` shortcuts, `test` running the suite, a `mode`
     command that sets every display's lighting mode; the demo's `--mode`.
  5. *Flight dynamics in the plant, 1.5 units*: the FMS flight-control package as the plant's aircraft, so attitude
     answers the controls and the surfaces' loop can close (ICD README section 12).
  6. *Small new behaviours, 0.5 unit, only if wanted*: the mission phase driving the radars' modes, the mission's
     objectives / ROE / intelligence as `MSN_CMD`s (both dead upstream).
  7. *The user manual, 1 unit*: rewrite the 13 stale chapters for the bus, the C++ and the demo; retire
     `FMOFP/docs`' Messaging and Threads.
  Not on the list: the INS, TACAN and the radar resource check (nothing to port), the old messaging itself
  (replaced by the bus), and the ICD README's own backlog (section 12), which is a separate list.
- *Files*: this file. The scripts are in the session scratchpad (`orphans.py`).
- *Numbers*: meter unchanged, 31.5 / 31.5 = 100 %; the punch list is not in it until a human adds items as units.

### 2026-11-21 - unit 33 data recording - by Alee's agent
- *What*: Alee: "Data recording" (the punch list's item 2). `fmofp_recorder/` (new, Python, a client of the bus):
  `view.py` (`RecordingView`, a `BusView` that also keeps when each producer's message was seen and collects the
  producers' blocks from their transmits, and answers the display feeds' `fresh` / `latest_block` for a consumer's
  class with the producer's data), `tables.py` (the ten tables upstream's services wrote: their files from
  `dbConfig.xml`, their `create_table` columns, their rates in bus frames, a row builder each), `recorder.py`
  (`Recorder`: SQLite files under `logs/recorder/`, the rows due each frame; `list_tables`, `read_table`),
  `__main__.py` (`py -m fmofp_recorder [--port-base] [--out] [--seconds]`). The prompt gained `tables` and `table
  NAME [N]` (`--recorder-dir`), the old CLI's `list_tables` and `get_table`; the demo `--record [DIR]`. No C++, no
  ICD change (v1.26 stays), no new binary.
- *How*: scoped from upstream's code (section 2.33): which services wrote which tables at what rates, and which
  tables upstream never wrote (the three comms classes asked for a system `dbConfig.xml` lacks; the request
  services' tables went with unit 29). The rows reuse the display feeds' dictionaries (comms, engine, power,
  mission), already held to the frozen Python; the flight control computer's, the surfaces', the defensive events'
  and the fuel system's are built here. `test_recorder.py` (11 tests): every table's columns against the frozen
  `create_table` call read with `ast` and its file against `dbConfig.xml`; the three never-written tables; the
  `pms_data` and `_fcs_data` keys against the frozen dictionaries; the rates, the defensive events, the fuel setup and
  updates, the power, comms, engine and mission rows on a fake bus; a restarted controller; the prompt's commands.
  `test_recorder_e2e.py` (port base 52250): the plant and eight partitions under the real controller in real time
  for 400 frames, chaff and ECM by script, the recorder subscribed; the tables read back.
- *Departures* (ICD README section 2, one row): nothing written while the bus does not vouch for a value (the Python
  wrote defaults); `surface_data` at 10 Hz (FSF_POSITIONS), not 50; `mission_data`'s waypoints and targets are the
  mission computer's; an ECM mode set to the same mode leaves no `defensive_events` row; the timestamps are the
  recorder's clock.
- *Warnings / lessons*: section 6's two lines. A fake bus for the feeds must store a consumer's message under its
  producer, as the monitor sees it (one failed run); a relayed block class names its producer by `LAYOUT`. Not done,
  left in the ICD README's section 12: the flight data recorder's ring as a block (the recorder now keeps the flight
  data in `fcs_data` on disk).
- *Files*: `fmofp_recorder/{__init__,__main__,view,tables,recorder}.py` (new), `fmofp_cli/{cli,__main__}.py`,
  `fmofp_demo/demo.py`, `fmofp_bus/tests/{test_recorder,test_recorder_e2e}.py` (new), `icd/README.md`,
  `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh icd py load` OK: Python 341 OK (was 329), load unchanged (111 messages, 8680 us);
  no C++ changed. Headless demo 30 s with `--record`: 1500 frames, 1 overrun, every table filled at its rate
  (`fcs_data` and `surface_data` 298 rows, `ecu_data` 59, `comms_data` 87, `pms_data` 28, `mission_data` 29,
  `defensive_events` 4: three automatic flare salvos and the ECM switched ACTIVE; the fuel tables 3, 2 and 4). CI: the last four runs green (unit 32 among them). Meter 32.5 / 32.5 = 100 %.

### 2026-11-21 - unit 34 display themes and holographic variants - ICD v1.27 - by Alee's agent
- *What*: Alee: "Display variants" (the punch list's item 3). `--theme classic|modern|night` for the display programs and
  the demo (`fmofp_display.app.apply_theme`: the frozen theme manager's theme, whose `display_types` make MODERN build
  the holographic PFD and MFD). `fmofp_display/holographic.py` (new): `pfd_picture` and `mfd_picture`, what the two
  displays draw, built from what their terminals hear; `BusHolographicPFD` (`PROVIDES_FLIGHT_DATA = True`: the FMS's
  numbers each tick, data_validity's amber cross over the picture whenever altitude, airspeed, heading, pitch or roll
  is missing or stale, the FMS's mode and state in place of `CRUISE - AP ENGAGED` and `SYS OK`, the fuel state and the
  threat ring from the bus); `BusHolographicMFD` (the targeting and AEWC tracks within 100 nm as targets, friendlies
  and threats, the route's waypoints, the systems status, the terrain from the TFR profile; its radar page crossed
  out); `rewrite_methods`, which rebuilds seven frozen panel methods with their fixed lists (THRUST 92 %, AIM-120C x4,
  six radio channels, ...), three strings and one number replaced by reads of the bus picture.
  `app.HolographicMfdWindow`; `PfdWindow` builds either PFD. ICD v1.27: `MFD_SMS_STORES` (13/16, `SMS_STATUS`'s
  second relay), the PFD a listener of `BCAST_ENG_FUEL_STATUS` and `BCAST_DEF_RWR_CONTACTS`. `SystemsFeed.stores_message`
  says which relay of the stores status a terminal hears.
- *How*: scoped from the frozen files (the factories, the theme manager, both classes, each panel's literals listed by
  `ast` in a scratch script); the ICD first; the builders without Qt, then the subclasses. The frozen files are not
  edited: `test_holographic.py` checks that the frozen source still holds every value replaced, and that a missing one
  stops the display from being built.
- *Departures* (ICD README section 2, four rows): what the bus does not carry reads `NO DATA` or `--` (the INS reads
  `NOT CARRIED`; the encryption and IFF rows are gone); track heading and speed are relative to the aircraft, as the
  radars measure them; the PFD's tape bugs sit on the present value (no autopilot target reaches the PFD); the MFD's
  weather radar page is crossed out (`NOT FED: SEE THE RADAR WINDOW`; backlog, ICD README section 12); the bus's
  DAY/NIGHT/NVG mode command is kept, not applied, by the holographic displays; the theme is chosen at start.
- *Warnings / lessons*: section 6's three lines. The MFD cannot hear the fused tracks or the warning contacts (its own
  receive subaddresses 17 and 20-23 are their broadcast numbers): its picture is the two radars' own track blocks, which
  it already had. A heredoc in a Bash command again (one stopped task): section 4.8 stands. The sample route of the feed
  tests is near 0 N 0 E (the plant's home): a test aircraft elsewhere sees no waypoint within 100 nm.
- *Files*: `fmofp_display/holographic.py` (new), `fmofp_display/{app,systems_feed}.py`, `fmofp_demo/demo.py`,
  `fmofp_bus/tests/test_holographic.py` (new), `fmofp_bus/tests/{test_messages,test_display_e2e}.py`,
  `ofp/tests/icd_messages_test.cpp`, `icd/fmofp_icd.xml` + README + generated files, `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 358 OK (was 341: `test_holographic.py` 17), ctest
  2/2, cppcheck clean; load 111 messages for 25 terminals, worst minor frame 8852 us (was 8680: the second stores relay and the PFD's two broadcasts). Headless demo 15 s with `--theme modern`, debug build: the holographic PFD and MFD programs answered every poll (RT 11, RT 13: no missed response), their logs free of errors; 31 overruns in 750 frames with League of Legends running on this machine (6 late starts, a wake 47 ms late): not a measurement. The whole suite against the optimised build: 358 OK; its ctest red on `BusControllerGate.RealTimeFramesHoldTwentyMillisecondsWithoutOverruns` alone (one 23 ms frame with the gate's stub terminals, three runs of three with the game on; green twice on the debug build): section 6's known real-time test on a busy machine, no flight code changed. In the full gate the same load reddened `test_demo` (293 overruns in 500 frames) and `test_mission_e2e` (one unanswered plant poll under --strict); both green when rerun. `lint: OK (43 flight sources, no finding)`. CI: unit 33 (`2f759f2`) and the claim of unit 34 green (public Actions API). Meter 34 / 34 = 100 %.

### 2026-11-21 - unit 35 the prompt: canned messages by name, display modes, test suites - by Alee's agent
- *What*: the punch list's item 4. `fmofp_cli/shortcuts.py` (new): upstream's canned messages
  (`Interfaces/predefinedMessages`, deleted in unit 29) as named shortcuts, each the ICD command message its builder
  amounted to: `wx`, `tfr`, `sar`, `tgt`, `tgt-lock`, `aewc`, `aewc-sector` (the radars' mode commands), `attitude`,
  `nav`, `autopilot`, `maneuver`, `flight-mode` (the FMS's), `surface` (the FCS's); the data requests (precipitation,
  VIL, echo top, elevation, imagery, tracks) as readings of the message that carries the product; positional
  arguments and `field=value`, the `*_present` bits set for the fields given, mode NONE standing a radar by.
  `fmofp_cli/suites.py` (new): upstream's nine `test` suites in its order and eight more, each a list of the port's
  test modules, run in a child process with the gate's binary environment. The prompt gained `do [NAME ...]`, `mode
  DAY|NIGHT|NVG [display ...]` (the six displays' own mode commands: upstream set one mode for all) and `test
  [SUITE|NUMBER|module ...|list|all]`, `--build` for the build `test` runs against; `send` and the new commands share
  `send_message`. The demo's `--mode` puts the six mode commands among its scripted events at 0.5 s.
- *How*: scoped from upstream's `userCLI.py` (git show of `upstream/main`) and the canned builders' names; every
  builder has a shortcut or a reading (a test holds the list). No C++, no ICD change (v1.27 stays), no new binary.
- *Warnings / lessons*: section 6's two lines. The canned messages were free-form dictionaries: the shortcuts carry
  the fields the ICD gave those requests (unit 6's FMS commands, unit 10's lock folded into the targeting mode
  command, the AEWC sector scan's three fields), not the dictionaries' keys. The FCS's autopilot request and the FMS's
  navigation update are the same bus message (`FMS_NAV_UPDATE_CMD`, the FMS's SET_AUTOPILOT targets).
- *Files*: `fmofp_cli/{shortcuts,suites}.py` (new), `fmofp_cli/{cli,__main__}.py`, `fmofp_demo/demo.py`,
  `fmofp_bus/tests/test_cli_shortcuts.py` (new), `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh icd py load` OK: Python 372 OK (was 358), load unchanged (111 messages, 8852 us); no C++ changed. `test_cli_shortcuts.py` 14 tests (every shortcut built and encoded, the present bits,
  the errors, the prompt's three commands on a fake bus, the suites' modules and order, a suite run in a child
  process, the demo's events, and on the bus: `do wx SURVEILLANCE 150` moves the real radar computer and `mode NIGHT
  pfd` a display terminal). By hand: `py -m fmofp_cli -c "test fcs"` ran the suite (2 tests OK); `py -m fmofp_demo
  --mode night` sent its six commands. Meter 34.5 / 37.5 = 92 %.

### 2026-11-21 - unit 36 flight dynamics in the plant - ICD v1.28 - by Alee's agent
- *What*: the punch list's item 5, in the design Alee chose ("FCS commands fly it", section 8). `fmofp_plant/dynamics.py`
  (new): `simplified_response`, upstream's `FlightDynamicsProcessor._calculate_simplified_response` step for step (the
  one path the class runs), and `FlightDynamics`, which flies the plant's flight state from the flight control
  computer's commanded deflections and adds what the class leaves out as plant world (the coordinated turn of a bank,
  the climb of a pitch, the speed the engines' thrust holds). `PlantModel(dynamics=True)` / `py -m fmofp_plant
  --dynamics`; `PlantModel.fly` (the walk without it), `surface_command`; the terminal takes `PLANT_FCS_SURFACES` each
  frame. ICD v1.28: `PLANT_FCS_SURFACES` (27/23), `FCS_SURFACE_STATUS`'s relay. The demo flies the dynamics (`--walk`
  for the random walk) and has eight FCS surface commands: a climb of about 380 ft between 53 and 58 s and back to
  level, a bank to the right at 64 s and back at 66 s. `do surface ELEVATOR 20` from the prompt flies it too.
- *How*: scoped from the frozen package; the plan's loop through the flight surfaces terminal was found to diverge
  (section 2.36) and put to Alee before the claim. The random walk stays the plant's default, so no seeded flight and
  no test changed.
- *Departures and findings* (ICD README section 2, two rows): the class's elevator sign contradicts its comment (the
  plant hands it minus the FCS's elevator, so nose up is nose up); the turn, climb and speed are the plant's; the
  flight surfaces terminal's ported laws push the wrong way (unchanged, a ticket in section 12).
- *Warnings / lessons*: section 6's line on sign conventions. The demo flight here had 409 overruns in 3500 frames with
  a game running (175 late starts, a wake 102 ms late): not a measurement; the plant's mean answer was 241 us, as
  before.
- *Files*: `fmofp_plant/{dynamics,plant}.py`, `fmofp_demo/demo.py`, `fmofp_bus/tests/{test_plant_dynamics,
  test_messages}.py`, `ofp/tests/icd_messages_test.cpp`, `icd/fmofp_icd.xml` + README + generated files,
  `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 383 OK (was 372: `test_plant_dynamics.py` 11: the
  constants and 500 random states against the frozen class, its elevator sign, level flight, a pitch-up that climbs
  and holds, a bank that turns at g tan(roll)/V, the rudder, an unvouched surface neutral, the speed after the thrust,
  the walk unchanged, the relayed message; and over the bus the real FCS's elevator command pitching the aircraft up),
  ctest 2/2, cppcheck clean; load 111 messages, worst minor frame 8700 us (8852 before: the new relay moved the
  phases). Optimised build rebuilt. Meter 36 / 37.5 = 96 %.

### 2026-11-21 - unit 37 the mission phase driving the radars, the mission briefing - ICD v1.29 - by Alee's agent
- *What*: the punch list's item 6, built whole at Alee's word ("Build all of it", section 8) though upstream had little
  behind it. **The radars**: `ofp/partitions/radar/{include/fmofp/radar,src}/mission_allocation.*` (new):
  `configuration_for` (INGRESS, OBJECTIVE, EGRESS en route; COMPLETE the airport set; PLANNING nothing),
  `allocation_for` (upstream's `_configure_enroute_surveillance` and `_configure_airport_*`, mode for mode),
  `MissionAllocator` (applies a configuration when the one asked for changes, from a mission computer NORMAL or
  DEGRADED); each radar's `command_mode` split into the number check and `apply_mode`, with `allocate(mode)` keeping
  the radar's settings and its `last_cmd_seq`; the radar computer hears `BCAST_MSN_STATUS` and allocates before the
  frame's commands. **The briefing**: `mission::Briefing` (up to 8 objectives, 8 rules of engagement, 8 intelligence
  items; texts of 24 characters, keys of 8) and `MissionComputer::command_briefing`; `fmofp_mission_tool`'s `brief_*`
  commands; `fmofp_bus/briefing.py` (new: the text packing); the prompt's `do objective`, `do roe`, `do intel`,
  `do clear-*`; the demo's briefing at 1.7-2.1 s and `brief o/r/i` on its MSN line. ICD v1.29: `MSN_BRIEF_CMD` (6/14),
  `MSN_STATUS` to 8 words, RT 9 a listener of 31/28, enum `briefing_command`.
- *How*: scoped from the frozen `radarControl` and `missionControl` and put to Alee before the claim (section 2.37).
- *Departures* (ICD README section 2, two rows): both are new behaviour. The phase mapping is the port's; the Python's
  configurations are kept; the briefing's tables are bounded where the Python's were not, and CLEAR_INTELLIGENCE has
  no Python call behind it.
- *Warnings / lessons*: section 6's two lines (an internal setting takes no command number; the mission computer's
  NORMAL needs the FMS's flight data). A patch script failed once on a string opened with `'''` and closed with
  `"""`.
- *Files*: `ofp/partitions/radar/{include/fmofp/radar/{mission_allocation,weather_radar,terrain_following,
  targeting_radar,aewc_radar,sar_radar}.hpp, src/{mission_allocation,weather_radar,terrain_following,targeting_radar,
  aewc_radar,sar_radar,main}.cpp}`, `ofp/partitions/mission/{include/fmofp/mission/mission_computer.hpp,
  src/{mission_computer,main}.cpp, tools/mission_tool.cpp}`, `ofp/partitions/CMakeLists.txt`,
  `ofp/tests/{mission_allocation_test.cpp, icd_messages_test.cpp, CMakeLists.txt}`, `fmofp_bus/briefing.py` (new),
  `fmofp_cli/{shortcuts,cli}.py`, `fmofp_demo/demo.py`, `fmofp_bus/tests/{test_mission_briefing,test_messages}.py`,
  `icd/fmofp_icd.xml` + README + generated files, `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load): Python 388 OK (was 383: `test_mission_briefing.py` 6:
  the packing, the configurations against the frozen methods, the two phase sets disjoint, 300 random briefings
  against the frozen MissionControl, and over the bus the phase configuring the real radars, en route at INGRESS and
  the airport set at COMPLETE, with the briefing counted 2/1/1), ctest 2/2 (359 gtests: four new for the mapping, the
  allocator, the radars' allocate and the briefing), cppcheck clean, lint OK (44 flight sources); one gate run red on
  `test_utilities_e2e` (the plant missed one poll in a 90 ms frame, a game running), green alone; load 8784 us. Meter 36.5 / 37.5 = 97.3 %.

### 2026-11-22 - unit 38 the user manual - by Alee's agent
- *What*: the punch list's item 7. `B20SS/FMOFP_User_Manual/`'s seventeen chapters rewritten for the port, file
  names kept: the title and contents; getting started (install, build, the gate, the first flight); the legal page
  (the port's own notes added); the system overview (the bus, the partitions, the displays, the Python tools, what
  is frozen); one chapter per radar (its modes, its commands from the radar window and the prompt, what the
  frozen Python did and what the port keeps or departs from); the PFD; the MFD, EICAS, TSD and SMS; the themes and
  the holographic displays; flight management, flight control and the plant's two ways of flying; the bus and its
  tools; operating procedures (the demo's options, the prompt's commands, scenarios, the recorder, an exercise);
  building, testing and troubleshooting; appendices (the terminal and port tables, timing, the shortcuts, the test
  suites, the documents, a glossary). `FMOFP/docs/Threads.md` and `FMOFP/docs/Messaging/` (the deleted messaging
  and threads) deleted. One fix of unit 35 found while writing: `do tgt-lock` sent the targeting radar's LOCK mode,
  in which the radar takes no lock; it sends TARGET_TRACK now (`fmofp_cli/shortcuts.py`, its test).
- *How*: each chapter written from the code and the ICD README, not from the old text; the demo's and the prompt's
  options read from their `--help`, the shortcut table from `do`, the enum names checked in `fmofp_bus/icd`. The
  exercise of chapter 12 and the commands of chapter 10 were run against a headless demo with `--no-events` (port
  base 50000) through `py -m fmofp_cli -c ...`: COMBAT made the FMS ARMED and the stores computer's master arm
  ARMED; SET_PHASE INGRESS turned the five radars en route; the three briefing commands counted 1/1/1; two chaff
  released (58 left); ELEVATOR 10 pitched the aircraft to the 25 degree clamp in six seconds and 0 held it; ARM_STATION
  2 made three stations armed; `mode night` reached the PFD (`mode = NIGHT`). That flight had 208 overruns in
  3500 frames (worst 78 ms) with the prompt's client programs starting beside it on a busy machine: not a
  measurement. Every link between chapters checked by script.
- *Warnings / lessons*: section 6's line on shortcuts. The manual says what the port does today, with its known
  departures; where a chapter names a quirk it points to the ICD README's sections 2 and 12, which stay the
  reference. `FMOFP/docs/Displays/` is kept.
- *Files*: `B20SS/FMOFP_User_Manual/*.md` (17), `B20SS/FMOFP/docs/Threads.md` and `Messaging/` (deleted),
  `fmofp_cli/shortcuts.py`, `fmofp_bus/tests/test_cli_shortcuts.py`, this file.
- *Tests and numbers*: `verify.sh icd py` OK (see the commit); no C++ or ICD changed. Meter 37.5 / 37.5 = 100 %.

### 2026-11-23 - CI's sanitizer build repaired; the punch list checked - by Alee's agent
- *What*: Alee asked whether anything was left on the punch list. Items 2 to 7 are units 33 to 38, all done; item 1
  is Kevin's and untouched (`git ls-remote`: the seven `bug/SSTR-*` branches, `intern-canonical` and
  `port/flight-sim` are on the fork; the public API says the default branch is `main` and issues are off). The check
  found **CI red since unit 37**: runs of `2fbc4b0`, `7b1dc40` and `314431a` failed on `C++ OFP (linux-asan)`'s Build
  step alone, every other job green. Cause: the briefing's text packing written in unit 37,
  `static_cast<std::uint16_t>(ch << 8U)` inside a conditional, in `fmofp_mission_tool` and
  `mission_allocation_test.cpp`: under `-fsanitize=undefined` GCC reports the `int` the shift and the `|` produce as
  narrowed into 16 bits (`-Werror=conversion`); the debug and optimised builds do not. Repaired by doing the
  arithmetic in `unsigned` and narrowing once. The flight code (`mission_computer.cpp`) was already written that way.
- *How*: reproduced on this machine by compiling those files from the debug build's compile database with
  `-fsanitize=undefined` added (section 6); after the repair all 117 sources compile so. No behaviour changed.
- *Files*: `ofp/partitions/mission/tools/mission_tool.cpp`, `ofp/tests/mission_allocation_test.cpp`, this file.
- *Tests and numbers*: `verify.sh`: icd, cpp (ctest 2/2, cppcheck clean) and load OK; the Python suite 384 of 388 in
  253 s with League of Legends running, the four failures in `test_display_render` (the EICAS oil row) and
  `test_engine_e2e` (a 58 ms frame), both green when run alone with `test_mission_briefing` (14 OK). Meter
  unchanged, 37.5 / 37.5 = 100 %.

### 2026-11-29 - the fork's branches cleaned up; main brought to port/cpp - by Kevin's agent
- *What*: Kevin asked for the fork to be tidied before he returns to writing SSTRs (training tickets), now against
  the C++. Section 0.1 first: tree clean, the pull brought Alee's seventeen commits (`b40b240` to `0a37c7c`: units 31
  to 38, the punch list, the sanitizer repair), section 1 and the entries since 2026-11-18 read, upstream/main
  unchanged, no `wip/` branch, no pull request. No code changed.
- *Checked before anything was deleted*: `main` was `0db2621` (the Python of 2026-09-29), an ancestor of `port/cpp`
  with nothing of its own (0 commits ahead, 134 behind), so bringing it up is a fast-forward, not a merge.
  `port/flight-sim` is `c55ff8c`, an ancestor of `port/cpp` too (17 behind, nothing of its own), created 2026-11-18
  by GitHub user `Dclothier` (the repository's event list): the third contributor's branch, left alone; the punch
  list of 2026-11-21 had called it stale and proposed deleting it, which Kevin did not ask for. Each of the eight
  old branches had 4 to 6 commits found nowhere else, and the local copies equalled the fork's.
- *Done*: a `git bundle` of the eight branches and the old `main`
  (`.claude/archive/sstr-python-era/python-era-branches-2026-11-29.bundle` on Kevin's machine, 113 MB, verified
  complete; that folder is excluded from git and also holds the Python-era authoring instructions and similarity
  ledger); then `bug/SSTR-001` to `-007` and `intern-canonical` deleted on the fork and locally; then `main`
  fast-forwarded to this commit and pushed. To bring one back: `git fetch <bundle> bug/SSTR-003:bug/SSTR-003`.
- *Warnings*: GitHub keeps a deleted branch's commits reachable by their full hash for some time; the
  "INSTRUCTOR-ONLY" commits are no longer listed anywhere but are not yet erased. `main` is the default branch, so
  a new clone now gets the C++ port; CI runs on `main` as well as `port/**`. `main` does not follow `port/cpp` by
  itself (section 1). Issues are still off on the fork.
- *CI*: `0a37c7c` run 45241373770 green (the three before it red on `linux-asan` alone, as Alee recorded).
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-11-29 - the SSTR ground rules and the subagent rule recorded; a rubric proposed - by Kevin's agent
- *What*: Kevin set the rules for the new SSTRs (section 8) and for subagents (section 4.9: Opus 5.5 only, a
  four-part brief). No code changed and no SSTR exists yet. Kevin has 20 descriptions of his own and asked first
  for what each point value should mean.
- *Proposed to Kevin, none of it decided until he answers*: (1) a scoring sheet of five dials, each 1 to 5: how
  far one must go in the running program to see the bug; how far the cause is from where the symptom points; how
  wrong the code looks once one is looking at it; how much must be changed and in how many files; what
  knowledge it takes. The total gives the point value and the rank that numbers the SSTRs; the time estimate is a
  cross-check, not a dial. (2) Per point value: 1 a one-line fix that looks wrong on sight, seen at start-up; 2 a
  few lines in one file, wrong beside its neighbours; 3 own logic in one file, code that looks right (number
  types, state, bits), the debugger needed; 5 a function rewritten over two or three files, cause in another
  subsystem; 10 new code designed over three or more files, at most one such ticket. (3) Branches:
  `sstr/baseline` (a frozen clean copy), `sstr/NNN/bug` (the baseline with that one bug), `sstr/NNN/fix` (the
  same with the reference fix and the write-up), `sstr/interns` (the baseline with every bug, one squashed
  commit); working names until all exist, numbers by rank at the end. (4) Independence held by rule and by
  test: the program builds and flies with every bug in; no two bugs share a readout, a function or a chain of
  values; one build with all bugs and one per single fix, each symptom checked.
- *What the port raises that the Python program did not*: the 355 gtests and 388 Python tests name a planted bug
  the moment they are run (proposed: the intern branch leaves out the tests a bug fails, the fix branch brings
  them back as its proof); the frozen Python is a line-for-line reference for ported logic (proposed: leave it,
  count it in the score); the windows are Python and the fixes are to be C++, so each of Kevin's descriptions,
  written for the old program, keeps its symptom and gets a C++ cause, its wording changed where a menu moved
  (the radar modes are chosen in the radar window now, not the MFD); the quirks kept from the Python on purpose
  (ICD README section 2) must not be mistaken for SSTRs.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-11-29 - Kevin's answer to the rubric; the Bitbucket hand-over list - by Kevin's agent
- *What*: Kevin agreed with the entry above ("definitely on the right track", "everything else looks good") and
  set nothing in stone: the point categories are a guide to be bent as his descriptions come, fix and knowledge
  above all having more shades than a table holds. The tests that give answers away are a matter for the day
  the work moves to the interns' Bitbucket repository, not for this fork, which he repeated is no concern:
  section 1 now holds the list for that day. No code changed.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-11-29 - the first SSTR description investigated: "No Initialization of Radar Systems" - by Kevin's agent
- *What*: Kevin dropped the demo bug (no SSTR-000, section 8) and sent the first description: at start-up the
  radar initialization sequence fails and not all radars are initialized; his two screenshots are the old
  Python program's log (actual: no radar line; expected: one "... radar ... initialized" line for each of the
  five and "All radars initialized successfully"). He asked whether it can be reproduced at all. Investigated;
  a proposal put to him; no code changed, nothing built into the repository.
- *How*: two Opus 5.5 subagents (section 4.9), read-only on the repository: one mapped the radar computer's
  start-up in the C++, the other rebuilt the optimised preset (156 steps, exit 0) and flew four headless demos
  on port base 50200 with the prompt beside two of them (all exit 0, 0 overruns), capturing the console, the
  logs and `status radar`. The agent read `main.cpp` and `sar_radar.cpp` itself and the old SSTR-001 from the
  bundle. Section 6 has the findings (its "SSTR authoring" lines).
- *What was found*: the screenshots' lines came from the Python messaging deleted in unit 29; nothing prints a
  line per radar today, and the partitions' logs are empty under the demo. In the C++ a radar cannot fail to
  start in a way that lasts: `init_logic` is one `&&` chain of five `init()` calls that all return OK, the first
  `step()` makes a radar NORMAL, and any command or mission allocation overwrites the state. Leaving one
  `init()` out today gives a radar that starts in STANDBY and half works: no honest symptom.
- *Proposed to Kevin, not decided*: 1 point (reach 1, trail 1, disguise 2, fix 1, knowledge 1). Two additions
  to the clean code first: (1) the radar computer reports its start-up, a line per radar and "all radars
  initialized", shown when the program is started; (2) a radar that was never initialized stays out of service
  (takes no mode, does no work) instead of half working. Then the bug: the SAR radar's line missing from the
  start-up list in `partitions/radar/src/main.cpp`, one line to add by copying its neighbours. Seen at launch:
  four radar lines, not five; `SAR off` on the dashboard for the whole flight while the other four come on; the
  radar window's SAR buttons do nothing; no SAR picture on the MFD. Only the SAR, as in the Python-era ticket,
  because every radar out would block every other radar ticket: so no other SSTR may need the SAR (to be watched
  as the descriptions come). To be settled while building: that the fault does not reach the avionics table's
  one radar LRU. New screenshots will be needed from the port; the agent can make them.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-11-29 - the first SSTR built: radar-init (the radar start-up report; only the weather radar brought online) - by Kevin's agent
- *What*: Kevin said to build it, his way: only the weather radar initialized at start-up, no line for the
  targeting, TFR, SAR or AEWC radars, as in the Python-era fix he pasted (`radarControl.py`: the fix added the
  same `create_radar` line for the four). He doubted the "safety rule" of the proposal, and set a standing rule:
  before anything of an SSTR is pushed, he is told the bug, its file and its solution and shown new expected and
  actual pictures (section 8). So this entry describes work that is **local on Kevin's machine until he
  agrees**.
- *The clean code first* (`cd811d0`, on `port/cpp`): `partitions/radar/src/main.cpp` gains `start_radars()`,
  called once after `init_logic`: a `bring_online(name, flag)` line for each radar (weather, targeting, SAR,
  terrain-following, AEWC: the Python factory's order), each printing `radar: <name> initialized`, then
  `radar: all radars initialized` if all five flags are set, printed with or without `--quiet` and flushed. A
  radar that is not online is not stepped (`stepped()`): it stays as `init()` left it, INITIALIZING, healthy,
  mode NONE, until a mode command or the mission phase's allocation takes it out of INITIALIZING, and is stepped
  from that frame on. No radar class, no ICD message changed. `fmofp_demo` prints `start-up report:` and the
  partitions' log lines once, before its first dashboard line. New `test_radar_startup.py` (the six lines first,
  even with `--quiet`; all five radars NORMAL under the controller); `test_demo` asserts the report; a paragraph
  in `ofp/README.md`, a row in the ICD README's section 2.
- *The safety rule of the proposal is gone*: a radar left out does not stay out of service. With four radars
  left out that would have blocked every other radar ticket (rule 1). They wait and wake instead.
- *The bug* (`sstr/radar-init/bug`, `c6c0011`): the four `bring_online` lines after the weather radar's removed.
  *The fix* (`sstr/radar-init/fix`, `f389e92`): the four lines back; `git diff` of the clean commit and the fix
  branch is empty.
- *How*: Opus 5.5 subagents (section 4.9): one built the three commits to a written design and flew the
  evidence, one painted the two pictures. The agent read every diff, the gate log and the pictures itself.
- *Evidence, bug build against clean build*: the report has one line against six. With no scripted events at
  6 s: RT 9's TERM_STATUS and the TFR, SAR, targeting and AEWC statuses INITIALIZING (healthy 1, mode NONE),
  weather NORMAL; clean: all NORMAL. The dashboard's first line reads `TGT INITIALIZING | AEWC INITIALIZING | SAR
  INITIALIZING` (the TFR field prints "off" for mode NONE either way). `do sar STRIPMAP` from the prompt: NORMAL
  STRIPMAP and a first image within 3 s on both builds, the other three still INITIALIZING on the bug build. The
  scripted flight at 8 s: all five operating on both (INGRESS wakes them at frame 80). `AVN NOMINAL 0/11 faults`
  in all four pairs of flights; the CAS field the same without events (with events its first warning moves
  between 3 s and 6 s from run to run on the same build: the plant's seed, not fixed in these flights).
- *What still differs on a woken radar*: its first block goes out empty in the frame it wakes, in the new mode
  (a clean radar sent its empty block at start-up), so `test_targeting_e2e` sees one empty TARGET_SEARCH block;
  the SAR waits up to a second for the next ground scene; a self test asked of a waiting radar stays in progress
  until it wakes; the AEWC's sector ages differ by one frame. All within about a second of the first command.
- *Warnings / lessons*: section 6's new "SSTR authoring" lines. Not run: the lint (no clang-tidy on this
  machine) and `linux-asan`: CI's when this is pushed.
- *Files*: `B20SS/ofp/partitions/radar/src/main.cpp`, `B20SS/fmofp_demo/demo.py`,
  `B20SS/fmofp_bus/tests/{test_radar_startup.py (new), test_demo.py}`, `B20SS/ofp/README.md`,
  `B20SS/icd/README.md`; `sstr/LEDGER.md` (new: the ledger of every SSTR), `sstr/radar-init/{README.md,
  actual.png, expected.png}` (new); this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on the clean commit: Python 390 OK (was 388), ctest 2/2,
  cppcheck clean, load unchanged (111 messages, 8784 us). On the bug branch 6 of the 390 fail, as they should
  (`test_demo`, both of `test_radar_startup`, `test_radar_e2e`, `test_tfr_e2e`, `test_targeting_e2e`); ctest 2/2.
  Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-11-29 - radar-init reviewed by Kevin and pushed - by Kevin's agent
- *What*: Kevin was told the bug, its file and its solution and shown the two pictures, and approved ("very
  well done! go ahead and push the changes"). Pushed: `port/cpp` (the start-up report `cd811d0`, the ledger and
  write-up `54706f2`, this entry), `sstr/radar-init/bug` (`c6c0011`) and `sstr/radar-init/fix` (`f389e92`). The
  helper branch `sstr/prep/radar-startup` (the same commit as `cd811d0`) deleted locally, never pushed. `main`
  was not moved (it is where it was brought on the morning of 2026-11-29).
- *CI*: the workflow runs on `port/**` and `main`, so the push of `port/cpp` starts a run (the first with the
  start-up report: its lint and `linux-asan` jobs are the checks this machine could not make); the `sstr/*`
  branches start none. To be recorded.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK for this entry; the code's gate is the entry above. Meter unchanged,
  37.5 / 37.5 = 100 %.

### 2026-11-29 - the second SSTR description investigated: "Navigation Display Missing Cardinal Directions" - by Kevin's agent
- *What*: Kevin's second description: on the MFD in Navigation mode the cardinal direction indicators are
  absent (his pictures: the page with and without N, E, S, W around the compass circle). Investigated by an
  Opus 5.5 subagent, read-only; a proposal put to Kevin; nothing built, no code changed.
- *CI of the first SSTR*: `713f128` run 46289537611 all twelve jobs green, the lint, `linux-asan` and the
  coverage floors over the radar computer's new start-up code among them.
- *What was found*: the page is `MultiFunctionDisplay.draw_nav_page` in the frozen `mfd.py` (709-807), the page
  the window opens on. It reads no data: a title, a circle, and `points = [("N", 0), ("E", 90), ("S", 180),
  ("W", 270)]` drawn at fixed places, never turned by heading. Nothing in the port feeds it and nothing computed
  in C++ reaches it. The holographic MFD's navigation mode has no compass at all. The Python-era ticket was
  SSTR-002, 1 point: that list made empty. No test would notice the letters missing.
- *Ledger check*: no clash with `radar-init` (another file, another readout). The old SSTR-003 (the same page's
  circle) is likely to follow: if both are built on a live page they need separate fields and functions.
- *Proposed to Kevin, his choice between two ways*: (A, recommended, as he agreed on 2026-11-29 that fixes belong
  in the C++) make the page live first: the FMS computes a compass rose from the true heading it already
  carries (where each of N, E, S, W lies from the nose, with its validity), a new small message relayed to the
  MFD (ICD v1.30), and the MFD window draws the letters from it through a subclass, where the bus vouches for
  them; at heading 000 the page looks exactly as his expected picture and the letters turn with the aircraft.
  Then the fault in the FMS's C++ (the rose never marked valid, or the like: one line, one file). Score: reach 1,
  trail 3 (the window is Python, the cause one hop away in the computer that feeds it), disguise 2, fix 1,
  knowledge 1 = 8, the bottom of 2 points. (B) plant it in `mfd.py` as SSTR-002 did: 1 point, a day less work,
  and a ticket that teaches no C++. His answer also sets the default for the other display tickets.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-03 - Derek's machine set up; the gate green; the flight simulator kept on its own branch - by Derek's agent
- *What*: the first session on Derek's machine (2026-11-17, Windows 11): section 5's setup (Python 3.13 and
  MSYS2 by winget, section 6's notes), then `verify.sh` until green. One finding: cppcheck 2.22 reports
  `shadowFunction` on `remote_terminal.hpp`'s `set_bit` parameter, renamed `word` (section 6). Paused, then
  resumed 2026-12-03 after units 33-38 and the SSTR work had landed; nothing of this session was pushed before.
- *The flight simulator*: Derek's units (a JSBSim flight model behind `--fdm jsbsim` beside unit 36's
  `--dynamics`, fly-by-wire in the C++ FCS, a CesiumJS out-the-window view with pilot input over the bus, a B-2
  flying-wing model, terrain around Tinker AFB) are planned and tracked in `FLIGHT_SIM.md` on `port/flight-sim`,
  not in section 2 (section 8). Each finished unit lands here as one green commit and is logged here then.
- *Files*: `B20SS/ofp/bus/include/fmofp/bus/remote_terminal.hpp` (one parameter renamed), this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on 2026-11-17 at `6b45b36` plus the rename: Python 329
  OK in 71 s, ctest 2/2, cppcheck clean, load 111 messages for 25 terminals, 8680 us. On `86e4c61` plus the
  rename, 2026-12-03: OK again, Python 390 OK in 98 s, ctest 2/2, cppcheck clean, load 111 messages, 8784 us. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - main's four Python fixes checked against the port; C24.1 fixed in the C++ FMS; a production-readiness analysis - by Alee's agent
- *What was asked*: rebase `port/cpp` onto Alee's Bitbucket `main` so it carries `main`'s four bug fixes, then
  analyse what `port/cpp` needs before a production release.
- *No rebase*: `main` is not an older `port/cpp`. Its merge `3901012` kept `main`'s own all-Python code, so
  replaying `port/cpp`'s 142 commits onto it would conflict throughout. Section 0.5 also forbids rewriting this
  branch and editing the frozen Python. Each fix was checked on its own instead:
  - `57ed6b9` (precipitation never reached the database) is already here: it is the same commit as `4c25f52`,
    merged 2026-11-02.
  - `9be7a4d` (storm cells in surveillance mode) is a bug of the frozen `weather_radar.py`. The C++ weather radar
    does not have it.
  - `f24695d` fixed a test deleted in unit 29.
  - `5d20da5` (C24.1, empty FMS commands reported SUCCESS) **was in the C++ too**, and is fixed here.
- *The fix*: `FMS_ATTITUDE_CMD` with no `*_present` bit, and `FMS_NAV_UPDATE_CMD` with no target present, answered
  COMPLETED. The empty attitude command also marked every attitude SSM NORMAL. Both now answer `REJECTED_INVALID`
  and change nothing, as `FMS_CONTROL_CMD` with neither thrust nor gear already did. A field of value 0 that is
  present is still a command. No message changed (ICD v1.29). The departure is a new row in ICD README section 2.
- *The analysis*: `PRODUCTION_READINESS.md` at the repository root lists 19 findings by priority. For both
  humans:
  - what "production" means, given that the kept Python defects are the intern ticket supply;
  - the proprietary `LICENSE` beside bundled GPL PyQt6;
  - BIT that can never fail (no partition sets `bit_.failed`);
  - no Windows leg for the C++ in CI;
  - no supervision or restart of the processes.
- *Files*: `B20SS/ofp/partitions/fms/src/flight_management.cpp`, `B20SS/ofp/tests/flight_management_test.cpp`
  (`FlightManagement.CommandsWithNoFieldPresentAreRejected`), `B20SS/icd/README.md` (section 2), `PRODUCTION_READINESS.md`,
  this file (sections 6 and 7).
- *Tests and numbers*: on `e05ce14`, Windows 10, `windows-ucrt64`, Python 3.10 (`PY_PYTHON=3.10`):
  - build clean under `-Werror`;
  - `ofp_tests` green except the five `Udp.*` gtests, red only because Windows reserved this machine's UDP
    58041-58140 (section 6);
  - cppcheck clean, the full target before the fix and the changed file after it;
  - `verify.sh icd py load` OK: Python 390 OK in 143 s, load 111 messages for 25 terminals, 8784 us.
- *Flaky*: two full Python runs before the fix each failed one timing-dependent end-to-end test, a different one
  each time: `test_display_e2e`'s fuel total still exactly 40000, then `test_sar_e2e`'s controller exiting 1 under
  `--strict`. The run with the fix was green.
- *Meter*: unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - production punch list, phase 1: the nine quick fixes - by Alee's agent
- *What was asked*: Alee turned `PRODUCTION_READINESS.md` into a punch list kept on Alee's machine (not committed),
  then asked for its phases 1 to 8 to be addressed. This entry is phase 1; phase 0 (what "production" means, the
  license, platforms, the source of truth between Bitbucket `main` and `port/cpp`, the frozen Python's future,
  versioning) is the humans' and was not touched. One commit per item, on `port/cpp-main-fixes` (= `port/cpp`
  plus these), CI to be recorded after the push.
- *Q1, `6129147`*: `UdpSocket::local_port()` (getsockname after the bind, POSIX and Winsock); the `Udp` gtests bind
  port 0; `ofp/tests/free_port_base.hpp` gives the bus controller's (52000) and the socket loop's (52300) gtests a
  free base, as `_support.free_port_base` does for Python. ctest was red on this machine for the reserved range.
- *Q2, `a7fd462`*: `fmofp_demo` binds `port_base + 1` to `+ 34` before anything starts (`blocked_ports`), and on a
  clash names the ports, the `netsh` command on Windows and a free base (`free_port_base`, `port_advice`), exit 2.
  The 20 C++ programs' message reads "(port N in use, or reserved by the OS?)".
- *Q3, `08c36d2`*: ruff over all of `B20SS` in both CI files, no flags (the Bitbucket step had drifted: its own
  `--select` and `--exclude`). 27 findings: 25 unused imports or placeholder-less f-strings (`--fix`), and
  `__TOOLS__/nameAddXML.py` logging through an undefined `logger`.
- *Q4, `6cd8b6a`*: `.gitattributes` `eol=lf` for the five generated ICD files (section 6 updated on all three
  machines' lines).
- *Q5, `93bc20e`*: `verify.sh` picks a Python that imports the requirements (`PYTHON` overrides) and prints it.
  This file had said on 2026-12-05 that `py` here is "3.14 without the requirements": wrong, it is the free-threaded
  3.14t; the regular 3.14 has them, as the older line for this machine said. Corrected in section 6.
- *Q7 and Q8, `55506e7`, `94986b6`*: an Opus 5.5 subagent audited every command handler (read-only; its claims
  checked here against the code and the generated decoders). Nothing is reachable from the bus (scaled doubles,
  `kInvalidEnum`), and no empty-command fault is left beyond C24.1. Six handlers took or mis-answered a direct
  caller's non-finite value or undefined enum (PWR, ECS, FSF, the weather and TFR mode commands, AVN FORCE_FAULT,
  the FMS maneuver echo): each refuses now, with a gtest. cppcheck then found the two radar checks left always
  true (`94986b6`). ICD README section 2: a row for the audit, one for Bitbucket `main`'s two Python-only fixes.
- *Q6, `c1428c5`*: the root README rewritten for the port (fork URL and badge, the Windows quick start from clone to
  demo, the gate, the layout, the documents, the license question).
- *Q9, `95f3d0f`*: `--version` on `fmofp_bc`, the 18 partitions and the stub ("fmofp_fms 0.1.0 (commit ..., ICD
  1.29 DRAFT)"), from `fmofp/version.hpp`, written at every build by `cmake/version.cmake` (git describe, or HEAD
  read from the repository's files where the MSYS2 shell has no git; rewritten only on change). The demo prints the
  controller's line and names any program built otherwise. The release stays CMake's 0.1.0 until D6.
- *Warnings / lessons*: inserting a test class above a decorated one moves the decorators onto it (both new demo
  tests were skipped until the `@needs` went back to `DemoRunTest`). `sed -i` would turn the CRLF sources LF:
  scripted edits read and write bytes. Git for Windows is under `D:\Git` on this machine, not `Program Files`.
- *Files*: `ofp/osal/{include/fmofp/osal/udp.hpp, src/udp_posix.cpp, src/udp_win32.cpp}`,
  `ofp/tests/{free_port_base.hpp (new), osal_test.cpp, rt_process_test.cpp, bus_controller_test.cpp}`, six
  partitions' sources and their tests, every `main.cpp` (the bind message, `--version`), `ofp/cmake/version.cmake`
  (new), `ofp/CMakeLists.txt`, `ofp/partitions/CMakeLists.txt`, `ofp/bc/CMakeLists.txt`, `fmofp_demo/demo.py`,
  `fmofp_bus/tests/test_demo.py`, 13 Python files of the ruff sweep, both CI files, `.gitattributes`,
  `B20SS/verify.sh`, `README.md`, `icd/README.md`, this file.
- *Tests and numbers*: `bash B20SS/verify.sh` with no variable set, on `c1428c5`: OK (icd cpp py load), Python
  `py -3.14`, 393 OK in 134 s (was 390: `VersionTest` 1, `PortCheckTest` 2), ctest 2/2 (368 gtests, was 360 with 5
  red here), cppcheck clean, load 111 messages for 25 terminals, 8784 us; `lint: OK (44 flight sources, no
  finding)`; `ruff check B20SS` clean. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - every SSTR in C++; the SSTR method written down for both agents; nav-cardinals claimed - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, the pull brought Derek's and Alee's thirteen commits
  (`583f96e` to `3ac81b2`: Derek's machine, the C24.1 fix in the FMS, the production-readiness analysis, the
  punch list's nine quick fixes), every change to this file read, upstream unchanged; the five generated ICD
  files checked out again once for the new `eol=lf` rule. Then three things, no code changed in any of them:
  (1) Kevin's decision that every SSTR is debugged in C++ (section 8; the agent had gone as far as accepting a
  few Python display tickets on 2026-11-29: withdrawn). (2) Kevin: Alee will author SSTRs too, with his own
  agent: **section 9** is the method written down, and `sstr/LEDGER.md` gains a claims table. (3) The second
  ticket, `nav-cardinals`, is claimed there and is being built on Kevin's machine: not in this commit.
- *nav-cardinals so far* (local, unreviewed): the first design, a new `FMS_COMPASS_ROSE` message relayed to the
  MFD, could not be made: **RT 13 has no free receive subaddress** (1 to 29 are all its own or broadcasts it
  hears; the builder stopped and said so before changing anything). The rose rides in `FMS_FLIGHT_DATA`
  instead (`rose_ssm` in a spare of word 1, four new words), which the MFD already hears; ICD v1.30 is reserved
  for it in the claims table.
- *Warnings / lessons*: this commit was made in a scratch worktree at a detached `origin/port/cpp` and pushed
  as `HEAD:port/cpp`, because the main tree was on the builder's local branch with work in progress; the local
  `port/cpp` was then moved to it. The builder's three local branches are rebased onto it before their review.
- *Files*: this file (sections 1, 7, 8, the new section 9), `sstr/LEDGER.md` (the claims table).
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - the second SSTR built: nav-cardinals (ICD v1.30, the FMS's compass rose; the cardinal points missing) - by Kevin's agent
- *State*: **local on Kevin's machine, awaiting his review** (section 9.2 rule 3). The entry after this one will
  say when it was pushed; until then `origin` has none of it but its claim.
- *The clean code first* (`beef5ad`, ICD v1.30): `FMS_FLIGHT_DATA` (and its broadcast copy) grows from 21 to 25
  words: `rose_ssm` in a spare of word 1, `rose_north`, `rose_east`, `rose_south`, `rose_west` coded like the
  heading: where each cardinal point lies, clockwise from the nose. In the FMS, `bearing_from_nose(point,
  heading)` (declared in the header) and `FlightManagement::fill_compass_rose()`, called where the flight data is
  filled: NO_COMPUTED_DATA without a fresh, usable, finite heading, else the four points and NORMAL. The standard
  MFD (CLASSIC and NIGHT) is built as a subclass whose `draw_nav_page` is the frozen method with its fixed
  `points = [...]` replaced by a read of the bus (`fmofp_display/nav_rose.py`; `holographic.rewrite_methods`
  gained a "calls" kind, counted like the others; the frozen file not edited): the letters turn with the
  heading and none is drawn while the rose is not NORMAL. The holographic MFD has no compass and is untouched.
  Tests: gtests for the rose and the wrap; feed, render and display e2e tests; `test_compass_rose_e2e` (the
  plant's heading held at 90: north reads 270). A paragraph in `ofp/README.md`, the manual's MFD chapter, the
  ICD README (v1.30 paragraph, a section 2 row, the table, the revision row).
- *Why not its own message*: the first design was `FMS_COMPASS_ROSE` relayed to the MFD; the builder found RT 13
  has no free receive subaddress and stopped before changing anything (section 6).
- *The bug* (`sstr/nav-cardinals/bug`, `ca16f68`): in `fill_compass_rose()` the comment, the four assignments
  and the NORMAL line deleted: six lines, one file. The function checks the heading and ends; the message
  carries zeros with `rose_ssm` FAILURE_WARNING on every frame; the MFD draws the circle and no letter. In the
  spirit of the Python-era fix Kevin pasted (the block that draws the letters deleted, to be written back from
  patterns nearby). *The fix* (`sstr/nav-cardinals/fix`, `d868734`): the six lines back; the diff of the clean
  commit and the fix branch is empty.
- *Points*: 2, the top of the band: reach 1, trail 3, disguise 3, fix 2, knowledge 2 = 11.
- *How*: an Opus 5.5 subagent built to a written design, was redirected once (the subaddress), and ran the
  evidence; the agent read the diffs, the gate log, the bug build's test logs and the three pictures itself. The
  three branches were built on `ac02972` and moved onto `aafc640` (documents only between the two) with
  `git rebase --onto`; the gate was run before the move, `verify.sh icd` after it.
- *Evidence, bug build beside clean build*: `msg FMS_FLIGHT_DATA` at 6 s flying north: clean `rose_ssm` NORMAL,
  0 / 90 / 180 / 270; bug FAILURE_WARNING, four zeros; heading and its SSM the same in both. Forty-second scripted
  flights: the dashboard's fields alike, `AVN` identical second by second, 25/25 answering; values differ only by
  the plant's draws (no seed given). Three pictures grabbed from the real MFD window: with the letters, without,
  and turned at heading 045.
- *Together-check with `radar-init`* (section 9.6, by hand): both bugs in: one `radar:` line and FAILURE_WARNING;
  each fixed alone: only its own symptom gone; clean: neither. The radars operating by 6 s in all four.
- *Warnings / lessons*: section 6's four new lines. `test_display_e2e` stops at the rose's assertion on the bug
  build, so its later checks did not run there. The main tree's two build folders hold v1.30 binaries, which is
  what the local `port/cpp` is now.
- *Files*: `B20SS/icd/{fmofp_icd.xml, README.md, ICD_TABLES.md}`, `B20SS/fmofp_bus/icd/*.py`,
  `B20SS/ofp/partitions/fms/{include/fmofp/fms/flight_management.hpp, src/flight_management.cpp}`,
  `B20SS/ofp/tests/{flight_management_test.cpp, icd_messages_test.cpp}`, `B20SS/fmofp_display/{nav_rose.py (new),
  holographic.py, app.py, systems_feed.py}`, `B20SS/fmofp_bus/tests/{test_compass_rose_e2e.py (new),
  test_display_e2e.py, test_display_feeds.py, test_display_render.py, test_messages.py}`, `B20SS/ofp/README.md`,
  `B20SS/FMOFP_User_Manual/08_Multi_Function_Display.md`; `sstr/LEDGER.md`, `sstr/nav-cardinals/{README.md,
  actual.png, expected.png, expected_heading_045.png}`; this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on the clean commit: Python 397 OK (was 393), ctest 2/2
  (370 gtests, was 368), cppcheck clean, load 111 messages for 25 terminals, 8760 us (was 8784: the phases moved).
  On the bug branch: one gtest and two Python tests fail, as they should; it builds clean under `-Werror` and
  cppcheck finds nothing. Not run: the lint and `linux-asan` (CI's, at the push). Meter unchanged,
  37.5 / 37.5 = 100 %.

### 2026-12-05 - nav-cardinals reviewed by Kevin and pushed; two rules from his review - by Kevin's agent
- *What*: Kevin was told the bug, its file and its solution and shown the three pictures. He asked to see the
  helper too, which became section 9.2's rule 8 (what the intern must write, the code must let them work out;
  the review quotes those pieces), and asked for a suggested title and description for the port on every SSTR,
  done and to come (rule 9; both write-ups have theirs). He then approved ("looks very good well done") and,
  asked, gave the word ("Yes, push it"). Pushed: `port/cpp` (the compass rose `beef5ad`, the ledger and
  write-up `605b5df`, the two rules' commits `a7ed703` and `862f36f`, this entry), `sstr/nav-cardinals/bug`
  (`ca16f68`) and `sstr/nav-cardinals/fix` (`d868734`). The helper branch `sstr/prep/nav-rose` (the same commit
  as `beef5ad`) deleted locally, never pushed. `main` was not moved.
- *Before the push*: `git fetch`: nothing new on `origin` since `aafc640`, and the only other SSTR there is
  `radar-init`, which the together-check of the entry above already had in.
- *CI*: the push of `port/cpp` starts a run, the first with ICD v1.30: its lint and `linux-asan` jobs are the
  checks this machine could not make. To be recorded.
- *Files*: this file, `sstr/LEDGER.md`.
- *Tests and numbers*: `verify.sh icd` OK for this entry; the code's gate is the entry above. Meter unchanged,
  37.5 / 37.5 = 100 %.

### 2026-12-05 - the third SSTR description: "Navigation Display Missing Compass Presentation": a clash, put to Kevin - by Kevin's agent
- *What*: Kevin's third description: on the MFD in Navigation mode the compass presentation is absent (his
  pictures: the page empty under its title; the page with its circle and four letters). Nothing built, nothing
  claimed: section 9.2 says a clash and a ticket without an honest C++ cause are both told to the human first.
- *The clash* (the ledger's independence table): the symptom is on the page `nav-cardinals` owns the letters
  of. A bug that removed circle and letters would keep the letters away after `nav-cardinals` is fixed: one
  ticket would need the other. So this ticket can own only the circle.
- *No C++ behind the circle today*: `draw_nav_page` draws it at a fixed size from nothing (section 6). The
  Python-era ticket was the old SSTR-003 (`compass_rect = QRectF()`).
- *Proposed to Kevin, not decided*: (A, recommended) keep two tickets. First make the circle mean something a
  computer decides: the navigation display's range ring, its range scale (10 to 160 nm) chosen by the mission
  computer from the distance to the next waypoint and carried in the eight spare bits of `MSN_STATUS`, which
  the MFD already hears (ICD v1.31, no message or word added); the MFD draws the ring, with its range, only
  while the mission computer vouches for a scale. Then the fault in the mission computer's C++ (one wrong
  condition: the scale is never vouched for), in another partition, message and function than `nav-cardinals`.
  About 2 points (reach 1, trail 3, disguise 2, fix 1, knowledge 2 = 9). Suggested title: "Compass Ring Missing
  on MFD Navigation Page". (B) join it with `nav-cardinals` into one ticket, "the compass presentation is
  absent", two causes in two computers, about 5 points, 19 tickets in all. (C) leave it out.
- *Found while weighing it, for every ticket that shares a window with another*: the interns' copy has every
  bug in, so on that copy this page shows nothing (Kevin's "actual" picture exactly), and one ticket's fix
  brings back only its own part. The expected and actual pictures the interns are given must be taken from
  the all-bugs build with and without that one fix, when all the tickets exist; the pictures made at each
  ticket's review are single-bug pictures for the review.
- *CI*: `41c53fe` (the push of `nav-cardinals`) run 47576390284 in progress when this was written; `aafc640`
  run 47571148695 green.
- *Files*: this file.
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - the third SSTR built: nav-ring (ICD v1.31, the navigation display's range ring; the scale vouched for the wrong way round) - by Kevin's agent
- *State*: **local on Kevin's machine, awaiting his review** (section 9.2 rule 3). The entry after this one will
  say when it was pushed; until then `origin` has none of it but its claim (`92eb731`).
- *Between the last entry and this one*: Kevin told how the interns will work (section 8: a shared parent
  branch per team of up to four; tickets handed out by number, the same to every team), which became section
  9.2's rules 10 and 11 and the merge check of 9.6; then chose "Separate ring ticket".
- *CI*: `41c53fe` (the push of `nav-cardinals`, the first run with ICD v1.30) run 47576390284 all green, the
  lint and `linux-asan` among them; `698e6a2` run 47576743348 green.
- *The clean code first* (`e506863`, ICD v1.31): `MSN_STATUS`'s eight spare bits (word 7, bits 7-0) are
  `nav_range`, the navigation display's range scale in nm; no word, message or relay added, the load unchanged.
  In the mission computer: `nav_display_range(route_active, distance_nm)` (declared in the header with its
  constants: the smallest of 10, 20, 40, 80, 160 that holds the distance to the next waypoint, 160 beyond, 40
  with no waypoint ahead or a distance that is not finite or is negative) and, as the last statement of
  `fill_status()`, the scale vouched for only while the computer is running (NORMAL or DEGRADED), else
  `kNavRangeNone` (0). The standard MFD's Navigation page draws its ring only while its `BCAST_MSN_STATUS` is
  fresh with a range above 0, and then a label (`10 NM`) at the ring's lower right
  (`holographic.rewrite_methods` gained a "guards" kind; `nav_rose.py`; the frozen file not edited; the letters'
  rewrite untouched and independent). Tests: gtests for the scale and the vouching; feed, render (all four
  combinations of letters and ring), display e2e and mission e2e tests. `ofp/README.md`, the manual's MFD
  chapter, the ICD README (v1.31 paragraph, a section 2 row, the table, the revision row).
- *The bug* (`sstr/nav-ring/bug`, `9e12b7e`): that statement's two outcomes exchanged
  (`running ? kNavRangeNone : nav_display_range(...)`): one line, one file, the comment above it left saying
  what it should do. A running mission computer sends 0 and the MFD draws no ring and no label; the letters
  stay. *The fix* (`sstr/nav-ring/fix`, `ac00427`): the outcomes back; the diff of the clean commit and the fix
  branch is empty.
- *Points*: 2: reach 1, trail 3, disguise 2, fix 1, knowledge 2 = 9. Suggested title for the port: "Compass
  Ring Missing on MFD Navigation Page" (the write-up has the description).
- *How*: an Opus 5.5 subagent built to a written design and ran the evidence; the agent read the diffs, the
  gate log, the bug build's test logs and the three pictures itself. `origin` had not moved, so no rebase.
- *Evidence*: `msg MSN_STATUS` at 6 s of a scripted flight: clean `nav_range = 10`, bug 0, the state NORMAL in
  both; with `--no-events` clean 40, bug 0. Forty-second flights, bug beside clean: the dashboard's fields
  alike, `AVN` identical every second, 25/25 answering; the differences are the plant's draws (no seed). Three
  pictures from the real MFD window: ring, label and letters; letters only; with all three bugs in, nothing
  under the title (Kevin's original "actual").
- *Together-check and merge check* (section 9.6, by hand; three tickets now): four builds, the three probes on
  each: clean out/out/out; this bug alone out/out/in; all three in/in/in; all but this one in/in/out. Both
  earlier bugs cherry-picked without conflict. The three reference fixes applied as patches to the all-bugs
  tree in all six orders, each exactly, the result the clean tree each time.
- *Warnings / lessons*: section 6's five new lines. On the bug build `test_engine_e2e` failed once on one
  unanswered plant poll (a 46 ms frame) and passed alone: a timing flake, not the bug's. The vouching statement
  is 118 columns (the file already has 51 lines over the format's 100). The main tree's two build folders hold
  v1.31 binaries, which is what the local `port/cpp` is.
- *Files*: `B20SS/icd/{fmofp_icd.xml, README.md, ICD_TABLES.md}`, `B20SS/fmofp_bus/icd/*.py`,
  `B20SS/ofp/partitions/mission/{include/fmofp/mission/mission_computer.hpp, src/mission_computer.cpp}`,
  `B20SS/ofp/tests/{mission_computer_test.cpp, icd_messages_test.cpp}`, `B20SS/fmofp_display/{holographic.py,
  nav_rose.py, systems_feed.py}`, `B20SS/fmofp_bus/tests/{test_display_e2e.py, test_display_feeds.py,
  test_display_render.py, test_messages.py, test_mission_e2e.py}`, `B20SS/ofp/README.md`,
  `B20SS/FMOFP_User_Manual/08_Multi_Function_Display.md`; `sstr/LEDGER.md`, `sstr/nav-ring/{README.md,
  actual.png, expected.png, actual_all_bugs.png}`; this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) on the clean commit: Python 400 OK (was 397), ctest 2/2
  (372 gtests, was 370), cppcheck clean, load 111 messages for 25 terminals, 8760 us (unchanged). On the bug
  branch: one gtest and two Python tests fail, as they should; it builds clean under `-Werror` and cppcheck
  finds nothing. Not run: the lint and `linux-asan` (CI's, at the push); the NIGHT theme in a live window.
  Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - nav-ring reviewed by Kevin and pushed - by Kevin's agent
- *What*: Kevin was told the bug, its file and its solution, shown what the intern has to go on (the comment
  above the line, the header's constants and helper, the field's description, the prompt's `state = NORMAL`
  beside `nav_range = 0`), the suggested title and description, and the three pictures, and gave the word
  ("Yes, push it"). Pushed: `port/cpp` (the range ring `e506863`, the ledger and write-up `8a2253f`, this
  entry), `sstr/nav-ring/bug` (`9e12b7e`) and `sstr/nav-ring/fix` (`ac00427`). The helper branch
  `sstr/prep/nav-ring` (the same commit as `e506863`) deleted locally, never pushed. `main` was not moved.
- *Before the push*: `git fetch`: nothing new on `origin` since the claim `92eb731`, and the only other SSTRs
  there are `radar-init` and `nav-cardinals`, which the together-check and the merge check of the entry above
  already had in. No rebase.
- *CI*: `5bc91d8` run 47577045625, `9b020d2` run 47577814580, `3a8265a` run 47578532503 and `92eb731` (the
  claim) run 47578730532 all green (documents only). The push of `port/cpp` starts a run, the first with ICD
  v1.31: its lint and `linux-asan` jobs are the checks this machine could not make. To be recorded.
- *Still owed*: the together-check and merge-check script (section 9.6's last line); three tickets were
  checked by hand.
- *Files*: this file, `sstr/LEDGER.md`.
- *Tests and numbers*: `verify.sh icd` OK for this entry; the code's gate is the entry above. Meter unchanged,
  37.5 / 37.5 = 100 %.
### 2026-12-05 - production punch list, phase 2: CI and tests - by Alee's agent
- *What was asked*: "Start phase 2" of Alee's punch list (section 1). Done: C1, C2, C3, C5, C6, C7, C8. Not done:
  C4, the optimised build as a leg of the gate, which is the humans' word (section 1's waiting item 4). Phase 2
  touches no ICD and none of Kevin's claimed places (`sstr/LEDGER.md`: nav-cardinals is the FMS's compass rose).
- *C3, `c364a8d`, the flakiness*: `fmofp_bc --strict-allow N` (under `--strict`, up to N unanswered polls per
  terminal; malformed answers and overruns still fail). The 21 e2e runs that used `--strict` take
  `_support.STRICT` (allow 2); `test_bus_integration` keeps zero, and `test_timing` keeps zero but flies once more
  from a fresh start when a poll went unanswered (`first_output` keeps the first). `test_display_e2e` judges the
  fuel burn on the bus and the MFD's copy as one of the bus's values: its one failure here had the MFD holding
  the first, unburnt broadcast, which four runs under full CPU load in other processes did not reproduce (the
  in-process display threads, not the machine). `test_scenario_e2e`'s acknowledgement bound is 100 frames under
  coverage (45 seen), 25 otherwise.
- *C5, `0fd6f7b`, fuzzing*: `ofp/fuzz/`: `fuzz_transport` (decode, re-encode, decode), `fuzz_remote_terminal`
  (any series of frames into `RemoteTerminal::handle`), `fuzz_block_receiver` (descriptors and segments of any
  version and index into storage of any size). libFuzzer with clang (`linux-clang-fuzz`, every library
  instrumented, `OFP_FUZZ` in `cmake/flight_code.cmake`); otherwise `fuzz_driver.cpp` replays a fixed
  pseudo-random set under ctest (ctest 5/5 now: the two before and the three drivers), under ASan on `linux-asan`.
  200,000 inputs each here, a minute each under libFuzzer on CI: no finding. The command port's own checks after
  the decoder stay with its unit tests (they need a live controller).
- *C6, `963d8dd`, the soak*: `fmofp_demo/soak.py` (section 5.5's commands; `ofp/README.md`). **The first hour,
  here** (debug build, the training scenario every ten minutes, 180,000 frames): every C++ partition flat at 4 to
  11 MB and 75 handles, the controller at 5 MB, the plant, recorder and five display windows flat or trimmed by
  Windows; **the radar display window 432 MB after the warm-up and 1,578 MB at the hour, rising about 20 MB a
  minute** (322, 532, 572, 846, 1,043 MB at 6, 13, 20, 27 and 40 minutes), its handles flat at 223. Not yet
  diagnosed: the weather display keeps every scan's particles under new names (section 6, ICD README section
  12), and something there is not let go. A phase 4 item (punch list R6/R4 neighbourhood) and a release
  blocker. The hour's 9,901 overruns are not a measurement: the gate, a coverage run and CI watchers ran beside
  it on the debug build. Logs and databases: 44.6 MB in the hour.
- *C1, C2, C7, C8, `8e4aa13`, `4e10b6c`, CI*: new jobs `windows` (MSYS2 UCRT64 via `msys2/setup-msys2`, the
  `windows-ucrt64` preset, ctest, the port's suite on Python 3.10 and 3.13), `port-python` (the port's suite on
  3.10-3.14 against the linux-gcc binaries, handed over as a tar; the 3.12 leg under coverage with the floor) and
  `fuzz`. Coverage floor 83 %, measured 86 % (`pyproject.toml` `[tool.coverage.*]`). Bitbucket: the floor and a
  fuzz step; both files say what is GitHub-only (section 8). Failing tests become annotations
  (`run_port_suite.sh`, section 6), which is how the one CI failure of the work was read: `test_soak` naming a
  Windows path on Linux (`2e86637`).
- *How*: CI was proven on a scratch branch `port/ci-phase2` (runs 47572638381, 47573533976: red, read from the
  annotations; 47574422891: all twenty jobs green, the Windows legs in 3.5-6.1 min, the port suite's legs in
  1.9-2.8 min), then deleted. The coverage measurement used a scratch virtual environment, nothing installed
  globally.
- *Warnings / lessons*: section 6's new lines (the relink and Windows' locked `.exe`; annotations and scratch
  branches; coverage and frame tolerances). The first local gate failed to link because the soak was flying the
  same build.
- *Files*: `ofp/bc/src/main.cpp`, `ofp/fuzz/` (new), `ofp/CMakeLists.txt`, `ofp/CMakePresets.json`,
  `ofp/cmake/flight_code.cmake`, `ofp/README.md`, `fmofp_bus/tests/` (`_support.py`, 21 e2e modules,
  `test_timing.py`, `test_bus_integration.py`, `test_soak.py` new), `fmofp_demo/soak.py` (new),
  `.github/workflows/ci.yml`, `.github/scripts/run_port_suite.sh` (new), `bitbucket-pipelines.yml`,
  `pyproject.toml`, `.gitignore`, this file.
- *Tests and numbers*: `bash B20SS/verify.sh` on `2e86637` with no variable set: OK (icd cpp py load), Python
  `py -3.14`, 401 OK in 146 s (was 393: `StrictAllowTest` 2, `test_soak` 6), ctest 5/5 (368 gtests and the three
  fuzz drivers), cppcheck clean, load 111 messages for 25 terminals, 8784 us; ruff clean; CI run 47574422891 all
  twenty jobs green. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-05 - the together-check script: sstr/together_check.py and a probe.json per ticket - by Kevin's agent
- *What*: Kevin: "write the together-check script you owe" (section 9.6's last line). `sstr/together_check.py`
  (Python, standard library only; a tool for the authors, not flight code and not an SSTR): commands `list`,
  `merge`, `check --new NAME`, `matrix [--alone] [--markdown]`, `state --bugs|--fixed [--keep]`; section 9.6's
  end is its manual. Each ticket gains `sstr/<name>/probe.json` (its branches and its probe as patterns the
  output has and lacks) and a sentence in its write-up's Probe section. Sections 9.3 and 9.6 name the script;
  the ledger has a section for it with the whole table.
- *CI*: `ff9242e` (the push of `nav-ring`, the first run with ICD v1.31) run 47606353843 all twelve jobs green,
  the lint and `linux-asan` among them.
- *How it works*: nothing is cherry-picked and no branch is made. Each ticket's bug and fix are patches
  (`git diff <bug>^ <bug>`, `git diff <bug> <fix>`), applied to today's clean code in a temporary index; a
  combination of bugs becomes a commit no branch points at (`git commit-tree`), checked out in one scratch
  worktree whose one optimised build is reused from state to state. The merge check applies the fixes to the
  all-bugs tree as exact patches and merges them as commits (`git merge-tree --write-tree`), in every order up
  to five tickets and in shuffled orders from a printed seed beyond. A flight is the headless demo for twelve
  seconds or more; from its fifth second the prompt is asked each probe's command, one after another.
- *How it was built*: an Opus 5.5 subagent to a written design (section 4.9); the agent read the whole
  script, ran its own small checks of the pieces the subagent had not run (the orders past five tickets, the
  probe reader, the path rule), ran `list`, `merge`, `state` with `--keep`, a reused tree and
  `check --new nav-ring` itself, and changed one thing: `matrix` runs the merge check first too.
- *Proof* (the subagent's runs, their outputs read by the agent): `merge`: six of six orders as patches and as
  merges. `matrix --alone`: eight states, every cell as the hand-run check of the entries above had it, 5.8
  minutes (the first build 131 s, the seven after it 5 to 6 s each, 22 s a flight). Three planted failures
  caught, each exit 1: a fake ticket whose bug sits on `nav-ring`'s line ("the bug of nav-ring does not apply
  after clash ... two bugs collide"); a fake ticket whose fix edits `B20SS/ofp/README.md` ("its fix touches
  what is not hand-written C++"); `nav-ring`'s `in` and `out` patterns exchanged (four marked cells,
  `RESULT: FAILED`).
- *Warnings / lessons*: section 6's three new lines. Every probe is read once, about five seconds into a
  scripted flight: a ticket whose symptom comes later or heals by then needs a per-probe delay added first.
  Not run: Linux (`os.killpg`, plain `bash`), a git older than 2.38 (the merge part is skipped there with a
  line saying so), Ctrl-C in the middle of a flight, more than five real tickets. The script is under `sstr/`,
  which ruff in CI does not read (it lints `B20SS`) and which does not go to the interns.
- *Files*: `sstr/together_check.py` (new), `sstr/{radar-init,nav-cardinals,nav-ring}/probe.json` (new),
  `sstr/{radar-init,nav-cardinals,nav-ring}/README.md`, `sstr/LEDGER.md`, this file.
- *Tests and numbers*: `verify.sh icd` OK (no flight code, test or ICD changed). Meter unchanged,
  37.5 / 37.5 = 100 %.
### 2026-12-05 - phase 2 lands on nav-cardinals and nav-ring; the optimised build joins the gate (C4) - by Alee's agent
- *What*: phase 2's ten commits rebased onto Kevin's `ff9242e` (nav-cardinals, ICD v1.30, and nav-ring, ICD v1.31,
  with their write-ups). This file's two conflicts were both appended entries (sections 7 and 8): both sides kept,
  Kevin's first. Kevin's new `test_compass_rose_e2e` took `_support.STRICT` like the other end-to-end runs
  (`c957d38`). The scratch branch `port/ci-phase2` is deleted. Alee answered C4 (section 8): `verify.sh` gains a
  `release` step, in the default run (`fast` leaves it out).
- *What the release step found on its first run*: `ctest (windows-ucrt64-release)` red right after the optimised
  build, green on its own and six times in a row after: section 6's real-time controller tests. Every ctest of
  the gate now runs once more on a failure and names the gtests that failed first (`run_ctest`).
- *Warnings / lessons*: a gate run while `verify.sh` was being edited reported a bus-load failure under an
  in-budget line (bash reads the script as it runs; section 5.4). A copy of `verify.sh` run from the scratchpad
  finds the wrong folders (it locates `B20SS` from its own path).
- *Files*: `B20SS/verify.sh`, `B20SS/fmofp_bus/tests/test_compass_rose_e2e.py`, this file (sections 1, 5.4, 7, 8).
- *Tests and numbers*: see the commit that pushed this. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-10 - production punch list, phase 3: health and built-in test - by Alee's agent
- *What was asked*: "Start phase 3" (Alee). The session of 2026-12-05 had built most of it, uncommitted, in another
  worktree on Alee's machine when its process ended; that work was copied, reviewed and finished here.
- *H1, a built-in test that can fail*: `bus::BuiltInTest` and `LinkWatch` (`bus/built_in_test.hpp`), used by all
  eighteen partitions and the radar computer's five radars. What latches a fault and what releases it: ICD README
  section 2. Two sources of a fault are narrower than they sound: only the FCS, FMS, nav, engine, flight surfaces
  and TFR have an input whose message carries an SSM to watch, and a known-answer test proves the logic has not
  changed, so it cannot fail in a correct build (an SSTR's bug may make it). The link fault covers every partition.
- *H2, the LRU table*: `LruMonitor::take_bit_results` from `AVN_BUS_HEALTH.bit_failed_mask`. **A departure from
  answer (3) of 2026-12-05 (section 8)**: mode code 19 is not polled and no ICD version is taken, because
  `TERM_STATUS` already carries the failed bit to the controller once a second. v1.32 is released.
- *H3*: the plant fills `TERM_STATUS`. *H4*: the weapon system and fire control radar probes answer ABORT.
- *H5 not done*: the fitness check's equality is `TICKETS.md`'s worked example, OFP-001; repairing it uses the
  ticket up. The humans' to answer.
- *Also in it*: CI's `net.core.rmem_max` raised for the jobs that read the bus monitor (run 47613200472: a reader
  slowed by coverage lost records). Not yet seen on CI.
- *Warnings / lessons*: a `cppcheck` left running by a stopped task fails the real-time controller test twice in a
  row, so the gate's second try does not save it: look for one before blaming the change.
- *Not checked*: the three SSTRs' branches merge without a conflict, but `together_check.py` was not run on them.
- *Tests and numbers*: `verify.sh` (icd cpp py load release) OK before `test_built_in_test_e2e` was added, Python
  409 OK on both builds; that test then passed alone on both (410 in all). ctest 5/5, cppcheck and clang-tidy
  clean, worst minor frame 8760 us. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-10 - production punch list, phase 4 (first part): the radar window's colour leak; a partition notices a lost controller - by the agent of the session on `claude/fmofp-c-port-pull`
- *What was asked*: an in-depth analysis of the repository and a repair of what keeps it from being operational and
  production-ready. Read first: `PRODUCTION_READINESS.md` (2026-12-05), section 1 and the log since. Its findings 3,
  4, 6, 9 to 13 and 16 are closed by phases 1 to 3 (checked: the gate on `30d0164`, below). **Open and not mine to
  decide**: finding 1 (what "production" means), finding 2 (the proprietary `LICENSE` beside GPL PyQt6), and so
  findings 14, 15 and 17 (releases, the 89 MB of bundled packages, the frozen Python's future). Open and left
  alone: finding 8 (the command port has no authentication; it would change the frame protocol, and the bus binds
  to loopback only), finding 7 (timing headroom: 8760 of 10000 us; `PLANT_SENSORS` as one broadcast saves about
  1 ms a frame) and the rest of finding 5 (a supervisor that restarts a partition that died).
- *The radar window's leak* (the phase 2 soak's finding, "432 MB to 1,578 MB in an hour"): found by reading, not by
  a new soak. The frozen `WeatherRadarDisplay` stores a `QColor` for every precipitation and VIL reading it draws
  (`_particle_colors`, `weather_radar_display.py` lines 2211 and 3075) and its five-second sweep
  (`_periodic_cleanup`) pops the storm cells' colours only (line 3235). `radar_feed` names each scan's readings
  anew (`wx<scan>v<version>`), so the two tables grew by a few thousand colours a scan. `fmofp_display/weather_fast.py`
  now replaces `_periodic_cleanup` too (the frozen sweep, then `prune_particle_colors`: the colours of every
  particle group that is gone are dropped); `uninstall()` puts it back; a failure in the pruning is logged once and
  never stops the sweep. The frozen file is not edited.
- *A partition notices a lost controller* (finding 5, its first half): `RtProcess` counts the time `poll()` waited
  with nothing arriving (any datagram, junk included, ends the silence); `controller_lost()` is true at
  `RtProcessConfig::lost_after`, 30 s by default; each of the 18 partitions' mains prints `<name>: no bus
  controller for 30 s, exiting` and returns 3. A launcher killed during a flight no longer leaves a day of orphans.
  `FMOFP_BUS_LOST_S` overrides the limit at `init()` (whole seconds; 0 turns it off; anything but a plain number
  is ignored): **a controller or a partition held under gdb needs it** (`ofp/docs/DEBUGGING.md`, section 5's
  table). The test stub `fmofp_rt_stub` has no check. Not done: restarting a partition that died, and a terminal
  that resynchronises when the controller restarts (ICD README section 12).
- *Evidence*: gtests for the count, the reset by any datagram, the zero limit, the default and the environment's
  eight cases; `test_weather_fast` has five new tests (the frozen sweep leaves the colours: if it is ever repaired
  that test says the replacement can go; the replacement drops them and keeps the drawn ones; 300 scans leave the
  tables at 4 and 5 entries; a failing prune does not stop the sweep; `uninstall`). A real process: `fmofp_comms`
  with no controller and `FMOFP_BUS_LOST_S=2` exits 3 after 2 s; with 0 it ran until stopped.
- *Not verified*: that the memory growth is gone in a live window over an hour. The cause is read from the code and
  held by the tests above, but no new soak was flown (`py -m fmofp_demo.soak`, section 5.5): run one before
  calling it closed.
- *Warnings / lessons*: **never start `verify.sh` twice at once** (the debug and optimised builds, the build folders
  and the tests' port bases are shared: a second gate's `test_demo` failed with "28 of the bus's ports cannot be
  bound" while the first held them). A first background launch that looks dead may still be running: list the
  processes before launching again. An empty heredoc given to `py -` hung a tool call (section 4.8 stands).
- *CI*: `581effa` run 48694348943: 13 of 15 jobs green (the lint, `linux-asan`, coverage, `linux-gcc-release`, fuzz and
  every Python leg among them), **two red, neither read to its cause**. (1) `C++ OFP (linux-gcc)`, step `cppcheck`: the
  same step failed on `30d0164` (run 48678480633), so `port/cpp` was red there before this commit; the finding is in
  the job log, which needs a GitHub login (the API says only exit code 1), and cppcheck 2.21 here, also with Linux
  defines over the phase 3 files, finds nothing: **open, whoever has a login reads it**. (2) `Windows C++ and port
  suite (Python 3.10)`, `test_recorder_e2e.test_the_tables_fill_from_the_bus`: `fcs_data` 10 rows against 60
  (the recorder saw about the first 50 of 400 frames); the same test passed on the 3.13 Windows leg of the same run
  and in the local gate on both builds, and nothing changed here touches the recorder: **taken as a timing flake on
  the slow runner, not proven** (a rerun of the job would show it).
- *Files*: `B20SS/fmofp_display/weather_fast.py`, `B20SS/fmofp_bus/tests/test_weather_fast.py`,
  `B20SS/ofp/partitions/common/{include/fmofp/rt/rt_process.hpp, src/rt_process.cpp}`, the 18 partitions' `src/main.cpp`,
  `B20SS/ofp/tests/rt_process_test.cpp`, `B20SS/ofp/{README.md, docs/DEBUGGING.md}`, `PRODUCTION_READINESS.md`, this
  file. No ICD change (v1.32 stays free).
- *Tests and numbers*: baseline `bash B20SS/verify.sh` on `30d0164` (no change): OK (icd cpp py load release),
  Python 410 OK on both builds, ctest 5/5, cppcheck clean, 111 messages for 25 terminals, 8760 us. After the change: `verify.sh` OK (icd cpp py load release), Python 415 OK on both builds (was 410: five in
  `test_weather_fast`), ctest 5/5 on both (the gtests for the watchdog included), cppcheck clean, `lint: OK (45
  flight sources, no finding)`, the same 111 messages and 8760 us. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - CI's cppcheck step green again: two shadowed names in phase 3's self tests - by the agent of the session on `claude/fmofp-c-port-pull`
- *What*: the `cppcheck` red recorded on 2026-12-10 (`linux-gcc`, red since `30d0164`) read and repaired. CI's
  runner has cppcheck **2.19.0**, which reported `shadowFunction` twice where 2.21 and 2.22 report nothing: `ok` in
  `HydraulicController::known_answer_test` (beside `bus::ok()`) and `loadout` in
  `StoresManagement::known_answer_test` (beside its accessor). Renamed `primary_ok` and `stock`; no behaviour
  changed.
- *How*: the log needs a GitHub login and this machine can run neither WSL nor Docker (virtualisation off), so a
  scratch branch `port/cppcheck-probe` published the step's output as an annotation (run 49150777933), read
  through the public API, then deleted.
- *Still open*: the CI step still prints nothing readable without a login when it fails; the Windows
  `test_recorder_e2e` failure of run 48694348943 did not recur on `4171966` (taken as a flake, not proven).
- *Files*: `ofp/partitions/hydraulics/src/hydraulic_controller.cpp`, `ofp/partitions/stores/src/stores_management.cpp`,
  this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 415 OK on both builds, ctest 5/5, cppcheck
  clean, `lint: OK (45 flight sources, no finding)`, 111 messages, 8760 us. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - the coverage leg's lost monitor records - by the agent of the session on `claude/fmofp-c-port-pull`
- *What*: with `cppcheck` green, CI's `Port suite (Python 3.12)` (the coverage leg, run again for the first time)
  failed `test_sar_e2e` on 940 of 950 frames (run 49153009641; 745 and 763 before `rmem_max` was raised). The
  test monitor decoded each record while the free-running bus ran; under tracing it fell behind and the socket's
  buffer overflowed. On the fixed port `Monitor.read_until` now only collects the datagrams while the bus runs and
  decodes them afterwards. A subscriber reads as before. No assertion was loosened.
- *Evidence*: the SAR test run here with a shrunken receive buffer and a traced Python failed before (893 to 921
  frames at 4 to 16 KB) and passed after (three runs); `test_monitor.py` (new, 2 tests). Scratch branch
  `port/monitor-probe`: run 49163839919 never ran the test (`apt` failed on that runner); run 49164988201, all
  twenty jobs green. One green run does not prove the failure can never recur.
- *Files*: `fmofp_bus/monitor.py`, `fmofp_bus/tests/test_monitor.py` (new), this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 417 OK on both builds, ctest 5/5, cppcheck
  and clang-tidy clean, 111 messages, 8760 us. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - the radar window's leak, found and proven fixed - by the agent of the session on `claude/fmofp-c-port-pull`
- *What*: the hour-long soak owed since 2026-12-10 showed that entry's fix had not worked: 456 to 1,481 MB (peak
  1,576), as before. The cause was the frozen display's spatial grid (`rendering/spatial_partitioning.py`): every
  particle goes in and none comes out, so expired particles and those a new scan replaced stayed for good (about
  190,000 entries against 2,000 live after nine minutes). `weather_fast.periodic_cleanup` now prunes the grid to
  the particles some weather display still holds (`prune_spatial_grid`); the colour pruning stays.
- *How it was found*: a `sitecustomize.py` in the scratchpad, loaded through `PYTHONPATH`, writing from inside the
  radar window's process once a minute the size of every container the display holds. Do this before naming a
  cause: the 2026-12-10 entry named one from reading the code, with tests that agreed with the reading.
- *Evidence*: nine minutes, before 266 to 492 MB and climbing, after flat at 89. **The second hour-long soak: 88 to
  89 MB, no program growing, 101 late frames of 180,000 (498 in the first).**
- *Found by that soak, repaired next*: the faster window logs so much that the frozen logger's shared file fills
  its 50 MB and cannot be rotated on Windows while the other displays hold it; every warning then prints a
  traceback (2.5 GB in `display_radar.log` in the hour).
- *Files*: `fmofp_display/weather_fast.py`, `fmofp_bus/tests/test_weather_fast.py`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 419 OK on both builds, cppcheck and
  clang-tidy clean. `BusControllerGate.RealTimeFramesHoldTwentyMillisecondsWithoutOverruns` failed once and passed
  on the gate's second try (section 6). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - the display programs' log flood stopped - by the agent of the session on `claude/fmofp-c-port-pull`
- *What*: the frozen display code logs at WARNING for every precipitation reading at every repaint, and its logger
  names one file for all the display programs started in the same second. With the leak fixed the radar window
  repaints fast enough to fill the file's 50 MB; Windows then lets none of them rotate it and every record prints
  a traceback: 2.5 GB in `display_radar.log` in the second soak's hour. `fmofp_display.app.limit_fmofp_logging`
  (after the window is built; `--verbose` leaves it out) gives each program its own file and lets a line of code
  write five records a minute, errors always. The frozen logger is not edited.
- *Evidence*: a two-minute flight: every display log about 1 KB; one line alone had 20,335 records held back in a
  minute. `test_display_logging.py` (4). Not flown for an hour.
- *Files*: `fmofp_display/app.py`, `fmofp_bus/tests/test_display_logging.py` (new), this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release) with both of this day's changes in the tree, Python
  425 OK on both builds, ctest 5/5, cppcheck and clang-tidy clean, 111 messages, 8760 us. Meter unchanged,
  37.5 / 37.5 = 100 %.

### 2026-12-13 - the demo starts a dead partition again - by the agent of the session on `claude/fmofp-c-port-pull`
- *What*: production readiness finding 5's last process half. A partition that exits during a flight is started
  again, up to three times (`--restarts N`, 0 = stop as before); its log goes on. The run still ends with exit
  code 1, so a crash is never read as a clean flight (CI and the soak judge the code). Partitions only: the plant
  holds the aircraft's state, and a closed display window stays closed. A restarted partition has lost its state.
- *Evidence*: `fmofp_comms` killed 30 s into a two-minute flight: "started it again (1 of 3)", 25/25 answering to
  the end, exit 1. `test_demo.RestartTest` (2).
- *Files*: `fmofp_demo/demo.py`, `fmofp_bus/tests/test_demo.py`, `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release) with both of this day's changes in the tree, Python
  425 OK on both builds, ctest 5/5, cppcheck and clang-tidy clean, 111 messages, 8760 us. Meter unchanged,
  37.5 / 37.5 = 100 %.

### 2026-12-13 - a partition takes a new controller's commands - by the agent of the session on `claude/fmofp-c-port-pull`
- *What*: the rest of production readiness finding 5. A partition that outlived its controller could drop the next
  one's first command as a repeat (one time in a hundred). `RemoteTerminal` counts a new bus epoch when the first
  synchronise word comes again, not by the count's wrap, and `CommandSequence` forgets its last number then. All in
  `ofp/bus`; no partition and no message changed. The other half the notes claimed (frozen frame timers) was wrong.
- *Evidence*: `test_controller_restart.py` (one communications computer, two controllers, the same number) fails
  with the count switched off (243 MHz kept) and passes with it; two gtests.
- *Files*: `ofp/bus/{include/fmofp/bus/remote_terminal.hpp,src/remote_terminal.cpp}`,
  `ofp/tests/{remote_terminal,schedule}_test.cpp`, `fmofp_bus/tests/test_controller_restart.py` (new),
  `icd/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 426 OK on both builds, ctest 5/5, cppcheck
  and clang-tidy clean. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - timing headroom: the sensed flight state as one broadcast - ICD v1.32 - by Alee's agent
- *What*: production readiness finding 7. `PLANT_SENSORS`' five relayed copies are one broadcast (31/20); worst minor frame 8760 to 7512 us. `FMS_FLIGHT_MODE_CMD` moved to 12/13 to free subaddress 20. The partitions accept the broadcast and use `BcastPlantSensors` where they used their own copy; no flight logic changed.
- *Lessons*: the ICD README said 30 was a free broadcast subaddress: messages stop at 29. A broadcast number must be free of every listener's own receive messages; `icd_tool.py check` says which clashes.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 426 OK on both builds, ctest 5/5, cppcheck and clang-tidy clean; `together_check.py merge` OK. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - who the bus listens to: terminals obey only the controller; an optional command port key - by Alee's agent
- *What*: production readiness finding 8. A terminal (C++ and Python) obeys a well-formed frame only from the controller's port; before, any local program could command any terminal directly, so a key on the command port alone would have guarded little. The command port asks for `FMOFP_BUS_KEY` when the controller is started with it (frame type 8); unset, nothing changes. Junk still counts against the link self test (two tests rely on it).
- *Decided by the agent, either human may change it*: off by default, so no script, test or SSTR changes.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 427 OK on both builds, ctest 5/5, cppcheck and clang-tidy clean. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - a release archive - by Alee's agent
- *What*: `B20SS/package.py` zips the built programs (with the three MinGW libraries on Windows), the tracked Python without its tests, the documents and a SHA-256 manifest into `dist/` (ignored by git). It refuses a dirty tree or programs from another commit. `test_package.py` unpacks one and checks it. No tag or release was published.
- *Still the humans'*: who may be given an archive (the proprietary `LICENSE`; PyQt6 is GPL and is not bundled, the user installs it), and the release number (the programs say 0.1.0; the frozen application's tag is v1.2.0).
- *Lesson*: Windows may refuse to delete a just-run program for a moment (seen in three runs of eight): a test that runs a program in a temporary folder passes `ignore_cleanup_errors=True`.

### 2026-12-13 - the radar coordinator's time stamps; the readiness report brought up to date - by Alee's agent
- *What*: the frozen radar data coordinator keeps a time stamp for every reading a scan replaced before it expired (about 750 a minute in the radar window). `weather_fast.prune_coordinator_timestamps` drops them from the port's five-second cleanup. `PRODUCTION_READINESS.md` opens with where each of its findings stands.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load release), Python 429 OK on both builds, cppcheck and clang-tidy clean. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-13 - GPL-3.0-or-later, release 2.0.0, and the plan to finish - by Alee's agent
- *What*: Alee asked for a licence that fits, a release number, and defined production (section 8). `LICENSE` is the GPL v3 text (copied from MSYS2's GCC), `NOTICE` carries the copyright and third-party parts; the README, the manual's legal chapter and `pyproject.toml` say so. The number is 2.0.0 (`FMOFP.__version__`, CMake, the manual's title; `test_release_number.py` holds them together). `FINISHING_PLAN.md` lists what stands between the code and the definition: chiefly that the autopilot, attitude commands and maneuvers move nothing.
- *Corrected*: manual chapter 2 said the port keeps the storm tracker's fault; it does not (ICD README section 2).
- *Nothing tagged or published.* Meter unchanged, 37.5 / 37.5 = 100 % (the finishing work is not in it).

### 2026-12-13 - finishing plan A1: the autopilot flies its targets - ICD v1.33 - by Alee's agent
- *What*: a target given to the FMS is now flown until disengaged: the FCS steers ailerons (heading) and elevator (altitude, vertical speed) in `fcs/autopilot.cpp`; the engine computer's autothrottle holds airspeed. Two relays of `FMS_NAV_UPDATE_STATUS`; `disengage` and four engaged bits in spare bits.
- *Found on the way*: the ported autothrottle never settled (it integrated twice). Replaced by the velocity form of the same PI; departure in ICD README section 2, shown by `test_engine_oracle.py`.
- *For A2*: attitude commands and maneuvers still only change the FMS's numbers. They can reach the aircraft the same way (a second FMS output the FCS steers to).
- *Not done*: no engage controls or targets on the PFD or MFD (prompt and scenario only); no envelope limit by flight mode in the steering; no rudder.
- *Tests and numbers*: `autopilot_test.cpp`, `test_autopilot_e2e.py` (90 s of flight: +45 deg, +1000 ft, -20 kt captured and held); the gate as in the commit. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-14 - finishing plan A2: attitude commands and maneuvers reach the aircraft - ICD v1.34 - by Alee's agent
- *What*: `FMS_ATTITUDE_STATUS` gained engaged bits and is relayed to the FCS (`FCS_ATTITUDE_HOLD`, 5/17), which steers ailerons, elevator and rudder to the held attitude; `FMS_ATTITUDE_CMD` `disengage` releases. The last command owns an axis, between this and the autopilot; the FMS decides, so the FCS needs no priority rule beyond the hold first.
- *Found on the way*: a break turn's yaw rate outlived a command levelling the wings (the old FMS gtest caught it): a new roll now ends a rate held on its own.
- *Not done*: maneuvers are held attitudes, not sequences; nothing recovers a held dive; no display control or indication of what is held (prompt only).
- *Tests*: four FMS and two autopilot gtests, `test_attitude_e2e.py` (40 s of flight); gate as in the commit.

### 2026-12-14 - finishing plan A3: the autopilot follows the flight plan - ICD v1.35 - by Alee's agent
- *What*: `FMS_NAV_UPDATE_CMD` `route`: the FMS hears `BCAST_MSN_STATUS` and gives the active waypoint's bearing and altitude (new word `altitude_to_next`) as the autopilot's targets; the FCS is unchanged. The mission computer hears `route_engaged` (`MSN_AUTOPILOT`) and then also passes a waypoint abeam within the turn radius, since the Python's 0.5 nm rule would leave the aircraft circling.
- *Not done*: straight at the waypoint (no turn anticipation or leg intercept); no display shows or engages it.
- *Lesson*: a relayed copy needs both the `<message>` with `layout_of` and a `<relay from to>` row; `icd_tool.py check` does not notice the missing row, the C++ relay count test does.
- *Tests*: three mission and two FMS gtests, `test_route_e2e.py` (under four minutes of flight); gate as in the commit.

### 2026-12-14 - finishing plan A4: the flight surfaces in the loop - ICD v1.36 - by Alee's agent
- *What*: `FCS_SURFACE_STATUS` (with new `*_steered` bits) goes to the surfaces terminal, which mixes it with its levelling law (signs corrected) and the trim; the plant flies `FSF_POSITIONS` once received. The demo's surface events are four gentler commands.
- *Changed behaviour to know*: an axis nothing steers or commands returns to level (an autopilot or attitude hold let go no longer leaves the bank). Without RT 21 on the bus the plant flies the commands as before.
- *Tests*: gtests, the oracle on the mirrored attitude, `test_surfaces_loop_e2e.py`; gate as in the commit.

### 2026-12-14 - finishing plan A5: the gear moves; the flight model is the normal aircraft - ICD v1.37 - by Alee's agent
- *What*: `AFR_STATUS` is relayed to the plant, which moves the gear in 8 s (30 kt of drag) and senses it in `PLANT_SENSORS`; the airframe terminal reports `gear_position`. `PlantModel` and `py -m fmofp_plant` default to the dynamics model (`--walk` for the random walk). The demo's gear-up moved from 78 to 82 s so the gear gets down first.
- *Only one test leaned on the walk as the default* (`test_plant_dynamics`), so none needed holds added.
- *Tests*: a gtest, a plant test, `test_gear_e2e.py`; gate as in the commit.

### 2026-12-15 - two gap reports: the original B20SS folder against the fork, and what user flight-control input needs - by the agent of the session on `claude/compare-fmofp-b2oss-a3d732`
- *What*: documents only, no code and no ICD change. `B20SS/ofp/docs/B20SS_GAP_REPORT.md` compares a desktop `B20SS` folder (the original, Python-only, unfinished project, 617 files) with every branch of the fork and the three other remotes by file hash (line endings normalised); it matches no branch (closest: the first commit, 167 files differ) and has none of the C++ port. `B20SS/ofp/docs/USER_CONTROL_INPUT_GAP_REPORT.md` is a handoff for a developer who will add a user's flight-control input (stick, pedals, throttle): what `port/cpp` (autopilot, attitude hold, surfaces loop, ICD v1.37) and `port/flight-sim` (pilot station, `PILOT_INPUT`, SURFACE/DIRECT/NORMAL laws) each have, what collides, a gap register, a work plan and the setup.
- *Found on the way, for whoever builds it*: a trial merge of `port/cpp` and `port/flight-sim` conflicts in 12 files; both use RT 5 SA 17 and RT 27 SA 24 for different messages and both used ICD v1.30; the surfaces terminal (RT 21) gives an axis to its levelling law unless `FCS_SURFACE_STATUS` carries a `*_steered` bit or a non-zero command, so a hands-off pilot law would be overridden unless the FCS sets those bits (there is no rudder bit); nothing carries a pilot throttle. All read from source, nothing run.
- *Not decided*: whether flight-sim work may be recreated on `port/cpp` (Derek's rule of 2026-12-03 says it stays on its branch), and the arbitration between pilot, autopilot and hold. The reports list seven decisions for the owners.
- *Files*: `B20SS/ofp/docs/B20SS_GAP_REPORT.md`, `B20SS/ofp/docs/USER_CONTROL_INPUT_GAP_REPORT.md`, this file.
- *Tests and numbers*: `verify.sh icd` (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-15 - finishing plan B1: the SAR change detector has guard cells - no ICD change - by Alee's agent
- *What*: the detector's statistics (mean and standard deviation of the log-ratio) are taken over the ring between a 21 x 21 guard and a 31 x 31 window, direct from the running sums of both box filters, not over the 11 x 11 window that held the pixel's own neighbourhood. A 19-pixel ship, or a 10 x 10 block, lies inside the guard of each of its own pixels, so it no longer raises its own threshold. A pixel whose log-ratio is under 1e-6 is never a change, which ends the rounding residue that reported unchanged ground as CHANGE. A ship that moved three pixels is two regions, an ADDITION and a REMOVAL, 53 pixels each (three rows of nineteen less the four corners the opening takes); a 10 x 10 block is one region of 96.
- *How*: `ChangeDetector::ring_mean` (window sum less guard sum, over the 520 cells between them); `uniform_line` and `uniform_filter` take the window. `test_sar_oracle.py` runs the frozen `ChangeDetector` with only its `ndimage.uniform_filter` replaced by the ring's direct-sum mean (`guard_cell_filter`), so the log-ratio, threshold formula, morphology, labelling and every event field are still compared with the Python, and it asserts what the unpatched frozen detector does (no block, no ship).
- *Departure*: ICD README section 2's row for the change detector, rewritten. Still true: a change wider than the guard raises its own threshold at its edges and is reported smaller than it is.
- *Not done*: the picture the MFD draws is unchanged; the ship's two regions reach the bus in `RDR_SAR_IMAGE`'s change records but no display marks them (finishing plan C4).
- *Tests*: three gtests replace the old self-masking one (block, ship, unchanged ground); oracle tests for the block and the ship; the gate as in the commit.

### 2026-12-15 - finishing plan B2: the AEWC radar's range equation takes watts to dBm - no ICD change - by Alee's agent
- *What*: `aewc_snr_db` adds 30 dB (watts to milliwatts) to `10 log10(received_w)` before subtracting the -110 dBm floor; the
  Python subtracted a floor in dBm from a power in dBW and so was 30 dB low, zeroing every track beyond about 40 km. Now a
  10 m2 aircraft reads 68.6 dB at 5 km, 16.6 dB at 100 km and 0 from about 250 km. Confidence (snr / 30, at most 1) saturates
  for near tracks; a stealth aircraft near by is detected more often (0.2 x snr / 30). `kAewcWattsToMilliwattsDb`, the known-
  answer test of the AEWC's built-in test (68.61 / 44.53 / 0 at 400 km) and the radar's gtests follow.
- *How*: `test_aewc_oracle` still runs the frozen `_calculate_snr` over 30 cases, with the frozen radar's `noise_floor` set to
  -140 (the same sum). ICD README section 2's row and the manual's 6.2 and 6.5 are rewritten.
- *Not done*: the targeting radar's own equation (`30 - 20 log10(range)`) was not touched; the plant's traffic is unchanged.
- *Tests*: radar gtests (479 in all) pass; the gate is run before the push, see the commit.

### 2026-12-15 - finishing plan B3: the fitness check is a threshold - no ICD change - by Alee's agent
- *What*: `FmFitness::check_thresholds` compares `>=` (CRITICAL at 90 processor or memory, WARNING at 80 processor or 75
  memory), so 99 % reads CRITICAL, not OK. The placeholder memory reading (`kFitnessMemory`) goes from 80 to 70: 80 is over the
  warning threshold, which the first check of the ticket text warned would put WARNING on all three components and on the EICAS
  for good. Feeding real readings stays open (the ICD README row).
- *How*: the oracle test still runs the frozen equality over 80 cases (it asserts the equality rule against the frozen answer, and
  the tool against the threshold rule); the gtest covers below, on and above each threshold of each measure.
- *For the humans*: **`TICKETS.md`'s OFP-001 (the fitness check never fires) is now repaired**, so its worked example, its `fitness 99 99`
  output and its "where to start" test name are stale; the document is a draft and was not rewritten. H5 of phase 3 is this.
- *Tests*: 479 gtests pass; the gate is run before the push, see the commit.

### 2026-12-15 - finishing plan B4: LIDAR points have a bearing - no ICD change - by Alee's agent
- *What*: `SensorManagement::update` sets a LIDAR point's `has_bearing` and `bearing_deg` from its azimuth (a non-finite azimuth is
  skipped like a non-finite distance). The Python read `det.get("angle")` of a point that carries `azimuth`, so every point had no
  bearing, never merged and filled the table (about a hundred live contacts). Now a LIDAR point merges within the 5 degree gate, a
  radar/infrared/ESM detection can merge into it (FUSED from a second source), and the table holds one contact per bearing sector.
- *How*: the oracle test gives the frozen fusion the azimuth under `angle` (the key it reads) and compares the whole table with the
  tool: the same contacts, ids, FUSED names and counts (4 after the first scan, 5 with the LIDAR off). The gtests: the LIDAR points
  at azimuth 200 and 201 are one contact, the one at 330 corroborates the radar contact and makes it FUSED; sixty contacts after two
  passes of points 6 degrees apart, none dropped.
- *Not done*: the plant's LIDAR still draws uniform random azimuths, so a flight's table is the LIDAR's sectors plus the others.
- *Tests*: 12 sensor gtests pass; the gate is run before the push, see the commit.

### 2026-12-15 - finishing plan B5: data loads and periodic test results - no ICD change - by Alee's agent
- *What*: `SoftwareConfig::perform_update` applies every component of a load (`kLoads` now holds each load's specs: 20190601 sets
  5.2, 3.8, 2.5; 20191015 sets 5.2.1 only); the Python parser kept the first component. `BuiltInTest::run_due` adds a test's own
  result count to its stored count, not everything the call had produced so far.
- *How*: the oracle asserts both Python faults (one-component specs; stored 4 and 8 when both tests are due) and compares the
  tool with the results each test produced and with the XML's full load list. gtests, `test_avionics_e2e.py` (stored 2 and 3) follow.
- *Not done*: nothing feeds real readings to the fitness check (still open from B3).
- *Tests*: avionics gtests and oracle pass; the gate is run before the push, see the commit.

### 2026-12-15 - finishing plan B6: four display faults repaired from the port's side - no ICD change - by Alee's agent
- *What*: `fmofp_display/display_repairs.py` (new). (1) The MFD's ENGINE page is added to `pages` after SYSTEMS and dispatched from
  `draw_page_content`. (2) `_read_tfr_clearance` returns NORMAL (or UNKNOWN) as the health, not the clearance level. (3) The TSD's
  `_draw_metrics` runs with no brush. (4) The PFD's `draw_airspeed_tape` gets a painter wrapper that moves the `M0.710` text to the
  right of the speed box. The frozen display files are not edited; the MFD repairs are set on `BusMultiFunctionDisplay` itself (the
  render tests expect that class directly over the frozen one), the TSD and PFD get subclasses in the window factories.
- *How*: the Mach position was found by grabbing the PFD (offscreen: glyph boxes, layout visible) before and after. The existing
  render test that asserted the terrain page's health `CAUTION` (the fault) now asserts NORMAL. `test_display_repairs.py` (5 tests):
  the ENGINE menu item and click, the health mapping, the TSD's pixel with the red brush left set (frozen red, repaired not), the
  Mach rectangle beside the box on the real frozen draw, the painter wrapper alone.
- *Not done*: the MFD ENGINE page shows engine 1 only (the feed's engine data is engine 1); the holographic MFD and PFD (MODERN
  theme) are untouched; a picture of the MFD ENGINE page was not taken.
- *Tests*: the display tests pass; the gate is run before the push, see the commit.

### 2026-12-15 - finishing plan C1: IFF - ICD v1.38 - by Alee's agent
- *What*: `PLANT_TRAFFIC`'s target record carries `transponder` (two bits of the spare byte of word 0, enum `iff_identity`): what an
  aircraft would answer to an interrogation. The plant draws three in ten generated aircraft as FRIENDLY and one in ten as NEUTRAL
  from a generator of its own (`seed ^ 0x494646`, so a seeded flight's aircraft do not change); an injected scenario contact answers as
  its `identity` says (FRIENDLY and NEUTRAL answer, HOSTILE and UNKNOWN do not). The targeting and AEWC radars set a track's identity
  to the reply at every detection; the threat rule's FRIENDLY branch, never reachable in the Python, now fires.
- *Decided by the agent, either human may change it*: an aircraft that does not answer is UNKNOWN, never HOSTILE (an interrogator
  cannot tell a foe from a silent friend); the heuristic hostile rule still applies to it. The interrogation range is each radar's own.
- *Tests*: plant traffic tests (the fractions, the separate generator, the message, injected identities), a targeting and an AEWC
  gtest (identity from the reply, FRIENDLY threat, a reply that stops); the count tests follow v1.38.
- *Not done*: no display marks a friendly differently beyond what the feeds already did with the identity and threat fields; the
  fusion keeps its first report's identity as before.
- *Tests and numbers*: see the commit.

### 2026-12-15 - finishing plan C5: the utility hydraulic system and the oxygen bottle - ICD v1.39 - by Alee's agent
- *What*: `PLANT_HYDRAULICS` and `HYD_STATUS` carry `utility_psi` (system C), `PLANT_CABIN` and `ECS_STATUS` carry `oxygen_psi`; the plant draws both from generators of their own (`seed ^ 0x555449`, `seed ^ 0x4F5859`, so seeded flights keep their other readings); the terminals report them, judged by nothing. The EICAS's SYS C and OXY PSI rows fill, the crew alerting terminal judges system C like A and B, so HYD C PRESSURE UNKNOWN leaves a flight's list.
- *Tests*: hydraulics and ECS gtests, the crew alerting fixture, plant tests (own generators, holds), the feed, render, CAS and display e2e expectations; gate as in the commit.
- *Not done*: the holographic EICAS-less displays read neither; nothing alerts on a low oxygen bottle (the Python's rule is `oxy < 500` in the display's row colour only).

### 2026-12-16 - finishing plan C2: the ECS regulates, the airframe judges limits - ICD v1.40 - by Alee's agent
- *What*: `ECS_STATUS` carries `temperature_effort` and `pressure_effort` (the check's finding as a proportional effort, +-100 %) and four `*_out_of_limits` bits from ecsConfig.xml's ranges; it is relayed to the plant (`PLANT_ECS_CMD`, 27/26). The plant's cabin soaks toward 25 C, 98 kPa, 93 % and follows the efforts back (the walk stays). `AFR_STATUS` flags a wing root over 1500 microstrain, a fuselage over 900 and a leading edge outside -60 to 120 C: limits the config lists none of, so chosen here.
- *Not done*: no display or crew alert reads the new bits; the power terminal's HVAC cabin model is still a second, unconnected cabin; the airframe's health does not change on an overstress.
- *Tests*: ECS and airframe gtests, plant cabin regulation tests; gate as in the commit.

### 2026-12-16 - finishing plan C3: wind, spool-up, afterburner fuel, loads - ICD v1.41 - by Alee's agent
- *What*: `PLANT_SENSORS` and its broadcast carry `ground_speed` and `track`; the plant flies in a 15 kt wind from 270 that drifts (own generator, `seed ^ 0x57494E`) and its position follows the ground velocity; the FMS's ground speed and track and the nav's dead reckoning use them (fallback to the airspeed when the SSMs read FAILURE_WARNING). The engines' thrust approaches the command with a 1.5 s time constant; with the afterburner commanded, thrust above 90 % burns 160 kg/h more per percent; the electrical consumption adds 0.15 kW per percent of the ECS efforts and 12 kW while the gear is in transit.
- *Changed behaviour to know*: tests that read the plant's engine thrust right after a command now wait or allow for the lag; `test_fms_e2e` holds the wind at zero (it tests the FMS's passthrough). The wind is on by default in `PlantModel` and the demo; `--hold wind_speed=0` removes it.
- *Not done*: wind is not in the weather radar's storm motion (the weather world has its own wind); the afterburner adds no thrust or EGT; the avionics and displays show no wind.
- *Tests*: FMS gtest, plant wind, spool, afterburner and load tests; gate as in the commit.

### 2026-12-16 - finishing plan C4 (part): the SAR change regions are marked - no ICD change - by Alee's agent
- *What*: `fmofp_display.radar_feed.mark_change_regions` draws a box round each significant change region into the PGM the MFD's SAR page decodes (white for an ADDITION, black for a REMOVAL); the frozen display is not edited. B1's ship that moved is two boxes.
- *Not done* (each needs a message, a subaddress or a way into a frozen display, so each wants its own design): the holographic MFD's weather page; the autopilot's targets as bugs on the PFD (the PFD hears no `FMS_NAV_UPDATE_STATUS`); the mission briefing's texts (only their counts are on the bus); an LRU table on a display (the slot masks need the catalogue's names in Python); the flight data recorder's ring as a block.
- *Tests*: two feed tests for the marking; the display feed and render tests pass; gate as in the commit.

### 2026-12-16 - finishing plan C4: the last displays - ICD v1.42 - by Alee's agent
- *What*: `PFD_AUTOPILOT` (11/12) relay; the PFD draws bugs for engaged targets (`display_repairs.py`; the holographic PFD's own tapes take the targets). `MSN_BRIEF` block relayed to the TSD (`TSD_MSN_BRIEF`), printed under it. `FDM_CMD DUMP` and the `FDM_RECORDS` block; the prompt's `fdr`. The holographic MFD's radar page draws the standard weather display. The EICAS window lists the LRUs.
- *Changed from the plan*: the briefing is on the TSD, not the MFD's mission page: the MFD has one free receive subaddress and a block needs two. The PFD's bugs sit beside the tape's own labels, which put higher values lower, the opposite of the frozen class's own (hidden) marker.
- *Not done*: no heading bug on the holographic PFD; scenario-declared LRUs have no names on the bus.
- *Lessons*: `app.py` and `display_repairs.py` are LF while the other display files are CRLF, and `grep -c $'\r$'` under Git Bash does not tell them apart: count bytes in Python.
- *Tests*: two gtests, `test_c4_displays_e2e.py`, feed, render and window tests; `verify.sh` OK (icd cpp py load release), Python 463 OK on both builds, ctest 5/5, cppcheck and clang-tidy clean; 115 scheduled messages, worst minor frame 8204 us. CI not checked. Meter unchanged, 37.5 / 37.5 = 100 %.

### 2026-12-16 - finishing plan D1 and D2: the tested machine, the soak, the manual - by Alee's agent
- *What*: D1: an hour's soak (180,000 frames, six scenario runs, no leak, about 720 MB peak) and the machine it flew on
  in the manual. D2: the manual's stale statements after groups A to C corrected; the ICD README's finished backlog
  items removed. Release notes drafted for D4.
- *Numbers*: 2306 late frames of 180,000 (798 starting late, worst 78 ms) with the desktop in use; 17 of 15,000 in five
  undisturbed minutes; the 2026-12-13 hour had 101. The difference is taken to be the desktop, not shown to be.
- *Found*: `soak.label` split a program's path at a space, so on this checkout all the C++ programs were summed as one
  program, `claude` (flat at 88 MB, so no leak hid in this hour). Fixed; no second hour was flown.
- *Not done*: D3 is Kevin's and Derek's; D4 is not started.

### 2026-12-16 - CI's lint red since the C4 displays: the prompt's `fdr` errors - by Alee's agent
- *What*: `cmd_fdr` raised `CliError`, which does not exist, so a bad argument, a view with no blocks or a dump that
  never arrived ended the prompt with a NameError. It raises ValueError like the other commands. CI's ruff step found
  it (red from `1d67654`); the gate does not run ruff, and CI was not read after that push.
- *Lesson*: read CI after a push before calling work done; a test of a command's success is not a test of its errors.

### 2026-12-16 - 2.0.0 tagged - by Alee's agent
- *What*: D4, at Alee's "Tag 2.0.0": annotated tag `v2.0.0` on `b8949a5` after CI passed on it; a release archive
  built from it on Alee's machine (`dist/`, not committed or published). `main` was not moved.

### 2026-12-17 - the manual's smaller known limits (ICD v1.43) - by Alee's agent
- *What*: the six above, one commit each; ICD README section 2 has the v1.43 paragraph.
- *Found*: the C4 briefing code (`1d67654`) sat between `fill_status()` and `fill_plan()`, inside the context of
  `nav-ring`'s patch, so the ticket did not apply, `v2.0.0` included. Moved; `together_check.py merge` is OK.
- *Lesson*: run `py sstr/together_check.py merge` after any change to the mission computer, the FMS or the radar's main.

### 2026-12-17 - the recorder no longer waits for the disk at each commit - by Alee's agent
- *What*: `test_recorder_e2e` failed on a Windows CI runner (run 49978247595, 21 `fcs_data` rows of at least 60; also
  2026-12-10, 10 rows). The recorder writes once per table per period and skips a period it was too busy to see; each
  write committed five SQLite files with a disk flush. Measured here: 22 ms median (2.9 ms without the flush).
  `PRAGMA synchronous=OFF`. The cause on the runner is inferred from that, not observed there.

### 2026-12-17 - main brought to port/cpp - by Alee's agent
- *What*: at Alee's "Update main", `main` fast-forwarded from `dce6cfd` to this commit: ICD v1.43, the
  recorder fix, and the repair that lets `nav-ring`'s bug patch apply again. CI passed on `926b69f` first.
  The `v2.0.0` tag is unchanged and still has the broken patch.

### 2026-12-18 - route editing repaired; the flaky recorder and display tests explained and repaired - by Alee's agent
- *What*: (1) `RouteManager::remove` keeps the active waypoint active. As the Python, it clamped the index: removing a
  passed waypoint skipped the next leg, which the autopilot has flown since v1.35, and removing one from a flown
  route brought a passed one back. (2) Waypoint, target and unit numbers are given again after 255; every later
  addition was refused. (3) Bearings cross the 180th meridian the short way. ICD README section 2 has the row.
- *The recorder test*: 2026-12-17's repair (no disk flush) was not enough: it failed again on `c9179c9`. Each step
  waited for its commit. With 300 ms a commit the old code gives CI's counts (27 `fcs_data` rows; CI had 25). Rows are
  now written by a thread of the recorder's own, `flush()` waits for it, and `synchronous=OFF` is gone.
- *The display test*: it read the display mirrors before their helper processes had handed the run over. Suspending
  the helpers for 0.3 s after the run gives CI's `0 not greater than 0` every time; `settle()` waits for the last frame.
- *Also*: the helper-exit test tries its port again until its deadline (Windows ends a process before it closes its
  sockets: read, not reproduced); `free_port_base` searches twelve bases down (all five of 61000's places were
  reserved on Alee's machine, so the gate could not pass there).
- *Not done*: the gate does not run ruff, which caused three of the recent CI reds.


### 2026-12-18 (later) - ruff is a step of the gate - by Alee's agent
- *What*: at Alee's "Add ruff", `verify.sh` runs `ruff check B20SS` first (`lint`), in the default and `fast` runs. Three
  recent CI reds were ruff findings the gate had not looked for. Without ruff it is skipped and the closing line says
  so, so that Kevin's and Derek's machines still run the gate: `py -m pip install ruff` there.
- *CI*: `aa5ec13` run 50395851470 all twenty jobs green, both Windows legs among them.
- *Tests*: a planted undefined name fails the step, a run without ruff says SKIPPED, the tree is clean.

### 2026-12-18 (later) - the surfaces' levelling law lets go without an attitude - by Alee's agent
- *What*: with the sensed attitude stale or marked failed the flight surfaces terminal (RT 21) held the law's last
  deflection, which the plant has flown since v1.36: a steady roll or pitch. The law's demand is now neutral once the
  attitude is stale; commands, trim, flaps and slats are unchanged. ICD README section 2; no ICD change (next: v1.44).
- *Lesson*: a gtest required the hold, as the Python did, from before anything flew the positions. Closing a loop
  makes "keep the last value" a command: look for it in the other closed loops too.
- *Tests*: `WithoutAnAttitudeTheLevellingLawLetsGo` (fails on the old code); not flown in the demo (the plant never
  stops or fails its attitude there). CI: `d52facc` run 50401274374 green.
- *Corrected*: `d52facc` had dropped section 8's heading from this file (an edit of this agent's); restored here.

### 2026-12-20 - Kevin back after two weeks: Alee's work pulled, the three SSTRs flown on it - by Kevin's agent
- *What*: section 0.1 on Kevin's machine: tree clean, the pull brought Alee's commits `a8b2538` to `1be998c` (the
  production punch list's phases 2 to 4, the finishing plan's groups A to D, release 2.0.0, ICD v1.32 to v1.43) and
  Luciano Lawson's claim of unit 39; section 1 read; upstream unchanged. **Kevin was told, in plain words, that
  group B repaired faults kept for intern tickets** (the SAR change detector, the AEWC range equation, the fitness
  check, the LIDAR bearing, the data loads and periodic tests, four display faults) and that the goal is now a
  finished product. He gave no answer to it yet. No code changed.
- *The three SSTRs on today's code* (Kevin: "Run the check"): `py sstr/together_check.py matrix --alone --markdown`
  on `1be998c`: the merge check six of six orders as patches and as merges; then eight builds and flights in 5.4
  minutes (the first build 114 s), 25/25 answering in each, every probe as expected: the table is the ledger's of
  2026-12-05, cell for cell. So `radar-init`, `nav-cardinals` and `nav-ring` still apply, build, fly and show
  their symptoms, alone and together, after v1.32 to v1.43.
- *Not checked*: the three tickets' pictures were not taken again (the probes read the bus and the demo's
  start-up report, not the MFD window, and `display_repairs.py` and the flight model are new since the pictures);
  the tests each bug fails were not listed again on today's code (the lists in the ledger are of 2026-12-05).
- *CI*: `1be998c` run 50409525483 green (GitHub's run list).
- *Files*: this file, `sstr/LEDGER.md` (one sentence).
- *Tests and numbers*: `verify.sh icd` OK (documents only). Meter unchanged, 37.5 / 37.5 = 100 %.

---

## 8. Decisions (append-only: date, who, what, why)

- 2026-10-03, Kevin: port the flight software to C++ (restricted C++17), per Alee's two
  documents; displays, scenario engine, CLI, storage, installer and tests stay Python; the
  bus is the only link. The Python-era SSTR training tickets are legacy; new tickets will be
  written against the C++.
- 2026-10-10, Alee (via Kevin): freeze the Python at `0ab9236` until the conversion is done;
  bus controller as its own process; one process per subsystem and per display; UDP on
  127.0.0.1 from port 51000; UCRT64 toolchain on the intern machines; true heading; leave the
  old Python codec's bugs.
- 2026-10-10, Kevin: no more approvals through Alee; the ICD and every design choice are ours.
  Commit and push each milestone to `origin port/cpp` without asking ("yes and yes, do your
  thing").
- 2026-10-11, Kevin: interns must debug C++, so flight logic goes to C++ and displays stay
  Python ("skip the PFD, do the FMS/nav in C++").
- 2026-10-25, Kevin: keep pulling upstream/main into `port/cpp` while it merges cleanly and
  does not interfere with the mirrored logic; otherwise do not pull and say so.
- 2026-10-25, Kevin: every summary states the conversion percentage and the time to 100 %.
- 2026-11-02, Kevin: skip the HUD (unit 27 struck; total weight 29.5); do mission and comms.
- 2026-11-04, Kevin: two people alternate on the fork, each with Claude; the shared working
  file is this `CLAUDE.md` at the repository root; every session pulls first and reads it,
  every turn that changes anything updates it and pushes; `B20SS/verify.sh` is the gate.
- 2026-11-04, Kevin: the second contributor is Alee (GitHub `TubAleeLo`), added as a
  collaborator with write access; the fork is renamed `fmofp-c-port`. Section 0.5 does not
  change: port work is never pushed to `TubAleeLo/fmofp` from this workflow and the frozen
  Python stays frozen; "ours" in section 4.1 now means the two contributors.
- 2026-11-07, Kevin ("ok go") and his agent: unit 18 as designed in section 2.18 with two
  changes: `DEF_STATUS` is the EICAS's own relay (one consumer) and only the contacts block
  is broadcast (31/16-17); the dead fused-track branch of the Python RWR is departed from
  (the contacts are computed), the rest of the Python's quirks kept (THREAT_DB as written, the
  empty-dispenser cooldown, the unbounded table capped at 64 with a refusal count). The
  scenario engine's threat injection rides in `DEF_CMD` (`INJECT_THREAT`) for unit 28. The
  plant draws the ESM ranges the service drew. Recorded in the ICD README section 2.
- 2026-11-08, Kevin ("ok go unit 15") and his agent: unit 15 as designed in section 2.15 with
  these choices: the fused track count stays the EICAS's (counted from the block it hears;
  RT 10 is no listener of it); one set of sensor states (a sensor switched off by `SNS_CMD`
  leaves the fusion too, where the Python's fusion had its own always-on managers); no
  contacts block (no display draws the contacts; the oracle tool reads the table); the table
  capped at 192 with a refusal count; `PLANT_ESM` steps every 10 frames for both consumers.
  Recorded in the ICD README section 2.
- 2026-11-08, Kevin ("ok go unit 16") and his agent: unit 16 as designed in section 2.16 with
  these choices: the dead `set_generator_output` becomes a hold on the plant's generator
  (`PWR_GEN_CMD` → `PLANT_GEN_CMD`, released by GENERATOR_AUTO); `PWR_STATUS` is the EICAS's own
  relay (RT 14 SA 4) at 5 Hz, `PLANT_ELECTRICAL` at the Python's 1 Hz; the EICAS's two generator
  rows show the one generator (online while its output is above zero) and its essential bus
  row the 28 V auxiliary bus; the component classes' manual controls nothing in the Python
  called ride in `PWR_CMD`; one heat source; the mission equipment batteries stay off the bus.
  Recorded in the ICD README section 2.
- 2026-11-10, Kevin's agent (a coordination rule under section 4.1; either human may overrule):
  while a unit is open on a `wip/` branch with its ICD version already chosen, the next unit that
  lands on `port/cpp` takes the version after it, not the same number, so neither side renumbers
  when the second lands. Unit 17 holds v1.20 on `wip/unit17-avionics`; Kevin's next unit is v1.21
  even if it lands first (the README's section 1 paragraph and revision row for v1.20 are then
  inserted in order when unit 17 lands). The message, relay and block counts are still whoever
  pushes second's to fix.
- 2026-11-10, Kevin ("ok go unit 19") and his agent: unit 19 departs from the section 2.19 sketch where the
  Python did: the service follows the sensed roll, pitch and angle of attack (PLANT_SENSORS by relay,
  `FSF_SENSORS`), not the FCS's commanded deflections, and no measured position goes back to the FCS (no
  consumer in the Python or the displays); closing that loop is backlog (ICD README section 12). A producer may
  now be relayed to six consumers (four until v1.21). The trim stays bookkeeping, the 50 Hz SQLite persist is
  dropped. Recorded in the ICD README section 2.
- 2026-11-10, Kevin ("ok go unit 20") and his agent: unit 20 as designed in section 2.20, corrected where the
  Python differed from the plan: the three readings are the plant's (the Python had none); the ECS's checks stay
  flags that regulate nothing and its config stays unread; the hydraulic thresholds are judged at-or-under (the
  Python's equality with a constant made the monitor unusable), one system and its backup are SYS A and B and
  SYS C stays unknown; the airframe judges nothing and its gear follows the FMS's command when it changes (and
  AFR_CMD by hand); the recorder records the FDR's three config parameters from the FMS flight data into a ring
  of 512, the voice recorder stays idle, a card is out once ejected (the Python kept no card state) and
  ejecting stops nothing; CAB ALT is the cabin pressure's altitude and OXY PSI stays unknown. The EICAS's own
  g-load hydraulics model is overridden by the terminal's readings in the display process, not by editing the
  frozen display. Recorded in the ICD README section 2.
- 2026-11-09, Alee ("Yes, build it") and Alee's agent: unit 17 as designed in section 2.17 with four choices put to
  Alee: the built-in test probe's random 1 % failure is left out (a probe with no terminal behind it always
  passes); the fitness rule is ported as written (`==`, not `>=`, on the placeholder metrics 75 and 80, so it
  never fires) and documented as a defect; a forced fault on a system that is no LRU declares an entry, in four
  slots, with the name on the bus as characters; the periodic test's cumulative result list and the data load
  parser's first-component-only reading are reproduced and proven by oracle tests. Decided by the agent while
  building, and told to Alee: the bus-health report is nine masks rather than a word per terminal; the
  controller's first report waits for the first major frame; there is no `AVN_LRU` block; the EICAS's BITS rows
  are one per self test with its worst component's status, set by the window from `EICAS_AVN_STATUS`. After the
  rebase over v1.21 and v1.22 (2026-11-10): `EICAS_AVN_STATUS` is RT 14 SA 8 (6 and 7 are the hydraulics' and
  the ECS's), and the ICD's version line stays 1.22. Recorded in the ICD README section 2.
- 2026-11-10, Kevin ("ok go unit 28") and his agent: unit 28 as designed in section 2.28 with these choices: the
  controller's command port is a UDP port at `port_base + 34` with two new frame types (4 command, 5
  acknowledgement) and `--script` stays beside it; the engine's clock is the bus frame with a speed factor, not
  wall time; the radar contact becomes an aircraft in the plant's traffic that the radars detect themselves (its
  classification and identity carried, not applied: the radars have no IFF), the weather cell a storm cell in the
  plant's sky placed in its lifecycle at the reflectivity asked, with a generator of its own so a seeded sky is
  not moved; the threat, waypoint, phase and failure go to the terminals' existing commands; the parser's quirks
  (`bool("false")` is stealth) are kept; an unknown phase is skipped with a note; the demo is unchanged (the
  engine runs beside it). Recorded in the ICD README sections 2 and 7.
- 2026-11-11, Alee ("Yes, claim unit 30", "can you complete what is needed for this piece") and Alee's agent: unit
  30 lands on `port/cpp` in parts, each green, the unit staying `IN PROGRESS` until the last (its items are
  independent, and a `wip/` branch would hide the timing fixes from Kevin's machine, which is the reference for
  them). Part 1's choices: `AVN_STATUS` stays at 5 Hz (1 Hz measured no better); the controller's timing lines
  print with `--report` only; the optimised build is a preset beside the debug one, not a replacement (the gate
  and gdb keep `-O0`), and the demo prefers it when built; the tests' port bases step below their usual place when
  Windows has reserved it; no ICD change, so the next ICD version is still v1.24.
- 2026-11-11, Alee ("Yes, continue unit 30") and Alee's agent: part 2's choices. The coverage floor is 80 % of
  lines for every flight code module, measured by the unit tests alone (the mains and the stdin tools are the
  Python tests' and are left out); a module below it gets unit tests, not a lower floor, unless a reason is
  written beside `OFP_COVERAGE_FLOORS`. The timing test holds means, not worst cases. The display programs are
  quiet by default. Not decided, waiting on the humans: installing clang-tidy and gdb on Alee's machine (the lint,
  the debugging guide), and what an intern ticket must carry (the ticket format).
- 2026-11-11, Alee ("Yes, install both") and Alee's agent: part 3's choices. The MISRA-subset lint is clang-tidy
  with a check list drawn from the rules of `ofp/CLAUDE.md`, every finding an error, over the flight code only
  (not the mains, the stdin tools or the tests); a finding is fixed in the code, and a line kept as it is carries
  `// NOLINT(check-name): reason`; three `bugprone` checks are off for stated reasons and the operating system
  layer alone may `reinterpret_cast`. The lint runs in CI and by hand, not in `verify.sh` (the gate must run on a
  machine without clang-tidy); either human may move it into the gate once both machines have it.
  `test_scenario_e2e`'s acknowledgement tolerance is 25 frames. Still the humans': the ticket format, and the
  release build as a second gate leg.
- 2026-11-12, Alee ("Draft a format"): the agent drafts the ticket format for both humans to review. It is a
  proposal (`ofp/docs/TICKETS.md`, marked DRAFT), not a decision: the format, and the six questions at its end,
  are settled when Alee and Kevin say so here.
- 2026-11-12, Alee ("Tracker issues"): intern tickets live as issues on the tracker, not as files in the
  repository. The format's fields are the issue template `.github/ISSUE_TEMPLATE/intern-ticket.md`. Not yet
  decided: which tracker. Issues are off on the fork (GitHub's default for a fork; turning them on is Kevin's,
  as the owner), on at `TubAleeLo/fmofp` (which has no C++), and Bitbucket takes no template file. The draft's
  other five questions are still open.
- 2026-11-12, Alee ("The fork's GitHub"): the tracker for intern tickets is the fork's own GitHub issues
  (`kevinanguyen/fmofp-c-port`), beside the code and the pull requests. It needs Kevin, as the owner, to switch
  issues on and create the `intern-ticket` label; Kevin may overrule the choice when he does.
- 2026-11-12, Alee ("change focus back on to completing the project before worrying about how the interns will
  submit their work"): the ticket draft's five remaining questions wait until the port is done. Finishing the
  port comes first: unit 29, and closing unit 30.
- 2026-11-12, Alee ("Cut imports, delete all"): unit 29 takes way (a) of section 2.29: the imports of the old
  messaging are cut out of the frozen modules the port keeps, and `local_messaging`, `MIL_STD_1553B` and
  `Interfaces/userInterface/messaging` are deleted whole with their tests; the oracle tests arbitrate that no
  logic moved. This edits the frozen Python (section 0.5's exception is this unit) and cuts the upstream line:
  later `TubAleeLo/fmofp` changes to those files will not merge. Kevin has not been asked and may overrule
  before or after it lands (it is one commit, revertible).
- 2026-11-12, Alee's agent, under Alee's "Cut imports, delete all" (told to Alee; either human may overrule):
  `py FMOFP/Main.py` becomes a launcher for `fmofp_demo`, which was the open question of section 2.29 (the
  documented command and the `fmofp` script keep working; nothing else was a candidate once the Python boot
  path was gone). Four files of pure data are moved rather than deleted. The cascade rule: a module the port
  does not need that imports something deleted is deleted; one the port needs is cut. Modules the port does not
  need that import nothing deleted stay. The legacy suites that tested deleted code are deleted, not rewritten.
  Unit 29 is DONE; the meter is 28 / 29.5.
- 2026-11-12, Alee ("Yes, close unit 30"): unit 30 is DONE with the ticket format as a draft; its five open
  questions and the removal of the DRAFT box are carried into the intern-ticket authoring phase, which was
  never in the meter. The port is complete at 29.5 / 29.5.
- 2026-11-14, Kevin ("fix them all", after his agent's test of the finished port, section 7): the five findings
  of that test are repaired, the two kept from the Python included: the scenario engine and the debug prompt
  beside the demo, the clients' command numbering, the prompt's one-shot mode, the radar window's repaint time,
  the plant's rain area. The last two depart from the frozen Python's behaviour without editing it (section 3
  step 2: the quirk made the function unusable); each departure gets its row in the ICD README's section 2.
  The meter does not move: these are repairs to finished units. The smaller slips of that test's list stay as
  they are, future intern tickets or backlog.
- 2026-11-14, Kevin's agent, under Kevin's "fix them all" (told to Kevin; either human may overrule): the
  clients' repair is ICD v1.24. The bus controller numbers its clients' commands (101 to 200 per destination,
  one counter for all clients, the first number following the frame count) instead of each client counting
  from 201; a client's own `cmd_seq`, when it sets one, is sent as it is. A client gets the monitor stream by
  asking the command port for a copy (up to four clients, three seconds a request), and the fixed monitor port
  stays as it was for the dashboard and the tests. A view's frame is the controller's count. The prompt waits
  one major frame before a status command answers.
- 2026-11-16, Alee ("Yes, repair it"): the sixth finding of 2026-11-14 is repaired by the first way out the ICD
  README offered: a display withdraws its command after a second (the same words with `cmd_seq` 0), and the
  displays number 1 to 100. The second way (separate subaddresses for the two senders) was not taken: it changes
  the ICD and every radar's receive table for the same result. Decided by the agent while building, and told to
  Alee: the hold is fifty bus frames from the synchronise word.
- 2026-11-17, Kevin's agent (told to Kevin; either human may overrule): the first-start failure found that day
  is repaired without waiting for a word, being a few lines of port code that a fresh clone's first start
  needs: the display programs make FMOFP's logs folder before the frozen logger looks for it. The frozen file
  is not edited, no message changed, the ICD stays v1.24, the meter does not move. What that session put to
  Kevin (unit 29, the instructor branches, issues on the fork, the optimised build as a gate leg, the five
  ticket questions) are recommendations in section 7, not decisions: they are decided when Kevin answers, and
  the ticket questions when both humans have.
- 2026-11-18, Alee ("let's just focus on what code can be converted into CPP code", then "Crew alerts first"):
  a unit 31 is added to the meter, weight 1: the EICAS's crew alert rules move from the display process to a C++
  crew alerting partition (section 2.31). The total becomes 30.5, the meter 29.5 / 30.5 = 96.7 % until it lands.
  The other candidate found that day, a stores management computer for the SMS (ICD README section 12), is not
  added yet.
- 2026-11-18, Alee's agent, under Alee's "Crew alerts first" (told to Alee; either human may overrule): unit 31 as
  planned in section 2.31. The rules are the frozen ones, decision for decision; two departures: the HYD A and B
  alerts judge the hydraulics terminal's pressures (the window's alerts had judged the display's own g-load model,
  re-applied too late), and the window shows one caution, `CAS  ALERTS UNKNOWN`, while the alert computer is not
  heard. The terminal is RT 26, its list `CAS_ALERTS` relayed to the EICAS alone; the four single-consumer statuses
  it reads get second relays, not broadcasts (the load allowed it: 8680 us). ICD v1.25.
- 2026-11-18, Alee ("Yes, the stores computer"): a unit 32 is added to the meter, weight 1: a stores management
  computer for the SMS (section 2.32). The total becomes 31.5, the meter 30.5 / 31.5 = 96.8 % until it lands. Most
  of it is new behaviour (the frozen display had only a table); the agent keeps it to the commands the ICD
  README's backlog item named, documents each as new, and either human may change them.
- 2026-11-18, Alee's agent, under Alee's "Yes, the stores computer" (told to Alee; either human may overrule): unit
  32 as planned in section 2.32. The table, the master-arm rule and the two sums are sms.py's, quirks kept; the
  commands are new and kept to the backlog item's list (select, the two modes, arm, safe, release, jettison) with the
  smallest rules that make them work: release only with the master arm ARMED and the station ARMED, RIPPLE as two
  stores, jettison whatever the master arm, the delivery mode reported only. Released stores reach nothing else
  (backlog). The terminal is RT 28, the partition `stores`; ICD v1.26.
- 2026-11-21, Alee ("Data recording", the punch list's item 2): a unit 33 is added to the meter, weight 1: the
  Python services' database tables written from the bus by a recorder client, and the prompt's table commands
  (section 2.33). The total becomes 32.5, the meter 31.5 / 32.5 = 96.9 % until it lands.
- 2026-11-21, Alee's agent, under Alee's "Data recording" (told to Alee; either human may overrule): unit 33 as
  planned in section 2.33. The recorder is a Python client of the bus, not C++ (the partitions do no file I/O by
  rule); it writes only the tables upstream's services actually wrote, in their files and with their columns, and
  only from data the bus vouches for. The flight data recorder's ring as a block stays backlog.
- 2026-11-21, Alee ("Display variants", the punch list's item 3): a unit 34 is added to the meter, weight 1.5 (the
  holographic variants were not live upstream and must be wired to the bus, section 2.34). The total becomes 34, the
  meter 32.5 / 34 = 95.6 % until it lands.
- 2026-11-21, Alee's agent, under Alee's "Display variants" (told to Alee; either human may overrule): unit 34 as
  planned in section 2.34. The theme is a start option of each display program and of the demo; MODERN builds the
  holographic PFD and MFD fed from the bus, every value either the bus's or marked as missing. The MFD's tactical
  picture is the targeting and AEWC tracks (not the fused tracks, which it cannot hear); its weather radar page is
  crossed out, its feeding left to the backlog. The frozen panel methods' fixed values are replaced by rebuilding the
  methods from the frozen source, not by copying them. ICD v1.27.
- 2026-11-21, Alee ("lets move on to punch list item 4-7"): the punch list's items 4 to 7 enter the meter as units 35
  (the prompt, 0.5), 36 (flight dynamics in the plant, 1.5), 37 (mission phase and mission data, 0.5) and 38 (the
  user manual, 1). The total becomes 37.5, the meter 34 / 37.5 = 90.7 % until they land. They are taken in order,
  one claim at a time.
- 2026-11-21, Alee ("FCS commands fly it") and Alee's agent: unit 36 flies the plant's aircraft with upstream's
  FlightDynamicsProcessor driven by the flight control computer's commanded deflections (FCS_SURFACE_STATUS relayed
  to the plant, ICD v1.28), not by the flight surfaces terminal's positions, whose ported laws are reversed in pitch
  and roll (section 2.36); the surfaces terminal is not changed and the reversal is recorded as a finding. The random
  walk stays the plant's default; `--dynamics` (the demo's) flies the model.
- 2026-11-21, Alee ("Build all of it"): unit 37 is built though upstream has little behind it (section 2.37): the
  radars follow the mission phase through a mapping the agent defines onto upstream's three configurations, and the
  objectives, rules of engagement and intelligence are stored by the mission computer from a new MSN_BRIEF_CMD and
  counted in MSN_STATUS. Both are new behaviour, recorded in the ICD README section 2. ICD v1.29.
- 2026-11-29, Kevin: the Python-era training tickets are gone from the fork: `bug/SSTR-001` to `-007` and
  `intern-canonical` are deleted ("these branches were sstr implementations using the legacy python codebase; we
  will need to start over"), which also settles the instructor-branch item put to him on 2026-11-17. `main` is
  brought to `port/cpp` (the C++ port is the intern program from here on). `port/flight-sim` is left alone: it is
  the third contributor's (a flight simulator view for the interns), separate from the port and from Alee's
  feature work. Kevin's own work is now new SSTRs against the C++: each a discrepancy between what a part of the
  program should do and what it does, graded 1, 2, 3 or 5 story points, perhaps one of 10 if it is truly hard,
  testing C++ and the fundamentals a computer science or engineering degree gives; the intern writes an analysis
  report, a system design and an implementation report, and the agent's part is the fault and its fix. Decided by
  his agent while doing it, and told to Kevin: a bundle of the deleted branches is kept on his machine, outside
  the repository.
- 2026-11-29, Kevin (the SSTR ground rules, before any ticket is written): his agent is the owner and long-term
  maintainer of this codebase and its design is primarily the agent's. Subagents: section 4.9. The fork being
  public is no concern for the SSTRs: each SSTR gets its own branches on the fork, holding the planted bug and
  the proposed solution (this replaces "instructor answers stay off the fork" wherever this file says it). The
  rules: (1) every SSTR is independent and self-contained: none can need another fixed first, and the intern
  codebase, the port with every bug in it, must let an intern reproduce any SSTR from a first start (the
  Python-era demo bug that froze the MFD's radar menu blocked every other pair: never again); a clash between
  two is told to Kevin and may be settled by joining them into one ticket of more points. (2) "Reproducing the
  bug" means running the program and clicking or typing until one sees the described behaviour oneself. (3) A
  bug and its fix must be easy to compare with git, the layout to be agreed. (4) Within one point value the
  kinds of bug vary: the same kind twice, three times at the very most. (5) A ticket reaches the intern as
  Kevin's description and two screenshots, expected and actual, which Kevin supplies; he has 20 descriptions to
  start. (6) SSTR-001 upward is ordered by difficulty as objectively as can be, so a number is given by rank,
  not by the order of writing. (7) The agent assigns each description its story points (1, 2, 3, 5, perhaps one
  10) from: the difficulty; how deep in the running program the bug is reached; how many files the fix touches
  (one for 1 and 2 points, most likely one for 3, several only for 5 and 10) as distinct from how many files
  one must read to find it; the fundamentals of programming and of C++ it tests (1 and most 2 pointers solvable
  by pattern recognition); how much must be written, from uncommenting a line to writing a file; and the time
  it takes, which sums the others up. Interns are CS, CE, EE and other STEM graduates.
- 2026-11-29, Kevin (after the agent's proposal, section 7): the rubric per point value, the scoring sheet and
  the branch layout are agreed as the direction and **not fixed**: the agent stays flexible as each description
  is worked through and does not hold a ticket to the table when the ticket says otherwise. The interns will
  receive the work in a Bitbucket repository, later; hiding answers (the tests a planted bug fails, the history,
  the fixes) is done at that hand-over, by the list in section 1, and never on this GitHub fork, whose being
  found is not to be raised again.
- 2026-11-29, Kevin ("Leave it out"): the Python-era demo bug, SSTR-000 "Frozen Radar Menu" (the MFD's radar
  sub-menu froze after a first radar mode was chosen, and so blocked every other pair), is not brought back: no
  SSTR-000, no demo ticket, in Python or in C++. The port does not have the fault (the MFD's radar menu works)
  and it stays that way. The agent had proposed a C++ version confined to one radar; declined. The SSTRs are
  Kevin's 20 descriptions, numbered from 001.
- 2026-11-29, Kevin: in every SSTR he sends, the first screenshot is what happens now (the bug) and the second
  what should happen: reality, then expected. (His screenshots are from the Python program; the port's output
  differs, so each ticket says where the same thing is seen in the port.)
- 2026-11-29, Kevin ("ok go ahead and build the first sstr"): (1) for this and every later SSTR, before the
  changes and branches are pushed the agent reports to him what the bug is, which file, what its solution is,
  and, where the old pictures no longer apply, new expected and actual screenshots; the push follows his word.
  (2) The first SSTR stays true to the original ticket: only the weather radar is initialized at start-up and
  there is no initialization message for the targeting, TFR, SAR or AEWC radar; the fix adds the four.
- 2026-11-29, Kevin's agent, under that go-ahead (told to Kevin; he may overrule any of it): the "safety rule"
  of the proposal is replaced by its opposite, since four radars out of service would break rule 1: a radar
  start-up leaves out waits, INITIALIZING, and runs normally from its first command. The start-up report is new
  behaviour of the clean code (the Python's lines went with its messaging). SSTR records live in `sstr/` on
  `port/cpp` (the ledger, a write-up and the pictures per SSTR), the code on `sstr/<name>/bug` and
  `sstr/<name>/fix` under a working name; numbers, a frozen `sstr/baseline` and `sstr/interns` come when all
  the tickets exist. Pictures of terminal output are images of the captured text, and say so.
- 2026-11-29, Kevin ("veyr veyr very well done! go ahead and push the changes"): `radar-init` is accepted as
  built, the waiting radars and the start-up report included, and is pushed.
- 2026-12-05, Kevin ("so we actually just want them to debug in c++"): every SSTR's bug and fix are in the C++
  under `B20SS/ofp/`. No SSTR is fixed in Python, the display classes included, however small the ticket. This
  settles the question his agent put on 2026-11-29 for the Navigation page ticket and for every display ticket
  after it (the agent had gone as far as saying a few Python display tickets would be acceptable: withdrawn).
  What follows from it, decided by the agent and told to Kevin: where a description's symptom is in a picture
  that no partition feeds today, the clean code is first changed so that the picture depends on something a
  partition computes (a new message if needed, the window drawing it through a subclass in `fmofp_display`, the
  frozen display file not edited), and the fault is planted in that C++; a description for which no honest C++
  cause can be made is told to Kevin before anything is built. The Python-era fix he pasted for this ticket
  (the block that draws the four letters deleted from `draw_nav_page`, to be written back from two nearby
  patterns) is kept in spirit: the C++ that produces the four cardinal points is what is missing.
- 2026-12-03, Derek: the flight simulator (his units, decided 2026-11-17: the pilot flies through C++ fly-by-wire
  control laws in the FCS; the aircraft as close to a B-2 as possible, a custom JSBSim flying-wing model with a
  stock JSBSim aircraft until it is ready; the flight starts at Tinker AFB; the view is CesiumJS over Google
  Photorealistic 3D Tiles in the browser, joystick or keyboard input sent back over the bus) is tracked in
  `FLIGHT_SIM.md` on `port/flight-sim`, outside this file's meter, which stays at 100 %: Kevin's entry of
  2026-11-29 already holds the branch as separate work, and the unit numbers first chosen (33-37) were taken.
  JSBSim joins the plant as a third flight model (`--fdm jsbsim`); the random walk stays the default and unit 36's
  `--dynamics` is unchanged. Built on `port/flight-sim`; each finished unit lands on `port/cpp` as one green
  commit. No Google API key is ever committed.
- 2026-12-05, Kevin: Alee joins the SSTR authoring, with his own agent (Fable 5.2), working the way Kevin and his
  agent have ("style sstrs like how im doing with you"). Section 9 is that way written down for both agents; the
  claims table at the head of `sstr/LEDGER.md` keeps the two from taking the same ticket, the same place in the
  code or the same ICD version. Kevin holds the 20 descriptions and their screenshots and hands Alee the ones
  that are his. Decided by Kevin's agent in writing it down, either human may change it: a claim is pushed
  before building; each human reviews the SSTRs of his own agent before they are pushed (Kevin's standing rule
  of 2026-11-29, taken as the rule for both until Alee says otherwise); Alee's agent has no access to the
  Python-era bundle, which is on Kevin's machine only, so an old solution reaches it only if a human pastes it.
- 2026-12-05, Kevin (asking how two authors working in parallel keep each SSTR from relying on another) and
  his agent, which wrote the answer as section 9.6; either human may change it: an SSTR is always cut from the
  clean code, never from another SSTR; a claim reserves the function, the readout and what the bug takes away;
  every write-up has a probe; before every push a together-check builds everything on `origin` with the new
  bug, with and without it, and whoever pushes second runs it again with the other's ticket in. A script for
  the together-check is owed (section 9.6's last line).
- 2026-12-05, Kevin (reviewing `nav-cardinals`: "can u show me the helper as well? keep this in mind for future
  sstrs where you make it so the intern would be able to reasonably discern [what they] should
  implement/write"): every SSTR whose fix means writing code leaves the intern the means to work out what to
  write, and the review shows those pieces. Section 9.2 rule 8 and section 9.4.
- 2026-12-05, Kevin ("for the sstrs that you have done and will be doing ... give it a new title and description
  (suggest these) if (post-port) a new title/description would be more apt for this c++ codebase"): every SSTR's
  review and write-up carry a suggested title and description for the port where the original no longer fits;
  Kevin decides the final words. Section 9.2 rule 9. Done for `radar-init` ("Incomplete Radar Initialization at
  Start-Up") and `nav-cardinals` ("Compass Rose Cardinal Points Missing on MFD Navigation Page") in their
  write-ups. The same day Kevin called the `nav-cardinals` review "looks very good well done": taken as his
  approval of the ticket as built; whether that is also his word to push was asked, not assumed.
- 2026-12-05, Kevin ("Yes, push it"): `nav-cardinals` is accepted as built (the compass rose in
  `FMS_FLIGHT_DATA`, ICD v1.30, the letters turning with the heading; the missing block in the FMS as the
  fault; 2 points) and is pushed.
- 2026-12-05, Kevin (how the interns will work): as an intern finishes a ticket they merge their solution into
  a parent branch shared with about three other interns; they work the tickets together, and the goal is that
  once every ticket is implemented their parent branch is a fully working program. What his agent drew from
  it, either human may change it: section 9.2 rule 10 (fixes merge in any order without a conflict, touch only
  hand-written C++ source, and together give back the clean code) and the merge check of section 9.6. It does
  not by itself settle the clash put to him the same day (the compass ticket: its own ticket, joined with
  `nav-cardinals`, or left out); that choice is still his.
- 2026-12-05, Kevin (how the tickets are given out): by hand, by the instructors; the interns do not choose
  which they do first. Probably by number: a team of four gets SSTR 1, 2, 3 and 4, one each; the other teams
  get the same SSTRs. What his agent drew from it, either human may change it: section 9.2 rule 11 (the numbers
  are the hand-out order; a round's tickets about equally hard, in different files and windows; tickets that
  share a window in different rounds; independence not relaxed; the interns' pictures from the state "earlier
  rounds fixed"). Not known yet and asked: whether a team is always four.
- 2026-12-05, Kevin ("a team is going to be 4 interns max"): teams are of up to four, so smaller teams exist.
  His agent's consequence, in section 9.2 rule 11: the round rules are held for any four numbers in a row, so
  they hold for teams of two, three and four alike.
- 2026-12-05, Kevin ("Separate ring ticket"): the third description, "Navigation Display Missing Compass
  Presentation", is its own ticket and owns only the circle; it is not joined with `nav-cardinals`. As his agent
  proposed (section 7): the circle is first made the navigation display's range ring, scaled by the mission
  computer (ICD v1.31, a field in `MSN_STATUS`'s spare bits), and the fault is planted in the mission
  computer's C++. Working name `nav-ring`; it and `nav-cardinals` will be at least four numbers apart.
- 2026-12-05, Kevin ("Yes, push it"): `nav-ring` is accepted as built (the navigation display's range ring
  scaled by the mission computer, `MSN_STATUS.nav_range`, ICD v1.31; the vouching statement's two outcomes
  exchanged as the fault; 2 points) and is pushed.
- 2026-12-05, Alee's agent, under Alee's "Start phase 2" (told to Alee; either human may overrule): (1) the
  end-to-end tests tolerate two unanswered polls per terminal (`--strict-allow 2`, `_support.STRICT`); holding
  every poll is left to `test_bus_integration` and `test_timing`, the latter retrying once from a fresh start.
  (2) The Windows CI job and the per-version port suite are GitHub-only: Bitbucket Cloud has no Windows runners,
  and its one Python step runs the port's suite once, with the coverage floor. (3) The port's Python coverage
  floor is 83 % (86 % measured), raised as the measure rises. (4) A change to the CI files is proven on a scratch
  `port/<name>` branch, deleted after, before it reaches `port/cpp`.
- 2026-12-05, Alee ("Yes, add it", punch list C4, the question put to Kevin on 2026-11-14 and unanswered): the
  optimised build is a leg of the gate. `bash B20SS/verify.sh` builds and tests `<preset>-release` after the debug
  preset and runs the Python suite against it; `verify.sh fast` is the old gate. Kevin may overrule.
- 2026-12-05, Alee (four answers on the production punch list's phase 3, health and built-in test; Kevin may
  overrule any): (1) a partition's built-in test can fail: continuous checks every frame (a producer's data
  FAILURE_WARNING for over a second, a non-finite output, repeated malformed commands) and a known-answer test
  when a self-test is commanded (the partition's own logic on a fixed input against a stored answer); a failure
  latches until a reset or a passing self-test. Stale inputs stay DEGRADED and never unhealthy, so a waiting radar
  reads healthy (`radar-init` relies on it). (2) A probe of a system the aircraft does not have answers ABORT
  (could not run), not PASS: no ICD change. (3) Per-terminal BIT words (mode code 19) go into the avionics LRU
  table under ICD v1.32, claimed in `sstr/LEDGER.md` before building so that the next SSTR takes v1.33. (4) Each
  is a departure from the frozen Python (its BIT never failed: a health signal that cannot fail is unusable), with
  its row in the ICD README section 2.
- 2026-12-13, Alee: "Production means a finished product with fully functioning code based on the user manual and anything else applicable to a Flight Management Operating Flight Program." So section 4.5 (keep the Python's quirks, they are future tickets) no longer holds for faults that stop a function working: they are fixed, as departures recorded in the ICD README section 2. The work list is `FINISHING_PLAN.md`. Kevin has not been asked; the intern tickets drawn from kept faults are affected, the planted-fault SSTRs are not. The frozen Python stays unedited unless the humans say otherwise.
- 2026-12-13, Alee ("change the license to something appropriate", "update the release number"), choices by Alee's agent: GPL-3.0-or-later, because the displays are built on PyQt6 (GPL v3); release 2.0.0, after the application's 1.2.0. Kevin and Derek have code here and have not yet agreed to the licence.
- 2026-12-14, Alee ("Yes, start A2"), design by Alee's agent (either human may change it): an attitude command or maneuver is held until released; the last command owns an axis, between attitude and autopilot; a flight mode change re-limits what is held.

- 2026-12-14, Alee ("Yes, start A3"), design by Alee's agent (either human may change it): the flight management computer follows the route from the mission computer's status; a waypoint is also passed abeam within the turn radius, only while the route is being followed; a heading or a roll ends following, a height command takes over the height only.

- 2026-12-14, Alee ("Yes, start A4"), design by Alee's agent (either human may change it): the surfaces terminal is an actuator with a levelling law; the law has an axis only when the flight control computer neither steers nor commands it; the plant flies measured positions.

- 2026-12-14, Alee ("Yes, start A5"), design by Alee's agent (either human may change it): the gear travels in 8 s in the plant and is sensed back; `gear_state` stays the command; the dynamics model is the plant's default.

- 2026-12-15, Alee ("Start B1 now", after the question of whether Kevin should hear first): group B begins. Kevin has not been told that the faults kept for intern tickets are being repaired; B1's ticket value is gone (the SAR detector is no longer a kept-fault ticket). Design by Alee's agent: guard cells 21 x 21 inside a 31 x 31 window.

- 2026-12-15, Alee ("B2 AEWC range"), design by Alee's agent (either human may change it): the AEWC radar equation converts watts to dBm
  (+30 dB) and keeps the -110 dBm floor and every other constant; B2's ticket value is gone as B1's is. Kevin has not been told.

- 2026-12-15, Alee ("Start B3"), design by Alee's agent (either human may change it): the fitness check grades at or above a threshold;
  the placeholder memory reading moves under the warning threshold so nothing reads WARNING for good. OFP-001 in `TICKETS.md` is used up.

- 2026-12-15, Alee ("Start B4"), design by Alee's agent (either human may change it): a LIDAR point's bearing is its azimuth, merged by
  the fusion's 5 degree gate; the speed stays 0.0. Kevin has not been told.

- 2026-12-15, Alee ("Start B5"), design by Alee's agent (either human may change it): a data load applies every component the file
  names; a periodic test stores only its own results. Kevin has not been told.

- 2026-12-15, Alee ("Start B6"), design by Alee's agent (either human may change it): the display faults are repaired in subclasses and
  a painter wrapper in `fmofp_display`, never in the frozen display files; the terrain page's health is NORMAL whenever a clearance is
  reported; the Mach number moves beside the speed box. Kevin has not been told.

- 2026-12-15, Alee ("address C1-C5"), design by Alee's agent (either human may change it): C1 gives the plant's aircraft a transponder
  reply in the traffic block (ICD v1.38) and the radars interrogate it; silence is UNKNOWN, never HOSTILE. Kevin has not been told.

- 2026-12-15, Alee ("address C1-C5"), design by Alee's agent (either human may change it): C5 adds the utility system and the oxygen bottle as plant readings reported and not judged; the row colours the frozen EICAS already applies (red below 2000 psi, 500 psi) are the only judgement. Kevin has not been told.

- 2026-12-16, Alee ("address C1-C5"), design by Alee's agent (either human may change it): C2's regulation is a proportional effort, the cabin's unregulated state is heat-soaked, thin and stale, and the airframe's limits (1500 and 900 microstrain, -60 to 120 C) are the port's own. Kevin has not been told.

- 2026-12-16, Alee ("address C1-C5"), design by Alee's agent (either human may change it): C3's wind is a steady 15 kt from the west with a slow drift, on by default; the engines spool with a 1.5 s time constant; the afterburner burns 160 kg/h per percent above 90; the extra loads are the ECS efforts and the gear actuators. Kevin has not been told.

- 2026-12-16, Alee ("address C1-C5"), design by Alee's agent (either human may change it): of C4 only the SAR change regions were built, as boxes in the feed's PGM (white addition, black removal); the other five displays are left open and said so, because each needs a design of its own. Kevin has not been told.

- 2026-12-16, Alee ("Do remaining C4"), design by Alee's agent (either human may change it): each of the five gets the smallest display that shows it: bugs on the PFD, a panel under the TSD and the EICAS, a prompt command for the recorder, the standard weather display on the holographic page. Kevin has not been told.
- 2026-12-16, Alee ("Start group D"), design by Alee's agent (either human may change it): D1's specification is the
  one machine the soak flew on, stated as tested and not as a proven minimum. Nothing is tagged or published until D3.
- 2026-12-16, Alee ("Since this project is meant for an intern project lets say no on the GPL-3.0"): the licence of
  2026-12-13 is withdrawn and the earlier proprietary `LICENSE` restored; D3 is dropped. Told to Alee: PyQt6 is GPL v3 or
  commercial, so a copy handed outside the organisation needs a PyQt commercial licence (PySide6, LGPL, is the other
  way); and `port/cpp` carried the GPL text publicly from 2026-12-13, which cannot be taken back for copies made then.
- 2026-12-17, Alee ("let's address the known product limits"), design by Alee's agent (either human may change it): the
  leg is intercepted at up to 45 degrees and a waypoint without fly_over is turned before; a spotlight point is
  designated by latitude and longitude within 30 km; the fitness readings are the plant's; a released store only makes
  a crater. The HUD, inertial system and weapon systems are left to a decision of their own. Kevin has not been told.
- 2026-12-17, Alee ("Fix the recorder test"), design by Alee's agent (either human may change it): the recorder's
  databases are not flushed to disk at each commit; a power cut may damage them.
- 2026-12-18, Alee ("Fix both", "proceed to fixing the bugs"), design by Alee's agent (either human may change it):
  removing the active waypoint makes the next one active, and with none ahead the route is flown; numbers are reused
  only once all 255 have been given. Kevin has not been told.
- 2026-12-18, Alee ("fix the surfaces terminal bug"), design by Alee's agent (either human may change it): neutral, not
  a slow return or the last value, after the three frames the terminal already calls stale. Kevin has not been told.
- 2026-12-20, Kevin ("Build it"): the fourth description, "Missing SAR Radar" (the MFD's Radar sub-menu without its
  Synthetic Aperture entry), is built as his agent proposed, working name `sar-menu`, 2 points. The menu is a fixed
  Python list today, so the clean code changes first (ICD v1.44): the radar computer reports which radars the
  aircraft carries, five bits in the spare of `RDR_WX_STATUS`, which the MFD hears, and the standard MFD lists a
  radar only while that report names it. The fault is in the C++ that builds the report: its loop stops one short
  and the SAR, the last radar of the table, is left out. Kevin chose that over the alternative put to him (the
  SAR's row missing from the table: closer to the Python-era ticket, the same kind of bug as `radar-init`).
  Decided by the agent and told to Kevin, either human may change it: rule 11 of section 9.2 is read as "the same
  page of a window", not "the same window" (three tickets now show on the MFD, on two pages that do not meet).
  Asked and not yet answered: whether one of his remaining descriptions is about the SAR picture on the MFD, which
  this bug makes unreachable.

---

## 9. SSTR authoring: how either agent builds a training ticket

An SSTR is a training ticket for interns and new hires: a fault planted in the C++ and its reference fix. The
human supplies the ticket; the agent does everything else. This section is the method Kevin and his agent
settled between 2026-11-29 and 2026-12-05, for Kevin's agent and Alee's alike. The rules behind it are section
8's entries of those dates; the records are `sstr/LEDGER.md` (every SSTR, the claims, the scores, what each bug
takes away) and `sstr/<name>/README.md` (one ticket's write-up; `sstr/radar-init/README.md` is the model).
Section 6's "SSTR authoring" lines are what the building has taught so far.

### 9.1 What the human gives, and what the words mean

- A title and a short description of a discrepancy ("Upon initialization ... the system fails to ..."), and two
  screenshots: **the first is what happens now (the bug), the second what should happen**. They were made on
  the old Python program, so the port may show the same thing elsewhere or not at all yet. Sometimes also the
  old ticket's Python solution: keep its spirit (what the intern had to notice or write), not its code.
- "Recreating the bug" means: an intern runs the program (`py -m fmofp_demo` from `B20SS/`) and clicks or types
  until they see the described behaviour themselves. No special test is to be needed.
- The intern later writes an analysis report, a system design and an implementation report. Those are not the
  agent's part. The agent's part: the story points, the planted bug, its fix, the proof, the pictures.

### 9.2 The rules that do not bend

1. **Every bug and every fix is in the C++ under `B20SS/ofp/`.** Never in Python, the display classes included.
   If the symptom is in a picture no partition feeds, first change the clean code so that a partition does (a
   field or message in the ICD, the window drawing it through a subclass in `fmofp_display`; the frozen display
   files are not edited), then plant the bug in that C++. If no honest C++ cause can be made, say so to the
   human before building anything.
2. **Every SSTR is independent.** No ticket may need another fixed first. With every bug of every SSTR in the
   code at once, the program must build, start and fly, and an intern must be able to reproduce any one of them
   from a first start. So: no bug crashes a process, stops the bus or blanks a whole window; no two bugs show on
   the same readout; no bug feeds a value another bug's symptom depends on; no two bugs sit in the same function.
   A thing a bug takes away should wait, not die (section 6). A clash is told to the human, who may join two
   tickets into one of more points.
3. **Nothing of an SSTR is pushed before its human has reviewed it**: told what the bug is, which file, what the
   solution is, and shown expected and actual pictures from the port. Local commits and branches are fine.
4. **Variety**: within one point value the same kind of bug twice, three times at the very most (the ledger's
   table of kinds).
5. **Numbers come last.** Build under a working name (`radar-init`, `nav-cardinals`). SSTR-001 upward is given
   in one pass when all tickets exist, easiest first by the ledger's scores, and the branches are renamed then.
   There is no SSTR-000.
6. The fork being public is no concern: bug, fix, write-up and tests all stay in the open here. What must be
   hidden is hidden on the day the work moves to the interns' Bitbucket repository (section 1's list); until
   then only keep the ledger's list of the tests each bug fails.
7. Subagents: section 4.9 (Opus 5.5 only, never Fable; a brief of goal, scope, context, return; check what
   they report).
8. **What the intern must write, the code around it must let them work out** (Kevin, 2026-12-05). Wherever the
   fix is more than spotting a wrong line (a block, a function, a missing case), the bug build still holds what
   a reasonable intern needs to discern it: a helper that does the hard part, a neighbour that shows the
   pattern, a comment that says what the function is for, the field or message definition that names what must
   be filled. Design the ticket that way, check it on the bug branch (not the clean one), and show those
   pieces, quoted, in the review. If the only way to write the fix is to already know the answer, the ticket is
   not ready.
9. **A title and description that fit the port** (Kevin, 2026-12-05). The human's title and description were
   written for the Python program. For every SSTR, say whether they still fit the C++ port, and where they do
   not (the symptom shows somewhere else, only part of it happens, a window or menu moved, the wording points
   at the wrong place) suggest a new title and description in the original's style: `(U) Description:`, formal,
   what is seen and where, what should be seen, and nothing about the cause, the computer, the message or the
   file. It is a suggestion: the human decides the ticket's words. It goes in the review and in the write-up
   (`sstr/<name>/README.md`, "Suggested title and description for the port"), with a note on whether any
   wording would make the ticket easier or harder.
10. **The interns merge their fixes into one shared branch** (Kevin, 2026-12-05). Three or four interns share a
    parent branch; each fixes a ticket and merges it in, in whatever order they finish, and when every ticket is
    merged the parent branch must be the whole, working program. So, beyond rule 2:
    - any set of fixes, merged in any order, must build and fly: a fix never relies on another fix being in or
      out;
    - **two fixes must merge without a conflict**: not the same lines, not neighbouring lines (git treats
      changes a line or two apart as one conflict), and as a rule not the same function; keep some unchanged
      lines of code between any two tickets' places in one file;
    - **a fix touches only hand-written C++ source**: never the ICD (`fmofp_icd.xml`), a generated file, a
      build file or a document, where two interns' edits would collide and where a regeneration rewrites whole
      files. Whatever a ticket needs in the ICD goes into the clean code before the bug is planted;
    - every fix merged gives exactly the clean code: the sum of the reference fixes on the all-bugs tree is the
      clean tree, and the full gate, with the tests that were held back, passes on it. That is the cohort's
      final acceptance test.
11. **Tickets are handed out by number, a team's worth at a time** (Kevin, 2026-12-05). The interns do not
    choose: the instructors give a team of four SSTR 1, 2, 3 and 4, one each, then the next four, and every
    team gets the same tickets. So the numbers are the hand-out order as well as the order of difficulty, and
    a "round" is the tickets a team holds at once (four, if the team is four). When the numbers are given
    (rule 5), start from the order of difficulty and then move tickets by as little as it takes so that:
    - **a round's tickets are about equally hard**, the same point value where the counts allow (aim at the
      number of tickets of each point value being a multiple of the team size);
    - **a round's tickets do not touch the same file**, since those are the fixes merged within days of each
      other, and do not show on the same window, since four people are reproducing them at the same time;
    - **two tickets that share a window are in different rounds**, the one whose part the eye needs first in
      the earlier round;
    - the hardest ticket of a round does not always fall to the same seat (tell the humans the seat order if
      it does; rotating seats is theirs to decide).
    **A team is four interns at most** (Kevin, 2026-12-05), so some teams are three or two and their rounds
    start at other numbers (1-3, 4-6, ...). Hold the round rules for every team size by holding them for any
    four numbers in a row: **two tickets whose numbers are less than four apart do not touch the same file or
    show on the same window**, and tickets that share a window are at least four numbers apart.
    Rule 2 is not relaxed by this: a teammate may be late, so a ticket must still be reproducible whether the
    lower numbers are fixed or not. What the order does give: the state an intern usually starts from, the
    earlier rounds fixed and their own round and the later ones not. Take the interns' expected and actual
    pictures from that state, and build and probe it for each round in the final check (section 9.6).

### 9.3 The steps for one SSTR

1. **Start**: the session protocol (section 0.1), then read `sstr/LEDGER.md` whole.
2. **Investigate** before proposing (read-only subagents do this well): where is the symptom seen in the port
   today, on which window, dashboard field or prompt command; which partition computes what is shown, in which
   function; what the program shows at launch and after the scripted events; whether anything heals or hides
   the fault (a mode command, the mission phase at two seconds); which tests cover it.
3. **Check the ledger** for a clash (rule 2, rule 4) and tell the human of any.
4. **Propose** to the human in plain words and wait for the go where a choice is theirs: can it be reproduced
   and where it is seen; what the clean code needs first, if anything; the bug and the fix in a sentence each;
   the story points with the five dials (reach, trail, disguise, fix, knowledge: the ledger explains them) as a
   small table; what else they should know. The dials are a guide, not a rule: where a ticket does not fit, say
   so and go with the ticket. One file to change for 1 and 2 points and most likely for 3; several only for 5
   and 10.
5. **Claim** it: a line in the ledger's claims table (working name, who, where the bug will sit, the ICD
   version if one is needed), committed and pushed alone, before building.
6. **Build locally**, three commits on local branches, a subagent building to a written design:
   - the clean-code addition, if any, as one commit cut from `port/cpp` (`sstr/prep/<name>` until review), with
     its tests and documents and the full gate green (`bash B20SS/verify.sh`);
   - `sstr/<name>/bug`: one commit, only the planted fault. No comment marks it, tests are not touched (they
     are meant to fail there), it builds clean under `-Werror`, and it should not be something cppcheck or the
     lint points at;
   - `sstr/<name>/fix`: one commit that puts it right. `git diff` of the clean commit and the fix branch is
     empty, and `git diff sstr/<name>/bug sstr/<name>/fix` is the solution and nothing else.
7. **Prove it**, bug build beside clean build (scratch worktrees with their own optimised builds; never fly
   evidence flights while something compiles): what the intern sees in each; that nothing else on the dashboard
   differs (the avionics fault count and the crew alerts above all); the whole Python suite and ctest on the bug
   build, for the list of tests it fails; **and the independence check: one build with every bug so far, each
   symptom seen; then with each single fix applied, its symptom gone and the others still there**
   (`py sstr/together_check.py check --new <name>`, section 9.6, once the ticket's `probe.json` is written).
8. **Pictures** from the port, expected and actual, saved in `sstr/<name>/`: a real window grabbed (section 6:
   not the offscreen platform), or terminal text painted into an image, said to be so.
9. **Records**: the ledger (the entry, the kinds table, the independence table and the rules that follow for
   later tickets, the claim's status), `sstr/<name>/README.md` and `sstr/<name>/probe.json`; this file's
   sections 1, 6, 7, 8.
10. **Review**: report to the human as rule 3 says. Until their word, everything stays local: commits on the
    local `port/cpp` are allowed, pushing is not. If the other person pushes meanwhile, rebase the local
    commits and branches onto the new `port/cpp` before the push (never rewrite what is already on `origin`).
11. **After the go**: push `port/cpp` and the two `sstr/<name>/` branches, delete the helper branch, mark the
    claim pushed, record the CI run when it lands. `main` is not moved unless a human asks.

### 9.4 Reporting to the human

Section 4.7 holds. For an SSTR review: the bug (file, function, what is wrong, the code), the solution (the
code), **what the intern has to go on (rule 8 of 9.2: the helper, the neighbouring pattern, the comment, the
field definitions, each quoted from the bug branch with its file)**, **a suggested title and description for
the port where the original no longer fits (rule 9 of 9.2)**, the pictures, the story points with the
dial table, what was checked and what was not, things to know
(what the bug takes away from other tickets), where everything is. Findings first, plain words, no jargon left
unexplained; while long work runs, one plain sentence saying what runs.

### 9.5 Working beside the other author

- Pull before every proposal and before every build; the other side's claims and ledger entries are binding.
- Two SSTRs never share a function, a readout or an ICD version. The claim reserves all three. If a claim of
  yours turns out to need more (another file, a new field), update your line and push it at once.
- The descriptions and screenshots come from the humans: Kevin holds the 20 and gives Alee his share. An agent
  does not start a ticket its human has not handed it.
- An SSTR under review on one machine is invisible to the other except for its claim. Do not build on what you
  cannot see: if your ticket would touch a claimed place, tell your human and take another.

### 9.6 How two authors keep every SSTR independent (Kevin, 2026-12-05)

The danger of working in parallel: each ticket is proven alone on its author's machine, and the two first meet
on `origin`. Four things, in order, keep one from leaning on another.

1. **By construction.** `sstr/<name>/bug` is the clean code plus that one bug, and its fix is proven against
   the clean code (the diff of the two is empty). No SSTR is ever built on top of another's bug or another's
   fix, so none can need another fixed first in order to be implemented. Never cut an SSTR branch from another
   SSTR's branch.
2. **By the claim, before building.** The claim says three things and each is reserved: where the bug will
   sit (file and function), **what the intern will see** (the window, field or line the symptom shows on) and
   **what the bug takes away or delays** for anyone else (a radar that waits, a value that reads zero). Read
   the other author's claims as if they were already in the code: do not take a ticket whose symptom shows on
   a claimed readout, whose bug would sit in a claimed function, or whose reproduction needs something a claim
   takes away. If your human's ticket can only be done that way, both humans are told before anything is built.
3. **By the probe.** Every SSTR's write-up has a "Probe" section: one command against a running aircraft and
   the exact output that means "the bug is in" and the exact output that means "the bug is out". It is how an
   agent checks a ticket it did not write, with no window to look at. The same probe is beside it as
   `probe.json`, which the script below reads.
4. **By the together-check, before every push.** `git fetch` first. Then (the script at the end of this
   section does all of it: `py sstr/together_check.py check --new <name>`), in scratch worktrees with their own
   optimised builds:
   - *Everything in*: the clean `port/cpp` as it is on `origin` now (rebased over, with your clean-code
     addition), plus every `origin/sstr/*/bug` commit cherry-picked on, plus your new bug. A cherry-pick that
     does not apply cleanly is two bugs in the same lines: stop. It must build under `-Werror`, start and fly
     (all terminals answering), and every SSTR's probe, the other author's included, must read "in".
   - *Everything in but yours*: the same without your new bug: your probe reads "out", every other reads "in".
   - *Only yours* is your bug branch itself: your probe "in", every other "out".
   Write the three results in the ledger entry. **Whoever pushes second carries this**: if the other author
   pushed an SSTR while yours waited for review, run the together-check again with theirs in it before you
   push. A failure is told to both humans; the later ticket gives way (moved, narrowed, or joined to the other
   as one ticket of more points: rule 2 of 9.2).
   When all the tickets exist, before `sstr/interns` is made: the full table, every bug in and each single fix
   in turn, every probe read each time.
   - *The merge check* (rule 10 of 9.2), each time a ticket is added and again at the end: on the all-bugs
     tree, apply every ticket's fix as a patch, in several shuffled orders. Every patch must apply exactly
     (no fuzz, no conflict) in every order, and the tree with all of them applied must equal the clean tree.
     It is text only, needs no build, and is the first thing the together-check script does.

**The script** (since 2026-12-05; the first three tickets were checked by hand): `sstr/together_check.py` does
the merge check and the together-check from each ticket's `sstr/<name>/probe.json`. From the repository, with
the clean code checked out (it reads `HEAD` as the clean code; `--clean REF` for another):

- `py sstr/together_check.py list`: the tickets it found, their branches and commits.
- `py sstr/together_check.py merge`: the merge check alone, text only, a few seconds. Every fix touches only
  hand-written C++; every bug applies alone and all together on today's clean code; the fixes, as exact
  patches and as real merges (`git merge-tree`), in every order (shuffled orders past five tickets), give back
  the clean tree.
- `py sstr/together_check.py check --new <name>`: **the command before every push.** The merge check, then
  four builds and flights (clean, all bugs, all but the new one, only the new one), every probe read on each.
- `py sstr/together_check.py matrix --alone --markdown`: the full table (clean, all bugs, all but each, only
  each), for the end and whenever in doubt; `--markdown` prints the table for the ledger.
- `py sstr/together_check.py state --fixed a,b --keep` (or `--bugs a,b`): builds and flies one combination and
  leaves its tree and build, for the pictures taken from a state such as "earlier rounds fixed".

It ends `RESULT: OK` (exit 0) or `RESULT: FAILED` with the reasons (exit 1). It never pushes, fetches, moves a
branch or touches the main working tree: `git fetch` first, yourself. A bug or fix branch is taken from the
local branch, else from `origin/`; if both exist and differ it stops and asks for `--prefer`. One scratch
worktree and one optimised build serve every state (about two minutes for the first build, seconds for each
later one, twenty seconds a flight).

**`probe.json`**, one per ticket, written with the ticket and committed with its write-up (`sstr/nav-ring/` is
the model): the ticket's name and title, its `bug` and `fix` branches, and the probe: `source` `cli` (with the
prompt's `command`, such as `msg MSN_STATUS`) or `demo` (the demo's console output), and for each of `in` and
`out` the patterns the output `has` and `lacks`. Every probe is read once, about five seconds into a scripted
flight: **a probe must read the same from five seconds on**; a ticket whose symptom comes later or heals by
then needs the script extended first (tell the other author). When the tickets are numbered and the branches
renamed, each `probe.json` is updated in the same commit.
