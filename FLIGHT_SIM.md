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
| FS2 | Fly-by-wire control laws in the C++ FCS (pitch-rate / roll-rate command, protections) | 1.5 | open |
| FS3 | The out-the-window view (CesiumJS, Photorealistic 3D Tiles) and pilot input over the bus | 2 | open |
| FS4 | The B20SS flying-wing model for JSBSim (four engines, split rudders, elevons) | 1.5 | open |
| FS5 | Real terrain around Tinker for terrain-following and the ground collision warning | 1 | open |
| FS6 | GPS that works at Tinker: a constellation the frozen 12 cannot give (plant and C++ nav, an ICD change), and the mission's waypoints near Tinker | 1 | open |

**Done: 1.5 / 8.5 = 17.6 %.** Next: FS2 (the aircraft needs its fly-by-wire before a pilot can fly it), then FS6. The weights are the agent's estimates, on `CLAUDE.md` section 2's scale.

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
