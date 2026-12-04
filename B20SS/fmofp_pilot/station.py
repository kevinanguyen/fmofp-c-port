"""The pilot station terminal (RT 29, ICD v1.30; the flight simulator's FS2a).

    py -m fmofp_pilot [--port-base 51000] [--syncs 0] [--script FILE] [--quiet]

PILOT_INPUT every frame: the stick's pitch (aft, nose up, positive) and roll (right positive), the pedals (right
positive), percent of travel, and the law asked of the flight control computer. While nothing has set the inputs,
inputs_ssm is NO_COMPUTED_DATA and the computer keeps its SURFACE law.

A script (--script) is lines of `SECONDS LAW PITCH ROLL PEDALS`, the time counted from the first frame (50 a
second), LAW one of SURFACE, DIRECT, NORMAL; blank lines and `#` comments are skipped. Each line holds until the next.
`SECONDS release` hands the controls back: NO_COMPUTED_DATA again.
"""

import argparse
import sys

from fmofp_bus.icd.enums import FcsLaw, Ssm
from fmofp_bus.icd.messages import PilotInput
from fmofp_bus.rt_process import RtProcess
from fmofp_bus.status import Status

PILOT_RT = PilotInput.RT
SYNC_HZ = 50


class Controls:
    """What the pilot is doing now: the law asked for, the stick and pedals in percent, or nothing at all."""

    def __init__(self):
        self.engaged = False
        self.law = FcsLaw.SURFACE
        self.pitch = 0.0
        self.roll = 0.0
        self.pedals = 0.0

    def set(self, law, pitch=0.0, roll=0.0, pedals=0.0):
        self.engaged = True
        self.law = FcsLaw(law) if not isinstance(law, str) else FcsLaw[law.upper()]
        self.pitch = max(-100.0, min(100.0, float(pitch)))
        self.roll = max(-100.0, min(100.0, float(roll)))
        self.pedals = max(-100.0, min(100.0, float(pedals)))

    def release(self):
        self.__init__()

    def message(self):
        m = PilotInput()
        m.inputs_ssm = Ssm.NORMAL if self.engaged else Ssm.NO_COMPUTED_DATA
        m.law_request = self.law if self.engaged else FcsLaw.SURFACE
        m.stick_pitch = self.pitch if self.engaged else 0.0
        m.stick_roll = self.roll if self.engaged else 0.0
        m.pedals = self.pedals if self.engaged else 0.0
        return m


def parse_script(text):
    """[(frame, ('set', law, pitch, roll, pedals) | ('release',))], in time order."""
    events = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        fields = line.split()
        try:
            frame = int(round(float(fields[0]) * SYNC_HZ))
            if len(fields) == 2 and fields[1].lower() == "release":
                events.append((frame, ("release",)))
                continue
            if len(fields) != 5:
                raise ValueError("want SECONDS LAW PITCH ROLL PEDALS")
            law = FcsLaw[fields[1].upper()]
            events.append((frame, ("set", law, float(fields[2]), float(fields[3]), float(fields[4]))))
        except (KeyError, ValueError, IndexError) as error:
            raise ValueError(f"script line {number}: {line!r}: {error}") from error
    events.sort(key=lambda e: e[0])
    return events


class PilotTerminal:
    """RT 29 on the bus: PILOT_INPUT loaded every frame, after the script's events for that frame."""

    def __init__(self, controls=None, port_base=51000, script=()):
        self.controls = controls if controls is not None else Controls()
        self.process = RtProcess()
        self.port_base = port_base
        self.script = list(script)
        self.syncs = 0
        self.publish_failures = 0

    def init(self):
        status = self.process.init(PILOT_RT, self.port_base)
        if status == Status.OK:
            self.publish()
        return status

    def publish(self):
        status, words = self.controls.message().encode()
        if status not in (Status.OK, Status.CLAMPED):
            self.publish_failures += 1
            return
        self.process.terminal.set_transmit(PilotInput.SUBADDRESS, words)

    def apply_script(self):
        while self.script and self.script[0][0] <= self.syncs:
            _, event = self.script.pop(0)
            if event[0] == "release":
                self.controls.release()
            else:
                self.controls.set(*event[1:])

    def poll(self, timeout_s=0.1):
        """One iteration of the loop: handle a datagram, publish on sync. Returns True on a sync."""
        self.process.poll(timeout_s)
        got, _ = self.process.terminal.take_sync()
        if not got:
            if self.process.terminal.take_reset_request():
                self.controls.release()
                self.publish()
            return False
        self.apply_script()
        self.syncs += 1
        self.publish()
        return True

    def shutdown(self):
        self.process.shutdown()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port-base", type=int, default=51000)
    parser.add_argument("--syncs", type=int, default=0, help="exit after this many frames (0 = run until killed)")
    parser.add_argument("--script", default=None, help="a file of `SECONDS LAW PITCH ROLL PEDALS` lines")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    script = []
    if args.script:
        try:
            with open(args.script, encoding="utf-8") as f:
                script = parse_script(f.read())
        except (OSError, ValueError) as error:
            parser.error(str(error))
    pilot = PilotTerminal(port_base=args.port_base, script=script)
    status = pilot.init()
    if status != Status.OK:
        print(f"pilot: init failed: {status.name} (port {args.port_base + PILOT_RT} in use?)", file=sys.stderr)
        return 1
    if not args.quiet:
        print(f"pilot: RT {PILOT_RT} on 127.0.0.1:{args.port_base + PILOT_RT}")
    try:
        while args.syncs == 0 or pilot.syncs < args.syncs:
            if pilot.poll() and not args.quiet and pilot.syncs % 50 == 1:
                c = pilot.controls
                print(f"pilot: frame {pilot.syncs}: " + (f"{c.law.name} pitch {c.pitch:+.0f} roll {c.roll:+.0f} "
                                                         f"pedals {c.pedals:+.0f}" if c.engaged else "hands off"))
    except KeyboardInterrupt:
        pass
    finally:
        pilot.shutdown()
    c = pilot.process.terminal.counters
    print(f"pilot: syncs={pilot.syncs} transmits={c.transmits} publish_failures={pilot.publish_failures}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
