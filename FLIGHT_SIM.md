# The flight simulator: Derek's units on `port/flight-sim`

Read `CLAUDE.md` first: its session protocol, rules (no heap or exceptions in the C++, the ICD as the source of
truth, the frozen Python untouched, no secrets) and gate (`bash B20SS/verify.sh`) all apply here. This file tracks
only the flight-simulator work, which sits **outside `CLAUDE.md`'s meter** (its section 8, 2026-12-03). All of it
is built and kept on `port/flight-sim`, isolated from `port/cpp` until the flight simulator is done (Derek,
2026-12-03); nothing of it is landed there unit by unit. Claims and records for these units go here only. To pick up
the others' work, merge `port/cpp` into this branch (never the other way until Derek says so).

## Decisions (Derek, 2026-11-17; append-only)

- The pilot flies through C++ fly-by-wire control laws in the FCS, never straight to the surfaces.
- The aircraft is as close to a B-2 as possible: a custom JSBSim flying-wing model (FS4); a stock JSBSim
  aircraft until it is ready (the B747: four engines, a 211.5 ft span; JSBSim has no B-2).
- The flight starts at Tinker AFB (35.4147 N, 97.3866 W).
- The out-the-window view is CesiumJS over Google Photorealistic 3D Tiles in the browser; joystick or keyboard
  input goes back over the bus. **The Google Maps Platform API key is never committed**: it is read from the
  environment or an ignored local file.
- 2026-12-03: the work stays isolated on `port/flight-sim` until the simulator is done; no unit lands on `port/cpp`
  meanwhile (Derek: "I'm trying to keep this work isolated until it's done"). This replaces the plan of 2026-11-17
  to land each finished unit there.
- 2026-12-03: JSBSim joins the plant as a third flight model, `--fdm jsbsim`. The random walk stays the default
  (the tests' seeded flights), and unit 36's `--dynamics` (Alee's) is unchanged. All three read the same input:
  the FCS's commanded deflections, `PLANT_FCS_SURFACES` (RT 27 SA 23).

## Units

| Unit | What | Weight | Status |
|---|---|---|---|
| FS1 | JSBSim flight model in the plant behind `--fdm jsbsim`, airborne over Tinker, nav checked there | 1.5 | DONE 2026-12-03 (nav measured, its fix is FS6) |
| FS2a | The fly-by-wire's plumbing: rate gyros (PLANT_RATES), the pilot station (RT 29), the FCS's laws SURFACE / DIRECT / NORMAL, the surfaces at 50 Hz (ICD v1.30) | 1 | DONE 2026-12-03 |
| FS2b | Fly-by-wire control laws in the C++ FCS (NORMAL: rate command, attitude hold, protections, yaw damper and turn coordination; gains tuned against JSBSim with an `fmofp_fcs_tool`) | 1 | DONE 2026-12-03 |
| FS3 | The out-the-window view (CesiumJS, Photorealistic 3D Tiles) and pilot input over the bus | 2 | open |
| FS4 | The B20SS flying-wing model for JSBSim (four engines, split rudders, elevons) | 1.5 | open |
| FS5 | Real terrain around Tinker for terrain-following and the ground collision warning | 1 | open |
| FS6 | GPS that works at Tinker: a constellation the frozen 12 cannot give (plant and C++ nav, an ICD change), and the mission's waypoints near Tinker | 1 | open |

**Done: 3.5 / 9 = 38.9 %.** Next: FS6 (GPS at Tinker), then FS3. FS2 became FS2a and FS2b on 2026-12-03 (1 each: the
plumbing found larger than the 1.5 first estimated). The weights are the agent's estimates, on `CLAUDE.md` section 2's scale.

## Known going in

- **Nav at Tinker.** The frozen 12-satellite constellation (`plant.py` `build_constellation`, mirrored in
  `ofp/partitions/nav/src/gps_solver.cpp`) shows four coplanar satellites there, and its fixes are off by
  kilometres (`plant.py`'s comment at `HOME_LATITUDE`). That is why the plant's home is 0 N 0 E.
- **The flight surfaces terminal's laws push the wrong way** in pitch and roll (`CLAUDE.md` 2.36, ICD README
  section 2). The plant flies the FCS's commands, not RT 21's positions. FS2 must not build on RT 21's loop.
- **JSBSim's signs** (B747, measured): `elevator-cmd-norm` + is nose down and `rudder-cmd-norm` + is nose left,
  the opposite of FCS_SURFACE_STATUS; `aileron-cmd-norm` + rolls right in both. `jsbsim_fdm.command` flips the two.
- **The trim**: at 10,000 ft and 250 kt, gear up, the B747 trims at 51 % throttle (58 % with the gear down: a first
  probe left it down). The demo's engine computer commands 58 %, then 82 %, 98 %, and pulls engine 2 back to 50 % at
  41 s: with JSBSim the aircraft climbs, yaws right and, its bank left alone from 64 s, spirals down to 425 kt by
  72 s. That is the B747 without fly-by-wire, not a fault: FS2's laws are what hold it.
- **Python and the user site**: `py -I` hides the user site-packages, where this machine's numpy lives, and
  jsbsim imports numpy: run with `py -P` (keeps the current folder off the path) and `PYTHONPATH=.` when needed.
- **ICD numbers on this branch.** v1.30 is taken here (FS2a, 2026-12-03); `port/cpp` may take v1.30 meanwhile
  (Kevin's SSTR proposal named it). At the final merge, renumber this branch's versions after `port/cpp`'s, and
  re-measure the bus load with both sets of messages.
- **The bus is at 92 %.** With the pilot station, the rates and the surfaces at 50 Hz the worst minor frame is 9216 us
  of 10000 (8784 before FS2a). The ICD README's backlog (section 12) names the biggest saving if more is needed:
  `PLANT_SENSORS` as one broadcast instead of five 50 Hz relays (about 0.9 ms of every frame).
- **cppcheck 2.22's shadowFunction**: a parameter or local named like an accessor (`rates`, `law`) fails the gate;
  name them otherwise (`gyros`, `flown`).
- **A test window for a status of N Hz must be at least 50/N frames long**, or a change of the schedule's phases
  (any message added at a rate that fills frames) makes it catch nothing. FS2a found three that were not.
- **The plant's engines are two** (`fmofp_plant/engine.py`, `ENGINES = 2`); a B-2 has four.
- **ICD v1.30 may already be Kevin's** (the SSTR compass rose proposal, `CLAUDE.md` section 7, 2026-11-29). Check
  the XML's version just before any ICD change and take the next free number.

## Log (append-only; newest at the bottom)

### 2026-12-03 - the file started; FS1 claimed and scoped - by Derek's agent
- Units first numbered 33-37 in a draft for `CLAUDE.md` section 2; Alee took 33-38 meanwhile and Kevin recorded
  this branch as separate work, so they became FS1-FS5 here (Derek's choice). `port/flight-sim` was
  fast-forwarded from `c55ff8c` to `port/cpp`.

### 2026-12-03 - FS1 done: the plant's JSBSim aircraft (`--fdm jsbsim`) - by Derek's agent
- *What*: `fmofp_plant/jsbsim_fdm.py`: JSBSim 1.3.3's B747 as the plant's third flight model, beside the walk and unit
  36's dynamics, from the same input (PLANT_FCS_SURFACES), stepped twice a 50 Hz frame (100 Hz, about 7 us a step),
  trimmed level at 10,000 ft and 250 kt over Tinker heading north, the engines started at the trimmed thrust and
  each engine's thrust its two throttles. JSBSim owns the position; the plant moves only the world then.
  `py -m fmofp_plant --fdm jsbsim` (`--dynamics` stays, as `--fdm dynamics`); `py -m fmofp_demo --fdm jsbsim`
  (no holds by default there). `requirements-flightsim.txt` (jsbsim 1.3.3) is optional: the gate does not need it.
- *Nav at Tinker, measured*: the frozen constellation shows 4 satellites there (5 at home). The frozen receiver's
  least squares, started from the truth, over 60 epochs: median error 145 km, worst 432 km (home: 5 m, worst 11 m).
  The C++ nav's fused solution in the demo stayed near the truth in latitude and wandered up to about 0.05 deg
  (4.5 km) in longitude. The fix is FS6. Also found: the mission's waypoints are near 0 N 0 E, 5,764 nm away.
- *Demo, headless, 75 s, debug build*: 3750 frames, 0 overruns, worst frame 12.8 ms, 25/25 answering, the plant's
  mean answer 86 us; the flight as in "the trim" above.
- *Files*: `fmofp_plant/jsbsim_fdm.py` (new), `fmofp_plant/plant.py` (`--fdm`, the JSBSim hooks, the world split
  from the position), `fmofp_demo/demo.py` (`--fdm`), `fmofp_bus/tests/test_plant_jsbsim.py` (16, skipped without
  jsbsim), `requirements-flightsim.txt`, the user manual's chapters 10 and 12, `ofp/README.md`, this file.
- *Tests and numbers*: `verify.sh` OK (icd cpp py load) with jsbsim installed: Python 406 OK in 103 s (was 390; the
  16 new ones), ctest 2/2, cppcheck clean, load 111 messages for 25 terminals, 8784 us. No C++ or ICD changed.

### 2026-12-03 - FS2a done: the fly-by-wire's plumbing (ICD v1.30) - by Derek's agent
- *Split*: FS2 became FS2a (this) and FS2b (the laws), Derek's choice on the agent's recommendation.
- *ICD v1.30*: the pilot station (RT 29) and `PILOT_INPUT` → `FCS_PILOT_INPUT` (5/19; 5/18 is the engine status
  broadcast the FCS hears); `PLANT_RATES` → `FCS_RATES` (27/24 → 5/17); enum `fcs_law`; `FCS_SURFACE_STATUS.law`;
  the surfaces and their relay to the plant at 50 Hz (were 10). Load measured before choosing 50 Hz: 9044 us without
  the pilot station, 9216 us with it, of 10000; the 25 Hz fallback was not needed.
- *The FCS (C++)*: `FlightControl::fly()` after `step()` each frame: the law the pilot asks for while its input is
  fresh (3 frames) and vouched for and the computer flies (NORMAL or DEGRADED), SURFACE otherwise; NORMAL flown as
  DIRECT until FS2b; DIRECT puts the stick and pedals on the ailerons, elevator and rudder; leaving it puts those to
  neutral; under the stick an `FCS_SURFACE_CMD` for them is `REJECTED_STATE`. The rates are held, with their
  freshness, for FS2b. 8 gtests (`FlightControlLaw`).
- *The plant*: `PLANT_RATES` every frame from JSBSim (p, q, r, beta), unit 36's dynamics (its rates, the yaw rate
  with its turn rate: `FlightDynamics.turn_rate` added) or none from the walk.
- *The pilot station* (`fmofp_pilot`): `Controls` (what FS3 will set from the browser and the joystick), a script
  (`SECONDS LAW PITCH ROLL PEDALS`, `SECONDS release`), `py -m fmofp_pilot`. Not in the demo yet (FS2b, with the
  laws: a stick to fly with is the demo's then).
- *Tests*: `test_pilot_station.py`, 8 (the controls, the script, each model's rates, and over the bus the station
  asking the real FCS for DIRECT, the stick on the plant's surfaces at 50 Hz, SURFACE and neutral after the stick is
  let go). The counts the ICD moved: `icd_messages_test` (v1.30, 172 messages, 60 relays), `bus_controller_test`
  (three 50 Hz relays a frame between the plant and the FCS), `test_messages`. `verify.sh`'s load step adds RT 29.
- *Files*: `icd/fmofp_icd.xml`, `icd/README.md`, the generated `fmofp_bus/icd/` and `icd/ICD_TABLES.md`,
  `ofp/partitions/fcs/` (header, logic, main), `ofp/tests/` (three), `fmofp_plant/plant.py`, `jsbsim_fdm.py`,
  `dynamics.py`, `fmofp_pilot/` (new), `fmofp_bus/tests/test_pilot_station.py` (new), `test_messages.py`,
  `verify.sh`, `ofp/README.md`, `test_engine_e2e.py` and `test_utilities_e2e.py` (below), this file.
- *Two older tests leaned on the schedule's phases*: the new 50 Hz messages moved where the controller places the
  slower ones, and three 1 Hz windows shorter than a second in `test_utilities_e2e` (AFR_STATUS 110-150, FDM_STATUS
  110-150 and 405-450) caught none; each is now a full second (its run 460 frames, was 450). `test_engine_e2e`
  wanted Main Left at exactly 10000 kg in the status after its top-up; it now allows the 5 kg it burns before the
  1 Hz sample. Nothing they test changed. (When this branch merges, Alee's and Kevin's tests get these edits too.)

### 2026-12-03 - FS2b done: the fly-by-wire NORMAL law - by Derek's agent
- *The law* (`ofp/partitions/fcs/control_laws.hpp/.cpp`, `NormalLaw`, new flight logic, no heap): pitch rate command
  (full aft 5 deg/s) with attitude hold captured at stick release and the coordinated turn's pitch rate; roll rate
  command (full 15 deg/s) with bank hold up to 33 deg (beyond, it rolls back to 33) and never past 60; elevator and
  ailerons PI on the rate errors (the integrators are the trim, clamped at full travel); a yaw damper toward the
  turn's yaw rate with sideslip PI (an engine out trimmed away) and the pedals on top; protections on the pitch-rate
  demand (AoA 12, nz -1..2.5, pitch -15..30), the hold giving way while one pushes; gains scaled with
  (250 kt / airspeed)^2, clamped 0.25..4. Engages bumpless on the surfaces as they are.
- *The FCS*: NORMAL is flown while the sensors (pitch, roll, airspeed, AoA, g) and the rate gyros (p, q, r) are fresh
  and NORMAL (sideslip optional), DIRECT otherwise and reported so. No ICD message changed; the `fcs_law` NORMAL doc
  text was updated (v1.30 still).
- *Tuning*: `fmofp_fcs_tool` (new, test support) steps the FCS's logic one frame a stdin line, so Python closes the
  loop round the JSBSim B747 at 50 Hz faster than real time. Measured: hands off within 3 ft for 60 s; 50 % aft for
  2 s, +3.7 deg of pitch, held; 10 deg of bank held within 1.5 deg for 20 s; 36 deg let go, back to 33.2; full aft,
  pitch 30.3, AoA 12.8, nz 1.8; engine 2 to 20 %: roll under 0.2 deg, heading 0.85 deg, beta trimmed to 0 with
  -12 % rudder, where DIRECT hands off spirals to 35 deg of bank and loses 1500 ft. The gains are the B747's; FS4
  retunes them for the flying wing. The bank hold drifts a little in some cases (accepted).
- *The demo*: with `--fdm jsbsim` it runs the pilot station (RT 29) with a NORMAL stick script (`PILOT_SCRIPT`: a pull,
  a push, a bank right, wings level) in place of the FCS's elevator and aileron events, which NORMAL refuses; the
  dashboard shows `FCS NORMAL` and the surfaces. Checked headless for 80 s: 20 terminals, no retries, the demo's
  asymmetric thrust held by -22 % rudder.
- *Tests*: `control_laws_test.cpp` (12 gtests: signs, holds, the 33/60 bank limits, each protection and the hold's
  give-way, the turn formulas, the yaw terms, the integrators' trim and stops, the schedule); `FlightControlLaw`
  gains NORMAL flown while fresh and DIRECT when the gyros stop or the AoA is not vouched for (the FS2a test renamed
  `NormalWithoutTheRateGyrosIsFlownAsDirect`); `test_fcs_normal_law.py` (6, the closed loop above, needs jsbsim and
  `FMOFP_FCS_TOOL`, which `verify.sh` now exports).
- *Files*: `ofp/partitions/fcs/` (control_laws new, flight_control, tools/fcs_tool.cpp new),
  `ofp/partitions/CMakeLists.txt`, `ofp/tests/` (control_laws_test.cpp new, flight_control_test.cpp,
  CMakeLists.txt), `fmofp_bus/tests/test_fcs_normal_law.py` (new), `fmofp_demo/demo.py`, `fmofp_pilot/__init__.py`,
  `icd/fmofp_icd.xml` (doc text), the generated `fmofp_bus/icd/` and `icd/ICD_TABLES.md`, `icd/README.md`,
  `ofp/README.md`, the user manual's chapters 10 and 12, `verify.sh`, this file.
