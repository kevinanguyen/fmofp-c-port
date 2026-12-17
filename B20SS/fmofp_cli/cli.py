"""The debug CLI's commands.

Utils/debug/userCLI.py was a click REPL on four threads that reached into the Python objects of the running
program: `status` printed each subsystem's getters, `send` and `msg` pushed messages through the old messaging
stack, `test` ran assertion suites against the live program, `scenario` drove the scenario engine. On the bus a
program has no objects to reach into: everything a terminal says is on the monitor stream, and everything an
operator can do is a command through the controller's command port. So `status` decodes the latest TERM_STATUS
and status messages the monitor has shown, `send` builds any ICD command message from `field=value` pairs and
queues it, and `scenario` runs fmofp_scenario's engine. Its `list_tables` and `get_table` read the services'
SQLite tables; the recorder (`py -m fmofp_recorder`, unit 33) writes those tables from the bus, and `tables` and
`table NAME [N]` read them back. Since unit 35: `do NAME` sends upstream's canned messages
(`Interfaces/predefinedMessages`) by name (`fmofp_cli.shortcuts`), `mode` sets every display's lighting mode as
upstream's one display manager did, and `test` runs the port's tests for upstream's nine suites, and the rest, in a
child process (`fmofp_cli.suites`); `test_1553b` is the `bus` suite.

A prompt that has just joined a running bus has seen nothing of it yet. The commands that read the picture
(terminals, status, msgs, msg) first let the view watch one major frame, in which every terminal's TERM_STATUS
and the slowest messages come round: until v1.24 `py -m fmofp_cli -c terminals` answered at the first frame, with
half the terminals and no status.
"""

import dataclasses
import enum
import threading
import time

from fmofp_bus.bus_view import SYNC_HZ, TERMINAL_NAMES, terminal_address, terminal_name
from fmofp_bus.icd import blocks as b
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import DisplayMode, FdmCommand
from fmofp_cli import shortcuts, suites
from fmofp_recorder import recorder
from fmofp_scenario.engine import ScenarioEngine, describe

BY_ID = {info.id: info.cls for info in m.MESSAGES}
BY_CLASS_NAME = {info.cls.__name__: info.cls for info in m.MESSAGES}
ID_BY_CLASS = {info.cls: info.id for info in m.MESSAGES}

HELP = """\
Commands (the bus controller must be running at this port base; status comes from a copy of its monitor stream,
commands go through its command port):
  frame                      the bus controller's frame count and the seconds it has run
  terminals                  every terminal seen: its state, health and when it last answered
  status [RT|name]           one terminal's TERM_STATUS and the latest of each message it transmits
  msgs                       the message ids seen on the bus so far
  msg ID [RT]                the latest message with that id, field by field (TERM_STATUS needs the RT)
  send ID [field=value ...]  a command message to its terminal: fields by name, enums by name or number,
                             booleans as 1/0; the bus controller numbers it (cmd_seq) unless you give
                             cmd_seq=N; rt=N for a message of every terminal
  scenario load FILE         read a scenario (a path, or a name in FMOFP/Interfaces/scenarios)
  scenario events            list its events
  scenario start [speed]     fire it from the present frame, at a time factor (10 runs it ten times faster)
  scenario stop              stop it
  scenario status            where it stands
  do                         list the shortcuts: upstream's canned messages by name
  do NAME [args]             one of them (do wx SURVEILLANCE 200, do tgt-lock 3, do attitude roll=10)
  mode DAY|NIGHT|NVG [display ...]
                             the displays' lighting mode (all six, or radar pfd mfd eicas tsd sms)
  test [SUITE ...|list|all]  the port's tests for a suite (upstream's nine by name or number, and the rest),
                             in a child process against the built programs; 'test list' names them
  tables                     the recorder's tables (py -m fmofp_recorder) and their row counts
  table NAME [N]             the last N rows of a recorded table (10 by default)
  fdr [N]                    the flight data recorder's ring, dumped over the bus: the last N records (10)
  help                       this text
  quit                       leave"""

TRUE_WORDS = ("1", "true", "on", "yes")
FALSE_WORDS = ("0", "false", "off", "no")


def fmt(value):
    """A field value for a status line: enums by name, booleans as 1/0, floats short."""
    if isinstance(value, enum.Enum):
        return value.name
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float):
        return f"{value:.4g}" if abs(value) < 1e6 else f"{value:.1f}"
    return str(value)


def fields_line(message):
    return " ".join(f"{f.name}={fmt(getattr(message, f.name))}" for f in dataclasses.fields(message))


def message_id(cls):
    return ID_BY_CLASS.get(cls, cls.__name__)


def resolve_message(text):
    """The message class for an ICD id (MSN_CMD) or a class name (MsnCmd); None for neither."""
    return BY_ID.get(text.upper()) or BY_CLASS_NAME.get(text)


def parse_field(cls, name, text):
    """`text` as the type of the dataclass field `name` of `cls` (from its default): an enum by name or number, a
    bool, an int (0x allowed), a float. ValueError with a usable message otherwise."""
    by_name = {f.name: f for f in dataclasses.fields(cls)}
    field = by_name.get(name)
    if field is None:
        raise ValueError(f"{message_id(cls)} has no field {name!r}; its fields: {', '.join(by_name)}")
    default = field.default
    if isinstance(default, enum.Enum):
        kind = type(default)
        try:
            return kind[text.strip().upper()]
        except KeyError:
            pass
        try:
            return kind(int(text, 0))
        except ValueError:
            raise ValueError(f"{name}: {text!r} is not one of {', '.join(e.name for e in kind)}") from None
    if isinstance(default, bool):
        if text.strip().lower() in TRUE_WORDS:
            return True
        if text.strip().lower() in FALSE_WORDS:
            return False
        raise ValueError(f"{name}: {text!r} is not a boolean (1/0, true/false, on/off)")
    if isinstance(default, int):
        try:
            return int(text, 0)
        except ValueError:
            raise ValueError(f"{name}: {text!r} is not an integer") from None
    if isinstance(default, float):
        try:
            return float(text)
        except ValueError:
            raise ValueError(f"{name}: {text!r} is not a number") from None
    raise ValueError(f"{name}: cannot set a field of type {type(default).__name__}")


FDR_TIMEOUT_S = 20.0  # a dump's 67 segments at 10 Hz take under 7 s of bus time


class DebugCli:
    """The commands over a BusView (status) and a CommandClient (commands). `out` takes each output line."""

    PROMPT = "fmofp> "
    SETTLE_FRAMES = 50      # one major frame: every TERM_STATUS and every 1 Hz message has come round
    SETTLE_TIMEOUT_S = 5.0  # a bus in real time takes a second for it; a loaded machine longer

    def __init__(self, view, client, out=print, recorder_dir=None, build_dir=None, run_tests=suites.run):
        self.view = view
        self.client = client
        self.out = out
        self.recorder_dir = recorder_dir if recorder_dir is not None else recorder.DEFAULT_OUT
        self.build_dir = build_dir
        self.run_tests = run_tests
        self.engine = ScenarioEngine(client)
        self.engine.on_fire = lambda firing: self.out(describe(firing))
        self._scenario_thread = None

    def settle(self):
        """Before a command reads the picture: lets a view that has just joined a running bus watch one major
        frame of it. Nothing to wait for when no controller has been seen at all."""
        wait = getattr(self.view, "wait_until_watched", None)
        if wait is not None and self.view.current_frame() >= 0:
            wait(self.SETTLE_FRAMES, self.SETTLE_TIMEOUT_S)

    def close(self):
        self.engine.stop()
        if self._scenario_thread is not None and self._scenario_thread.is_alive():
            self._scenario_thread.join(timeout=2.0)

    def execute(self, line):
        """One command line. False when the session should end."""
        words = line.split()
        if not words:
            return True
        command, args = words[0].lower(), words[1:]
        if command in ("quit", "exit", "q"):
            return False
        handler = {"help": self.cmd_help, "?": self.cmd_help, "frame": self.cmd_frame, "terminals": self.cmd_terminals,
                   "status": self.cmd_status, "msgs": self.cmd_msgs, "msg": self.cmd_msg, "send": self.cmd_send,
                   "scenario": self.cmd_scenario, "tables": self.cmd_tables, "table": self.cmd_table, "fdr": self.cmd_fdr,
                   "do": self.cmd_do, "mode": self.cmd_mode, "test": self.cmd_test}.get(command)
        if handler is None:
            self.out(f"unknown command {words[0]!r}; 'help' lists them")
            return True
        try:
            if command == "scenario" and len(args) >= 2 and args[0].lower() == "load":
                # the file name as typed, spaces and all (a Windows path has backslashes shlex would eat)
                args = ["load", line.split(None, 2)[2].strip().strip('"').strip("'")]
            handler(args)
        except ValueError as error:
            self.out(f"error: {error}")
        return True

    # ---- the recorder's tables (the old CLI's list_tables and get_table)

    def cmd_tables(self, args):
        found = recorder.list_tables(self.recorder_dir)
        if not found:
            self.out(f"no recorded tables in {self.recorder_dir} (start py -m fmofp_recorder beside the bus)")
            return
        for database, table, count in found:
            self.out(f"  {table:18} {count:8d} rows  ({database})")

    def cmd_table(self, args):
        if not args:
            raise ValueError("table NAME [N]")
        last = 10
        if len(args) > 1:
            if not args[1].isdigit():
                raise ValueError(f"not a row count: {args[1]!r}")
            last = int(args[1])
        result = recorder.read_table(args[0], last, self.recorder_dir)
        if result is None:
            self.out(f"no recorded table {args[0]!r}; 'tables' lists them")
            return
        columns, rows = result
        self.out("  " + " | ".join(columns))
        for row in rows:
            self.out("  " + " | ".join(str(value) for value in row))

    # ---- status

    def cmd_fdr(self, args):
        """fdr [N]: asks the flight data recorder for its ring (FDM_CMD DUMP, v1.42) and prints the last N records."""
        try:
            count = int(args[0]) if args else 10
        except ValueError:
            raise ValueError("usage: fdr [N]") from None
        if not hasattr(self.view, "blocks"):
            raise ValueError("this view collects no blocks")
        before = self.view.blocks.get(b.FdmRecords)
        previous = None if before is None else before[0].dump_seq
        self.send_message(m.FdmCmd(command=FdmCommand.DUMP))
        deadline = time.monotonic() + FDR_TIMEOUT_S
        while time.monotonic() < deadline:
            entry = self.view.blocks.get(b.FdmRecords)
            if entry is not None and entry[0].dump_seq != previous:
                records = entry[0].record
                self.out(f"flight data recorder dump {entry[0].dump_seq}: {len(records)} records")
                for r in records[max(0, len(records) - count):]:
                    self.out(f"  t {r.frame / 50.0:9.1f} s  altitude {r.altitude:7.0f} ft  airspeed {r.airspeed:6.1f} kt")
                return
            time.sleep(0.05)
        raise ValueError("no dump arrived: is the flight data recorder (RT 23) flying, and was a dump not just taken?")

    def cmd_help(self, args):
        self.out(HELP)

    def cmd_frame(self, args):
        frame = self.view.current_frame()
        if frame < 0:
            self.out("no bus controller seen yet (no frame on the monitor stream)")
        else:
            self.out(f"frame {frame} ({frame / SYNC_HZ:.1f} s on the bus)")

    def cmd_terminals(self, args):
        self.settle()
        snap = self.view.snapshot()
        now = time.monotonic()
        rts = sorted(set(snap["term_status"]) | set(snap["last_poll"]))
        if not rts:
            self.out("no terminal seen yet (is the bus controller running at this port base?)")
            return
        self.out(f"frame {snap['frame']}: {len(rts)} terminals")
        for rt in rts:
            term = snap["term_status"].get(rt)
            answered = snap["last_answer"].get(rt)
            age = f"answered {now - answered:.1f} s ago" if answered is not None else "never answered"
            if term is None:
                self.out(f"  RT {rt:2d} {terminal_name(rt):<14} (no TERM_STATUS yet)      {age}")
            else:
                self.out(f"  RT {rt:2d} {terminal_name(rt):<14} {term.state.name:<12} healthy={int(term.healthy)} "
                         f"faults={term.fault_count} icd={term.icd_major}.{term.icd_minor} "
                         f"last_cmd_seq={term.last_cmd_seq} {age}")

    def cmd_status(self, args):
        if not args:
            return self.cmd_terminals(args)
        rt = terminal_address(args[0])
        if rt is None:
            raise ValueError(f"no terminal {args[0]!r}: give a number, or one of "
                             f"{', '.join(sorted(TERMINAL_NAMES.values()))}")
        self.settle()
        snap = self.view.snapshot()
        term = snap["term_status"].get(rt)
        if term is None:
            seen = "it answered a poll" if rt in snap["last_answer"] else "it has not answered a poll"
            self.out(f"RT {rt} ({terminal_name(rt)}): no TERM_STATUS seen; {seen}")
        else:
            self.out(f"RT {rt} ({terminal_name(rt)}) TERM_STATUS: {fields_line(term)}")
        shown = 0
        for key, message in snap["latest"].items():
            if isinstance(key, tuple) or key.RT != rt:
                continue
            self.out(f"  {message_id(key)}: {fields_line(message)}")
            shown += 1
        if shown == 0:
            self.out("  (no message of its own seen yet)")
        return None

    def cmd_msgs(self, args):
        self.settle()
        snap = self.view.snapshot()
        ids = sorted(message_id(key) for key in snap["latest"] if not isinstance(key, tuple))
        terms = sorted(snap["term_status"])
        if not ids and not terms:
            self.out("no message seen yet")
            return
        if terms:
            self.out("TERM_STATUS from RT " + ", ".join(str(rt) for rt in terms))
        for message_name in ids:
            self.out(message_name)

    def cmd_msg(self, args):
        if not args:
            raise ValueError("msg ID [RT]")
        cls = resolve_message(args[0])
        if cls is None:
            raise ValueError(f"unknown message {args[0]!r} (the ids are in icd/ICD_TABLES.md; 'msgs' lists those seen)")
        self.settle()
        snap = self.view.snapshot()
        if cls is m.TermStatus:
            if len(args) < 2:
                raise ValueError("msg TERM_STATUS RT: every terminal has one")
            rt = terminal_address(args[1])
            message = snap["term_status"].get(rt)
            label = f"TERM_STATUS of RT {rt}"
        else:
            message = snap["latest"].get(cls)
            label = message_id(cls)
        if message is None:
            self.out(f"no {label} seen yet" + ("" if cls.DIRECTION == "T" else
                                              " (a receive message: the monitor shows what terminals transmit)"))
            return
        self.out(f"{label}:")
        for field in dataclasses.fields(message):
            self.out(f"  {field.name} = {fmt(getattr(message, field.name))}")

    # ---- commands

    def send_message(self, message, rt=None):
        """Queues one command message through the command port; the acknowledgement line."""
        cls = type(message)
        rt = cls.RT if rt is None else rt
        ack = self.client.send(message, rt=rt)
        line = f"{message_id(cls)} -> RT {rt} SA {cls.SUBADDRESS}: {ack.status.name}"
        if ack.queued:
            line += f", queued at frame {ack.frame}"
            if ack.cmd_seq:
                line += f" (cmd_seq {ack.cmd_seq})"
        elif ack.status.name == "MALFORMED" and getattr(message, "cmd_seq", 1) == 0:
            line += (" (the bus controller could not read a numbered command: one built before ICD v1.24? "
                     "rebuild it, or give cmd_seq=N yourself)")
        return line

    def cmd_do(self, args):
        """Upstream's canned messages by name (unit 35)."""
        if not args:
            self.out("shortcuts (do NAME ...), each an ICD command message:")
            for line in shortcuts.listing():
                self.out(line)
            return
        name = args[0].lower()
        if name in shortcuts.BRIEFINGS:
            self.out(self.send_message(shortcuts.briefing(name, args[1:])))
            return None
        reading = shortcuts.READING_BY_NAME.get(name)
        if reading is not None:
            self.out(f"{reading.help}:")
            return self.cmd_msg([reading.message_id])
        shortcut = shortcuts.BY_NAME.get(name)
        if shortcut is None:
            raise ValueError(f"no shortcut {args[0]!r}; 'do' lists them")
        message = shortcuts.build(shortcut, args[1:], parse_field)
        self.out(self.send_message(message))
        return None

    def cmd_mode(self, args):
        """Every display's lighting mode at once, or the named displays' (unit 35): their DSP_*_MODE_CMD."""
        if not args:
            raise ValueError("mode DAY|NIGHT|NVG [radar pfd mfd eicas tsd sms]")
        try:
            mode = DisplayMode[args[0].upper()]
        except KeyError:
            raise ValueError(f"{args[0]!r} is no lighting mode: DAY, NIGHT or NVG") from None
        if mode == DisplayMode.NOT_SET:
            raise ValueError("NOT_SET is no lighting mode: DAY, NIGHT or NVG")
        for _, message in shortcuts.display_mode_commands(mode, args[1:]):
            self.out(self.send_message(message))

    def cmd_test(self, args):
        """The port's tests for upstream's suites, in a child process (unit 35)."""
        if not args or args[0].lower() == "list":
            self.out("test suites (test NAME|NUMBER ... or all; or a test module's name):")
            for line in suites.listing():
                self.out(line)
            return
        modules = suites.resolve(args)
        build_dir = self.build_dir
        if build_dir is None:
            from fmofp_demo.demo import default_build_dir
            build_dir = default_build_dir()
        self.out(f"running {len(modules)} test modules against {build_dir}: {', '.join(modules)}")
        code = self.run_tests(modules, build_dir, self.out)
        self.out("test: OK" if code == 0 else f"test: FAILED (exit {code})")

    def cmd_send(self, args):
        if not args:
            raise ValueError("send ID [field=value ...] [rt=N]")
        cls = resolve_message(args[0])
        if cls is None:
            raise ValueError(f"unknown message {args[0]!r} (the ids are in icd/ICD_TABLES.md)")
        if cls.DIRECTION != "R":
            raise ValueError(f"{message_id(cls)} is a transmit message (its terminal publishes it); only receive "
                             f"messages can be sent")
        rt = cls.RT
        values = {}
        for arg in args[1:]:
            name, sep, text = arg.partition("=")
            if not sep:
                raise ValueError(f"{arg!r}: fields are given as name=value")
            if name == "rt":
                rt = terminal_address(text)
                if rt is None:
                    raise ValueError(f"rt={text!r} is no terminal")
                continue
            values[name] = parse_field(cls, name, text)
        if rt == m.EVERY_TERMINAL:
            raise ValueError(f"{message_id(cls)} is defined for every terminal: say which with rt=N")
        self.out(self.send_message(cls(**values), rt=rt))

    # ---- the scenario engine

    def cmd_scenario(self, args):
        what = args[0].lower() if args else "status"
        engine = self.engine
        if what == "load":
            if len(args) < 2:
                raise ValueError("scenario load FILE")
            if engine.running:
                raise ValueError("a scenario is running: 'scenario stop' first")
            try:
                scenario = engine.load(args[1])
            except (OSError, SyntaxError) as error:
                raise ValueError(f"cannot load {args[1]}: {error}") from None
            last = scenario.events[-1].trigger_s if scenario.events else 0.0
            self.out(f"loaded '{scenario.name}': {len(scenario.events)} events over {last:g} s")
        elif what == "events":
            if engine.scenario is None:
                raise ValueError("no scenario loaded: 'scenario load FILE'")
            for event in engine.events:
                mark = "fired " if event.fired else "      "
                self.out(f"  {mark}T+{event.trigger_s:g}s  [{event.event_type}]  {event.event_id}  {event.params}")
        elif what == "start":
            if engine.scenario is None:
                raise ValueError("no scenario loaded: 'scenario load FILE'")
            if engine.running:
                raise ValueError("already running")
            if len(args) >= 2:
                try:
                    engine.speed = float(args[1])
                except ValueError:
                    raise ValueError(f"speed {args[1]!r} is not a number") from None
                if engine.speed <= 0:
                    raise ValueError("the speed must be positive")
            frame = self.view.current_frame()
            if frame < 0:
                raise ValueError("no bus controller seen yet: nothing to time the events against")
            self.out(f"started '{engine.name}' at frame {frame}, speed x{engine.speed:g}")
            self._scenario_thread = threading.Thread(target=engine.run, args=(self.view,), daemon=True,
                                                     name="ScenarioEngine")
            self._scenario_thread.start()
        elif what == "stop":
            was_running = engine.running
            engine.stop()
            if self._scenario_thread is not None:
                self._scenario_thread.join(timeout=2.0)
            self.out("stopped" if was_running else "nothing was running")
        elif what == "status":
            if engine.scenario is None:
                self.out("no scenario loaded")
                return
            status = engine.status()
            state = "running" if status["running"] else ("complete" if engine.complete else
                                                         ("not started" if engine.start_frame is None else "stopped"))
            self.out(f"'{status['scenario_name']}': {state}, {status['events_fired']}/{status['events_total']} events "
                     f"fired, T+{status['elapsed_s']:g} s at speed x{status['speed']:g}, "
                     f"{status['commands_queued']} commands queued, {status['commands_failed']} not acknowledged")
        else:
            raise ValueError("scenario load FILE | events | start [speed] | stop | status")
