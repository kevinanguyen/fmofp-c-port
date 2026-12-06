# SSTR nav-ring: Navigation Display Missing Compass Presentation

Working name `nav-ring`; its number is given when all the tickets exist (see `../LEDGER.md`).
Instructor material: this page names the bug and its fix.

## The ticket as the intern gets it (Kevin's description)

> The display anomaly is observed in the compass presentation on the Multi-Function Display (MFD) while in
> Navigation Mode. This is characterized by the absence of the compass presentation from the navigation
> display.

Pictures, all grabbed from the real MFD window of the port:

- `actual.png`: what happens with only this bug in. The four letters, no ring, no range label.
- `expected.png`: what should happen. The ring with its range label (`10 NM`) and the four letters.
- `actual_all_bugs.png`: the page with every bug so far in (this one and the letters ticket,
  `nav-cardinals`): nothing under the title. This is what Kevin's original "actual" picture shows, and what an
  intern sees on the all-bugs code before either ticket is fixed.

The pictures the interns are given are to be taken again from their starting state when all the tickets exist
(root `CLAUDE.md`, section 9.2 rule 11).

## Suggested title and description for the port (Kevin decides)

The original says the whole compass presentation is absent. In the port the letters belong to another ticket
(`nav-cardinals`), so this ticket owns the ring only, and the ring is now the navigation display's range
ring, with a range label. "Display anomaly" also points the intern at the display, which is not where the
fault is. Suggested:

> **Compass Ring Missing on MFD Navigation Page**
>
> (U) Description: On the Multi-Function Display (MFD) Navigation page, the compass ring is not displayed. The
> ring, which should be drawn around the centre of the page with the navigation display's range scale shown
> beside it (for example "10 NM"), is absent at all times, together with its range label. The cardinal
> direction letters are not part of this report.

It says what is seen and what should be seen, and names no computer, message or file. The last sentence keeps
this ticket apart from the letters ticket. An easier-ticket lever, if wanted: "the navigation display's range
scale is reported as zero" would shorten the search.

## Story points: 2

| Dial | Score | Why |
|---|---|---|
| Reach | 1 | The MFD opens on the Navigation page: seen as soon as the windows are up |
| Trail | 3 | The symptom is in a Python window; the cause is one hop away, in the C++ computer that feeds it |
| Disguise | 2 | The line reads plausibly until it is set beside the comment right above it |
| Fix | 1 | One line in one file: the two outcomes exchanged back |
| Knowledge | 2 | Following a value from a window to the program that makes it; reading a `condition ? a : b` |

Kind of bug: a condition the wrong way round (the two outcomes exchanged).

## How to see it

1. Build the C++ (`B20SS/ofp/README.md`) and, from `B20SS/`, run `py -m fmofp_demo`.
2. Look at the MFD window (the one with the menu down its left side). It opens on Navigation.

There is no ring around the centre of the page and no range label.

With the program still running, the debug prompt shows the same thing as a number:

```
py -m fmofp_cli -c "msg MSN_STATUS"
```

What should be there (the scripted flight, a waypoint a few miles ahead): `nav_range = 10`. What is there:
`nav_range = 0`.

## How the page works (since ICD v1.31)

The ring on the Navigation page is the navigation display's range ring. The mission computer (a C++ program)
chooses its range scale: the smallest of 10, 20, 40, 80 and 160 nautical miles that holds the distance to the
next waypoint, or 40 when no waypoint lies ahead. It sends that number in its status message (`MSN_STATUS`,
field `nav_range`). The number is only vouched for while the mission computer is running; otherwise it sends
0, which means "no scale". The MFD draws the ring and the label (`10 NM`) when it is given a scale, and
neither when it is given 0.

## The bug

File `B20SS/ofp/partitions/mission/src/mission_computer.cpp`, the last statement of
`MissionComputer::fill_status()`. The two outcomes are the wrong way round:

```cpp
    const bool running = status_.state == TerminalState::NORMAL || status_.state == TerminalState::DEGRADED;
    // The navigation display's range scale (MSN_STATUS.nav_range). It is vouched for only while the
    // mission computer is running; 0 tells the display that no scale is vouched for, and it draws no ring.
    status_.nav_range = running ? kNavRangeNone : nav_display_range(status_.route_active, status_.distance_to_next);
```

While the mission computer is running, which is all the time in a normal flight, it sends "no scale" (0), so
the MFD draws no ring. It would send a scale only when it is not running.

## The fix

Exchange the two outcomes, so the scale is sent while running and "none" otherwise:

```cpp
    status_.nav_range = running ? nav_display_range(status_.route_active, status_.distance_to_next) : kNavRangeNone;
```

`git diff sstr/nav-ring/bug sstr/nav-ring/fix` shows exactly this one line. Rebuild, run again: the ring and
its label are back.

## What the intern has to go on (all of it on the bug branch)

The comment directly above the faulty line, in `mission_computer.cpp`, says what the line should do:

```cpp
    // The navigation display's range scale (MSN_STATUS.nav_range). It is vouched for only while the
    // mission computer is running; 0 tells the display that no scale is vouched for, and it draws no ring.
```

The constants and the helper, in `B20SS/ofp/partitions/mission/include/fmofp/mission/mission_computer.hpp`:

```cpp
// The navigation display's range scales (MSN_STATUS.nav_range, v1.31), in nautical miles.
constexpr std::array<std::uint8_t, 5> kNavRangesNm{10U, 20U, 40U, 80U, 160U};
constexpr std::uint8_t kNavRangeNoRouteNm = 40U;  // the scale shown when no waypoint lies ahead
constexpr std::uint8_t kNavRangeNone = 0U;        // no scale vouched for: the display draws no range ring

// The navigation display's range scale: the smallest of kNavRangesNm that holds `distance_nm`, the distance to
// the next waypoint (the largest beyond them all); kNavRangeNoRouteNm when no waypoint lies ahead
// (`route_active` false) or the distance is not a finite, non-negative number. MSN_STATUS.nav_range carries it
// while the mission computer is running.
[[nodiscard]] std::uint8_t nav_display_range(bool route_active, double distance_nm) noexcept;
```

The field's description in the message definition, `B20SS/icd/fmofp_icd.xml`:

```
nav_range  "The navigation display's range scale, one of 10, 20, 40, 80, 160 nm: the smallest that holds the
           distance to the next waypoint; 40 when no waypoint lies ahead; 0 = no scale vouched for (the mission
           computer is not running), and the display then draws no range ring"
```

And the debug prompt, which shows `state = NORMAL` beside `nav_range = 0`: a running computer that vouches for
nothing.

So the reasoning goes: the ring needs a range; the range reads 0; 0 means "not vouched for"; the comment says
it is vouched for while running; the computer is running; the line gives `kNavRangeNone` exactly when
`running` is true.

An intern's fix is right when the ring and its label are back (`nav_range` reads 10 in the scripted flight,
40 with `--no-events`) and the mission computer still reports 0 before it is running.

## How this follows the Python-era ticket

The original (the old SSTR-003) emptied the rectangle the compass circle is drawn in, in `mfd.py`. Kevin decided
on 2026-12-05 that every SSTR is debugged in C++, and that circle was fixed drawing that read nothing, so the
clean code was first changed: the circle is the navigation display's range ring, scaled by the mission
computer (commit `e506863`, ICD v1.31). The fault is now in the C++ that vouches for the scale.

## Why nothing else is affected (independence)

The bug changes one field of one message. The letters on the same page come from another computer (the FMS)
and another message; the Mission page, the TSD and the radars read other fields of `MSN_STATUS`, which are
filled as before. Checked on 2026-12-05, bug build beside clean build: the dashboard has the same fields in
both, the avionics fault count is the same every second, all 25 terminals answer, the mission computer reads
NORMAL in both.

With the two earlier tickets, 12-second scripted flights, each ticket's probe read on each build:

| Build | Radar start-up (`radar-init`) | Letters (`nav-cardinals`) | Ring (this ticket) |
|---|---|---|---|
| Clean | out | out | out |
| This bug alone | out | out | **in** |
| All three bugs | in | in | in |
| All but this one | in | in | **out** |

The merge check: the three tickets' reference fixes, applied as patches to the all-bugs code in all six
orders, each applied exactly, and each time the result was the clean code.

For the numbering: this ticket and `nav-cardinals` share a window, so their numbers are to be at least four
apart.

## Probe (how anyone, or any agent, tells whether this bug is in a build)

With that build's aircraft flying (`py -m fmofp_demo --headless --seconds 30` from its `B20SS/` folder), from
the same folder, a few seconds in:

```
py -m fmofp_cli -c "msg MSN_STATUS"
```

- **The bug is in**: the output has the line `nav_range = 0`.
- **The bug is out**: the output has `nav_range = 10` (or 20, 40, 80, 160).

The same probe, in the form `sstr/together_check.py` reads, is `probe.json` in this folder.

## Tests

Clean code with the range ring (`e506863`): the full gate green, Python 400 tests, C++ unit tests 2/2,
cppcheck clean, bus load 8760 us of 10000 (unchanged: no word was added to any message).

On the bug branch three tests fail, as they should; these are the ones to leave out of the interns' copy: the
C++ unit test `MissionComputerTest.TheNavRangeIsVouchedForOnlyWhileRunning`, and the Python tests
`test_mission_e2e` and `test_display_e2e` (its part "the navigation display's range scale"). The bug branch
builds clean under `-Werror` and cppcheck finds nothing in it.

Not run on this machine: the lint and the sanitizer build; CI runs them when this is pushed. Only the default
(CLASSIC) theme was pictured in a live window.

## Branches

| Branch | Commit | Holds |
|---|---|---|
| `sstr/nav-ring/bug` | `9e12b7e` | the clean code plus the bug |
| `sstr/nav-ring/fix` | `ac00427` | the bug branch plus the fix |
