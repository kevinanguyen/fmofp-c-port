# FMOFP — Flight Management Operating Flight Program

[![FMOFP CI](https://github.com/kevinanguyen/fmofp-c-port/actions/workflows/ci.yml/badge.svg?branch=port/cpp)](https://github.com/kevinanguyen/fmofp-c-port/actions/workflows/ci.yml?query=branch%3Aport%2Fcpp)

An **avionics simulation** of the fictional B20SS military aircraft: five
radars, the cockpit displays, flight management and flight control, and about
twenty subsystems, each its own program, talking over a simulated
MIL-STD-1553B bus.

The flight software (everything that decides something about the aircraft)
is C++17 under `B20SS/ofp/`: one process per subsystem, the bus controller
its own process and the master clock. The displays, the simulated world
around the aircraft (the *plant*), the scenario engine, the debug prompt,
the data recorder and the tests are Python. The original all-Python
application was ported to C++ between October and November 2026; its
subsystems' logic is kept, frozen, under `B20SS/FMOFP/`, and the tests run it
beside the C++ to prove the two agree.

This is a simulation for training and education. It is **not** certified
avionics software and must not be used for real flight operations.

![Weather radar display](B20SS/__ABOUT__/Weather-standby.PNG)

## What's inside

- **Flight software (C++)**: flight control (RT 5), navigation with a GPS
  solution (RT 7), flight management (RT 12), the radar computer with the
  weather, terrain-following, targeting, AEWC and SAR radars and track fusion
  (RT 9), engines and fuel, mission computer, communications, defensive
  systems, sensor management, power, flight surfaces, environmental control,
  hydraulics, airframe, flight data recorder, avionics health and built-in
  test, crew alerting, stores management; and the bus controller.
- **The bus**: 16-bit words over UDP on the loopback, a 20 ms minor frame,
  every message defined once in `B20SS/icd/fmofp_icd.xml`, from which both the
  C++ and the Python codecs are generated.
- **Displays (Python, PyQt6)**: PFD, MFD, EICAS, TSD, SMS and the radar
  window, in classic, modern (holographic) and night themes.
- **Tools**: the one-command demo, an XML scenario engine, a debug prompt,
  and a recorder that writes the subsystems' SQLite tables from the bus.

## Requirements

What the project is built and tested on today (the final list of supported
platforms is an open decision, `PRODUCTION_READINESS.md`):

- **Windows 10 or 11, 64-bit**: Python 3.10 to 3.14 from python.org (with the
  `py` launcher) and MSYS2's UCRT64 toolchain (GCC, CMake, Ninja, GoogleTest,
  cppcheck). The packages to install are in `CLAUDE.md` section 5.2.
- **Linux**: the packages CI installs, `CLAUDE.md` section 5.3.
- Python packages: `B20SS/requirements.txt` (PyQt6 6.8.1, NumPy, SciPy,
  qasync, click). PyQt6-sip publishes wheels up to Python 3.13; on 3.14 pip
  compiles it, which needs a C compiler.

## Quick start (Windows)

```bash
git clone https://github.com/kevinanguyen/fmofp-c-port.git
cd fmofp-c-port
py -m pip install -r B20SS/requirements.txt
```

Build the flight software, in an MSYS2 UCRT64 shell (`C:\msys64\ucrt64.exe`),
from `B20SS/ofp`:

```bash
cmake --preset windows-ucrt64-release
cmake --build --preset windows-ucrt64-release
```

Then fly it, from `B20SS` in any shell:

```bash
py -m fmofp_demo            # the plant, every partition, six display windows, the bus controller
py -m fmofp_demo --help     # --headless, --seconds S, --theme modern, --record, --port-base N, ...
```

The demo prints the flight software's version (every program answers
`--version`) and a dashboard line per second; Ctrl-C stops everything. If
Windows has reserved part of the bus's ports (it reserves UDP blocks for
Hyper-V, WSL and Docker), the demo says so before starting anything and
suggests a free `--port-base`.

With the aircraft flying, from `B20SS` in a second shell: `py -m fmofp_cli` is
the debug prompt (`help`), and
`py -m fmofp_scenario FMOFP/Interfaces/scenarios/trainingScenario.xml` runs a
scenario. The user manual has the procedures.

On Linux, use the `linux-gcc-release` preset and `python3` in place of `py`.

### macOS

1. In Terminal, run `xcode-select --install`. Click **Install** in the dialog
   and wait for it to finish. Only the Xcode Command Line Tools are needed,
   not the full Xcode app. If the tools are already installed, skip ahead.
2. If you don't have Homebrew, follow the [Homebrew installation instructions](https://brew.sh/)
   and run the **Next steps** commands printed by the installer so your shell can find `brew`.
3. Install Ninja and CMake with `brew install ninja cmake`. Verify both with
   `ninja --version` and `cmake --version` (CMake 3.21 or newer is required).

With Python 3.11–3.13 installed, run the following from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r B20SS/requirements.txt
cd B20SS/ofp
cmake --preset macos-clang-release
cmake --build --preset macos-clang-release
cd ..
python -m fmofp_demo --headless --seconds 5
python -m fmofp_demo
```

The launcher prefers the release binaries. For a debug build with tests,
install GoogleTest (`brew install googletest`) and select `macos-clang` instead.

## Testing

```bash
bash B20SS/verify.sh            # the gate: ICD check, C++ build + unit tests + cppcheck, Python suite, bus load
bash B20SS/verify.sh icd py     # any subset
```

`verify.sh` picks a Python that has the requirements (or `PYTHON="py -3.10"`
names one) and the debug preset (`PRESET=...` overrides it). It is what every
change passes before it is pushed; CI (`.github/workflows/ci.yml`, mirrored in
`bitbucket-pipelines.yml`) adds the sanitizer build, the optimised build,
coverage floors, clang-tidy and ruff. The legacy Python suites:
`py B20SS/FMOFP/Tests/run_all_tests.py`.

## Repository layout

| Path | Contents |
|---|---|
| `B20SS/ofp/` | The C++ flight software: the bus library, the OS layer, the bus controller, one partition per subsystem, the unit tests |
| `B20SS/icd/` | The bus interface definition (`fmofp_icd.xml`), its generators and checks, and its README (every design decision and departure from the Python) |
| `B20SS/fmofp_bus/` | The Python bus library and all the port's tests |
| `B20SS/fmofp_plant/`, `fmofp_display/`, `fmofp_demo/` | The simulated world, the display terminals, the launcher |
| `B20SS/fmofp_scenario/`, `fmofp_cli/`, `fmofp_recorder/` | The scenario engine, the debug prompt, the data recorder |
| `B20SS/FMOFP/` | The frozen Python: `Systems/` (the logic the tests compare against), `Interfaces/` (the display classes, the scenario files), `Main.py` (starts the demo), `Tests/` (the legacy suites) |
| `B20SS/FMOFP_User_Manual/` | The user manual, 17 chapters |
| `B20SS/verify.sh` | The gate |
| `CLAUDE.md` | The contributors' working file: state, rules, machines, log, decisions |
| `PRODUCTION_READINESS.md` | What the project needs before a production release |

## Documentation

- [`B20SS/FMOFP_User_Manual/`](B20SS/FMOFP_User_Manual/00_Title_and_TOC.md): operating the aircraft, the displays, the prompt, scenarios.
- [`B20SS/ofp/README.md`](B20SS/ofp/README.md): the C++ programs, their command lines and tests.
- [`B20SS/ofp/docs/ARCHITECTURE.md`](B20SS/ofp/docs/ARCHITECTURE.md) and [`DEBUGGING.md`](B20SS/ofp/docs/DEBUGGING.md): how it fits together; a partition under gdb.
- [`B20SS/icd/README.md`](B20SS/icd/README.md): the bus, and why each message is as it is.
- [`CLAUDE.md`](CLAUDE.md): how the contributors work on it.

## License

Proprietary, all rights reserved: see [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party parts keep their own
licences; the displays are built on PyQt6, which is GPL v3 or commercial. The software is for training and
simulation and is not certified for flight.
