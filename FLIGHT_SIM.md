# The flight simulator: Derek's units on `port/flight-sim`

Read `CLAUDE.md` first: its session protocol, rules (no heap or exceptions in the C++, the ICD as the source of
truth, the frozen Python untouched, no secrets) and gate (`bash B20SS/verify.sh`) all apply here. This file tracks
only the flight-simulator work, which sits **outside `CLAUDE.md`'s meter** (its section 8, 2026-12-03). Work is
built on `port/flight-sim`; each finished unit lands on `port/cpp` as one green commit, logged in `CLAUDE.md`
section 7 then. Claims and records for these units go here.

## Decisions (Derek, 2026-11-17; append-only)

- The pilot flies through C++ fly-by-wire control laws in the FCS, never straight to the surfaces.
- The aircraft is as close to a B-2 as possible: a custom JSBSim flying-wing model (FS4); a stock JSBSim
  aircraft until it is ready (the B747: four engines, a 211.5 ft span; JSBSim has no B-2).
- The flight starts at Tinker AFB (35.4147 N, 97.3866 W).
- The out-the-window view is CesiumJS over Google Photorealistic 3D Tiles in the browser; joystick or keyboard
  input goes back over the bus. **The Google Maps Platform API key is never committed**: it is read from the
  environment or an ignored local file.
- 2026-12-03: JSBSim joins the plant as a third flight model, `--fdm jsbsim`. The random walk stays the default
  (the tests' seeded flights), and unit 36's `--dynamics` (Alee's) is unchanged. All three read the same input:
  the FCS's commanded deflections, `PLANT_FCS_SURFACES` (RT 27 SA 23).

## Units

| Unit | What | Weight | Status |
|---|---|---|---|
| FS1 | JSBSim flight model in the plant behind `--fdm jsbsim`, airborne over Tinker, nav checked there | 1.5 | IN PROGRESS (Derek, 2026-12-03): scoped, awaiting approval |
| FS2 | Fly-by-wire control laws in the C++ FCS (pitch-rate / roll-rate command, protections) | 1.5 | open |
| FS3 | The out-the-window view (CesiumJS, Photorealistic 3D Tiles) and pilot input over the bus | 2 | open |
| FS4 | The B20SS flying-wing model for JSBSim (four engines, split rudders, elevons) | 1.5 | open |
| FS5 | Real terrain around Tinker for terrain-following and the ground collision warning | 1 | open |

**Done: 0 / 7.5.** The weights are the agent's estimates, on `CLAUDE.md` section 2's scale.

## Known going in

- **Nav at Tinker.** The frozen 12-satellite constellation (`plant.py` `build_constellation`, mirrored in
  `ofp/partitions/nav/src/gps_solver.cpp`) shows four coplanar satellites there, and its fixes are off by
  kilometres (`plant.py`'s comment at `HOME_LATITUDE`). That is why the plant's home is 0 N 0 E.
- **The flight surfaces terminal's laws push the wrong way** in pitch and roll (`CLAUDE.md` 2.36, ICD README
  section 2). The plant flies the FCS's commands, not RT 21's positions. FS2 must not build on RT 21's loop.
- **The plant's engines are two** (`fmofp_plant/engine.py`, `ENGINES = 2`); a B-2 has four.
- **ICD v1.30 may already be Kevin's** (the SSTR compass rose proposal, `CLAUDE.md` section 7, 2026-11-29). Check
  the XML's version just before any ICD change and take the next free number.

## Log (append-only; newest at the bottom)

### 2026-12-03 - the file started; FS1 claimed and scoped - by Derek's agent
- Units first numbered 33-37 in a draft for `CLAUDE.md` section 2; Alee took 33-38 meanwhile and Kevin recorded
  this branch as separate work, so they became FS1-FS5 here (Derek's choice). `port/flight-sim` was
  fast-forwarded from `c55ff8c` to `port/cpp`.
