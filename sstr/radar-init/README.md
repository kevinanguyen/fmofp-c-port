# SSTR radar-init: No Initialization of Radar Systems

Working name `radar-init`; its number is given when all the tickets exist (see `../LEDGER.md`).
Instructor material: this page names the bug and its fix.

## The ticket as the intern gets it (Kevin's description)

> Upon initialization of the Operational Flight Program (OFP), a failure occurs in the radar initialization
> sequence. The system fails to initialize all required radar systems.

Screenshots: `actual.png` (what happens) and `expected.png` (what should happen). They are images of the
terminal text captured from real runs of the bug build and the clean build.

## Suggested title and description for the port (Kevin decides)

The original was written for the Python program. It still fits, but in the port not every radar fails (the
weather radar is initialized), and an intern needs to know where the failure shows. Suggested:

> **Incomplete Radar Initialization at Start-Up**
>
> (U) Description: Upon start-up of the Operational Flight Program (OFP), the radar initialization sequence
> does not complete. The start-up report shows only the weather radar as initialized. The targeting, synthetic
> aperture (SAR), terrain-following (TFR) and AEWC radars are not reported, the "all radars initialized" line
> does not appear, and those four radars remain in the INITIALIZING state until they are first commanded.

It names what is seen and where, and nothing about the cause or the file.

## Story points: 1

| Dial | Score | Why |
|---|---|---|
| Reach | 1 | In the terminal the moment the program starts |
| Trail | 1 | Searching the code for the word "initialized" lands on the function |
| Disguise | 2 | Nothing is misspelled; four lines are absent beside one that is there |
| Fix | 1 | Four lines in one file, each a copy of the line above with a name changed |
| Knowledge | 1 | Reading code, spotting a pattern, rebuilding and running |

Kind of bug: some of several repeated lines missing.

## How to see it

1. Build the C++ (`B20SS/ofp/README.md`) and, from `B20SS/`, run `py -m fmofp_demo`.
2. Look at the terminal. Just before the first once-a-second status line the program prints its start-up
   report.

What should be there:

```
start-up report:
  radar: weather radar initialized
  radar: targeting radar initialized
  radar: SAR radar initialized
  radar: terrain-following radar initialized
  radar: AEWC radar initialized
  radar: all radars initialized
```

What is there:

```
start-up report:
  radar: weather radar initialized
```

More places it shows, all before the radars are first commanded (in the scripted flight that is the first two
seconds; start with `py -m fmofp_demo --no-events` to keep them that way):

- the first status line in the terminal reads `TGT INITIALIZING | AEWC INITIALIZING | SAR INITIALIZING`
  where the clean program reads `TGT off | AEWC off | SAR off`;
- the Radar window's status line reads `TFR INITIALIZING`, `TGT INITIALIZING`, `AEWC INITIALIZING`,
  `SAR INITIALIZING` beside `WX NORMAL`;
- the debug prompt, `py -m fmofp_cli -c terminals -c "status radar"`, shows the radar terminal and four of
  its five radars in state INITIALIZING.

## The bug

File `B20SS/ofp/partitions/radar/src/main.cpp`, function `start_radars()`. The function brings each radar
online at start-up and prints a line for it. Only the weather radar's line is there:

```cpp
void start_radars() {
    bring_online("weather radar", g_online.weather);
    if (g_online.weather && g_online.tfr && g_online.targeting && g_online.aewc && g_online.sar) {
        std::printf("radar: all radars initialized\n");
    }
    (void)std::fflush(stdout);
}
```

The other four radars are never brought online, so the radar computer does not run them: they sit in state
INITIALIZING. "All radars initialized" is not printed because not all are.

## The fix

Add the four missing lines, each the weather radar's line with the radar's name and flag changed:

```cpp
void start_radars() {
    bring_online("weather radar", g_online.weather);
    bring_online("targeting radar", g_online.targeting);
    bring_online("SAR radar", g_online.sar);
    bring_online("terrain-following radar", g_online.tfr);
    bring_online("AEWC radar", g_online.aewc);
    if (g_online.weather && g_online.tfr && g_online.targeting && g_online.aewc && g_online.sar) {
        std::printf("radar: all radars initialized\n");
    }
    (void)std::fflush(stdout);
}
```

The names of the four flags are in the `Online` structure a few lines above the function, and the same four
radars appear by name all through the file. `git diff sstr/radar-init/bug sstr/radar-init/fix` shows exactly
these four lines. Rebuild, run again: the report has its six lines.

An intern's fix is right when the start-up report matches the expected picture. The order of the four lines
does not matter to the program; the expected picture has them in the order above.

## How this follows the Python-era ticket

The original fix was in `radarControl.py`, `RadarManagementSystem.initialize`: only the weather radar was
created, and the fix added the same line for the targeting, SAR, TFR and AEWC radars. The log lines of the old
screenshots came from the Python messaging, which the port deleted, so the clean C++ was given a start-up
report first (commit `cd811d0`).

## Why the four radars are not simply dead (independence)

Every other ticket must be reproducible while this bug is in the code. A radar left out at start-up therefore
waits: its first mode command, from the Radar window, the prompt, the flight's script or the mission phase,
wakes it, and from then on it runs exactly like a radar brought online at start-up. In the scripted flight the
mission phase does that two seconds in.

Checked on 2026-11-29, bug build against clean build, same commands:

| Check | Clean | Bug |
|---|---|---|
| Start-up report | six lines | one line |
| States at 6 s, no scripted events | all five NORMAL | weather NORMAL, four INITIALIZING |
| SAR commanded to STRIPMAP from the prompt | NORMAL STRIPMAP, first image within 3 s | the same |
| Scripted flight at 8 s | all five operating | all five operating |
| Avionics fault table | `AVN NOMINAL 0/11 faults` | the same |
| Crew alerts with no scripted events | the same in both | the same in both |

Known small differences on a radar woken by its first command: its first data block goes out empty in the
frame it wakes (a clean radar sent its empty block at start-up), and the SAR waits up to a second for the next
ground scene. Both pass within about a second.

## Probe (how anyone, or any agent, tells whether this bug is in a build)

From that build's `B20SS/` folder:

```
py -m fmofp_demo --headless --seconds 5
```

Read the lines between `start-up report:` and the first line that begins `t=`.

- **The bug is in**: exactly one line begins `  radar:`, and it is `  radar: weather radar initialized`.
- **The bug is out**: six lines begin `  radar:`, the last of them `  radar: all radars initialized`.

The same probe, in the form `sstr/together_check.py` reads, is `probe.json` in this folder.

## Tests

Clean code with the start-up report (`cd811d0`): the full gate green, Python 390 tests, C++ unit tests 2/2,
cppcheck clean.

On the bug branch six Python tests fail, as they should; these are the ones to leave out of the interns' copy:
`test_demo` (DemoRunTest), `test_radar_startup` (both tests), `test_radar_e2e`, `test_tfr_e2e`,
`test_targeting_e2e`. No C++ unit test fails (the file has none).

## Branches

| Branch | Commit | Holds |
|---|---|---|
| `sstr/radar-init/bug` | `c6c0011` | the clean code plus the bug |
| `sstr/radar-init/fix` | `f389e92` | the bug branch plus the fix |
