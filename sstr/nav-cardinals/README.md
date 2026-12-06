# SSTR nav-cardinals: Navigation Display Missing Cardinal Directions

Working name `nav-cardinals`; its number is given when all the tickets exist (see `../LEDGER.md`).
Instructor material: this page names the bug and its fix.

## The ticket as the intern gets it (Kevin's description)

> A display anomaly occurs on the Multi-Function Display (MFD) when operating in Navigation mode. This is
> characterized by the absence of cardinal direction indicators from the navigation display.

Pictures, all grabbed from the real MFD window of the port:

- `actual.png`: what happens. The Navigation page with its circle and no letters.
- `expected.png`: what should happen, flying north. N at the top, E right, S bottom, W left.
- `expected_heading_045.png`: what should happen flying north-east: the letters have turned with the aircraft
  (N is up and to the left). For the instructor; the ticket needs only the first two.

## Suggested title and description for the port (Kevin decides)

The original still describes the symptom. Two things changed with the port: the letters are no longer fixed
(they turn with the aircraft's heading), and "display anomaly" points the intern at the display, which is not
where the fault is. Suggested:

> **Compass Rose Cardinal Points Missing on MFD Navigation Page**
>
> (U) Description: On the Multi-Function Display (MFD) Navigation page, the compass rose is displayed without
> its cardinal direction indicators. The letters N, E, S and W, which should be positioned around the compass
> circle according to the aircraft's heading, are absent at all times.

It says what should happen (the letters follow the heading) and what does, and names no computer, message or
file. A harder-to-easier lever, if wanted: adding "the compass rose data in the flight data message is flagged
as not valid" would shorten the search and make this an easier 2 points.

## Story points: 2 (the top of the band)

| Dial | Score | Why |
|---|---|---|
| Reach | 1 | The MFD opens on the Navigation page: seen as soon as the windows are up |
| Trail | 3 | The symptom is in a Python window; the cause is one hop away, in the C++ computer that feeds it |
| Disguise | 3 | Nothing looks wrong; the code that should be there is not |
| Fix | 2 | Five statements in one file, written with a helper that is already there |
| Knowledge | 2 | Following a value from a window to the program that makes it; a function call per point; a validity flag |

Kind of bug: a block of code missing, to be written with a helper and the pattern around it.

## How to see it

1. Build the C++ (`B20SS/ofp/README.md`) and, from `B20SS/`, run `py -m fmofp_demo`.
2. Look at the MFD window (the one with the menu down its left side). It opens on Navigation.

There is a circle and no N, E, S or W around it.

With the program still running, the debug prompt shows the same thing as numbers:

```
py -m fmofp_cli -c "msg FMS_FLIGHT_DATA"
```

What should be there (flying north):

```
rose_ssm = NORMAL
rose_north = 0
rose_east = 90
rose_south = 180
rose_west = 270
```

What is there:

```
rose_ssm = FAILURE_WARNING
rose_north = 0
rose_east = 0
rose_south = 0
rose_west = 0
```

## How the page works (since ICD v1.30)

The flight management computer (the FMS, a C++ program) knows the aircraft's true heading. From it, it works
out where each cardinal point lies, in degrees clockwise from the aircraft's nose, and sends the four angles
in its flight data message (`FMS_FLIGHT_DATA`: `rose_north`, `rose_east`, `rose_south`, `rose_west`) with a
validity flag, `rose_ssm`. The MFD draws a letter at each angle, with the nose at the top of the circle, and
draws no letter unless the flag says NORMAL. So the letters turn as the aircraft turns.

## The bug

File `B20SS/ofp/partitions/fms/src/flight_management.cpp`, function `fill_compass_rose()`. The function checks
that it has a good heading and then does nothing:

```cpp
void FlightManagement::fill_compass_rose(icd::FmsFlightData& d) const noexcept {
    if (!sensors_fresh_ || !usable(sensors_.heading_ssm) || !std::isfinite(sensors_.heading)) {
        d.rose_ssm = Ssm::NO_COMPUTED_DATA;
        return;
    }
}
```

The four angles are never filled in and the flag is never set to NORMAL, so the message carries zeros with the
flag at its fail-safe value, and the MFD draws no letters.

## The fix

Fill in the four cardinal points and say they are good:

```cpp
void FlightManagement::fill_compass_rose(icd::FmsFlightData& d) const noexcept {
    if (!sensors_fresh_ || !usable(sensors_.heading_ssm) || !std::isfinite(sensors_.heading)) {
        d.rose_ssm = Ssm::NO_COMPUTED_DATA;
        return;
    }
    // The cardinal points
    d.rose_north = bearing_from_nose(0.0, sensors_.heading);
    d.rose_east = bearing_from_nose(90.0, sensors_.heading);
    d.rose_south = bearing_from_nose(180.0, sensors_.heading);
    d.rose_west = bearing_from_nose(270.0, sensors_.heading);
    d.rose_ssm = Ssm::NORMAL;
}
```

`git diff sstr/nav-cardinals/bug sstr/nav-cardinals/fix` shows exactly these six lines. Rebuild, run again:
the letters are back.

What the intern has to find, all of it in the repository:

- the helper `bearing_from_nose(point, heading)`, declared in the FMS's header with a comment that says the
  compass rose is made of four of these, and defined in the same `.cpp` file;
- the four field names and the flag, in the message's definition (`B20SS/icd/fmofp_icd.xml`, or the debug
  prompt's `msg FMS_FLIGHT_DATA`);
- that north is at 0, east at 90, south at 180 and west at 270 degrees;
- the pattern for saying a value is good (`... = Ssm::NORMAL`), used all through the same file, with the
  "not good" case right above in the same function.

Those pieces as they stand on the bug branch:

The helper, in `B20SS/ofp/partitions/fms/include/fmofp/fms/flight_management.hpp`:

```cpp
// Where a point at true bearing `point_deg` lies, in degrees clockwise from a
// nose at true heading `heading_deg`: point - heading wrapped into [0, 360).
// The compass rose of FMS_FLIGHT_DATA (v1.30) is made of four of these.
[[nodiscard]] double bearing_from_nose(double point_deg, double heading_deg) noexcept;
```

and its body, in `flight_management.cpp`:

```cpp
double bearing_from_nose(double point_deg, double heading_deg) noexcept {
    double b = std::fmod(point_deg - heading_deg, 360.0);  // keeps the sign of the difference
    if (b < 0.0) {
        b += 360.0;
    }
    return b < 360.0 ? b : 0.0;  // -1e-17 + 360 rounds to 360
}
```

The comment that stays above the emptied function:

```cpp
// The navigation display's compass rose, carried in FMS_FLIGHT_DATA: where each cardinal point lies,
// clockwise from the nose. Nothing is vouched for without a good heading. `d` is rebuilt from zero
// every frame (produce_outputs), so a field not written here goes out as the fail-safe zero.
```

The fields, in `B20SS/icd/fmofp_icd.xml` (each line's `doc` shortened here):

```
rose_ssm    "Validity of the four compass rose fields: NORMAL only with a fresh, valid heading"
rose_north  "Where true north lies, clockwise from the nose"
rose_east   "Where east lies, clockwise from the nose"
rose_south  "Where south lies, clockwise from the nose"
rose_west   "Where west lies, clockwise from the nose"
```

The pattern for marking a value good, a few lines above in the same file:

```cpp
d.position_ssm = position_ok ? Ssm::NORMAL : Ssm::NO_COMPUTED_DATA;
```

An intern's fix is right when the Navigation page shows the four letters, in the right places for the heading
(compare `expected.png` flying north), and `rose_ssm` reads NORMAL. Any correct arithmetic is acceptable; using
the helper is the short way.

## How this follows the Python-era ticket

The original (the old SSTR-002) deleted the block of `mfd.py` that draws the four letters, and the intern wrote
it back from two similar patterns in the same function. Kevin decided on 2026-12-05 that every SSTR is debugged
in C++, and that page read nothing from the aircraft, so the clean code was first changed: the FMS computes the
rose and the MFD draws its letters from it (commit `beef5ad`, ICD v1.30). The missing block is now the C++ that
produces the four cardinal points.

## Why nothing else is affected (independence)

The bug leaves five fields of one message at zero and touches nothing else: heading, position, attitude and
every other field of the flight data are filled as before. Checked on 2026-12-05, bug build beside clean build:
the dashboard has the same fields in both, the avionics fault count is the same second by second, all 25
terminals answer.

With the earlier ticket (`radar-init`), 12-second scripted flights:

| Build | Radar start-up report | Compass rose |
|---|---|---|
| Both bugs in | one `radar:` line | FAILURE_WARNING |
| Radar fixed, this bug in | six lines | FAILURE_WARNING |
| This fixed, radar bug in | one line | NORMAL |
| Clean | six lines | NORMAL |

One thing later tickets must respect: the rose needs a good heading in the FMS. A bug that takes the FMS's
heading away would also take the letters away.

## Probe (how anyone, or any agent, tells whether this bug is in a build)

With that build's aircraft flying (`py -m fmofp_demo --headless --seconds 30` from its `B20SS/` folder), from
the same folder, a few seconds in:

```
py -m fmofp_cli -c "msg FMS_FLIGHT_DATA"
```

- **The bug is in**: the output has the line `rose_ssm = FAILURE_WARNING`.
- **The bug is out**: the output has the line `rose_ssm = NORMAL`.

The same probe, in the form `sstr/together_check.py` reads, is `probe.json` in this folder.

## Tests

Clean code with the compass rose (`beef5ad`): the full gate green, Python 397 tests, C++ unit tests 2/2,
cppcheck clean, bus load 8760 us of 10000.

On the bug branch three tests fail, as they should; these are the ones to leave out of the interns' copy: the
C++ unit test `CompassRose.FollowsTheHeadingInTheFlightData`, and the Python tests `test_compass_rose_e2e` and
`test_display_e2e` (`test_the_displays_see_the_radars_and_the_fms_and_command_the_radars`). The bug branch
builds clean under `-Werror` and cppcheck finds nothing in it.

Not run on this machine: the lint and the sanitizer build; CI runs them when this is pushed.

## Branches

| Branch | Commit | Holds |
|---|---|---|
| `sstr/nav-cardinals/bug` | `ca16f68` | the clean code plus the bug |
| `sstr/nav-cardinals/fix` | `d868734` | the bug branch plus the fix |
