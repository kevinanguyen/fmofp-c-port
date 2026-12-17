# Legal Information & Development Status

**Navigation:** [← Getting Started](00a_Getting_Started.md) | [Table of Contents](00_Title_and_TOC.md) | [System Overview →](01_System_Overview.md)

---

## Copyright Notice

**© 2024-2026 TubAleeLo and the FMOFP contributors**
Flight Management Operating Flight Program (FMOFP)
All rights reserved.

This software and documentation are proprietary. No part of them may be reproduced, distributed or transmitted
in any form or by any means without the prior written permission of the copyright holder, except for brief
quotations in critical reviews and other noncommercial uses permitted by copyright law. The text is in `LICENSE`
at the top of the repository, and `NOTICE` beside it names the third-party parts.

---

## Development Status Disclaimer

**⚠️ NOT FOR OPERATIONAL FLIGHT USE.** FMOFP is a training system. Its aircraft, sensors and threats are
simulated; its flight software is written to the rules of avionics code (no dynamic memory after start-up, no
exceptions, every value carrying its validity) so that interns learn on code that looks like the real thing, but it
has not been certified and must not be used to fly anything.

### Current status (2026-12-16)

- **The C++ port is complete.** Every unit of the conversion plan is done or deliberately struck (the HUD, which
  was an empty placeholder). The flight logic is C++17 in 18 partitions; the displays, the plant, the scenario
  engine, the prompt and the recorder are Python; the bus controller is C++.
- **The ported logic is measured against the frozen Python** by oracle tests: the same inputs into the frozen
  Python and the C++, the same outputs required. Where the port departs from the Python (a defect that made a
  function unusable, or new behaviour), the departure is recorded with its evidence in `B20SS/icd/README.md`,
  section 2.
- **Known limitations**, the ones an operator meets:
  - the autopilot steers straight at a waypoint, with no turn anticipation or leg intercept;
  - a released store has no effect on the world, and no spotlight point can be designated for the SAR;
  - there is no HUD, no inertial system, no weapon system or fire control radar;
  - the fitness check grades placeholder processor and memory readings;
  - a generator held at zero shows GEN FAIL but never MAIN BUS LO;
  - the holographic PFD has no heading bug.

  The full backlog is the ICD README's section 12.

---

## Usage Restrictions

**Permitted:** training, education, software engineering practice, research into avionics software methods.
**Not permitted:** operational flight, safety-critical decisions, any use as a source of real tactical data.

The software is provided as is, without warranty of any kind; the development team accepts no liability for its
use.

---

## Contact Information

The maintainers are TubAleeLo and kevinanguyen, through the repository at
`github.com/kevinanguyen/fmofp-c-port`.

---

## Third-Party Components and Standards

- **C++:** GCC (MSYS2 UCRT64 on Windows), CMake, Ninja, GoogleTest, cppcheck, clang-tidy, gcovr.
- **Python:** Python 3.10+, PyQt6 (the displays), NumPy and SciPy (the plant and the oracle tests), SQLite (the data
  recorder), qasync, click.
- **Standards:** MIL-STD-1553B (the bus's word formats, command/response protocol and mode codes, simulated over
  UDP); the C++ follows a MISRA-style subset checked by clang-tidy.

---

## Version History

### FMOFP 2.0.0 (in preparation)
**Date:** 2026-12-16. **Status:** the C++ port, ICD v1.42; finished against this manual, not yet published.

- The flight software is C++: 18 partitions and the bus controller on a simulated MIL-STD-1553B bus.
- The old Python messaging stack and boot path are retired; `py FMOFP/Main.py` starts the demo.
- Added since the port closed: the crew alerting computer, the stores management computer, the data recorder,
  display themes and the holographic PFD and MFD, the prompt's named commands and test suites, the plant's flight
  dynamics flown by the flight control computer, the radars following the mission phase, the mission briefing.
- Added while finishing: the autopilot, attitude commands, maneuvers and route following fly the aircraft; the
  flight surfaces and landing gear move; wind; IFF; cabin regulation and airframe limits; a third hydraulic system
  and oxygen pressure; displays for the autopilot's targets, the briefing, the LRUs, the SAR's changes and the
  holographic weather page; the flight data recorder's dump.
- Repaired from the original: the SAR change detector, the AEWC radar's range equation, the fitness check, LIDAR
  bearings, software data loads and four display faults.

### FMOFP 1.2.0
**Date:** August 2026. **Status:** superseded by the port. The last single-process Python release.

### FMOFP 1.1.0
**Date:** August 2026. **Status:** superseded.

### Version B20SS (original)
**Date:** December 2024. **Status:** superseded; retained for reference.

---

## Legal Compliance

Users are responsible for complying with the export control and data protection rules that apply to them. The
software contains no real tactical, geographic or threat data: every aircraft, emitter, storm and terrain feature
is generated by the plant.
