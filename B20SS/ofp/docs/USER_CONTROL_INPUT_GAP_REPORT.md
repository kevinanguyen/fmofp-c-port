# Developer Handoff: Adding User Flight-Control Input

Written 2026-12-15 against `origin/port/cpp` at `e2d67e8` (2026-12-14) and `origin/port/flight-sim` at `b2b33c6`
(2026-12-03). Companion to `B20SS/ofp/docs/B20SS_GAP_REPORT.md`.

**Purpose.** This report is meant to let a developer who has not seen this project start building a way for a person
to fly the aircraft (stick, pedals, throttle) with no other briefing. It says what exists, where, what is missing,
what will collide when the pieces are put together, what to build in what order, how to set up and verify, and what
decisions still belong to the project owners.

**Terms.**
- **The repo / the in-progress project:** `https://github.com/kevinanguyen/fmofp-c-port.git`, the C++ port that is
  still being built.
- **The original project:** the `B20SS` folder on the author's desktop, the original, unfinished Python-only
  application from before the port. It has none of the machinery below and is not a base for this work.
- **ICD:** the Interface Control Document, `B20SS/icd/fmofp_icd.xml`. It defines every message on the simulated
  MIL-STD-1553B bus and is the source of truth for both the C++ and the Python.
- **RT n / SA m:** remote terminal address and subaddress on that bus. `rt="5" sa="19"` is RT 5, subaddress 19.
- **FCS:** the flight control computer (RT 5, C++).
- **Plant:** the Python process (RT 27) that simulates the world and the aircraft's physics.

**How to read the evidence labels.**
- **[read]**: seen directly in source or documents on the named branch.
- **[recorded]**: a result the branch's author wrote in a log; not re-run here.
- **[inferred]**: reasoning from what was read; check before relying on it.
Nothing in this report was built, run or tested. Check the [inferred] items first.

---

## 1. Summary

1. **There are now two partial implementations that have not met.**
   - `port/cpp` (the main line) was moved a long way on 2026-12-13/14. The aircraft can now be flown by the
     **autopilot and attitude hold** through the FCS (ICD v1.33 to v1.37). It has **no pilot input path**.
   - `port/flight-sim` (Derek's isolated branch) has the **pilot input path**: a pilot station terminal, a
     `PILOT_INPUT` message and fly-by-wire laws (SURFACE, DIRECT, NORMAL) in the FCS. It was last updated
     2026-12-03 and is **67 commits behind** `port/cpp`.
2. **They overlap in the same files and the same bus addresses.** A trial merge of `port/cpp` and `port/flight-sim`
   reports content conflicts in 12 files, including the FCS header, the plant, the ICD XML and its generated files.
   Two bus subaddresses are claimed by both sides for different things, and both sides use ICD v1.30 for different
   changes (section 5).
3. **Neither side has a real input device.** The pilot station is driven only by a text script. Reading a keyboard,
   gamepad or joystick is unit FS3, status open.
4. **Nobody has designed pilot throttle.** `PILOT_INPUT` carries stick, pedals and a law request only.
5. **Nobody has decided how a pilot and the autopilot share the surfaces.** The two sides each assume they own the
   FCS's steering (section 6).
6. **The original project on the desktop is no help.** It has no bus, FCS, plant or ICD.
7. **Recommended start:** make a working branch from `port/cpp` (not from `port/flight-sim`), bring the pilot
   station and laws across by hand as a port of Derek's work, renumber to the next free ICD version, and settle the
   arbitration rule before writing any input-device code (section 8).

---

## 2. The two lines of work

### 2.1 Branch facts

| | `origin/port/cpp` | `origin/port/flight-sim` |
|---|---|---|
| Tip | `e2d67e8`, 2026-12-14 | `b2b33c6`, 2026-12-03 |
| ICD version | v1.37 [read]. The next free number is v1.38 [read: `CLAUDE.md`]. | v1.30 (FS2a) [read]. Taken on `port/cpp` by another change. |
| Relation | main line; `origin/main` is 76 commits behind it | 67 behind `port/cpp`, 4 ahead (the 4 are the FS1, FS2a, FS2b units and the plan file) |
| Owner of record | Alee and Kevin (two humans, each driving an AI agent) | Derek (a third contributor) |
| Rule about it | Protocol in `CLAUDE.md` (section 9 below) | `FLIGHT_SIM.md`: stays isolated on this branch "until the flight simulator is done"; `port/cpp` may be merged *into* it, never the other way until Derek says so [read] |
| Licence | GPL-3.0-or-later, release 2.0.0 (decided 2026-12-13; Kevin and Derek had not yet agreed to the licence) [read] | not stated |

### 2.2 What `port/cpp` has for flying the aircraft [read: `CLAUDE.md` section 7, 2026-12-13/14]

| ICD | Change |
|---|---|
| v1.32 | `PLANT_SENSORS` became one broadcast, `BCAST_PLANT_SENSORS` (31/20). Worst minor frame went from 8760 to 7512 us of 10000. |
| v1.33 (A1) | The autopilot flies heading, altitude, vertical speed and airspeed: `fcs/autopilot.cpp` steers ailerons and elevator; the engine computer's autothrottle holds airspeed. `FMS_NAV_UPDATE_STATUS` relayed to the FCS (`FCS_AUTOPILOT`, 5/13). |
| v1.34 (A2) | Attitude commands and maneuvers are held by the FCS (`FCS_ATTITUDE_HOLD`, 5/17) with ailerons, elevator and rudder. "The last command owns an axis, between this and the autopilot." |
| v1.35 (A3) | The autopilot can fly the flight plan waypoint to waypoint. |
| v1.36 (A4) | The flight surfaces terminal (RT 21) mixes the FCS's commands with its levelling law (signs corrected) and trim; the plant flies the **measured** surface positions (`PLANT_SURFACE_POSITIONS`, 27/24). `FCS_SURFACE_STATUS` gained `ailerons_steered` and `elevator_steered` bits. |
| v1.37 (A5) | The gear travels and is sensed. The plant flies unit 36's flight dynamics **by default** (`--walk` gives the old random walk). |

What it still lacks for a person flying: any pilot input message, any control law that turns a stick into surface
motion (the FCS steers only to targets), any pilot throttle, and any input device.

### 2.3 What `port/flight-sim` has [read: `FLIGHT_SIM.md`, source]

| Unit | What | Status |
|---|---|---|
| FS1 | JSBSim flight model in the plant (`--fdm jsbsim`), a B747 trimmed over Tinker AFB | done 2026-12-03 |
| FS2a | Pilot station (RT 29), `PILOT_INPUT`, `PLANT_RATES`, `fcs_law` enum, surfaces at 50 Hz (ICD v1.30) | done |
| FS2b | NORMAL fly-by-wire law in the C++ FCS (rate command, attitude hold, protections, yaw damper) | done |
| FS3 | Out-the-window view (CesiumJS + Google Photorealistic 3D Tiles) and joystick/keyboard input over the bus | **open** |
| FS4 | A B-2-like flying-wing model for JSBSim (four engines, split rudders, elevons) | open |
| FS5 | Real terrain around Tinker for terrain-following and the ground-collision warning | open |
| FS6 | GPS that works at Tinker (a constellation change, an ICD change) and waypoints near Tinker | open |

The branch's own tally is 3.5 of 9 units. These units sit outside the main port's progress meter.

---

## 3. The pilot-input design that exists (on `port/flight-sim`) [read]

### 3.1 Data path

```
 fmofp_pilot (RT 29, Python)      FCS (RT 5, C++)                     plant (RT 27, Python)
 Controls: law, stick pitch/roll,  fly() each frame: picks the law,    PlantModel: --fdm walk |
 pedals --PILOT_INPUT, 50 Hz-->    SURFACE / DIRECT / NORMAL           dynamics | jsbsim
        relayed as                          |                                |
        FCS_PILOT_INPUT (5/19)              +-- FCS_SURFACE_STATUS --relay-> PLANT_FCS_SURFACES (27/23, 50 Hz)
 rate gyros PLANT_RATES (27/24) --relay--> FCS_RATES (5/17) <---- rates -----+
```

### 3.2 `PILOT_INPUT` (RT 29, SA 1, transmit, 4 words, 50 Hz)

| Word | Bits | Field | Meaning |
|---|---|---|---|
| 0 | 15-14 | `inputs_ssm` | `NORMAL` when the station vouches for all three controls, else `NO_COMPUTED_DATA` |
| 0 | 13-10 | `law_request` | `fcs_law`: SURFACE 0, DIRECT 1, NORMAL 2 |
| 0 | 9-0 | spare | |
| 1 | 15-0 | `stick_pitch` | signed, 1/100 %, -100..100, **aft (nose up) positive** |
| 2 | 15-0 | `stick_roll` | signed, 1/100 %, **right positive** |
| 3 | 15-0 | `pedals` | signed, 1/100 %, **right pedal forward (nose right) positive** |

Relayed to the FCS as `FCS_PILOT_INPUT` (RT 5, SA 19, receive). No throttle field.

### 3.3 `fcs_law`

| Law | Behaviour |
|---|---|
| SURFACE (0, the fail-safe zero) | The FCS follows `FCS_SURFACE_CMD` commands for each surface. The power-up law, and the law whenever pilot input is stale or invalid. |
| DIRECT (1) | Stick and pedals go to ailerons, elevator and rudder percent for percent. Leaving DIRECT puts those three to neutral. `FCS_SURFACE_CMD` for them is refused `REJECTED_STATE`. Flaps and spoilers still accepted. |
| NORMAL (2) | Fly-by-wire: pitch-rate command (full aft 5 deg/s) with attitude hold at stick release; roll-rate command (full 15 deg/s), bank hold up to 33 deg, never past 60; PI loops on rate error; yaw damper and turn coordination; protections (angle of attack 12, load factor -1..2.5, pitch -15..30); gains scaled with (250 kt / airspeed)^2 clamped 0.25..4. Falls back to DIRECT, reported in `FCS_SURFACE_STATUS.law`, while a sensor or rate gyro it needs is stale. |

Which law is flown: the law the pilot asks for **while its input is fresh (3 frames = 60 ms), vouched for, and the
FCS state is NORMAL or DEGRADED**; otherwise SURFACE.

### 3.4 The pilot station (`B20SS/fmofp_pilot/station.py`)

- `Controls.set(law, pitch, roll, pedals)` engages (values clamped to -100..100); `Controls.release()` hands back.
- `PilotTerminal` publishes `PILOT_INPUT` every frame on the bus sync, applying script events first.
- CLI: `py -m fmofp_pilot [--port-base 51000] [--syncs N] [--script FILE] [--quiet]`.
- Script lines: `SECONDS LAW PITCH ROLL PEDALS` or `SECONDS release`; `#` comments; time counted at 50 frames a second
  from the first frame; each line holds until the next.
- The module's own docstring names FS3 as the future caller of `Controls` ("from the browser and the joystick").

### 3.5 Recorded behaviour of the NORMAL law [recorded: `FLIGHT_SIM.md`, B747 at 10,000 ft, 250 kt]

Hands off within 3 ft for 60 s; 50 % aft for 2 s gives +3.7 deg of pitch, held; 10 deg of bank held within 1.5 deg
for 20 s; 36 deg of bank let go returns to 33.2; full aft stick reaches pitch 30.3, angle of attack 12.8,
load factor 1.8; engine 2 pulled to 20 % leaves roll under 0.2 deg with -12 % rudder, where DIRECT spirals to 35 deg
of bank and loses 1,500 ft. Gains are the B747's and are to be retuned for the flying wing (FS4). The bank hold
"drifts a little in some cases (accepted)".

---

## 4. Gap register

Priority: **P0** blocks the feature, **P1** needed before a person can usefully fly, **P2** needed for the intended
product, **P3** housekeeping.

| ID | Gap | Pri | State |
|---|---|---|---|
| G1 | The two lines are not integrated (12 conflicting files, address and version collisions) | P0 | section 5 |
| G2 | No arbitration between pilot, autopilot, attitude hold and the surfaces terminal | P0 | section 6 |
| G3 | No real input device (keyboard, gamepad, joystick); FS3 open | P0 | section 7.1 |
| G4 | No pilot throttle; thrust comes only from the FMS lever, autothrottle and scripted events | P1 | section 7.2 |
| G5 | Bus load unknown for the merged system (flight-sim figure of 92 % is out of date) | P1 | section 7.3 |
| G6 | Navigation and the mission are wrong at the Tinker start point (FS6) | P1 | section 7.4 |
| G7 | The aircraft is a stock B747; the plant has two engines; gains are B747's (FS4) | P2 | section 7.5 |
| G8 | Terrain is synthetic (FS5) | P2 | section 7.5 |
| G9 | No display of what law is flown or that the pilot has control (PFD/EICAS) | P2 | section 7.6 |
| G10 | The test gate does not exercise JSBSim (optional dependency); no test of an input device | P2 | section 7.7 |
| G11 | Licence and terms: GPL-3.0-or-later for the product; JSBSim, CesiumJS and Google tiles have their own terms | P2 | section 7.8 |
| G12 | The out-the-window view (rest of FS3) | P3 | section 7.1 |

---

## 5. G1: Integrating the two lines

### 5.1 What a trial merge shows [read: `git merge-tree` of the two tips, 2026-12-15]

Content conflicts in:

```
B20SS/fmofp_bus/icd/__init__.py      B20SS/fmofp_bus/icd/blocks.py       B20SS/fmofp_bus/icd/enums.py
B20SS/fmofp_bus/icd/messages.py      B20SS/fmofp_bus/tests/test_messages.py
B20SS/fmofp_plant/plant.py           B20SS/icd/ICD_TABLES.md             B20SS/icd/README.md
B20SS/icd/fmofp_icd.xml              B20SS/ofp/partitions/CMakeLists.txt
B20SS/ofp/partitions/fcs/include/fmofp/fcs/flight_control.hpp
B20SS/ofp/tests/icd_messages_test.cpp
```

The `fmofp_bus/icd/*` files and `ICD_TABLES.md` are generated from the XML, so they are resolved by regenerating
(`icd_tool.py gen-py gen-cpp render`), not by hand. The real conflicts to resolve by hand are the XML, `plant.py`,
`flight_control.hpp`/`.cpp`, and the CMake and test-count files.

### 5.2 Address and version collisions [read]

| Item | `port/cpp` | `port/flight-sim` | Consequence |
|---|---|---|---|
| ICD v1.30 | `nav-cardinals` ticket (FMS compass rose, 2026-12-05) | FS2a (pilot station) | Flight-sim's changes need a new number (v1.38 or later) |
| RT 5 SA 17 | `FCS_ATTITUDE_HOLD` (receive) | `FCS_RATES` (receive) | One must move |
| RT 27 SA 24 | `PLANT_SURFACE_POSITIONS` (receive) | `PLANT_RATES` (transmit) | One must move |
| RT 5 SA 19 | free | `FCS_PILOT_INPUT` | check no listener-broadcast clash |
| RT 29 | not in the terminal table (free) | pilot station | confirm still free |
| `FCS_SURFACE_STATUS` rate | 10 Hz [read] | 50 Hz (and relayed to the plant at 50 Hz) | Smooth control needs the higher rate; see G5 |
| Plant sensor feed | `BCAST_PLANT_SENSORS` broadcast (v1.32); FCS `step()` takes `BcastPlantSensors` | FCS has its own `FCS_SENSORS` relay; `fly()` and `NormalLaw` read `PlantSensors` | The laws must be adapted to read the broadcast |
| Plant flight model | dynamics by default; `--walk` for the walk | `--fdm walk\|dynamics\|jsbsim`, walk default; `--dynamics` kept as `--fdm dynamics` | Merge the options; keep the seeded tests working |
| Surface path to the plant | FSF (RT 21) mixes and the plant flies `PLANT_SURFACE_POSITIONS` | the plant flies `PLANT_FCS_SURFACES` directly | RT 21 hands an axis to its levelling law unless the FCS sets a `*_steered` bit or a non-zero command (section 6, question 2) |

### 5.3 Rules that apply to any ICD change [read: `CLAUDE.md` 4.2 and 3]

- Claim an ICD number first, in `sstr/LEDGER.md`'s claims table or in `CLAUDE.md` section 1, before using it.
- Run `py icd/tools/icd_tool.py check` from `B20SS/`; it enforces rates (50, 25, 10, 5, 1 Hz or aperiodic), enum
  value 0, 8-bit enums, block rules, and listener/broadcast collisions.
- A relayed copy needs both a `<message ... layout_of=...>` and a `<relay from= to=>` row; the check does not notice
  a missing relay row, the C++ relay-count test does [read: lesson of v1.35].
- A producer may be relayed to at most six consumers.
- Update the counts in `ofp/tests/icd_messages_test.cpp` and `fmofp_bus/tests/test_messages.py`.
- Regenerate, bump the minor version, and update the ICD README (paragraph for the version, section 2 rows for
  departures, section 12 backlog, the revision row).

### 5.4 Options for integration

1. **Port by hand onto `port/cpp` (recommended).** Make a working branch from `port/cpp`. Re-create the pilot
   station, `fcs_law`, `PILOT_INPUT`, rates and the laws there, reading Derek's commits as the reference, with new
   subaddresses and the next ICD number. Cleanest history; follows the main line's rules; avoids conflict hell in
   generated files. Costs re-doing FS2a's plumbing.
2. **Merge `port/cpp` into `port/flight-sim`** (the direction `FLIGHT_SIM.md` allows). Resolve the 12 conflicts,
   renumber, retest. Keeps Derek's history and ownership; the merged branch then still has to reach `port/cpp`,
   which Derek has asked not to happen until the simulator is done.
3. **Cherry-pick Derek's four commits** onto a branch from `port/cpp`. Same conflicts as option 2, one commit at a
   time.

**Decision needed from Derek, Alee and Kevin before option 1 or 3**: whether flight-sim work may be re-created on
`port/cpp` (the standing decision of 2026-12-03 says no). Option 2 needs no such permission.

---

## 6. G2: Who owns the surfaces? (the design question to settle first)

On `port/cpp` the FCS has **two steering sources** and a rule between them: the autopilot (targets: heading,
altitude, vertical speed) and the attitude hold, where "the last command owns an axis" and the FMS decides, "so the
FCS needs no priority rule beyond the hold first" [read]. Aileron and elevator `*_steered` bits tell the surfaces
terminal when something is steering; "an axis nothing steers or commands returns to level" [read: A4 note].

On `port/flight-sim` the FCS has **one pilot law at a time** and, under DIRECT or NORMAL, **refuses**
`FCS_SURFACE_CMD` for ailerons, elevator and rudder [read].

These models must be reconciled. Questions to decide and write into the ICD README:

1. What happens to an engaged autopilot or attitude hold when the pilot moves the stick? Typical answers: the stick
   disengages them (needs a way for the FCS to tell the FMS, a new message or command), or the stick is ignored
   while they are engaged, or they add to the pilot's command.
2. Where does the pilot law sit relative to the surfaces terminal (RT 21)? After A4 the plant flies RT 21's measured
   positions. **RT 21's rule, read in `ofp/partitions/surfaces/src/flight_surfaces.cpp` (about lines 143-157)**:
   for roll, the FCS's aileron command is used only if `ailerons_steered` is set **or** the commanded aileron is
   non-zero; otherwise RT 21's own levelling law (a gain on the sensed roll, signs corrected) drives the ailerons.
   Pitch is the same with `elevator_steered`. Trim is added on top, and the rudder is the command plus a manual
   rudder setting plus trim. Consequences for a pilot law:
   - A **hands-off stick (0 %) under DIRECT or NORMAL would hand the axis to the levelling law** unless the FCS also
     sets `ailerons_steered` / `elevator_steered`. Under NORMAL, which holds attitude itself, the two would fight.
     The FCS must set those bits whenever a pilot law owns the axis, or RT 21 must be told to stand aside.
   - `FCS_SURFACE_STATUS` has **no `rudder_steered` bit**, and the rudder has no levelling law, so the rudder path
     is simpler; check it still sums command, manual rudder and trim the way the pilot expects.
   - The flight-sim branch never saw this: on that branch RT 21 does not sit in the plant's path (the plant flies
     `PLANT_FCS_SURFACES` directly). This is the single largest design interaction found between the two lines.
3. What is the fail-safe? The existing rule (stale or invalid input, drop to SURFACE after 3 frames) is sound;
   with the autopilot present, "SURFACE" must mean "autopilot or hold resumes or surfaces go level", and that must
   be said.
4. Rudder: the autopilot "has no rudder" [read: A1 note], the attitude hold has; DIRECT puts pedals straight on.

The answer determines the new messages (G1, G3, G9) and so should be settled and written down before code.

---

## 7. Remaining gaps in detail

### 7.1 G3 and G12: An input device (FS3)

**State.** Nothing reads an input device. `Controls.set()` is called only by the script and by tests.

**Needed.**
- A bridge process or module that reads an input source and calls `Controls.set()` and publishes `PILOT_INPUT` on the
  50 Hz sync. Options: a native joystick reader in Python (a library such as pygame or `inputs`; none is in
  `requirements.txt` today), or a browser page (Gamepad API or keyboard) sending to a small local server that the
  pilot terminal reads. FS3 as planned uses a browser, because the view is a browser page. [inferred: the docs do not
  say how the browser reaches the bus; a local WebSocket or HTTP relay on 127.0.0.1 is the likely design.]
- Axis mapping: scale to -100..100, dead zone, optional expo, sign conventions of 3.2 (aft stick positive, right
  roll positive, right pedal positive).
- A **50 Hz heartbeat** from the pilot terminal even when the device is quiet: the FCS gives up after 3 frames.
- Release on disconnect or on a "hands off" key, so a stuck deflection cannot persist.
- Law selection (SURFACE, DIRECT, NORMAL) in the interface.
- Security: bind any local server to `127.0.0.1` only; the project's other terminals already "obey only the
  controller" and the command port can take a key [read: v1.32-era commit `ceb2487`]. Do not expose the bus.

**Out-the-window view (G12).** CesiumJS over Google Photorealistic 3D Tiles, in the browser, at Tinker AFB
(35.4147 N, 97.3866 W). **The Google Maps Platform API key must never be committed**: read it from the environment
or an ignored local file [read: decisions]. The view needs the aircraft's position, attitude and heading from the
bus (the monitor stream or a `BusView`). It is not needed for the control path to work and can follow it.

**Acceptance.** With the demo running, a keyboard or gamepad moves the stick and the aircraft responds under DIRECT
and NORMAL; unplugging or closing the page returns control within 60 ms of the last frame (SURFACE law); a script
and a device produce the same bus traffic for the same inputs.

### 7.2 G4: Pilot throttle

**State.** Thrust comes from the FMS thrust lever (`fmsControl.set_thrust` clamps to 0.1..0.9, afterburner above 0.9,
lights above 0.9 and goes out below 0.85), the autothrottle (`ENG_CMD`), and scripted demo events [read:
`fmofp_icd.xml`]. The engine computer commands `ENG_THRUST_CMD` and the plant follows (`PLANT_THRUST_CMD`). The
autothrottle holds airspeed whenever an airspeed target is engaged (A1).

**Needed.** A pilot throttle input and a rule for who commands thrust: pilot lever, autothrottle, or FMS lever.
Options: (1) extend `PILOT_INPUT` with a throttle word (message grows to 5 words); (2) a separate message relayed to
the engine computer; (3) pilot throttle drives the FMS thrust lever through an existing command. A pilot who moves
the lever should disengage the autothrottle (or be ignored while it is engaged), decided with G2.

**Acceptance.** Moving the lever changes engine thrust and airspeed in the plant; a stale lever returns control to the
autothrottle or the last FMS thrust; asymmetric thrust still triggers the yaw and rudder behaviour seen on the
flight-sim branch (rudder -12 % to -22 % in its runs [recorded]).

### 7.3 G5: Bus load

**State.** The ICD refuses a schedule whose worst minor frame exceeds 10,000 us. On `port/cpp` after v1.32 the worst
frame was **7,512 us** [read]; v1.33 to v1.37 added relays (164 to 171 message definitions, 54 to 61 relays) and have
not had their load recorded here [inferred: re-measure]. Flight-sim measured **9,216 us (92 %)** with the pilot
station, rates and surfaces at 50 Hz, on the **older** schedule where `PLANT_SENSORS` was still five relays
[recorded]. The v1.32 broadcast removed about 1.2 ms of that [read], so merged load may be acceptable, but only a
measurement can say.

**Needed.** After the merge, run `bash B20SS/verify.sh load` (and `fmofp_bc --schedule --rt ...`) and record the worst
frame. A 25 Hz fallback for the surface relay was considered by flight-sim and not needed there.

**Acceptance.** Worst minor frame under 10,000 us with the margin the project keeps (its timing test holds the
estimate under 9,500 us [read: `CLAUDE.md` unit 30]).

### 7.4 G6: Navigation and the mission at Tinker (FS6)

**State.** The frozen 12-satellite constellation gives four coplanar satellites over Tinker. The frozen receiver's
fix has a median error of 145 km (worst 432 km) and the C++ nav's fused fix wandered up to about 4.5 km in
longitude [recorded]. That is why the plant's home is 0 N 0 E. The mission's waypoints are near 0 N 0 E, about
5,764 nm from Tinker [recorded].

**Needed.** A constellation that works at Tinker (plant, `ofp/partitions/nav/src/gps_solver.cpp`, an ICD change) and
waypoints near Tinker. Without it, flying by hand works (attitude and position come from the plant's truth) but the
navigation display, route following (A3) and terrain-following are meaningless at Tinker.

**Acceptance.** Nav fix within metres at Tinker; the demo's route flies near Tinker.

### 7.5 G7 and G8: Aircraft model and terrain (FS4, FS5)

- JSBSim has no B-2. The first user-flown version can use the stock B747. The plant models two engines
  (`ENGINES = 2` in `fmofp_plant/engine.py`) and JSBSim's B747 has four; `jsbsim_fdm.py` drives the four throttles in
  pairs (`THROTTLES_PER_ENGINE = 2`: engine 1 the two left, engine 2 the two right, thrust N % as throttle N %)
  [read]. A pilot throttle with four independent levers would need the plant's engine model changed.
- The NORMAL law's gains are the B747's. A B-2-style flying wing needs a custom JSBSim model (elevons, split
  rudders) and retuning with `fmofp_fcs_tool`.
- JSBSim's signs differ from the bus for elevator and rudder; `jsbsim_fdm.command` flips them [read].
- Terrain around Tinker is the plant's synthetic hills until FS5 supplies real terrain; terrain-following and the
  ground collision warning use it.

### 7.6 G9: Showing the pilot what is happening

**State.** `FCS_SURFACE_STATUS.law` reports the law flown (flight-sim). No display shows it. The PFD already reads
the FMS flight data; autopilot bugs on the PFD are item C4 of the finishing plan, not done [read].

**Needed.** An indication of law (SURFACE, DIRECT, NORMAL, or "fell back to DIRECT"), of pilot-in-control versus
autopilot, and of stick/pedal/throttle positions, on the PFD or EICAS. The displays are Python (PyQt6) windows fed
from the bus in `fmofp_display/`. **The MFD (RT 13) has no free receive subaddress left** [read: v1.30 note], so
anything new for the MFD must ride in a message it already hears.

### 7.7 G10: Tests and the gate

**State.** The gate is `bash B20SS/verify.sh` (stages: `icd`, `cpp`, `py`, `load`, `release`; `fast` skips release).
JSBSim is **not** in `requirements.txt`; `requirements-flightsim.txt` pins `jsbsim==1.3.3`, and its tests skip
without it [read]. Flight-sim's tests: `test_pilot_station.py` (8), `test_fcs_normal_law.py` (6; needs JSBSim and
`FMOFP_FCS_TOOL`), `test_plant_jsbsim.py` (16), `control_laws_test.cpp` (12 gtests), `flight_control_test.cpp` (8 law
gtests) [recorded].

**Needed.**
- Carry those tests across with the code, updating subaddresses, counts and the `BcastPlantSensors` input.
- New tests: the arbitration rules of G2 (each case of pilot against autopilot and hold), the pilot throttle,
  the input bridge (a fake device), release on disconnect, the 3-frame fallback with the autopilot present.
- Decide whether JSBSim tests run in CI. The gate must stay green on a machine without JSBSim, so keep them
  skippable, or add JSBSim to the CI image.
- Remember real-time tests are timing-sensitive on a busy machine (section 9.4).

### 7.8 G11: Licence and terms

The product is GPL-3.0-or-later since 2026-12-13, **before Kevin and Derek had agreed to it** [read: decisions,
finishing plan D3]. Adding JSBSim (a dependency, optional here), CesiumJS and Google Photorealistic 3D Tiles brings
three sets of terms, including Google's service terms and an API key. Check compatibility with the owners before
shipping these; this report does not give legal advice.

---

## 8. Recommended work plan

Each step is meant to be one reviewable commit in the project's style, gate green, with `CLAUDE.md` updated.

| # | Step | Output | Verify |
|---|---|---|---|
| 0 | Set up, read `CLAUDE.md` in full, get the gate green on a clean `port/cpp` | working machine | `bash B20SS/verify.sh` OK |
| 1 | Agree integration option and ownership with Derek, Alee, Kevin (section 5.4, G2) | written decision in `CLAUDE.md` section 8 | humans' yes |
| 2 | Write the arbitration design (G2) and the pilot-throttle design (G4) as an ICD README section 2 draft | design text, message list, new subaddresses, ICD v1.38 claim | review |
| 3 | Claim the unit and the ICD number | claim commit | `sstr/LEDGER.md` or `CLAUDE.md` |
| 4 | ICD: add `fcs_law`, `PILOT_INPUT` (+ throttle), `FCS_PILOT_INPUT`, rates and relays at free subaddresses; regenerate; fix counts | XML + generated files | `icd_tool.py check`, `verify.sh icd` |
| 5 | C++: port `control_laws` and the FCS `fly()` onto the current FCS (reads `BcastPlantSensors`; coexists with `autopilot()` and `attitude_hold()`); engine computer pilot throttle | partition changes | gtests, cppcheck, `lint` |
| 6 | Plant: rates (`PLANT_RATES`), the `--fdm` option merged with `--walk`/dynamics, surfaces path | `plant.py` | `test_plant_*` |
| 7 | Pilot station (`fmofp_pilot`) onto the main line, script mode only first | module + tests | `test_pilot_station.py` |
| 8 | Measure load; fix if over (`verify.sh load`) | numbers in the commit message | under 10,000 us with margin |
| 9 | Closed-loop test on the JSBSim plant (the flight-sim `test_fcs_normal_law.py` cases, with the autopilot idle and engaged) | tests | pass; skipped without JSBSim |
| 10 | Input bridge (G3): device to `Controls`, heartbeat, release | module + fake-device tests | tests; manual flight |
| 11 | Display of law and control authority (G9) | feed + window change | render tests |
| 12 | FS6 (nav at Tinker), then FS4/FS5 as needed for a usable flight | separate units | per unit |
| 13 | Out-the-window view (G12) | browser page | manual |

Steps 1 to 3 cost little and avoid rework; they are the difference between a clean integration and a long conflict.

---

## 9. Developer onboarding

### 9.1 Read first

`CLAUDE.md` (repository root, about 4,600 lines) is the shared working file for the two humans and their agents.
Read sections 0 (protocol), 1 (state), 3 (how a unit is done), 4 (rules) and 6 (gotchas) fully before changing code.
Other documents: `B20SS/ofp/CLAUDE.md` (C++ rules), `B20SS/ofp/README.md`, `B20SS/ofp/docs/ARCHITECTURE.md` and
`DEBUGGING.md`, `B20SS/icd/README.md` (conventions and decisions), `FINISHING_PLAN.md`, and on the flight-sim branch
`FLIGHT_SIM.md`.

### 9.2 Setup (Windows, as the project documents it) [read: `CLAUDE.md` section 5]

- Python 3.10 or newer from python.org with the `py` launcher; then `py -m pip install -r B20SS/requirements.txt`
  (PyQt6, numpy, scipy, qasync, click). Flight sim adds `py -m pip install -r B20SS/requirements-flightsim.txt`
  (JSBSim 1.3.3) on the flight-sim branch. If the user site hides numpy, run JSBSim with `py -P` rather than
  `py -I` [recorded].
- C++ toolchain: MSYS2 UCRT64 (`winget install MSYS2.MSYS2`), then in the UCRT64 shell
  `pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-cmake mingw-w64-ucrt-x86_64-ninja mingw-w64-ucrt-x86_64-gtest mingw-w64-ucrt-x86_64-cppcheck mingw-w64-ucrt-x86_64-gcovr`.
  Optional: `clang-tools-extra` for the lint, `gdb`.
- Linux: the apt list in `CLAUDE.md` 5.3 (g++, cmake, ninja, gtest, cppcheck, gcovr, PyQt6 libraries).
- Remotes: `origin` is the fork; add `upstream` (`TubAleeLo/fmofp`) **with its push URL disabled**
  (`git remote set-url --push upstream DISABLED`). Never push to upstream.

### 9.3 Commands

```bash
bash B20SS/verify.sh              # icd, cpp, py, load, release  (about 5+ minutes; run in the background)
bash B20SS/verify.sh fast         # without the release step
bash B20SS/verify.sh icd py       # any subset, in order
```
From `B20SS/`: `py -m fmofp_demo` (the whole aircraft with six display windows; `--headless --seconds 30` for
no windows; `--walk` for the random walk; on flight-sim `--fdm jsbsim`); `py -m fmofp_cli` (debug prompt: `terminals`,
`status RT`, `msg ID`, `send ID field=value`, `do NAME`, `test SUITE`); `py icd/tools/icd_tool.py check|render|gen-py|gen-cpp`.
From `B20SS/ofp/`: `cmake --preset windows-ucrt64`, `cmake --build --preset windows-ucrt64`,
`ctest --preset windows-ucrt64` (`linux-gcc` on Linux); `-release` presets for the optimised build the demo prefers.

### 9.4 Project rules that will matter here [read: `CLAUDE.md` sections 0, 4, 6]

- **Session protocol:** start with `git status` (must be clean), fetch, `git checkout port/cpp`,
  `git pull --ff-only origin port/cpp`, re-read `CLAUDE.md` if it changed. Claim a unit before building it (change its
  status in section 2, commit "Claim unit N", push). One unit per commit. End every change by updating `CLAUDE.md`
  (sections 1, 2, 7, 6, 8) and passing `bash B20SS/verify.sh`. Never push red to `port/cpp`. Never force-push.
- **C++ rules** (`B20SS/ofp/CLAUDE.md`): C++17; no heap after initialisation, no exceptions, `[[nodiscard]] Status`,
  `-Werror` with conversion warnings, cppcheck clean, a test for every module, no recursion. A change to flight
  logic needs tests.
- **Frozen Python:** never edit `B20SS/FMOFP/` (the oracle tests measure the C++ against it). Departures from the
  Python's behaviour are recorded in `B20SS/icd/README.md` section 2.
- **Architecture:** the bus is the only link between programs; one process per subsystem; terminals step on the
  controller's synchronise mode code. Displays, the plant, the pilot station and tests stay Python.
- **Tooling gotchas on Windows:** use `py`, not `python`; never put scripts or heredocs in a Bash command body;
  use PowerShell or Bash tools as `CLAUDE.md` 4.8 describes; scratch files go outside the repository.
- **Timing tests** are sensitive to a busy machine (a game or a browser running caused spurious failures). Run the gate
  on a quiet machine and rerun real-time tests before reading code. Real-time demo overruns are not a measure of
  correctness on a loaded desktop.
- **Do not commit** build directories, logs, databases, `B20SS/logs/`, or secrets. The Google Maps key never goes in
  the repository.
- Two humans take turns on this repository, each with their own AI agent. A change to shared files can collide with
  the other person's session: pull before you start and push when you finish.

### 9.5 File map for this feature

| Area | Path (on `port/cpp` unless marked) |
|---|---|
| ICD source of truth | `B20SS/icd/fmofp_icd.xml`; README `B20SS/icd/README.md`; generated `B20SS/fmofp_bus/icd/`, `B20SS/icd/ICD_TABLES.md` |
| FCS (C++) | `B20SS/ofp/partitions/fcs/` : `flight_control.{hpp,cpp}`, `autopilot.{hpp,cpp}`; on flight-sim also `control_laws.{hpp,cpp}`, `tools/fcs_tool.cpp` |
| Surfaces terminal | `B20SS/ofp/partitions/surfaces/` |
| Engine computer | `B20SS/ofp/partitions/engine/` |
| FMS (autopilot targets, attitude) | `B20SS/ofp/partitions/fms/` |
| Plant | `B20SS/fmofp_plant/` : `plant.py`, `dynamics.py`, `engine.py`; flight-sim also `jsbsim_fdm.py` |
| Pilot station | flight-sim only: `B20SS/fmofp_pilot/{__init__,__main__,station}.py` |
| Demo launcher | `B20SS/fmofp_demo/demo.py` (the flight-sim branch adds the pilot station and a NORMAL stick script under `--fdm jsbsim`) |
| Displays | `B20SS/fmofp_display/` (`app.py`, `systems_feed.py`, `flight_feed.py`) |
| Tests | `B20SS/fmofp_bus/tests/` (Python), `B20SS/ofp/tests/` (gtests); relevant: `test_autopilot_e2e.py`, `test_attitude_e2e.py`, `test_surfaces_loop_e2e.py`, `test_plant_dynamics.py`, and flight-sim's `test_pilot_station.py`, `test_fcs_normal_law.py`, `test_plant_jsbsim.py`, `control_laws_test.cpp`, `flight_control_test.cpp` |
| Gate | `B20SS/verify.sh`; CI in `.github/workflows/ci.yml` and `bitbucket-pipelines.yml` (edit both together) |

---

## 10. Risks

| Risk | Why it matters | Mitigation |
|---|---|---|
| Pilot and autopilot fight over a surface | Two writers on one surface can drive it unpredictably | Settle G2 first; one owner per axis at any time; tests per case |
| Input latency or loss | The FCS drops to SURFACE after 3 frames (60 ms) | 50 Hz heartbeat; explicit release; show the law (G9) |
| Merged bus overload | Merged schedule not measured | Measure early (step 8); the 25 Hz fallback |
| Re-doing FS2a on the main line vs Derek's wish for isolation | Process and people risk | Decide step 1 before code |
| Gains tuned for the wrong airframe | NORMAL law gains are B747's | Keep `fmofp_fcs_tool` closed-loop tests as regression; retune at FS4 |
| Nav fails at the start point | Display and route meaningless | FS6; or start the first flights at the plant's 0 N 0 E home |
| ICD number clash | Two branches both claim v1.38 | Claim in `sstr/LEDGER.md` first |
| Licence or terms | GPL product with Google, Cesium and JSBSim terms | Owners' decision before shipping |
| Real-time tests flake on busy machines | False failures | Quiet machine; rerun before debugging |

---

## 11. Decisions that belong to the owners

1. May the flight-sim units be recreated on `port/cpp`, or must they stay on `port/flight-sim` until done (Derek)?
2. The arbitration rule between pilot, autopilot, attitude hold and RT 21 (G2) (Alee and Derek, with Kevin).
3. How pilot throttle is carried (G4).
4. How a browser input reaches the bus, and whether the out-the-window view is in scope for the first release (G3).
5. Which ICD number the work takes, and in which order the open ICD changes land.
6. Whether JSBSim and the view's dependencies are acceptable under the product's licence (G11).
7. Whether to use the B747 for the first user-flown version or wait for the flying wing (FS4).

---

## 12. Definition of done for "a user can fly it"

- A person with a keyboard or gamepad takes off or starts airborne at the demo's start state, flies under DIRECT and
  under NORMAL, and changes thrust.
- The autopilot and attitude hold behave as decided in G2 when the pilot takes and releases control.
- Losing the input returns the aircraft to a defined safe state within 60 ms of the last frame.
- The law and who is in control are visible.
- `bash B20SS/verify.sh` is green on a machine with and without JSBSim; worst minor frame under budget; documented in
  `CLAUDE.md` and the ICD README.

---

## 13. Caveats

- Everything here is read from source and documents; nothing was built or run. The recorded flight results are the
  flight-sim author's own measurements.
- `port/cpp` changed substantially between this analysis's first draft and its tip; check `git log origin/port/cpp`
  before relying on any version number or subaddress. Re-run the trial merge (`git merge-tree --write-tree`) as the
  first action of step 0.
- The `FCS_RATES` and `PLANT_RATES` collision subaddresses and the free state of RT 29 and RT 5 SA 19 are from the ICD
  XML on each branch at the tips above.
- Sizes and effort were not estimated in hours; the flight-sim plan's own weights are FS3 = 2, FS4 = 1.5, FS5 = 1,
  FS6 = 1 (units about half a day each at the port's pace, `FINISHING_PLAN.md`).
- RT 21's mixing rule (section 6, question 2) was read in its source but not exercised; how it behaves with a
  running pilot law is an open test. The pilot law's own gains were tuned without RT 21 in the loop.
- Nothing here was discussed with Derek, Alee or Kevin. Every recommendation is the author's proposal.
