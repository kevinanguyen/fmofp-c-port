# port/cpp: production-readiness analysis

Branch analysed: `port/cpp` at `583f96e` (2026-12-03), working copy `port/cpp-main-fixes` (no commits yet).
Date: 2026-12-05.

## Status on 2026-12-13

The analysis below is as written on 2026-12-05. Where each finding stands now:

| Finding | Now |
|---|---|
| 1 What "production" means | Answered by Alee (2026-12-13): a finished product. The work list is `FINISHING_PLAN.md`. Kevin has not been asked |
| 2 Licence beside PyQt6 | Proprietary again (Alee, 2026-12-16, for the intern program). **The conflict with PyQt6's GPL is open** for any copy handed outside the organisation |
| 3 Empty FMS commands | Fixed |
| 4 BIT can never fail | Fixed (2026-12-10). The fitness check's equality is left as the example intern ticket |
| 5 Nothing recovers | Fixed: a dead partition is started again, a partition leaves a lost controller, and takes a new one's commands |
| 6 Reserved UDP ports | Fixed |
| 7 Timing headroom | Worst minor frame 7512 of 10000 us (was 8760). Not done: a minimum machine specification; Windows gives no timing guarantee |
| 8 Command port access | Terminals obey only the controller; the command port can ask for a key (off unless `FMOFP_BUS_KEY` is set) |
| 9, 10, 11 CI | Fixed: a Windows job, the port's tests on five Pythons, ruff over all of `B20SS` |
| 12 Checkout looks dirty | Fixed |
| 13 Flaky tests | Much reduced; timing tests can still fail on a busy machine |
| 14 Releases | `B20SS/package.py` builds an archive; the number is 2.0.0. Nothing is published |
| 15 89 MB of bundled packages | **Open** (ties to 2) |
| 16 README | Fixed |
| 17 Frozen Python cannot be fixed | **Open, Kevin and Alee**; display faults are repaired from the port's side |
| 18 Decisions waiting | The optimised build is in the gate. The ticket draft and issues on the fork are **open** |
| 19 Functions a full simulator needs | **Open** (ICD README section 12) |

## Summary

The C++ port has a strong engineering base:

- every warning is an error;
- no heap use after start-up;
- cppcheck and clang-tidy are clean;
- 93.8 % line coverage of the flight code;
- the sanitizer build (ASan/UBSan) runs in CI;
- every bus message is generated from one ICD file;
- every socket binds to loopback only;
- the datagram parser checks lengths.

Even so, it is not production-ready, for three kinds of reasons:

1. **No one has said what "production" means for this code.** The port deliberately keeps the old Python's
   defects. They are written down as the supply of intern tickets (`CLAUDE.md` section 4.5, `ofp/docs/TICKETS.md`
   section 1). A shipped product and an intern training baseline are opposite goals for those defects.
2. **Correctness and health reporting have gaps.** The built-in tests (BIT) can never fail. One FMS bug fixed on
   `main` also lives in the C++.
3. **Releases, licensing and operations aren't covered.** There are no versioned releases. The license has an
   unresolved conflict with PyQt6. CI doesn't test the platform the project ships on (Windows). Nothing restarts a
   process that dies.

## 1. main's four bug fixes vs port/cpp

A literal rebase of `port/cpp` onto `main` was not done, for three reasons:

- **The code would go backwards.** `main` is not an older `port/cpp`. Its merge `3901012` kept main's own (older,
  all-Python) code, so `main` and the merge base differ in 284 files. Replaying `port/cpp`'s 142 commits onto it
  would conflict throughout, and the result would be neither branch.
- **It breaks the project's rules.** `CLAUDE.md` section 0.5 forbids rewriting or force-pushing `port/cpp`, which
  is shared with Kevin, Alee and Derek.
- **Three of the fixes edit files the project freezes.** Section 0.5 also forbids editing the frozen Python under
  `B20SS/FMOFP/`.

Each fix was checked separately instead:

| Fix on main | In port/cpp? | Does the bug matter to the port? |
|---|---|---|
| `57ed6b9` precipitation never reached the database | **Yes**: it is a cherry-pick of `4c25f52`, which `port/cpp` merged on 2026-11-02 | The file it fixed (`RadarMessageHandler.py`) was deleted in unit 29 anyway |
| `9be7a4d` storm cells never reached the display in surveillance mode | No: the frozen `weather_radar.py:299` still passes `elevation_angles=` | **Not in the C++**: `weather_radar.cpp:124` asks for storm cells in SURVEILLANCE mode and the tracker runs on the 2D composite (`weather_radar.cpp:253`). The oracle tests only cover the frozen Python's paths that still work. |
| `5d20da5` empty FMS commands reported SUCCESS (C24.1), and a deadlock | No: the frozen `fmsControl.py:17` is still a plain `Lock` | **The C24.1 half is in the C++** (finding 3). The deadlock is Python-only and on a path the port no longer runs. |
| `f24695d` racy storm-cell test | No | The test it fixed (`test_weather_radar_live`) was deleted in unit 29 |

**Recommendation:** don't move the Python fixes across. Fix C24.1 in the C++ FMS (finding 3). Record the other two
as Python-only in the ICD README's section 2.

## 2. Findings

Priority: **P0** blocks any production release. **P1** should be fixed before release. **P2** can follow.

### P0

**1. Decide what "production" is.** The ICD README's section 2 has hundreds of decision rows. Many of them record
Python defects that were kept on purpose, for example:

- the storm-cell tracker deletes every cell it creates;
- the SAR change detector masks its own detections;
- the AEWC radar equation mixes dBW and dBm;
- the flight surfaces' control laws push the wrong way.

If production means "a product people rely on", each of these needs to be triaged and fixed. If it means "a stable
baseline that interns train on", these defects are the point, and production means releases, installers and stable
CI (findings 9 to 16). Every later finding depends on this answer, and only Kevin and Alee can give it.

**2. The license conflicts with the bundled GUI library (needs a legal check).** `LICENSE` says the software is
proprietary ("All rights reserved", TubAleeLo). At the same time:

- the repository is public on `kevinanguyen/fmofp-c-port`;
- it ships PyQt6 wheels and the PyQt6 source package (`B20SS/PyQt6/`, `B20SS/python packages/`).

PyQt6 is GPL v3 unless you buy a commercial license. A proprietary program that ships PyQt6 needs that commercial
license. The alternatives are to license under the GPL, or to move to PySide6 (LGPL). Someone with authority has to
settle this before anything is distributed.

**3. The FMS accepts empty commands as COMPLETED (the C24.1 bug, in C++).**

- In `ofp/partitions/fms/src/flight_management.cpp:379-398`, `command_attitude` reports `COMPLETED` when no field is
  present. It also sets every attitude SSM (validity flag) to NORMAL through `hold_attitude`.
- In `:401-412`, `command_nav_update` reports `COMPLETED` when nothing is present.
- `command_control` (`:430-436`) already rejects an empty command with `REJECTED_INVALID`. The other two should
  follow it.

**Fixed on `port/cpp-main-fixes` (2026-12-05, not committed).** Both commands now answer `REJECTED_INVALID` and
change nothing. A new gtest, `FlightManagement.CommandsWithNoFieldPresentAreRejected`, covers it, and the change
has a row in ICD README section 2. The Python suite passed in full (390/390) with the fix.

**4. Health and BIT can never report a failure.** No partition sets `bit_.failed`; a search finds no assignment
anywhere in `ofp/partitions`. The self-test ends with the comment "nothing in this partition can fail yet" in:

- `fcs/src/flight_control.cpp:128`;
- `radar/src/weather_radar.cpp:113`;
- `radar/src/targeting_radar.cpp:90`;
- `radar/src/terrain_following.cpp:220`.

Every terminal therefore reports `healthy = true` for good. The avionics weapon-system probe is always PASS
(`tests/avionics_test.cpp:225`). Avionics fitness, the EICAS and the bus-health view are all built on a signal that
can't change. To fix this:

- add real self-checks (sensor staleness, NaN inputs, overrun counts, failed decodes);
- add per-terminal BIT words (mode code 19 exists and nothing polls it; ICD README section 12).

### P1: reliability and operations

**5. Nothing recovers from a failure.**

- If any partition exits, the whole demo stops (`fmofp_demo/demo.py:710-720`).
- Each partition loops forever on `poll`, ignores the poll status (`(void)process.poll(...)`, for example
  `fms/src/main.cpp:148`), has no signal handler, and doesn't notice that the bus controller has gone. If the
  launcher is killed, the processes are left running.
- If the bus controller restarts without the terminals, about one command in a hundred is dropped as a duplicate,
  and the terminals' frame timers freeze (ICD README section 12).

What's needed: a supervisor that restarts or stops processes cleanly, a partition that notices its controller is
gone, and terminals that resynchronise from the sync word.

**Update 2026-12-10:** the second of the three is done: a partition exits with code 3 after 30 s with no controller
(`FMOFP_BUS_LOST_S` changes the limit, 0 turns it off). The supervisor and the resynchronisation are still open.

**6. Fixed UDP ports collide with ports Windows reserves.** On this machine the gate fails: 5 UDP tests in
`ofp/tests/osal_test.cpp` can't bind ports 58101 and 58102. Windows has reserved UDP 58041-58140 for itself
(`netsh int ipv4 show excludedportrange protocol=udp`). Those ranges are handed out by Hyper-V, WSL and Docker, and
they can change at each reboot. The aircraft's own ports (51000-51034) are clear today but aren't protected. What's
needed:

- tests that bind port 0 (the OS picks a free port);
- a start-up check that names the reserved range when a bind fails;
- a documented way to pick `--port-base`.

**7. Little timing headroom, on an operating system with no timing guarantees.** The schedule's worst minor frame
is estimated at 8,784 of 10,000 µs (88 % used). The measured overruns depend on how busy the machine is:

- one 1,500-frame run had 91 overruns;
- a busy desktop pushed the worst frame to 18.9 ms (`CLAUDE.md` section 1, "Load").

A few more terminals will push the estimate over the budget. The cheapest saving is already in the backlog: send
`PLANT_SENSORS` as one broadcast (about 1 ms per frame). A production build should also set a minimum machine
specification, and should either raise the processes' priority or document that overruns are expected.

**8. The command port has no authentication.** Any local process can send `port_base + 34` a command for any
terminal from 1 to 30, the flight controls (FCS) included. Any local process can also ask for a copy of all bus
traffic. Binding to loopback only (`osal/src/udp_win32.cpp:17`, `udp_posix.cpp:20`) makes this acceptable on a
single-user simulator. It's a gap on a shared host, or if the bus is ever networked. A shared secret or a list of
allowed callers would close it.

### P1: CI and testing

**9. CI doesn't test the platform the project ships on.** Windows is the primary target (README). The C++ build,
its tests and the port's Python suite (about 390 tests) run only on Linux (`ci.yml`, job `cpp`). The Windows legs
run only the 18 legacy Python suites. So the Windows-only code never runs in CI:

- `osal/src/udp_win32.cpp`;
- the MSYS2 build;
- the Windows process handling.

That's the code that failed here. A Windows job is needed (MSYS2 has a GitHub Action), at least for build plus
ctest.

**10. The Python version matrix tests the wrong code.** CI's five Python versions (3.10-3.14) run the legacy
`FMOFP/Tests`. The port's own tests run once, on the Ubuntu runner's system `python3`.

**11. The Python lint doesn't cover the port's Python.** CI runs `ruff check B20SS/FMOFP` only. The port's own
Python goes unchecked, about 35,000 lines: `fmofp_bus`, `fmofp_plant`, `fmofp_display`, `fmofp_demo`, `fmofp_cli`,
`fmofp_scenario`, `fmofp_recorder` and `icd/tools`. Running the same rules over it finds 14 problems (13 unused
imports and one f-string with no placeholders). All are trivial, and `--fix` repairs them all. The gap is that
nothing would stop worse ones.

**12. A fresh Windows checkout looks dirty after the gate.** `verify.sh icd` writes the generated files with LF line
endings. Under `* text=auto` with `core.autocrlf=true`, Git then lists 5 files as modified on a clean tree:
`fmofp_bus/icd/*.py` and `icd/ICD_TABLES.md`. The contents are identical (the diff is empty ignoring line endings).
Add `eol=lf` for the generated files in `.gitattributes`, or have the generator write the platform's line endings.

**13. Flaky tests.** `CLAUDE.md` section 1 already notes that the display end-to-end test (a 40 ms poll timeout)
and `test_demo.DemoRunTest` go red on slow runners. This analysis confirmed it: two full runs here each failed one
different end-to-end test (`test_display_e2e`, then `test_sar_e2e`; section 3). A gate that fails at random gets
ignored. The fix is either end-to-end tests that wait on a condition instead of a fixed window, or the strict timing
checks moved out of the per-commit gate into a separate timing job.

### P2: packaging, documentation, upkeep

**14. There is no release process.**

- The repository has no tags.
- The binaries carry no version (only the ICD has one, v1.29).
- No build artifacts are published.
- Every user has to install MSYS2 and build from source.
- `install.py` installs only the Python dependencies; it doesn't build or fetch the C++.
- The offline PyQt6 bundle has `PyQt6_sip` only for CPython 3.10 (`cp310`), so an offline install works only on
  Python 3.10.

What's needed: versioned releases with prebuilt Windows binaries and an installer that sets everything up.

**15. The repository carries 89 MB of third-party packages.** `B20SS/PyQt6` is 76 MB and `B20SS/python packages` is
13 MB; Git's packed history is 112 MiB. These belong in release assets or Git LFS. They tie into finding 2.

**16. The README is out of date.** Its CI badge and `git clone` URL point to `TubAleeLo/fmofp`. Its Quick start
starts the old Python application. "CI covers 3.10-3.14" doesn't apply to the port (finding 10).

**17. The frozen Python can never be fixed.** The display programs still embed about 84,000 lines of frozen Python
(the display classes, and the logic the comparison tests import). The rules forbid editing it (`CLAUDE.md` section
0.5). That made sense during the port. Kept as the rule in production, though, it means no display defect can be
fixed. A post-port maintenance policy is needed.

**18. Decisions waiting on the humans** (`CLAUDE.md` section 1):

- `ofp/docs/TICKETS.md` is still a DRAFT with five open questions;
- issues are switched off on the fork;
- whether the optimised build becomes a second leg of `verify.sh`.

**19. Functions a full simulator would need** (ICD README section 12):

- the control-surface loop isn't closed (the surfaces terminal's signs are reversed);
- there's no IFF;
- there's no wind or electrical-load model;
- the landing gear never moves;
- the ECS (environmental control) doesn't regulate;
- the plant reports an all-zero `TERM_STATUS`;
- there are no detailed per-terminal BIT results.

## 3. Verification run for this analysis

On this machine (Windows 10, MSYS2 UCRT64 g++ 16.2, Python 3.10 with the project's requirements), working tree
`port/cpp` at `583f96e`:

- ICD check: OK (28 terminals, 168 message definitions, 89 legacy types mapped).
- C++ build: OK under `-Werror`.
- ctest: 354 of 359 gtests pass. **The 5 OS-layer UDP tests fail** (finding 6, the reserved port range).
- cppcheck: clean (about 12 minutes on this machine).
- Python suite (`fmofp_bus/tests`, 390 tests, about 150 s): **one failure in each of two full runs, in a different
  test each time**:
  - Run 1: `test_display_e2e`, where the fuel total was still exactly 40,000 (no burn yet in the window).
  - Run 2: `test_sar_e2e`, where the bus controller exited 1 under `--strict` (an overrun or a late answer).
  - Both are timing-dependent (finding 13). The rest of the suite passed both times.
- Bus load: OK, 111 scheduled messages for 25 terminals, worst minor frame 8,784 of 10,000 µs.
- Generated files reported as changed after regenerating, though only their line endings differ (finding 12).

## 4. Suggested order

1. Kevin and Alee answer finding 1 (what production means) and finding 2 (licensing). Everything else is ordered by
   those answers.
2. The quick fixes:
   - C24.1 in the C++ FMS (finding 3);
   - tests on port 0 (finding 6);
   - ruff over the port's Python (finding 11);
   - `eol` rules for the generated files (finding 12);
   - the README (finding 16).
3. A Windows CI job (finding 9) and the port's tests across the Python versions (finding 10).
4. Health and BIT that can fail (finding 4); supervision and resynchronisation (finding 5).
5. Releases and an installer (findings 14 and 15); timing headroom (finding 7); command-port access (finding 8).
6. If production means "product": triage the kept defects in ICD README section 2, and the backlog (finding 19).
