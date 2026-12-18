"""The displays on the bus, end to end, headless.

The plant, the real fmofp_fcs, fmofp_nav, fmofp_fms, fmofp_radar and
fmofp_engine, and six DisplayTerminals in this process (the radar display,
RT 15, the PFD, RT 11, the MFD, RT 13, the EICAS, RT 14, the TSD, RT 16, and the SMS, RT 17) under the real
fmofp_bc. The radar
display commands the weather, terrain-following and targeting radars from its own
transmit subaddresses, exactly as the window's buttons do; the bus controller
broadcasts the radars' status, scan summary, guidance and product blocks, the
flight computer's alerts and exceedances, the FMS's flight data and the engine
computer's engine and fuel status once each to address 31, and each display
accepts the subaddresses it draws (ICD v1.7, v1.8). The feeds then make of it
what the Qt windows would draw.

Needs FMOFP_BC, FMOFP_FCS, FMOFP_NAV, FMOFP_FMS, FMOFP_RADAR, FMOFP_ENGINE, FMOFP_MISSION, FMOFP_COMMS,
FMOFP_DEFENSIVE, FMOFP_SENSOR, FMOFP_POWER, FMOFP_SURFACES, FMOFP_ECS, FMOFP_HYDRAULICS, FMOFP_AIRFRAME and
FMOFP_FDM, FMOFP_AVIONICS, FMOFP_CAS, FMOFP_STORES (CI sets them).
"""

import math
import os
import subprocess
import threading
import time
import unittest

from fmofp_bus.icd import blocks as b
from fmofp_bus.icd import messages as m
from fmofp_bus.command_word import BROADCAST_RT
from fmofp_bus.icd.enums import (AewcMode, FmsFlightMode, GcasStatus, SarMode, Ssm, TargetingMode, TerminalState,
                                 TfrMode,
                                 WeatherMode)
from fmofp_bus.monitor import Monitor
from fmofp_bus.status import Status
from fmofp_bus.tests._support import STRICT, binary_env, free_port_base, needs, settle
from fmofp_bus.tests.test_display_feeds import FakeCoordinator
from fmofp_display.app import (aewc_command, eicas_terminal, mfd_terminal, pfd_terminal, radar_terminal, sar_command,
                               sms_terminal, targeting_command, tfr_command, tsd_terminal, weather_command)
from fmofp_display.flight_feed import FlightDataFeed
from fmofp_display.radar_feed import RadarFeed
from fmofp_display.systems_feed import SystemsFeed
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(61000)
FRAMES = 420  # the SAR's first picture: a fix, 150 frames of integration, 134 frames of segments
SYNC_MODE_CODE = 17
BINARIES = ("FMOFP_FCS", "FMOFP_NAV", "FMOFP_FMS", "FMOFP_RADAR", "FMOFP_ENGINE", "FMOFP_MISSION", "FMOFP_COMMS",
            "FMOFP_DEFENSIVE", "FMOFP_SENSOR", "FMOFP_POWER", "FMOFP_SURFACES", "FMOFP_ECS", "FMOFP_HYDRAULICS",
            "FMOFP_AIRFRAME", "FMOFP_FDM", "FMOFP_AVIONICS", "FMOFP_CAS", "FMOFP_STORES")


class PlantThread(threading.Thread):
    def __init__(self, plant):
        super().__init__(daemon=True)
        self.plant = plant
        self.stop = threading.Event()

    def run(self):
        while not self.stop.is_set():
            self.plant.poll(0.002)


@needs("FMOFP_BC", *BINARIES)
class DisplaysEndToEndTest(unittest.TestCase):
    processes = []
    plant_thread = None
    plant = None
    monitor = None
    radar_display = None
    pfd = None
    mfd = None
    eicas = None
    tsd = None
    sms = None

    @classmethod
    def setUpClass(cls):
        try:
            cls.model = PlantModel(seed=5)
            cls.model.hold = dict(speed=450.0, heading=0.0, altitude=5000.0, vertical_speed=0.0)
            cls.plant = PlantTerminal(cls.model, PORT_BASE)
            assert cls.plant.init() == Status.OK, "plant port in use?"
            cls.plant_thread = PlantThread(cls.plant)
            cls.plant_thread.start()
            cls.monitor = Monitor(PORT_BASE)
            assert cls.monitor.open() == Status.OK, "monitor port in use?"
            cls.radar_display = radar_terminal(PORT_BASE)
            assert cls.radar_display.start() == Status.OK, "radar display port in use?"
            cls.pfd = pfd_terminal(PORT_BASE)
            assert cls.pfd.start() == Status.OK, "PFD port in use?"
            cls.mfd = mfd_terminal(PORT_BASE)
            assert cls.mfd.start() == Status.OK, "MFD port in use?"
            cls.eicas = eicas_terminal(PORT_BASE)
            assert cls.eicas.start() == Status.OK, "EICAS port in use?"
            cls.tsd = tsd_terminal(PORT_BASE)
            assert cls.tsd.start() == Status.OK, "TSD port in use?"
            cls.sms = sms_terminal(PORT_BASE)
            assert cls.sms.start() == Status.OK, "SMS port in use?"
            for binary in BINARIES:
                cls.processes.append(subprocess.Popen(
                    [os.environ[binary], "--port-base", str(PORT_BASE), "--quiet"], stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, env=binary_env()))
            time.sleep(0.3)
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for p in cls.processes:
            p.kill()
            p.wait(timeout=10)
            p.stdout.close()
        cls.processes = []
        for terminal in (cls.radar_display, cls.pfd, cls.mfd, cls.eicas, cls.tsd, cls.sms):
            if terminal is not None:
                terminal.stop()
        if cls.plant_thread is not None:
            cls.plant_thread.stop.set()
            cls.plant_thread.join(timeout=2)
        if cls.plant is not None:
            cls.plant.shutdown()
        if cls.monitor is not None:
            cls.monitor.close()

    def run_bus(self):
        terminals = ["27", str(m.FcsStatus.RT), str(m.NavSolution.RT), str(m.FmsStatus.RT), str(m.RdrWxStatus.RT),
                     str(m.EngStatus.RT), str(m.DspPfdStatus.RT), str(m.DspRadarStatus.RT), str(m.DspMfdStatus.RT),
                     str(m.DspEicasStatus.RT), str(m.DspTsdStatus.RT), str(m.DspSmsStatus.RT), str(m.MsnStatus.RT),
                     str(m.ComStatus.RT), str(m.DefStatus.RT), str(m.SnsStatus.RT), str(m.PwrStatus.RT),
                     str(m.FsfStatus.RT), str(m.EcsStatus.RT), str(m.HydStatus.RT), str(m.AfrStatus.RT),
                     str(m.FdmStatus.RT), str(m.AvnStatus.RT), str(m.CasAlerts.RT),
                     str(m.SmsStatus.RT)]
        args = [os.environ["FMOFP_BC"]]
        for rt in terminals:
            args += ["--rt", rt]
        args += ["--port-base", str(PORT_BASE), "--frames", str(FRAMES), "--free-run", *STRICT, "--timeout-ms", "40"]
        bc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        records = self.monitor.read_until(lambda: bc.poll() is not None)
        output = bc.stdout.read()
        bc.stdout.close()
        self.assertEqual(0, bc.wait(timeout=60), output)
        for terminal in (self.radar_display, self.pfd, self.mfd, self.eicas, self.tsd, self.sms):
            settle(terminal, FRAMES)
        return records, output

    @staticmethod
    def by_frame(records):
        frame = -1
        out = []
        for record in records:
            cw = record.command
            if cw.is_mode_code and cw.count_or_mode == SYNC_MODE_CODE:
                frame += 1
                continue
            out.append((frame, record))
        return out

    def transmitted(self, framed, cls, first, last, rt=None):
        rt = cls.RT if rt is None else rt
        out = []
        for frame, record in framed:
            cw = record.command
            if (first <= frame < last and cw.transmit and not cw.is_mode_code and cw.rt == rt
                    and cw.subaddress == cls.SUBADDRESS and record.answered):
                status, msg = cls.decode(record.received)
                self.assertEqual(Status.OK, status)
                out.append((frame, msg))
        return out

    def test_the_displays_see_the_radars_and_the_fms_and_command_the_radars(self):
        self.monitor.drain()
        # The control panel: both radars on, before the bus starts.
        self.radar_display.send(weather_command(self.radar_display, TerminalState.NORMAL, WeatherMode.SURVEILLANCE))
        self.radar_display.send(tfr_command(self.radar_display, TerminalState.NORMAL, TfrMode.TERRAIN_FOLLOWING, 984))
        self.radar_display.send(targeting_command(self.radar_display, TerminalState.NORMAL, TargetingMode.TARGET_SEARCH))
        self.radar_display.send(aewc_command(self.radar_display, TerminalState.NORMAL, AewcMode.AEWC_SEARCH))
        self.radar_display.send(sar_command(self.radar_display, TerminalState.NORMAL, SarMode.STRIPMAP, 1.0))
        records, output = self.run_bus()
        framed = self.by_frame(records)
        self.assertGreaterEqual(framed[-1][0], FRAMES - 2)

        # The commands reached the radars: their status says so, relayed back to the display.
        wx_status = self.radar_display.fresh(m.BcastRdrWxStatus, stale_after_s=60.0)
        self.assertIsNotNone(wx_status)
        self.assertEqual((TerminalState.NORMAL, WeatherMode.SURVEILLANCE, 1, False),
                         (wx_status.payload.state, wx_status.payload.mode, wx_status.payload.last_cmd_seq,
                          wx_status.payload.cmd_rejected))
        tfr_status = self.radar_display.fresh(m.BcastRdrTfrStatus, stale_after_s=60.0)
        self.assertEqual((TerminalState.NORMAL, TfrMode.TERRAIN_FOLLOWING, 2),
                         (tfr_status.payload.state, tfr_status.payload.mode, tfr_status.payload.last_cmd_seq))

        # The weather products block arrived whole and is the picture of a surveillance scan.
        products, version, age = self.radar_display.latest_block(b.BcastRdrWxProducts)
        self.assertIsNotNone(products, "no complete weather products block at the display")
        self.assertEqual(WeatherMode.SURVEILLANCE, products.mode)
        self.assertGreater(products.scan_id, 0)
        self.assertGreater(len(products.vil), 0)
        scan = self.radar_display.fresh(m.BcastRdrWxScan, stale_after_s=60.0)
        self.assertEqual(200.0, scan.payload.range_km)
        elevation, _, _ = self.radar_display.latest_block(b.BcastRdrTfrElevation)
        self.assertIsNotNone(elevation, "no complete terrain block at the display")
        self.assertEqual(TfrMode.TERRAIN_FOLLOWING, elevation.mode)
        self.assertEqual(100, len(elevation.profile))
        guidance = self.radar_display.fresh(m.BcastRdrTfrGuidance, stale_after_s=60.0)
        self.assertEqual(Ssm.NORMAL, guidance.payload.clearance_ssm)
        self.assertGreaterEqual(self.radar_display.blocks_completed, 4)

        # What the window would draw, from the same terminal.
        coordinator = FakeCoordinator()
        feed = RadarFeed(self.radar_display, coordinator)
        feed.update()
        self.assertEqual("SURVEILLANCE", feed.weather_draw_mode)
        self.assertAlmostEqual(200.0 / 1.852, feed.weather_range_nm)
        self.assertGreater(len(coordinator.stores.get("vil", [])), 0)
        self.assertGreater(len(coordinator.stores.get("cells", [])), 0)
        for item in coordinator.stores["vil"]:
            self.assertLessEqual(abs(item["position"][0]), feed.weather_range_nm + 1e-6)
        terrain = feed.tfr_data()
        self.assertEqual("TRACK", terrain["mode_name"])
        self.assertEqual(100, len(terrain["tfr_data"]))
        self.assertIsNotNone(terrain["terrain_clearance"])
        self.assertIsNotNone(terrain["current_altitude"])
        self.assertEqual("NORMAL", terrain["system_health"])

        # The PFD: the FMS's flight data, status and attitude status, relayed.
        flight = FlightDataFeed(self.pfd, stale_after_s=60.0)
        data = flight.get_flight_data()
        self.assertEqual({"attitude", "velocity", "navigation", "tactical", "status"}, set(data))
        self.assertAlmostEqual(5000.0, data["navigation"]["altitude"], delta=1.0)
        self.assertAlmostEqual(450.0, data["velocity"]["airspeed"], delta=0.2)
        self.assertEqual("NORMAL", data["status"]["mode"])
        tactical = flight.get_tactical_status()
        self.assertEqual("NORMAL", tactical["mode"])
        self.assertEqual({"max_g_force": 2.5, "max_aoa": 15.0, "engine_power": 0.7}, tactical["profile_limits"])
        self.assertIsNotNone(self.pfd.fresh(m.BcastFmsAttitudeStatus, stale_after_s=60.0))
        self.assertEqual(FmsFlightMode.NORMAL, self.pfd.fresh(m.BcastFmsStatus, stale_after_s=60.0).payload.flight_mode)

        # The displays answer the bus as terminals: their status messages and TERM_STATUS.
        radar_status = self.transmitted(framed, m.DspRadarStatus, 100, FRAMES)
        self.assertTrue(radar_status)
        self.assertEqual(TerminalState.NORMAL, radar_status[-1][1].state)
        pfd_status = self.transmitted(framed, m.DspPfdStatus, 100, FRAMES)
        self.assertEqual(TerminalState.NORMAL, pfd_status[-1][1].state)
        term = self.transmitted(framed, m.TermStatus, 100, FRAMES, rt=m.DspRadarStatus.RT)[-1][1]
        self.assertEqual((m.ICD_MAJOR, m.ICD_MINOR, TerminalState.NORMAL), (term.icd_major, term.icd_minor, term.state))
        # Display data goes out once, by broadcast (ICD v1.7): the broadcast map's subaddresses, and no unicast
        # copy written into any display.
        broadcast = {r.command.subaddress for _, r in framed
                     if not r.command.transmit and not r.command.is_mode_code and r.command.rt == BROADCAST_RT}
        self.assertEqual({1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 24, 25, 26, 27, 28},
                         broadcast)
        # A stream with one consumer is that consumer's own relay (v1.15): the MFD's targeting, AEWC and SAR
        # pictures, the TSD's energy metrics and the EICAS's defensive (v1.17), sensor (v1.18), power (v1.19),
        # hydraulics and ECS (v1.22) and avionics (v1.20, SA 8) statuses and the crew alerts (v1.25, SA 9) arrive
        # unicast, as does the stores management status into the SMS (v1.26, SA 1); nothing else is written into
        # a display.
        # ... and (v1.42) the autopilot's targets into the PFD (SA 12) and the briefing block into the TSD (SA 6, 7).
        own = {m.DspMfdStatus.RT: {16, 17, 20, 21, 22, 23, 26, 27}, m.DspTsdStatus.RT: {1, 6, 7},
               m.DspPfdStatus.RT: {12},
               m.DspEicasStatus.RT: {1, 3, 4, 6, 7, 8, 9}, m.DspSmsStatus.RT: {1}}
        for rt in (m.DspRadarStatus.RT, m.DspPfdStatus.RT, m.DspMfdStatus.RT, m.DspEicasStatus.RT, m.DspTsdStatus.RT,
                   m.DspSmsStatus.RT):
            unicast = {r.command.subaddress for _, r in framed
                       if not r.command.transmit and not r.command.is_mode_code and r.command.rt == rt}
            self.assertEqual(own.get(rt, set()), unicast, f"RT {rt}")
        # A terminal that did not accept a subaddress ignored the broadcasts on it: the PFD heard none of the radar's.
        self.assertIsNone(self.pfd.fresh(m.BcastRdrWxStatus, stale_after_s=60.0))
        # Its blocks are the radar warning contacts alone (v1.27, the holographic threat ring), and the fuel by broadcast.
        self.assertIsNotNone(self.pfd.latest_block(b.BcastDefRwrContacts)[0], "the contacts block at the PFD")
        self.assertIsNotNone(self.pfd.fresh(m.BcastEngFuelStatus, stale_after_s=60.0), "the fuel at the PFD")

        # The MFD: the radars' pictures from its own copies, the flight computer by relay, the position from the FMS.
        mfd_feed = RadarFeed(self.mfd, FakeCoordinator())
        mfd_feed.update()
        self.assertEqual("SURVEILLANCE", mfd_feed.weather_draw_mode)
        self.assertEqual(1, mfd_feed.blocks_applied, "no complete weather products block at the MFD")
        self.assertEqual("TRACK", mfd_feed.tfr_data()["mode_name"])
        self.assertEqual(100, len(mfd_feed.tfr_data()["tfr_data"]))
        systems = SystemsFeed(self.mfd, stale_after_s=60.0)
        gcas = self.mfd.fresh(m.BcastFcsGcasAlerts, stale_after_s=60.0).payload
        alerts = systems.get_alerts()
        bits = (("pullup", "PULLUP"), ("sink_rate", "SINK RATE"), ("terrain", "TERRAIN"), ("alt_low", "ALT LOW"))
        self.assertEqual([code for bit, code in bits if getattr(gcas, bit)], [a["code"] for a in alerts])
        self.assertEqual(gcas.status != GcasStatus.ARMED, bool(alerts))
        # Level at 5000 ft over hills that reach 1500 m: the radar's clearance ahead is under 500 ft.
        self.assertIn("TERRAIN", [a["code"] for a in alerts])
        self.assertTrue(alerts[-1]["message"].startswith("TERRAIN  "), alerts)
        # The Navigation page's compass rose (v1.30), in the MFD's copy of the flight data: valid, and turned by
        # the heading the same message carries.
        flight = self.mfd.fresh(m.BcastFmsFlightData, stale_after_s=60.0).payload
        self.assertEqual(Ssm.NORMAL, flight.rose_ssm)
        self.assertAlmostEqual(0.0, ((flight.rose_north + flight.heading) % 360.0 + 0.01) % 360.0 - 0.01, delta=0.02)
        self.assertEqual(["N", "E", "S", "W"], [letter for letter, _ in systems.compass_points()])
        # The Navigation page's range ring (v1.31), in the MFD's copy of the mission status: a scale the mission
        # computer vouches for. A subtest, so a failure here does not hide the checks that follow.
        with self.subTest("the navigation display's range scale"):
            mission = self.mfd.fresh(m.BcastMsnStatus, stale_after_s=60.0)
            self.assertIsNotNone(mission, "the mission status at the MFD")
            self.assertIn(mission.payload.nav_range, (10, 20, 40, 80, 160))
            self.assertEqual(mission.payload.nav_range, systems.nav_ring_range())
        perf = self.mfd.fresh(m.BcastFcsPerfStatus, stale_after_s=60.0)
        self.assertIsNotNone(perf)
        self.assertEqual([], systems.get_exceedances())
        # The engine computer: its engines at the FMS's lever (50 %), their fuel, and the fuel efficiency the
        # flight computer makes of the broadcast engine status.
        engine = systems.engine.get_data()
        self.assertAlmostEqual(50.0, engine["thrust_pct"], delta=0.5, msg="the FMS lever starts at 50")
        self.assertAlmostEqual(58.0, engine["n1_pct"], delta=0.6)
        self.assertAlmostEqual(2100.0, engine["ff_kgh"], delta=25.0)
        fuel = systems.fuel_data()
        self.assertEqual(([], [], False), (fuel["low"], fuel["critical"], fuel["leak_suspected"]))
        # The burn is judged on the bus, where the engine computer published it, and the MFD's copy as one of the
        # values the bus carried. The MFD keeps the latest broadcast it handled, and it is one Python thread among
        # the plant and five other displays in this process: on a busy run its copy was once the first, unburnt
        # one (40000.0, punch list C3), though the engine computer had burnt fuel.
        on_bus = [msg.total for _, msg in self.transmitted(framed, m.EngFuelStatus, 0, FRAMES)]
        self.assertTrue(on_bus, "the engine computer published no fuel status")
        self.assertLess(on_bus[-1], 40000.0, f"the engine computer burnt nothing: {on_bus}")
        self.assertGreater(on_bus[-1], 39900.0)
        self.assertTrue(any(abs(fuel["total"] - total) < 0.5 for total in on_bus),
                        f"the MFD's {fuel['total']} is none of the bus's {on_bus}")
        self.assertEqual(Ssm.NORMAL, perf.payload.fuel_ssm, "the FCS heard the engine status broadcast")
        self.assertAlmostEqual(450.0 / (4200.0 / 60.0), perf.payload.fuel_efficiency, delta=0.1)
        self.assertIn("ENG N1", systems.status_text())
        # The communications terminal and the mission computer, read as the MFD's pages read them: the links as
        # the plant's RF environment left them, the mission's empty plan.
        comms = systems.comms.get_data()
        self.assertEqual((118.0, "AM", 50, 3), (comms["radio"]["frequency"], comms["radio"]["mode"],
                                                 comms["radio"]["volume"], comms["radio"]["squelch"]))
        self.assertIn(comms["satcom"]["connection_status"], ("disconnected", "connected"))
        self.assertEqual(comms["satcom"]["connection_status"] == "connected",
                         comms["datalink"]["link_status"] == "active")
        mission = systems.mission.get_data()
        self.assertEqual("PLANNING", mission["phase"])
        self.assertEqual([], mission["route"]["route"], "no command loaded a route")
        self.assertEqual([], mission["targets"])
        self.assertEqual({"FRIENDLY": 0, "ENEMY": 0, "NEUTRAL": 0}, systems.mission.get_oob()["summary"])
        self.assertIsNotNone(systems.mission_plan(), "the empty plan block arrived whole")
        self.assertIn("MSN PLANNING", systems.status_text())
        self.assertIn("COM radio", systems.status_text())
        position = systems.mission_data()["current_position"]
        self.assertAlmostEqual(5000.0, position["alt_ft"], delta=1.0)
        self.assertLess(abs(position["lat"]) + abs(position["lon"]), 0.1, "the plant flies from 0 N 0 E")
        self.assertGreaterEqual(self.mfd.blocks_completed, 4)
        mfd_status = self.transmitted(framed, m.DspMfdStatus, 100, FRAMES)
        self.assertEqual(TerminalState.NORMAL, mfd_status[-1][1].state)

        # The EICAS: the engine computer's readings and tanks, the flight computer's alerts, the FMS's power
        # setting and the weather scan's severities, all by broadcast; it ignores the subaddresses it did not accept.
        eicas = SystemsFeed(self.eicas, stale_after_s=60.0)
        readings = eicas.engine_readings()
        self.assertEqual({"oil_psi", "oil_temp_c", "vib", "total_kg", "balance_kg"}, set(readings))
        self.assertAlmostEqual(fuel["total"], readings["total_kg"], delta=20.0)
        self.assertAlmostEqual(0.0, readings["balance_kg"], delta=20.0, msg="both mains burn alike")
        self.assertEqual(0.7, eicas.fms_control.get_tactical_status()["profile_limits"]["engine_power"])
        self.assertEqual(("NONE", "NONE", False), eicas.weather_severity(), "a surveillance scan finds no shear")
        self.assertIsNotNone(self.eicas.fresh(m.BcastRdrWxScan, stale_after_s=60.0))
        self.assertIsNone(self.eicas.fresh(m.BcastRdrWxStatus, stale_after_s=60.0), "not among its receives: ignored")
        self.assertGreaterEqual(self.eicas.blocks_completed, 1, "the fused tracks block, which it accepts")
        self.assertEqual(len(eicas.threat_tracks()), eicas.fused_summary()[1], "the hostile count the EICAS alarms on")
        self.assertEqual([a["code"] for a in alerts], [a["code"] for a in eicas.get_alerts()])
        # The defensive systems terminal: its status by the EICAS's own relay, the contacts block by broadcast.
        defensive = eicas.defensive.get_data()
        self.assertEqual((60, 30, "STANDBY", False), (defensive["chaff_remaining"], defensive["flares_remaining"],
                                                      defensive["ecm_mode"], defensive["jamming_active"]),
                         "nothing commanded the dispensers")
        self.assertIsNotNone(self.eicas.fresh(m.EicasDefStatus, stale_after_s=60.0), "the EICAS's own relay")
        self.assertIsNone(self.tsd.fresh(m.EicasDefStatus, stale_after_s=60.0), "one consumer: not written into the TSD")
        self.assertIsNotNone(self.eicas.latest_block(b.BcastDefRwrContacts)[0], "the contacts block at the EICAS")
        # The same contacts block by two getters. The two reads are taken together, and again if a block landed
        # between them: on a slow runner the terminal was still working through what the bus had sent it, and
        # reads made a few lines apart saw two different blocks (CI run 43642043228: 34 != 49).
        counts = (0, 1)
        for _ in range(20):
            counts = (len(eicas.defensive.get_data()["rwr_contacts"]), len(eicas.rwr_contacts()))
            if counts[0] == counts[1]:
                break
            time.sleep(0.05)
        self.assertEqual(counts[0], counts[1])
        self.assertIn("DEF chaff 60 flares 30 ECM STANDBY", eicas.status_text())
        # The sensor management terminal: its status by the EICAS's own relay; the fused track count is the block's.
        sensors = eicas.sensors.get_data()
        self.assertEqual("NOMINAL", sensors["health"], "every sensor on at start")
        self.assertEqual(len(eicas.fusion.get_fused_tracks()), sensors["fused_track_count"],
                         "counted from the fused tracks block the EICAS hears")
        self.assertGreaterEqual(sensors["sensor_contact_count"], 1)
        self.assertIsNotNone(self.eicas.fresh(m.EicasSnsStatus, stale_after_s=60.0), "the EICAS's own relay")
        self.assertIsNone(self.tsd.fresh(m.EicasSnsStatus, stale_after_s=60.0), "one consumer: not written into the TSD")
        self.assertIn("SNS NOMINAL", eicas.status_text())
        # The power management terminal: its status by the EICAS's own relay; the electrical rows through
        # set_system_readings (v1.19): the buses, and both generator rows from the one generator.
        electrical = eicas.system_readings()
        self.assertEqual({"main_bus_v", "ess_bus_v", "gen1_ok", "gen2_ok", "sys_a_psi", "sys_b_psi", "sys_c_psi",
                          "cabin_temp_c", "cabin_alt_ft", "oxy_psi"}, set(electrical), "the electrical, hydraulic and cabin rows (v1.22)")
        self.assertTrue(110.0 <= electrical["main_bus_v"] <= 120.0, electrical)
        self.assertTrue(25.0 <= electrical["ess_bus_v"] <= 28.0, electrical)
        self.assertTrue(electrical["gen1_ok"] and electrical["gen2_ok"], "the generator runs at 200-250 kW")
        power = eicas.power.get_data()
        self.assertTrue(200.0 <= power["generator_output"] <= 250.0, power)
        self.assertGreaterEqual(power["main_battery_charge"], 90.0)
        self.assertEqual("OK", power["thermal_status"])
        self.assertIsNotNone(self.eicas.fresh(m.EicasPwrStatus, stale_after_s=60.0), "the EICAS's own relay")
        self.assertIsNone(self.tsd.fresh(m.EicasPwrStatus, stale_after_s=60.0), "one consumer: not written into the TSD")
        self.assertIn("PWR gen ", eicas.status_text())
        # The hydraulics and environmental control terminals (v1.22): their statuses by the EICAS's own relays; SYS A
        # and SYS B are the primary and backup systems' pressures, the cabin rows the temperature and the pressure
        # altitude of the cabin pressure.
        self.assertTrue(2700.0 <= electrical["sys_a_psi"] <= 3100.0 and 2700.0 <= electrical["sys_b_psi"] <= 3100.0,
                        electrical)
        self.assertTrue(18.0 <= electrical["cabin_temp_c"] <= 26.0, electrical)
        self.assertTrue(-2000.0 <= electrical["cabin_alt_ft"] <= 2000.0, electrical)
        hydraulics = eicas.hydraulics.get_status()
        self.assertEqual(("Main hydraulic system", "OK"), (hydraulics["active_system"], hydraulics["pressure_status"]))
        self.assertTrue(21.0 < eicas.ecs.get_status()["oxygen"]["oxygen_level"] <= 23.0, eicas.ecs.get_status())
        for cls in (m.EicasHydStatus, m.EicasEcsStatus):
            self.assertIsNotNone(self.eicas.fresh(cls, stale_after_s=60.0), "the EICAS's own relay")
            self.assertIsNone(self.tsd.fresh(cls, stale_after_s=60.0), "one consumer: not written into the TSD")
        self.assertIn("HYD ", eicas.status_text())
        self.assertIn("ECS ", eicas.status_text())
        # The avionics terminal (v1.20): its status by the EICAS's own relay. The power-on self test ran on the bus
        # controller's first report, with the flight control and navigation terminals answering; every LRU's
        # terminal is on this bus, so none is OFFLINE and nothing is forced.
        self.assertEqual(["POST-FCC: PASS", "POST-NAV: PASS"], eicas.bit_results())
        avionics = eicas.avionics_data()
        self.assertEqual((11, 0, True), (avionics["lru_count"], avionics["forced_count"], avionics["post_complete"]),
                         avionics)
        self.assertIn(avionics["overall_health"], ("NOMINAL", "DEGRADED"), avionics)
        self.assertIsNotNone(self.eicas.fresh(m.EicasAvnStatus, stale_after_s=60.0), "the EICAS's own relay")
        self.assertIsNone(self.tsd.fresh(m.EicasAvnStatus, stale_after_s=60.0), "one consumer: not written into the TSD")
        self.assertIn("AVN ", eicas.status_text())
        # The crew alerting terminal (v1.25): the list by the EICAS's own relay, decided from the whole aircraft.
        cas = self.eicas.fresh(m.EicasCasAlerts, stale_after_s=60.0)
        self.assertIsNotNone(cas, "the EICAS's own relay")
        self.assertEqual((TerminalState.NORMAL, True), (cas.payload.state, cas.payload.computed))
        self.assertFalse(cas.payload.hyd_c_unknown, "the utility system is the third (v1.39)")
        self.assertFalse(cas.payload.fuel_qty_unknown or cas.payload.elec_bus_volts_unknown, cas.payload)
        texts = [a["text"] for a in SystemsFeed(self.eicas, stale_after_s=60.0).cas_alerts()]
        self.assertNotIn("HYD C  PRESSURE UNKNOWN", texts)
        self.assertNotIn("CAS  ALERTS UNKNOWN", texts)
        # The stores management terminal (v1.26): its status by the SMS display's own relay, the starting table.
        stores = SystemsFeed(self.sms, stale_after_s=60.0)
        self.assertIsNotNone(stores.stores_status(), "the SMS display's own relay")
        self.assertEqual((7806.0, 2), (stores.stores_status().total_weight, stores.stores_status().armed_count))
        self.assertEqual(("MK-82", 227, 4, "ARMED", "WEAPON"), stores.stores_stations()[0])
        mfd_stores = SystemsFeed(self.mfd, stale_after_s=60.0)
        mfd_stores.stores_message = m.MfdSmsStores
        self.assertEqual(stores.stores_stations(), mfd_stores.stores_stations(), "the MFD's copy (v1.27, 13/16)")
        eicas_status = self.transmitted(framed, m.DspEicasStatus, 100, FRAMES)
        self.assertEqual(TerminalState.NORMAL, eicas_status[-1][1].state)
        # The targeting radar, commanded from the radar display: its status and tracks reach the MFD's targeting page,
        # the fusion's tracks reach the EICAS and the TSD, and the TSD hears the FMS's energy metrics and position.
        tgt_status = self.radar_display.fresh(m.BcastRdrTgtStatus, stale_after_s=60.0)
        self.assertIsNotNone(tgt_status)
        self.assertEqual((TerminalState.NORMAL, TargetingMode.TARGET_SEARCH, 3, False),
                         (tgt_status.payload.state, tgt_status.payload.mode, tgt_status.payload.last_cmd_seq,
                          tgt_status.payload.cmd_rejected))
        self.assertGreaterEqual(tgt_status.payload.track_count, 1)
        targeting = mfd_feed.targeting_data()
        self.assertEqual("TARGET_SEARCH", targeting["mode_name"])
        self.assertGreaterEqual(len(targeting["targets"]), 1, "no tracks block at the MFD")
        for target in targeting["targets"]:
            self.assertLessEqual(math.hypot(target["position"][0], target["position"][1]), targeting["range_nm"] + 1e-6)
            self.assertIn(target["classification"], ("FIXED_WING", "ROTARY_WING", None))
        self.assertIn("TGT NORMAL TARGET_SEARCH", mfd_feed.targeting_status_text())
        # The AEWC radar, commanded from the radar display too: every aircraft within 400 km, its sectors, at the MFD.
        aewc_status = self.radar_display.fresh(m.BcastRdrAewcStatus, stale_after_s=60.0)
        self.assertIsNotNone(aewc_status)
        self.assertEqual((TerminalState.NORMAL, AewcMode.AEWC_SEARCH, 4, False),
                         (aewc_status.payload.state, aewc_status.payload.mode, aewc_status.payload.last_cmd_seq,
                          aewc_status.payload.cmd_rejected))
        self.assertGreaterEqual(aewc_status.payload.track_count, 7, "the plant's seven far aircraft at least")
        aewc = mfd_feed.aewc_data()
        self.assertEqual("SEARCH", aewc["mode_name"])
        self.assertGreaterEqual(len(aewc["targets"]), 7, "no AEWC block at the MFD")
        self.assertEqual(6, len(aewc["sectors"]))
        self.assertTrue(all(math.hypot(tr["position"][0], tr["position"][1]) <= aewc["range_nm"] + 1e-6
                            for tr in aewc["targets"]))
        self.assertIn(aewc["priority_sector"], range(1, 7))
        self.assertIn("AEWC NORMAL AEWC_SEARCH", mfd_feed.aewc_status_text())
        # The SAR, commanded from the radar display too: its first picture of the plant's ground reaches the MFD.
        sar_status = self.radar_display.fresh(m.BcastRdrSarStatus, stale_after_s=60.0)
        self.assertIsNotNone(sar_status)
        self.assertEqual((TerminalState.NORMAL, SarMode.STRIPMAP, 5, False, True, True),
                         (sar_status.payload.state, sar_status.payload.mode, sar_status.payload.last_cmd_seq,
                          sar_status.payload.cmd_rejected, sar_status.payload.scene_valid, sar_status.payload.nav_valid))
        self.assertGreaterEqual(sar_status.payload.image_seq, 1, "an image by frame 400")
        sar = mfd_feed.sar_data()
        self.assertEqual("STRIPMAP", sar["mode_name"])
        self.assertEqual(13 + 4096, len(sar["image_data"]), "a 64 x 64 PGM at the MFD")
        self.assertEqual((1.0, 16.0, 4), (sar["resolution"], sar["pixel_size_m"], len(sar["corner_points"])))
        self.assertIn("SAR NORMAL STRIPMAP  image", mfd_feed.sar_status_text())
        self.assertIsNone(self.tsd.fresh(m.BcastRdrSarStatus, stale_after_s=60.0), "not among the TSD's receives")
        tsd = SystemsFeed(self.tsd, stale_after_s=60.0)
        fused = tsd.fusion.get_fused_tracks()
        self.assertGreaterEqual(len(fused), 1, "no fused tracks block at the TSD")
        threats = [track.to_tsd_dict() for track in fused]
        self.assertTrue(all(0.0 <= t["bearing"] < 360.0 and 0.0 < t["range_nm"] <= 400.0 / 1.852 + 1.0 for t in threats), threats)
        self.assertTrue(any(t["sources"] == ["targeting_radar", "aewc_radar"] for t in threats), "near aircraft, seen by both")
        self.assertTrue(any(t["sources"] == ["aewc_radar"] for t in threats), "far aircraft, seen by the AEWC alone")
        self.assertEqual(tsd.fused_summary()[1], len([t for t in threats if t["hostile"]]))
        tactical = tsd.fms_control.get_tactical_status()
        self.assertIn("energy_metrics", tactical, "TSD_FMS_ENERGY reached the TSD by relay")
        self.assertEqual({"countermeasures", "targeting", "weapons", "stealth_mode"}, set(tactical["tactical_systems"]))
        self.assertIn("latitude", tsd.fms.get_flight_data()["navigation"])
        self.assertIsNone(self.tsd.fresh(m.BcastRdrWxScan, stale_after_s=60.0), "not among its receives: ignored")
        self.assertEqual([], tsd.mission.get_nav_data()["route"])
        self.assertEqual(0, tsd.mission.get_nav_data()["waypoints_remaining"], "the mission computer's empty plan")
        self.assertIsNotNone(self.tsd.latest_block(b.BcastDefRwrContacts)[0], "the contacts block at the TSD")
        for contact in tsd.defensive.get_rwr_contacts():
            self.assertIn(contact["band"], ("?", "L", "S", "C", "X", "Ku", "K", "Ka"))
            self.assertTrue(contact["contact_id"].startswith(("FUS-", "ESM-")), contact)
            self.assertTrue(contact["hostile"], "every fused threat and every intercept is hostile")
        self.assertEqual({}, tsd.defensive.get_data(), "the TSD reads the contacts only")
        tsd_status = self.transmitted(framed, m.DspTsdStatus, 100, FRAMES)
        self.assertEqual(TerminalState.NORMAL, tsd_status[-1][1].state)
        # The SMS: the FMS status by broadcast and nothing else; its master arm is the weapons state the FMS reports.
        self.assertIsNotNone(self.sms.fresh(m.BcastFmsStatus, stale_after_s=60.0), "BCAST_FMS_STATUS reached the SMS")
        self.assertIsNone(self.sms.fresh(m.BcastFmsFlightData, stale_after_s=60.0), "not among its receives: ignored")
        self.assertEqual(0, self.sms.blocks_completed)
        sms = SystemsFeed(self.sms, stale_after_s=60.0)
        tactical = sms.fms_control.get_tactical_status()
        self.assertEqual(("NORMAL", "SAFE", "STANDBY", "OFF"),
                         (tactical["mode"], tactical["tactical_systems"]["weapons"],
                          tactical["tactical_systems"]["countermeasures"], tactical["tactical_systems"]["stealth_mode"]))
        self.assertEqual("FMS NORMAL: weapons SAFE, countermeasures STANDBY, stealth OFF", sms.flight.tactical_text())
        sms_status = self.transmitted(framed, m.DspSmsStatus, 100, FRAMES)
        self.assertEqual(TerminalState.NORMAL, sms_status[-1][1].state)
        self.assertIn("overruns=0", output)
        self.assertGreaterEqual(self.radar_display.syncs, FRAMES - 2)


if __name__ == "__main__":
    unittest.main()
