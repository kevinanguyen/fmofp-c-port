# B20SS Desktop Folder vs. `kevinanguyen/fmofp-c-port`: Gap Report

Generated 2026-12-15.

- **Compared:** the `B20SS` folder on the author's desktop (the "desktop folder", 617 files) against every branch of
  `https://github.com/kevinanguyen/fmofp-c-port.git`, plus the three other remotes this clone already knows
  (`upstream` = TubAleeLo/fmofp, `bitbucket`, `tublo`).
- **Method:** every file under `B20SS/` on each branch was hashed and matched by path against the desktop folder.
  Line endings were normalised first (CRLF treated as LF), so CRLF/LF noise is *not* counted as a difference.
  Line counts below come from `git diff --no-index --ignore-cr-at-eol --ignore-space-at-eol`.
- **Nothing was modified.** This is a read-only comparison.
- **Scope note:** "B2OSS" in the request was read as `B20SS` (zero), the only matching folder on the desktop.
- **Terms used in this report:**
  - **"The repo"** means `https://github.com/kevinanguyen/fmofp-c-port.git`, the **in-progress version** of the
    project (the C++ port, still being built). Its branches are named explicitly where they differ.
  - **"The desktop folder"** (written B2OSS in the request, `B20SS` on disk) is the **original, unfinished
    project**: the Python-only application as it stood before the C++ port began.

---

## 1. Executive summary

1. **The desktop folder is the original, unfinished, Python-only project; the repo is its in-progress successor.** It has 617 files and is not a git repository.
   Its top-level files are dated 13 Jun 2025. It contains the original FMOFP Python application with its own
   MIL-STD-1553B messaging stack, and **none of the C++ port**.
2. **It matches no branch.** The closest tree in any history is the repo's very first commit
   (`b179ac5`, "Initial Commit", 2026-08-29): 445 identical files, 167 differing, 40 only in the commit, 5 only in the folder.
   So the folder predates even the oldest commit in the repository.
3. **The nearest branches are the Python-only ones** (`upstream/main`, `bitbucket/main`, `tublo/main`):
   about 288 identical files, but 302-312 differ and about 80-95 exist only on the branch.
4. **The port branches are far away.** Against `origin/port/cpp` only 182 files are identical, 182 differ,
   **397 exist only on the branch** and **253 exist only in your folder**.
5. **Three things exist only in your folder and in no branch:** `.vscode/` settings, `__ABOUT__/Original_Dev`,
   and two files, `FMOFP/Systems/fuelSystems/fuelControl.py` (62 lines) and
   `FMOFP/Systems/electricalPower/powerControl.py` (64 lines). The last two are not on `origin/port/cpp` or
   `upstream/main` (see section 6).
6. **Practical consequence:** the folder cannot be used to run, build or test the current project. Anything you
   edited locally in it is at risk of being lost if you "update" it from a branch without diffing first.

---

## 2. The branches compared

| Branch | Tip | Tip date | Role |
|---|---|---|---|
| `origin/port/cpp` | `e2d67e8` | 2026-12-14 | Working branch of the C++ port. 173 of its 254 commits touch `B20SS/`. ICD v1.37. Since the port was declared complete (2026-11-12) it has also gained a hardened build and CI, a release archive (GPL-3.0-or-later, release 2.0.0) and "finishing plan" group A: the autopilot flies its targets and the flight plan, attitude commands reach the aircraft, the flight surfaces are in the loop, and the plant flies its dynamics by default. |
| `origin/main` | `68555e6` | 2026-11-29 | Default branch. Fast-forwarded to `port/cpp` on 2026-11-29; now 76 commits behind it, 0 ahead. |
| `origin/port/flight-sim` | `b2b33c6` | 2026-12-03 | Third contributor's (Derek's) flight-simulator work (JSBSim FDM, pilot station, fly-by-wire laws; it uses ICD v1.30, a number `port/cpp` has since spent on something else). 67 behind `port/cpp`, 4 ahead. Its plan is `FLIGHT_SIM.md` on that branch. See `ofp/docs/USER_CONTROL_INPUT_GAP_REPORT.md`. |
| `origin/sstr/nav-cardinals/bug` and `/fix` | `ca16f68`, `d868734` | 2026-12-05 | Training ticket: the FMS fills no cardinal point. The fix adds 6 lines to `flight_management.cpp`. |
| `origin/sstr/nav-ring/bug` and `/fix` | `9e12b7e`, `ac00427` | 2026-12-05 | Training ticket: the range scale is vouched for the wrong way round. ICD v1.31. The fix changes 1 line in `mission_computer.cpp`. |
| `origin/sstr/radar-init/bug` and `/fix` | `c6c0011`, `f389e92` | 2026-11-29 | Training ticket: only the weather radar is brought online at start-up. The fix adds 4 lines to the radar `main.cpp`. |
| `upstream/main` (TubAleeLo/fmofp) | `4c25f52` | 2026-11-02 | Alee's original Python repo. 70 commits, 65 touching `B20SS/`. **Cut from the port since unit 29** (2026-11-12). |
| `bitbucket/main` | `66a365f` | 2026-11-02 | Alee's private Bitbucket copy (an "initial commit" at the same state as `upstream/main`). |
| `tublo/main` | `c491230` | 2026-11-30 | Python line that kept developing after the cut (v1.2.0 work, coverage, bug fixes, see section 5). |

The six `sstr/*` branches are training tickets cut from `port/cpp` at earlier points: each is 41 to 71 commits
behind the current `port/cpp` and 2 ahead (the planted bug, or its reference fix, which is 1 to 6 lines of C++).
They have since been merged into `port/cpp`. For this comparison they behave like an earlier `port/cpp`.

---

## 3. File-level results

Counts are for files under `B20SS/`. The desktop folder has **617** files.

| Branch | Branch files | Identical | Differ | Only on branch | Only in desktop folder |
|---|---|---|---|---|---|
| `upstream/main` | 679 | 288 | 312 | 79 | 17 |
| `bitbucket/main` | 678 | 288 | 312 | 78 | 17 |
| `tublo/main` | 674 | 277 | 302 | 95 | 38 |
| `origin/main` | 731 | 185 | 179 | 367 | 253 |
| `origin/port/flight-sim` | 744 | 185 | 179 | 380 | 253 |
| `origin/sstr/radar-init/bug` and `/fix` | 732 | 185 | 179 | 368 | 253 |
| `origin/sstr/nav-cardinals/bug` and `/fix` | 736 | 182 | 182 | 372 | 253 |
| `origin/sstr/nav-ring/bug` and `/fix` | 736 | 182 | 182 | 372 | 253 |
| `origin/port/cpp` | 761 | 182 | 182 | 397 | 253 |

Reading the table: the smaller the "Differ + Only on branch + Only in folder" total, the closer the branch.
`upstream/main` and `bitbucket/main` total about 408; `origin/port/cpp` totals 832.

### Closest point in history

The best match over the 400 most recent commits touching `B20SS/` on the Python lines was:

| Commit | Date | Message | Identical | Differ | Only commit | Only folder |
|---|---|---|---|---|---|---|
| `b179ac5` | 2026-08-29 | Initial Commit | 445 | 167 | 40 | 5 |
| `0d1e92d` | 2026-09-21 | Gate readiness on real component health | 445 | 167 | 42 | 5 |
| `0c81be6` | 2026-09-21 | Bound listener retry ... | 445 | 167 | 44 | 5 |

Even the best match differs in 167 files (about 4,900 lines added and 26,800 removed relative to your folder,
mostly whitespace-insensitive content changes plus whole files). The original project is therefore an earlier state of the work, not a
slightly edited copy of a repo commit.

---

## 4. The gaps, by category

### 4.1 Gap A: The entire C++ port is missing from the original project (about 397 files)

Present in the in-progress repo (`origin/port/cpp`) and absent from the original project on the desktop:

| Area | Files (approx.) | What it is |
|---|---|---|
| `ofp/partitions/` | 92 | One C++ process per subsystem: FCS, nav, FMS, radar computer (weather, TFR, targeting, AEWC, SAR), engine, mission, comms, defensive, sensor, power, surfaces, ECS, hydraulics, airframe, FDM, avionics, crew alerting (CAS), stores. |
| `ofp/tests/` | 44 | Hand-written gtests (359 when the port closed, more since) plus generated ICD round-trip tests. |
| `ofp/bus/`, `ofp/bc/`, `ofp/osal/`, `ofp/fuzz/`, `ofp/cmake/`, `ofp/docs/` | 17 + 12 + 9 + 5 + 4 + 3 | The simulated MIL-STD-1553B bus library, the bus controller, OS abstraction layer, fuzzing, build and lint scripts, architecture/debugging/ticket docs. |
| `fmofp_bus/` (+ `tests/`) | 88 tests + about 15 modules | Python bus library, block transport, command port, bus view, and the port's whole test suite (426 Python tests at the last record in `CLAUDE.md`, 2026-12-13). |
| `fmofp_display/`, `fmofp_plant/`, `fmofp_demo/`, `fmofp_cli/`, `fmofp_scenario/`, `fmofp_recorder/` | n/a | Display terminals fed from the bus, the world simulator ("plant"), the one-command demo (`py -m fmofp_demo`), the debug prompt, the scenario engine, the data recorder. |
| `icd/` | n/a | The Interface Control Document (XML source of truth, README, generators, generated tables). v1.37 on `port/cpp` (v1.30 and v1.31 are the SSTR tickets' clean-code additions); v1.30 on `flight-sim` is a different change, so the two collide (see `ofp/docs/USER_CONTROL_INPUT_GAP_REPORT.md`). |
| `verify.sh`, CI workflows | n/a | The gate script, GitHub Actions and Bitbucket pipelines. |

Consequence: none of the C++ build, the bus, the demo, the prompt, the recorder or any of the training tickets
can be run from the desktop folder.

### 4.2 Gap B: Code in the original project that the in-progress repo deleted (253 files)

Unit 29 (2026-11-12) removed the old Python messaging stack from the repo. The original project still has it:

| Area | Files only in folder | Notes |
|---|---|---|
| `FMOFP/local_messaging/` | 117 | The old message routing/handlers layer (about 38,700 lines). |
| `FMOFP/MIL_STD_1553B/` | 42 | The old Python 1553B bus library (about 19,300 lines). |
| `FMOFP/Interfaces/` | 39 | `predefinedMessages/` (12 files), `userInterface/messaging/` (the display-side mirror), `display_manager.py`, radar data handler and event manager. |
| `FMOFP/Utils/` | 17 | The old CLI (`debug/userCLI.py`), `message_loop_prevention/`, `message_format_adapter`, `universal_message_extractor`. |
| `FMOFP/Systems/` | 15 | Radar/FMS/FCS messengers and completion handlers, `radarMessenger`, `data_response_sender`, `fms_message_processor`, plus two unique files (section 6). |
| `FMOFP/Tests/` | 12 | Legacy suites that tested the deleted code (radar tests, FMS/FCS tests, predefined-message tests). |
| `FMOFP/core/` | 4 | The Python boot path (system manager, initialiser, start-up modules). |
| `FMOFP/docs/`, `SystemStart.py`, `.vscode/`, `__ABOUT__/Original_Dev` | 3 + 1 + 2 + 1 | Messaging/Threads docs, the old entry point, editor settings, original-developer attribution file. |

On `origin/port/cpp` these are gone by design: the bus replaced them, and `FMOFP/Main.py` is now a launcher for the
demo. They are *not* regressions on the branch. They are the main reason the folder cannot be treated as "behind but
compatible".

### 4.3 Gap C: Files that exist on both sides but differ (182 against `port/cpp`)

| Area | Differing files | What changed on the branch |
|---|---|---|
| `FMOFP/Systems/` | 78 | The five radars lost their message entry points (`receive_message*`, `_handle_*`, `_send_*`), the FMS/FCS lost message handlers, `missionControl`/`fuelControl`/`scenarioEngine` were cut, and a number of oracle-facing fixes were made. |
| `FMOFP/Interfaces/` | 66 | Display classes updated to import the moved files, the radar handler removed from `mfd.py`, theme and display fixes. |
| `FMOFP/Utils/` | 9 | Logger and common helpers. |
| `FMOFP/storage/` | 2 | `DBM.py`, `tempNodes.py`. |
| `FMOFP_User_Manual/` | 17 | **All 17 chapters were rewritten** for the bus, the C++ and the demo (about 1,470 lines in place of 10,600). Your copies describe the old single-process Python application. |
| `PLANNING.md` | 1 | Marked as history on the port. |
| `__TOOLS__/`, `FMOFP/Main.py`, `__init__.py`, `core/`, `dbConfig.xml`, `manual_animation_timer.py`, `FMOFP/Tests/` (1) | 1 each | Entry point is now the demo launcher; tools and config adjusted. |

Against `upstream/main` the differing set is larger and spread differently
(`Interfaces/userInterface` 82, `radarManagement` 32, `local_messaging/routing` 28,
`messageConfigurations` 19, `flightManagementSys` 13, `predefinedMessages` 11, 1553B remote terminal 11 and bus
controller 10, `powerManagement` 8, `Utils/common` 8, and so on). Line-level totals versus `upstream/main`:

| Directory | Files changed | Lines added (in folder) | Lines removed (from branch) |
|---|---|---|---|
| `FMOFP/Systems` | 100 | 1,809 | 11,013 |
| `FMOFP/Interfaces` | 101 | 1,503 | 5,916 |
| `FMOFP/local_messaging` | 58 | 1,637 | 5,663 |
| `FMOFP/MIL_STD_1553B` | 29 | 657 | 2,078 |
| `FMOFP/Utils` | 26 | 787 | 2,109 |
| `FMOFP/Tests` | 61 | 7,069 | 16,726 |
| `FMOFP_User_Manual` | 14 | 405 | 778 |
| **Whole `B20SS/`** | **408** | **15,071** | **47,936** |

Here "added" means present in your folder but not on `upstream/main`, and "removed" the reverse. The balance
(about 48k vs 15k) says the folder is the smaller and older tree.

### 4.4 Gap D: Content on the Python-only branches that your folder lacks

Relative to `upstream/main` (79 branch-only files):

- **CI and boot checks:** `FMOFP/Tests/ci_test_boot_smoke.py`, `ci_test_scenario_engine.py`,
  `ci_test_weather_radar.py`, `run_all_tests.py`, `live_system.py`, `performance_profile.py`, plus about 40 further
  test files (48 branch-only files under `FMOFP/Tests/`).
- **Packaging:** `install.py` and `requirements.txt` (the first commit has both; your folder has neither), and `FMOFP/busAdapterConfig.xml`,
  `MIL_STD_1553B/bus_adapter.py`.
- **Radar management and utils:** 6 new files under `Systems/radarManagement`, 6 under `Utils/common`
  (a shared common layer), 3 under `local_messaging/routing`.
- **Newer subsystem modules:** one new file each under `defensiveSys`, `flightSurfaces`, `missionPlanning`,
  `nav` and `sensorManagement`.
- Four new files under `Interfaces/userInterface`, one under `Interfaces/scenarios`.

Your folder has none of the CI gating, packaging entry point or the shared `Utils/common` layer.

### 4.5 Gap E: Files only in the folder relative to the Python-only branches (17)

`.vscode/launch.json`, `.vscode/settings.json`, `__ABOUT__/Original_Dev`,
`FMOFP/Interfaces/userInterface/displays/radar/radar_display_modes.py` (the branches moved it),
`FMOFP/Systems/electricalPower/powerControl.py`, `FMOFP/Systems/fuelSystems/fuelControl.py`
(see section 6), and 11 older test files under `FMOFP/Tests/`
(`combined_precipitation_vil_flow_test.py`, `flight_control_system_test.py`, `fms_system_test.py`,
`predefined_messages_test.py`, `weather_radar_surveillance_mode_test.py`, and the `radar_tests/` package).

---

## 5. What the `tublo/main` line adds (not on the port)

`tublo/main` is 17 commits ahead of `upstream/main` (2026-11-02 to 2026-11-30). These are Python-only changes
that neither the port nor your folder has:

- Distribution Statement C marking and a changelog for 1.2.0.
- Bug fixes: precipitation data never reaching the database; storm cells never reaching the display in
  surveillance mode; FMS commands with nothing in them reporting SUCCESS (and a deadlock); the bus controller
  dropping every RT reply; a corrupt last precip cell.
- Coverage work (`COVERAGE.md`, coverage against the user manual, dormant 1553B pipeline marked), lint and audit
  gates, bus port override, async EventBus subscribers, monotonic timeouts.
- Display themes: retired futuristic PFDs removed, themes tested.
- A merge of `origin/main` (the fork) "keeping main's code".

Per the port's working file (section 4.4), **upstream-style Python changes are no longer merged into
`port/cpp`**, so fixes in this line are not on the port unless ported by hand.

---

## 6. Items worth a human decision

1. **`fuelControl.py` and `powerControl.py` exist only in your folder.**
   `FMOFP/Systems/fuelSystems/fuelControl.py` (62 lines) and `FMOFP/Systems/electricalPower/powerControl.py`
   (64 lines) are in no branch's `fuelSystems/` and `electricalPower/` directories (those hold only `__init__.py`
   and a config XML there). The port keeps its own fuel and power logic under
   `Systems/engineManagement/fuelManagement/` and `Systems/powerManagement/`. They are small, likely thin
   wrappers or older versions. Open them before discarding the folder.
2. **`.vscode/launch.json` and `settings.json`** are your editor configuration and are not tracked anywhere.
3. **`__ABOUT__/Original_Dev`** holds the original developer's attribution and contact block. It is on no
   branch of the port or upstream's `main` (the Python `tublo/main` also lacks it). Keep a copy if the
   attribution matters to you.
4. **Unknown local edits.** Because the closest commit still differs in 167 files, some differences may be edits
   you made locally rather than just an old version. This report cannot tell the two apart without the original
   baseline. A per-file diff against `b179ac5` is the way to find them.
5. **Which line do you want to follow?** The folder resembles the Python-only line (`upstream`/`bitbucket`/
   `tublo`), but active development, the intern tickets (`sstr/*`) and the user manual are on `origin/port/cpp`
   (equivalently `origin/main`). Moving to the port means giving up the old messaging stack entirely.

---

## 7. Recommendations

| If you want... | Do this |
|---|---|
| To work on the current project | Use a fresh clone of the fork (`origin/main` or `origin/port/cpp`). Do **not** copy files over the desktop folder. |
| To keep the original project as a historical reference | Leave the desktop folder as it is; it matches no branch and is safe as an archive. Copy it elsewhere first if it holds local edits. |
| To find your local edits | Diff the folder against `b179ac5` (`git archive b179ac5 B20SS`, extract, `git diff --no-index --ignore-cr-at-eol`). |
| To recover the two unique Python files | Back up `fuelControl.py` and `powerControl.py` before any cleanup. |
| The Python-only line with fixes | Use `tublo/main` (newest) rather than `upstream/main`. Note it is not part of the port. |
| The intern tickets | Check out `origin/sstr/<ticket>/bug` and compare with `/fix`; each fix is 1-6 lines of C++. |

---

## 8. Caveats

- Matching is by path and normalised content hash. A file renamed on a branch counts as one removed plus one
  added.
- `tublo/main`, `bitbucket/main` and `upstream/main` were included for context even though the request named
  only the fork; the fork's own branches are `origin/*`.
- The `sstr/*` branches are listed with one shared row per ticket pair because each pair's two trees differ by
  at most a few lines; their file-level counts are within 3 files of each other. They are older than the current
  `port/cpp` (section 2), so the file counts for `port/cpp` are the current ones.
- The file-level counts were taken on 2026-12-15 against the branch tips in section 2.
- Line-count statistics were measured against `upstream/main` and the first commit, not against every branch.
- The raw per-branch lists of differing, branch-only and folder-only files were kept outside the repository and are
  not part of this report. To regenerate them: hash every file under `B20SS/` on a branch (line endings normalised)
  and match by path against the folder, as described under Method at the top.
- The folder's `__ABOUT__/Original_Dev` file holds a person's contact details. This report names the file only and
  does not reproduce its contents.
