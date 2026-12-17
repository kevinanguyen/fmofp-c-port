# FMOFP 2.0.0 (not yet published)

FMOFP is a training avionics simulation: a fictional military aircraft whose flight software runs as separate C++
programs on a simulated MIL-STD-1553B bus, with Python cockpit displays. It is not certified and must not be used to
fly anything.

## Since 1.2.0

- The flight software is C++17: 18 partitions and the bus controller, one process each. The old Python messaging is
  gone.
- The aircraft does what the flight management system says: autopilot, route following, attitude commands and
  maneuvers, flight surfaces and landing gear that move, wind.
- Added: crew alerting and stores management computers, a data recorder, display themes and holographic PFD and MFD,
  a debug prompt, scenarios on the bus, IFF, cabin regulation, airframe limits.
- Repaired from the original: the SAR change detector, the AEWC radar's range equation, the fitness check, LIDAR
  bearings, software data loads, four display faults.

## Running it

See the user manual (`B20SS/FMOFP_User_Manual/`), starting with Getting Started, which also states the machine it was
tested on. Known limitations are in the manual's legal and status chapter.

## Licence

GNU General Public License, version 3 or later (`LICENSE`, `NOTICE`). The source is this repository at the release's
tag.
