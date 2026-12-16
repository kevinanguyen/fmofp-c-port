"""The display feeds: bus words into what the Python displays draw. No Qt, no FMOFP imports."""

import re
import math
import unittest

from pathlib import Path

from fmofp_bus.avionics import LRU_IDS
from fmofp_bus.briefing import pack
from fmofp_bus.icd import blocks as b
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import (AewcMode, Affiliation, ChangeType, ClearanceLevel, CountermeasuresState,
                                 DatalinkMode, EcmMitigation, FmsFlightMode, GcasStatus, IffIdentity, JamType,
                                 LinkState, LockStatus, MissionPhase, PathReason, PrecipType, RadioMode, SarMode,
                                 SatcomState, ShearSeverity, Ssm, TargetClass, TargetKind, TargetStatus,
                                 TargetingMode, TargetingState, TerminalState, TfrMode, Threat, TurbulenceCategory,
                                 UnitKind, UnitStatus, WaypointType, Weapon, WeaponsState, WeatherMode)
from fmofp_bus.avionics import key_fields, key_text
from fmofp_bus.icd.enums import (AvionicsCommand, BitStatus, EcmMode, HydraulicSystem, LruHealth, PressureStatus,
                                 RwrBand, RwrSource, SensorHealth, ThermalStatus, ThreatType)
from fmofp_display.flight_feed import FlightDataFeed
from fmofp_display.terminal import STALE_AFTER_S
from fmofp_display.radar_feed import (BROADCAST_SOURCES, SYMBOL_CLASS, RadarFeed, aewc_item, cell_velocity_nm_s,
                                      mark_change_regions, polar_to_nm, sar_corners_nm, sar_pgm, targeting_item, weather_items)
from fmofp_display.systems_feed import (LIMITS, FusedTrackView, SystemsFeed, TerrainClearance, WeatherSeverity,
                                        name_of)


class FakeTerminal:
    """What the feeds ask a DisplayTerminal: fresh(cls), latest(cls), latest_block(cls)."""

    def __init__(self):
        self.messages = {}  # cls -> (message, age)
        self.blocks = {}    # cls -> (payload, version, age)

    def put(self, message, age=0.1):
        self.messages[type(message)] = (message, age)

    def put_block(self, cls, payload, version, age=0.1):
        self.blocks[cls] = (payload, version, age)

    def latest(self, cls):
        return self.messages.get(cls, (None, None))

    def fresh(self, cls, stale_after_s=2.0):
        message, age = self.latest(cls)
        return message if age is not None and age <= stale_after_s else None

    def latest_block(self, cls):
        return self.blocks.get(cls, (None, 0, None))


class FakeCoordinator:
    def __init__(self):
        self.stores = {}
        self.calls = []

    def store_data(self, data_type, items, request_id):
        self.stores[data_type] = list(items)
        self.calls.append(("store", data_type, len(items), request_id))
        return len(items)

    def reset_data(self, data_type=None):
        self.stores[data_type] = []
        self.calls.append(("reset", data_type))


def sample_products(scan_id=3):
    p = b.RdrWxProducts(scan_id=scan_id, mode=WeatherMode.SURVEILLANCE, max_reflectivity=55.0)
    p.vil = [b.RdrWxProductsVil(azimuth=90.0, range=18.52, value=12.0, intensity=0.4, layer_count=4, show_values=True),
             b.RdrWxProductsVil(azimuth=0.0, range=37.04, value=30.0, intensity=0.9, layer_count=9, show_values=True)]
    p.precip = [b.RdrWxProductsPrecip(azimuth=180.0, range=9.26, rate=60.0, intensity=1.0, type=PrecipType.HAIL,
                                      show_values=True)]
    p.cells = [b.RdrWxProductsCells(cell_id=7, azimuth=45.0, range=74.08, reflectivity=52.0, size=4.0, intensity=0.6,
                                    azimuth_rate=0.0, range_rate=0.001852, altitude=18000.0, vertical_development=100.0)]
    p.windshear = [b.RdrWxProductsWindshear(azimuth=270.0, range=1.852, shear=15.0, severity=ShearSeverity.LOW,
                                            microburst=True, divergence=0.1, altitude=900.0)]
    p.turbulence = [b.RdrWxProductsTurbulence(azimuth=0.0, range=1.852, intensity=0.5, spectrum_width=2.0,
                                              category=TurbulenceCategory.MODERATE, altitude=1200.0)]
    return p


def status(state, mode):
    return m.BcastRdrWxStatus(payload=m.RdrWxStatus(state=state, mode=mode))


def sample_elevation(samples=100, range_m=10000.0, mode=TfrMode.TERRAIN_FOLLOWING):
    e = b.RdrTfrElevation(profile_seq=5, mode=mode, level=ClearanceLevel.CAUTION, range_m=range_m, altitude=4000.0,
                          set_clearance=984.0, min_clearance=600.0)
    e.profile = [b.RdrTfrElevationProfile(elevation=1000.0 + 500.0 * math.sin(i / 10.0), level=ClearanceLevel.CLEAR)
                 for i in range(samples)]
    e.commands = [b.RdrTfrElevationCommands(distance=0.0, altitude=1219.0, reason=PathReason.TERRAIN_AVOIDANCE)]
    return e


def sample_tracks(mode=TargetingMode.TARGET_SEARCH):
    """An RDR_TGT_TRACKS block: a fighter 10 nm east, 1000 m up, and a locked friendly helicopter 20 nm south."""
    t = b.RdrTgtTracks(update_seq=7, mode=mode, lock_status=LockStatus.LOCKED, locked_track_id=2, lock_quality=0.8)
    t.track = [b.RdrTgtTracksTrack(track_id=1, x=18520.0, y=0.0, z=1000.0, velocity_east=0.0, velocity_north=250.0,
                                   classification=TargetClass.FIGHTER, identity=IffIdentity.UNKNOWN,
                                   threat=Threat.HOSTILE, confidence=0.7, stealth_probability=0.05),
               b.RdrTgtTracksTrack(track_id=2, x=0.0, y=-37040.0, z=-500.0, velocity_east=-100.0, velocity_north=0.0,
                                   classification=TargetClass.HELICOPTER, identity=IffIdentity.FRIENDLY,
                                   threat=Threat.FRIENDLY, locked=True, confidence=0.5)]
    return t


def sample_fused(epoch=3):
    """An RDR_FUSED_TRACKS block: a hostile fighter 10 nm east and 10 nm north, an unknown 5 nm south."""
    f = b.RdrFusedTracks(epoch=epoch, hostile_count=1, targeting_present=True)
    f.track = [b.RdrFusedTracksTrack(track_id=1, x=18520.0, y=18520.0, z=0.0, velocity_north=250.0,
                                     classification=TargetClass.FIGHTER, identity=IffIdentity.UNKNOWN,
                                     threat=Threat.HOSTILE, from_targeting=True, confidence=0.8),
               b.RdrFusedTracksTrack(track_id=2, x=0.0, y=-9260.0, z=0.0, classification=TargetClass.UNKNOWN,
                                     identity=IffIdentity.UNKNOWN, threat=Threat.UNKNOWN, from_targeting=True,
                                     confidence=0.8)]
    return f


def sample_aewc(mode=AewcMode.AEWC_SEARCH):
    """An RDR_AEWC_TRACKS block: a conventional fighter 100 nm north-east (no echo at that range in the Python's
    arithmetic) and a stealth aircraft 10 nm east, and six sectors with the first busy and the fourth jammed."""
    t = b.RdrAewcTracks(update_seq=3, mode=mode, scan_azimuth_start=-30.0, scan_azimuth_end=60.0)
    t.track = [b.RdrAewcTracksTrack(track_id=1, x=130968.0, y=130968.0, z=9000.0, velocity_north=-450.0,
                                    classification=TargetClass.FIGHTER, identity=IffIdentity.UNKNOWN,
                                    threat=Threat.UNKNOWN, detected=True, sector=1, confidence=0.0, snr=0.0),
               b.RdrAewcTracksTrack(track_id=2, x=18520.0, y=0.0, z=0.0, velocity_north=250.0,
                                    classification=TargetClass.STEALTH, identity=IffIdentity.UNKNOWN,
                                    threat=Threat.HOSTILE, stealth=True, detected=False, sector=0, confidence=0.3,
                                    snr=9.0)]
    t.sector = [b.RdrAewcTracksSector(azimuth_start=60.0 * i, active_tracks=1 if i == 0 else 0, jammed=(i == 3),
                                      scan_progress=0.3, dwell_fraction=0.25 if i == 0 else 0.15,
                                      priority_score=12.0 if i == 0 else 5.0,
                                      jam_type=JamType.DECEPTIVE if i == 3 else JamType.NONE,
                                      mitigation=EcmMitigation.FREQ_AGILITY if i == 3 else EcmMitigation.NONE,
                                      severity=0.2 if i == 3 else 0.0) for i in range(6)]
    return t


def sample_sar_image(mode=SarMode.STRIPMAP, heading=0.0, image_seq=4):
    """An RDR_SAR_IMAGE block: the strip 2.5 km east of a northbound aircraft at 0 N 0 E, pixels a gradient
    (column c of row r is (r * 64 + c) % 256), and one significant change region."""
    img = b.RdrSarImage(image_seq=image_seq, mode=mode, changes=1, resolution=1.0, pixel_size=16.0,
                        centre_latitude=0.0, centre_longitude=2512.0 / 111195.0, heading=heading, centre_along=0.0,
                        centre_cross=2512.0)
    img.pixel = [b.RdrSarImagePixel(even=(2 * k) % 256, odd=(2 * k + 1) % 256) for k in range(2048)]
    img.change = [b.RdrSarImageChange(row=10, col=20, area=57, change=ChangeType.ADDITION, significant=True,
                                      confidence=0.95, log_ratio=3.375)]
    return img


def sample_plan(phase=MissionPhase.INGRESS, active_index=0):
    """An MSN_PLAN block: the demo's first two waypoints, an engaged bridge, an enemy SAM site and a friendly tanker."""
    plan = b.MsnPlan(plan_seq=3, phase=phase, active_index=active_index, distance_to_next=4.3, bearing_to_next=359.0)
    plan.waypoint = [
        b.MsnPlanWaypoint(id=1, type=WaypointType.IP, fly_over=True, passed=False, name_0=0x4950, latitude=0.0719,
                          longitude=0.0, altitude=10000.0, ete=1.2),
        b.MsnPlanWaypoint(id=2, type=WaypointType.NAV, fly_over=True, passed=False, name_0=0x5455, name_1=0x524E,
                          latitude=0.1438, longitude=0.0, altitude=10000.0, ete=2.4)]
    plan.target = [
        b.MsnPlanTarget(id=1, kind=TargetKind.BRIDGE, status=TargetStatus.ENGAGED, priority=1, weapon=Weapon.JDAM,
                        track_quality=0.5, latitude=0.045, longitude=0.0, altitude=0.0)]
    plan.unit = [
        b.MsnPlanUnit(id=1, kind=UnitKind.SAM_SITE, affiliation=Affiliation.ENEMY, status=UnitStatus.OPERATIONAL,
                      threat_level=4, latitude=0.13, longitude=0.012, altitude=0.0),
        b.MsnPlanUnit(id=2, kind=UnitKind.TANKER, affiliation=Affiliation.FRIENDLY, status=UnitStatus.OPERATIONAL,
                      threat_level=0, latitude=0.25, longitude=-0.05, altitude=25000.0)]
    return plan


def sample_mission_status(phase=MissionPhase.INGRESS, active_index=0):
    return m.BcastMsnStatus(payload=m.MsnStatus(
        state=TerminalState.NORMAL, phase=phase, route_active=True, position_valid=True, waypoint_count=2,
        active_index=active_index, target_count=1, friendly_units=1, enemy_units=1, distance_to_next=4.3,
        bearing_to_next=359.0))


def sample_link(connected=True):
    return m.MfdComLinkStatus(payload=m.ComLinkStatus(
        frequency=243.0, radio_mode=RadioMode.USB, radio_active=True, volume=50, squelch=3, radio_signal=42.0,
        satcom_state=SatcomState.CONNECTED if connected else SatcomState.ACQUIRING, satellite_id=7 if connected else 0,
        datalink_state=LinkState.ACTIVE if connected else LinkState.INACTIVE, datalink_mode=DatalinkMode.LOS, channel=1,
        satcom_signal=65.0 if connected else 0.0, data_rate=120.0 if connected else 0.0,
        latency=350.0 if connected else 0.0, packets_sent=5, packets_received=9, error_rate=0.3))


def sample_def_status(chaff=8, flares=0, ecm=EcmMode.ACTIVE, contacts=2, high=1):
    """An EICAS_DEF_STATUS: chaff low, flares gone, the jammer on, two contacts of which one is priority 1."""
    return m.EicasDefStatus(payload=m.DefStatus(state=TerminalState.NORMAL, chaff_remaining=chaff, flares_remaining=flares,
                                                ecm_mode=ecm, jamming_active=ecm == EcmMode.ACTIVE,
                                                contact_count=contacts, high_priority_count=high, auto_salvos=1,
                                                flares_released=2, esm_valid=True, healthy=True))


def sample_rwr_contacts(update=4):
    """A DEF_RWR_CONTACTS block: an injected SA-10 at 030/25 nm, a hostile fighter track, a Ku-band intercept."""
    c = b.DefRwrContacts(update=update, high_priority_count=1)
    c.contact = [b.DefRwrContactsContact(bearing=30.0, range=25.0, band=RwrBand.X, threat_type=ThreatType.SAM, priority=1,
                                         hostile=True, source=RwrSource.SCENARIO, id=7),
                 b.DefRwrContactsContact(bearing=45.0, range=14.1, band=RwrBand.X, threat_type=ThreatType.AIR, priority=2,
                                         hostile=True, source=RwrSource.FUSION, id=3),
                 b.DefRwrContactsContact(bearing=200.25, range=42.0, band=RwrBand.KU, threat_type=ThreatType.UNK,
                                         priority=3, hostile=True, source=RwrSource.ESM, id=200)]
    return c


def sample_sns_status(health=SensorHealth.NOMINAL, contacts=14, lidar=True):
    """An EICAS_SNS_STATUS: every sensor on (or the LIDAR off), fourteen fused sensor contacts."""
    return m.EicasSnsStatus(payload=m.SnsStatus(state=TerminalState.NORMAL, health=health, main_radar_active=True,
                                                tfr_radar_active=True, lidar_active=lidar, flir_active=True,
                                                maws_active=True, esm_active=True, contact_count=contacts,
                                                sequence=250, scan_valid=True, esm_valid=True, healthy=True))


def sample_pwr_status(generator_kw=231.4, online=True, main_bus_v=115.3, aux_bus_v=27.4, main_charge=99.42,
                      emergency=False):
    """An EICAS_PWR_STATUS: the generator at 231 kW against 205 kW of load, the buses nominal, the main battery
    just under full, the coolant warming."""
    return m.EicasPwrStatus(payload=m.PwrStatus(
        state=TerminalState.NORMAL, electrical_valid=True, generator_online=online, emergency_mode_active=emergency,
        hvac_powered=True, dissipation_active=True, hvac_at_setpoint=True, healthy=True,
        thermal_status=ThermalStatus.OK, main_battery_charge=main_charge, emergency_battery_charge=100.0,
        apu_battery_charge=100.0, generator_output=generator_kw, total_power_consumption=205.0,
        power_balance=generator_kw - 205.0, main_bus_voltage=main_bus_v, aux_bus_voltage=aux_bus_v,
        generator_frequency=400.2, power_factor=0.97, coolant_temp=20.3, cabin_temp=22.0, fan_pct=10.0,
        heat_load=1230.0))


def sample_hyd_status(primary=2900.0, backup=2950.0, active=HydraulicSystem.PRIMARY, status=PressureStatus.OK,
                      utility=3000.0):
    """An EICAS_HYD_STATUS: both systems near nominal, the primary active."""
    return m.EicasHydStatus(payload=m.HydStatus(state=TerminalState.NORMAL, active_system=active, pressures_valid=True,
                                                pressure_status=status, healthy=True, primary_psi=primary,
                                                backup_psi=backup, utility_psi=utility))


def sample_ecs_status(temperature=22.4, pressure=101.0, air_quality=97.5, oxygen=21.3, bottle=1850.0):
    """An EICAS_ECS_STATUS: a cabin in limits, the oxygen generator three passes in."""
    return m.EicasEcsStatus(payload=m.EcsStatus(state=TerminalState.NORMAL, sensors_valid=True, healthy=True,
                                                temperature=temperature, pressure=pressure, air_quality=air_quality,
                                                climate_temperature=temperature, humidity=50.0, oxygen_level=oxygen,
                                                oxygen_rate=1.0, passes=3, oxygen_psi=bottle))


def sample_avn_status(nav=BitStatus.PASS, overall=LruHealth.NOMINAL, faults=0, forced=0, post_complete=True,
                      bus_health_valid=True):
    """An EICAS_AVN_STATUS: the power-on self test done (POST-NAV's components as given), eleven LRUs."""
    post = BitStatus.PASS if post_complete else BitStatus.PENDING
    nav = nav if post_complete else BitStatus.PENDING
    return m.EicasAvnStatus(payload=m.AvnStatus(
        state=TerminalState.NORMAL, healthy=True, bus_health_valid=bus_health_valid, post_complete=post_complete,
        overall_health=overall, lru_count=11, fault_count=faults, forced_count=forced,
        post_fcc_cpu=post, post_fcc_memory=post, post_fcc_databus=post,
        post_nav_cpu=post, post_nav_sensors=nav, post_nav_gps_receiver=post,
        ibit_runs=1, ibit_pass=14, ibit_fail=1, ibit_abort=0))


class WeatherItemsTest(unittest.TestCase):
    def test_positions_are_east_and_north_in_nautical_miles(self):
        self.assertAlmostEqual(10.0, polar_to_nm(90.0, 18.52)[0])
        self.assertAlmostEqual(0.0, polar_to_nm(90.0, 18.52)[1])
        self.assertAlmostEqual(20.0, polar_to_nm(0.0, 37.04)[1])
        self.assertAlmostEqual(-5.0, polar_to_nm(180.0, 9.26)[1])
        vx, vy = cell_velocity_nm_s(90.0, 18.52, 0.0, 0.001852)
        self.assertAlmostEqual(0.001, vx, msg="a radial rate at azimuth 90 is eastward")
        self.assertAlmostEqual(0.0, vy)
        vx, vy = cell_velocity_nm_s(0.0, 18.52, 1.0, 0.0)
        self.assertAlmostEqual(10.0 * math.radians(1.0), vx, msg="an azimuth rate at azimuth 0 is eastward")

    def test_items_have_the_shapes_the_bridge_stored(self):
        items = weather_items(sample_products(), "wx3v1", 1000.0)
        vil = items["vil"]
        self.assertEqual(2, len(vil))
        self.assertAlmostEqual(10.0, vil[0]["position"][0])
        self.assertEqual({"position", "value", "layer_count", "intensity", "show_values", "id", "timestamp"}, set(vil[0]))
        self.assertEqual(("wx3v1_vil_0", "wx3v1_vil_1"), (vil[0]["id"], vil[1]["id"]))
        precip = items["precipitation"][0]
        self.assertEqual(("hail", "hail", 60.0, 1.0), (precip["type"], precip["precip_type"], precip["rate"],
                                                         precip["intensity"]))
        cell = items["cells"][0]
        self.assertEqual(7, cell["cell_id"])
        self.assertEqual(cell["position"], (cell["x"], cell["y"]))
        self.assertAlmostEqual(40.0 * math.sin(math.radians(45.0)), cell["x"])
        self.assertEqual((52.0, 4.0, 0.6, 18000.0, 100.0), (cell["reflectivity"], cell["size"], cell["intensity"],
                                                             cell["altitude"], cell["vertical_development"]))
        shear = items["windshear"][0]
        self.assertEqual(("LOW", True, 15.0, 900.0, 0), (shear["severity"], shear["is_microburst"], shear["shear_knots"],
                                                         shear["altitude_ft"], shear["event_id"]))
        self.assertAlmostEqual(0.5, shear["intensity"])
        turb = items["turbulence"][0]
        self.assertEqual(("MODERATE", 0.5, 1200.0, 0), (turb["category"], turb["intensity"], turb["altitude_ft"],
                                                         turb["cell_id"]))
        ids = [item["id"] for store in items.values() for item in store]
        self.assertEqual(len(ids), len(set(ids)))


class RadarFeedTest(unittest.TestCase):
    def setUp(self):
        self.terminal = FakeTerminal()
        self.coordinator = FakeCoordinator()
        self.feed = RadarFeed(self.terminal, self.coordinator, clock=lambda: 1000.0)

    def test_mode_and_range_follow_the_radar(self):
        self.feed.update()
        self.assertEqual("STANDBY", self.feed.weather_draw_mode)
        self.assertEqual(40.0, self.feed.weather_range_nm)
        self.terminal.put(status(TerminalState.NORMAL, WeatherMode.SURVEILLANCE))
        self.terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=1, range_km=100.0)))
        self.feed.update()
        self.assertEqual("SURVEILLANCE", self.feed.weather_draw_mode)
        self.assertAlmostEqual(100.0 / 1.852, self.feed.weather_range_nm)
        self.terminal.put(status(TerminalState.NORMAL, WeatherMode.PRECIPITATION))
        self.feed.update()
        self.assertEqual("MAPPING", self.feed.weather_draw_mode, "the display has no precipitation picture of its own")
        self.terminal.put(status(TerminalState.STANDBY, WeatherMode.NONE))
        self.feed.update()
        self.assertEqual("STANDBY", self.feed.weather_draw_mode)
        self.terminal.put(status(TerminalState.NORMAL, WeatherMode.TURBULENCE), age=3.0)
        self.feed.update()
        self.assertEqual("STANDBY", self.feed.weather_draw_mode, "a stale status is no status")

    def test_each_new_block_is_stored_once_and_stale_data_is_cleared(self):
        self.terminal.put_block(b.BcastRdrWxProducts, sample_products(), 1)
        self.feed.update()
        self.assertEqual(["vil", "precipitation", "cells", "windshear", "turbulence"],
                         [c[1] for c in self.coordinator.calls])
        self.assertTrue(all(c[0] == "store" for c in self.coordinator.calls))
        self.assertEqual("wx3v1", self.coordinator.calls[0][3])
        self.feed.update()
        self.assertEqual(5, len(self.coordinator.calls), "the same version is not stored again")
        empty = b.RdrWxProducts(scan_id=4, mode=WeatherMode.NONE)
        self.terminal.put_block(b.BcastRdrWxProducts, empty, 2)
        self.feed.update()
        self.assertEqual([("reset", s) for s in ("vil", "precipitation", "cells", "windshear", "turbulence")],
                         self.coordinator.calls[5:])
        self.assertTrue(self.feed.stores_cleared)
        self.terminal.put_block(b.BcastRdrWxProducts, sample_products(scan_id=5), 3)
        self.feed.update()
        self.assertEqual(("store", "vil", 2, "wx5v3"), self.coordinator.calls[10])
        self.terminal.put_block(b.BcastRdrWxProducts, sample_products(scan_id=5), 3, age=5.0)
        self.feed.update()
        self.assertEqual(("reset", "vil"), self.coordinator.calls[15], "a block older than the stale limit is cleared")
        self.assertEqual(3, self.feed.blocks_applied)

    def test_terrain_display_data(self):
        data = self.feed.tfr_data()
        self.assertEqual(("STANDBY", [], None, "UNKNOWN"), (data["mode_name"], data["tfr_data"],
                                                            data["terrain_clearance"], data["system_health"]))
        self.terminal.put(m.BcastRdrTfrStatus(payload=m.RdrTfrStatus(state=TerminalState.NORMAL,
                                                                    mode=TfrMode.TERRAIN_FOLLOWING)))
        self.terminal.put(m.BcastRdrTfrGuidance(payload=m.RdrTfrGuidance(
            clearance_ssm=Ssm.NORMAL, level=ClearanceLevel.CAUTION, mode=TfrMode.TERRAIN_FOLLOWING, pull_up=False,
            commands_valid=True, min_clearance=600.0, commanded_altitude=4000.0, set_clearance=984.0)))
        self.terminal.put_block(b.BcastRdrTfrElevation, sample_elevation(), 2)
        data = self.feed.tfr_data()
        self.assertEqual("TRACK", data["mode_name"], "terrain following is drawn as the tracked profile")
        self.assertEqual("NORMAL", data["system_health"])
        self.assertAlmostEqual(600.0 * 0.3048, data["terrain_clearance"])
        self.assertAlmostEqual(4000.0 * 0.3048, data["clearance_altitude"])
        self.assertAlmostEqual(4000.0 * 0.3048, data["current_altitude"])
        self.assertEqual(("CAUTION", False), (data["level"], data["pull_up"]))
        points = data["tfr_data"]
        self.assertEqual(100, len(points))
        self.assertEqual(0.0, points[0]["distance"])
        self.assertAlmostEqual(10000.0 / 99.0, points[1]["distance"])
        self.assertEqual(10000.0, points[-1]["distance"])
        self.assertAlmostEqual(1000.0 + 500.0 * math.sin(0.1), points[1]["elevation"])
        self.terminal.put(m.BcastRdrTfrGuidance(payload=m.RdrTfrGuidance(clearance_ssm=Ssm.NO_COMPUTED_DATA)))
        self.terminal.put(m.BcastRdrTfrStatus(payload=m.RdrTfrStatus(state=TerminalState.STANDBY, mode=TfrMode.NONE)))
        data = self.feed.tfr_data()
        self.assertEqual(("STANDBY", None, None), (data["mode_name"], data["terrain_clearance"],
                                                   data["clearance_altitude"]))
        self.assertEqual(100, len(data["tfr_data"]), "the last profile stays until it goes stale")
        self.assertIn("TFR STANDBY NONE", self.feed.tfr_status_text())


class FlightDataFeedTest(unittest.TestCase):
    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = FlightDataFeed(self.terminal)

    def flight_data(self, **overrides):
        p = m.FmsFlightData(roll_ssm=Ssm.NORMAL, pitch_ssm=Ssm.NORMAL, heading_ssm=Ssm.NORMAL, airspeed_ssm=Ssm.NORMAL,
                            altitude_ssm=Ssm.NORMAL, vertical_speed_ssm=Ssm.NORMAL, g_ssm=Ssm.NORMAL, aoa_ssm=Ssm.NORMAL,
                            mach_ssm=Ssm.NORMAL, energy_ssm=Ssm.NORMAL, flight_mode=FmsFlightMode.COMBAT, roll=-12.0,
                            pitch=3.5, heading=275.0, airspeed=420.0, altitude=12345.0, vertical_speed=800.0,
                            mach=0.71, g_force=1.3, angle_of_attack=4.0, energy_state=61.0)
        for key, value in overrides.items():
            setattr(p, key, value)
        return m.BcastFmsFlightData(payload=p)

    def test_the_dictionary_the_pfd_reads(self):
        self.assertEqual({}, self.feed.get_flight_data(), "nothing yet: every tape is invalid")
        self.terminal.put(self.flight_data())
        data = self.feed.get_flight_data()
        self.assertEqual({"attitude", "velocity", "navigation", "tactical", "status"}, set(data))
        self.assertEqual({"roll": -12.0, "pitch": 3.5}, data["attitude"])
        self.assertEqual({"airspeed": 420.0, "vertical_speed": 800.0, "mach": 0.71}, data["velocity"])
        self.assertEqual({"heading": 275.0, "altitude": 12345.0}, data["navigation"])
        self.assertEqual({"g_force": 1.3, "aoa": 4.0, "energy_state": 61.0}, data["tactical"])
        self.assertEqual({"mode": "COMBAT"}, data["status"])

    def test_an_invalid_field_is_left_out(self):
        self.terminal.put(self.flight_data(mach_ssm=Ssm.NO_COMPUTED_DATA, roll_ssm=Ssm.FAILURE_WARNING,
                                           pitch_ssm=Ssm.NO_COMPUTED_DATA))
        data = self.feed.get_flight_data()
        self.assertNotIn("attitude", data, "no valid attitude field at all: the group is absent")
        self.assertEqual({"airspeed": 420.0, "vertical_speed": 800.0}, data["velocity"])
        self.terminal.put(self.flight_data(), age=2.5)
        self.assertEqual({}, self.feed.get_flight_data(), "stale data is no data")
        self.assertIn("(stale)", self.feed.status_text())

    def test_autopilot_targets_are_the_engaged_ones_while_fresh(self):
        """Finishing plan C4: what the PFD marks as bugs."""
        terminal = FakeTerminal()
        feed = FlightDataFeed(terminal)
        self.assertEqual({}, feed.autopilot_targets())
        status = m.FmsNavUpdateStatus(altitude=20000.0, heading=90.0, airspeed=450.0, altitude_engaged=True)
        terminal.put(m.PfdAutopilot(payload=status))
        self.assertEqual({"altitude": 20000.0}, feed.autopilot_targets())
        status.route_engaged = True
        self.assertEqual({"altitude": 20000.0, "route": True}, feed.autopilot_targets())
        terminal.put(m.PfdAutopilot(payload=status), age=9.0)
        self.assertEqual({}, feed.autopilot_targets())

    def test_tactical_status_from_the_fms_status_and_the_limited_bits(self):
        tactical = self.feed.get_tactical_status()
        self.assertEqual(("UNKNOWN", [], {"max_g_force": 9.0, "max_aoa": 25.0, "engine_power": 0.7}),
                         (tactical["mode"], tactical["envelope_warnings"], tactical["profile_limits"]))
        self.terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(state=TerminalState.NORMAL, flight_mode=FmsFlightMode.STEALTH)))
        self.terminal.put(m.BcastFmsAttitudeStatus(payload=m.FmsAttitudeStatus(bank_limited=True, yaw_rate_limited=True)))
        tactical = self.feed.get_tactical_status()
        self.assertEqual("STEALTH", tactical["mode"])
        self.assertEqual(["BANK_ANGLE", "YAW_RATE"], tactical["envelope_warnings"])
        self.assertEqual({"max_g_force": 5.0, "max_aoa": 20.0, "engine_power": 0.6}, tactical["profile_limits"])


def flight_payload(**overrides):
    p = m.FmsFlightData(roll_ssm=Ssm.NORMAL, pitch_ssm=Ssm.NORMAL, heading_ssm=Ssm.NORMAL, airspeed_ssm=Ssm.NORMAL,
                        altitude_ssm=Ssm.NORMAL, vertical_speed_ssm=Ssm.NORMAL, g_ssm=Ssm.NORMAL, aoa_ssm=Ssm.NORMAL,
                        mach_ssm=Ssm.NORMAL, energy_ssm=Ssm.NORMAL, position_ssm=Ssm.NORMAL, flight_mode=FmsFlightMode.NORMAL,
                        roll=-12.0, pitch=3.5, heading=275.0, airspeed=420.0, altitude=5000.0, vertical_speed=800.0,
                        mach=0.71, g_force=1.3, angle_of_attack=4.0, energy_state=61.0, latitude=1.5, longitude=-2.25)
    for key, value in overrides.items():
        setattr(p, key, value)
    return p


class BroadcastSourcesTest(unittest.TestCase):
    def test_every_display_hears_the_same_broadcasts_and_invalidate_restores(self):
        terminal = FakeTerminal()
        coordinator = FakeCoordinator()
        feed = RadarFeed(terminal, coordinator, clock=lambda: 1000.0)
        self.assertIs(BROADCAST_SOURCES, feed.sources)
        self.assertEqual((31, 1, 31, 7), (m.BcastRdrWxStatus.RT, m.BcastRdrWxStatus.SUBADDRESS, b.BcastRdrWxProducts.RT,
                                           b.BcastRdrWxProducts.SEGMENT_SUBADDRESS))
        terminal.put(m.BcastRdrWxStatus(payload=m.RdrWxStatus(state=TerminalState.NORMAL, mode=WeatherMode.MAPPING)))
        terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=2, range_km=50.0)))
        terminal.put_block(b.BcastRdrWxProducts, sample_products(), 4)
        feed.update()
        self.assertEqual("MAPPING", feed.weather_draw_mode)
        self.assertAlmostEqual(50.0 / 1.852, feed.weather_range_nm)
        self.assertEqual(1, feed.blocks_applied)
        feed.update()
        self.assertEqual(1, feed.blocks_applied)
        feed.invalidate()
        feed.update()
        self.assertEqual(2, feed.blocks_applied, "after invalidate() the same block is stored again")
        terminal.put(m.BcastRdrTfrStatus(payload=m.RdrTfrStatus(state=TerminalState.NORMAL, mode=TfrMode.TFR_SEARCH)))
        terminal.put_block(b.BcastRdrTfrElevation, sample_elevation(mode=TfrMode.TFR_SEARCH), 1)
        data = feed.tfr_data()
        self.assertEqual(("SEARCH", 100), (data["mode_name"], len(data["tfr_data"])))
        self.assertIn("WX NORMAL MAPPING", feed.weather_status_text())
        self.assertIn("TFR NORMAL TFR_SEARCH", feed.tfr_status_text())


class SystemsFeedTest(unittest.TestCase):
    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    @staticmethod
    def gcas(**fields):
        return m.BcastFcsGcasAlerts(payload=m.FcsGcasAlerts(**fields))

    def test_alerts_are_the_pythons_dictionaries(self):
        self.assertEqual([], self.feed.get_alerts())
        self.assertEqual("FCS: no data", self.feed.status_text())
        self.terminal.put(self.gcas(status=GcasStatus.WARNING, pullup=True, terrain=True, vertical_speed=-4500.0,
                                    altitude=1500.0, terrain_clearance=300.0, vertical_speed_ssm=Ssm.NORMAL,
                                    altitude_ssm=Ssm.NORMAL, clearance_ssm=Ssm.NORMAL))
        alerts = self.feed.get_alerts()
        self.assertEqual([("PULLUP", 1, "PULL UP  VS -4500 fpm", 1000.0), ("TERRAIN", 1, "TERRAIN  300 ft clearance", 1000.0)],
                         [(a["code"], a["severity"], a["message"], a["ts"]) for a in alerts])
        self.assertEqual("GCAS WARNING PULLUP,TERRAIN", self.feed.status_text())
        self.terminal.put(self.gcas(status=GcasStatus.CAUTION, sink_rate=True, alt_low=True, vertical_speed=-2500.0,
                                    altitude=150.0))
        self.assertEqual([("SINK RATE", 1, "SINK RATE  -2500 fpm"), ("ALT LOW", 2, "ALT LOW  150 ft")],
                         [(a["code"], a["severity"], a["message"]) for a in self.feed.get_alerts()])
        self.terminal.put(self.gcas(status=GcasStatus.ARMED))
        self.assertEqual([], self.feed.get_alerts())
        self.assertEqual("GCAS ARMED", self.feed.status_text())
        self.terminal.put(self.gcas(status=GcasStatus.WARNING, pullup=True), age=3.0)
        self.assertEqual([], self.feed.get_alerts(), "stale alerts are no alerts")
        self.assertEqual(self.feed.get_alerts(), self.feed.gcas.get_alerts(), "the stand-in the page calls")

    def test_exceedances_pair_the_bits_with_the_magnitudes(self):
        self.assertEqual([], self.feed.get_exceedances())
        self.terminal.put(m.BcastFcsPerfStatus(payload=m.FcsPerfStatus(exceed_g=True, exceed_roll=True,
                                                                  exceed_vertical_speed=True, g_ssm=Ssm.NORMAL,
                                                                  aoa_ssm=Ssm.NORMAL, g_force=-9.5, angle_of_attack=10.0)))
        rows = self.feed.get_exceedances()
        self.assertEqual(["g_force", "roll", "vertical_speed"], [r["parameter"] for r in rows])
        self.assertEqual((9.5, 9.0, 1000.0), (rows[0]["value"], rows[0]["limit"], rows[0]["ts"]))
        self.assertTrue(math.isnan(rows[1]["value"]), "no flight data yet: the roll's magnitude is unknown")
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload(roll=-72.456, vertical_speed=-6500.0)))
        rows = self.feed.get_exceedances()
        self.assertEqual((72.46, 60.0), (rows[1]["value"], rows[1]["limit"]))
        self.assertEqual((6500.0, 6000.0), (rows[2]["value"], rows[2]["limit"]))
        self.assertEqual([(bit, name) for bit, name, _ in LIMITS],
                         [("exceed_g", "g_force"), ("exceed_aoa", "angle_of_attack"), ("exceed_roll", "roll"),
                          ("exceed_pitch", "pitch"), ("exceed_vertical_speed", "vertical_speed")])
        self.assertEqual(rows, self.feed.performance.get_exceedances())
        self.assertIn("exceed g_force,roll,vertical_speed", self.feed.status_text())

    def test_pages_without_a_producer_and_the_position_from_the_fms(self):
        self.assertEqual({}, self.feed.engine.get_data(), "no engine computer yet")
        self.assertEqual({}, self.feed.comms.get_data())
        self.assertEqual({}, self.feed.mission.get_data())
        self.assertEqual({"summary": {}, "friendly": [], "enemy": [], "neutral": []}, self.feed.mission.get_oob())
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload()))
        self.assertEqual({"current_position": {"lat": 1.5, "lon": -2.25, "alt_ft": 5000.0}}, self.feed.mission.get_data())
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload(altitude_ssm=Ssm.NO_COMPUTED_DATA)))
        self.assertEqual({"lat": 1.5, "lon": -2.25}, self.feed.mission.get_data()["current_position"])
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload(position_ssm=Ssm.NO_COMPUTED_DATA)))
        self.assertEqual({}, self.feed.mission.get_data())

    def test_engine_rows_are_the_ecus_dictionary_and_the_fuel_is_the_tanks(self):
        engine = m.EngEngineStatus(engine_1_ssm=Ssm.NORMAL, engine_2_ssm=Ssm.NORMAL, thrust_1=80.0, n1_1=82.004,
                                   n2_1=82.0, egt_1=710.25, fuel_flow_1=3360.0, oil_pressure_1=61.237,
                                   oil_temperature_1=95.5, vibration_1=0.3124, compressor_efficiency_1=88.0,
                                   thrust_2=40.0, n1_2=50.0, total_fuel_flow=5040.0, egt_high_1=False)
        self.terminal.put(m.BcastEngEngineStatus(payload=engine))
        data = self.feed.engine.get_data()
        self.assertEqual({"thrust_pct": 80.0, "n1_pct": 82.0, "n2_pct": 82.0, "egt_c": 710.2, "ff_kgh": 3360.0,
                          "oil_psi": 61.24, "oil_temp_c": 95.5, "vibration": 0.312, "compressor_eff": 88.0,
                          "timestamp": 1000.0}, data, "engine 1, rounded as EngineControlUnit._snapshot did")
        self.assertIn("ENG N1 82.0% EGT 710C", self.feed.status_text())
        engine.engine_1_ssm = Ssm.NO_COMPUTED_DATA
        self.terminal.put(m.BcastEngEngineStatus(payload=engine))
        self.assertEqual({}, self.feed.engine.get_data(), "an invalid engine is no engine")
        self.terminal.put(m.BcastEngEngineStatus(payload=m.EngEngineStatus(engine_1_ssm=Ssm.NORMAL, n1_1=58.0)), age=3.0)
        self.assertEqual({}, self.feed.engine.get_data(), "stale data is no data")

        self.assertEqual({}, self.feed.fuel_data())
        self.terminal.put(m.BcastEngFuelStatus(payload=m.EngFuelStatus(main_left=1500.0, main_right=9000.0, center=900.0,
                                                                       total=11400.0, burn_rate=8400.0, transferred=1000.0,
                                                                       low_left=True, critical_center=True,
                                                                       leak_suspected=True, transfer_left=True)))
        fuel = self.feed.fuel_data()
        self.assertEqual((1500.0, 9000.0, 900.0, 11400.0, 8400.0, 1000.0),
                         (fuel["Main Left"], fuel["Main Right"], fuel["Center"], fuel["total"], fuel["burn_rate_kgh"],
                          fuel["transferred_kg"]))
        self.assertEqual((["Main Left"], ["Center"], True), (fuel["low"], fuel["critical"], fuel["leak_suspected"]))
        self.assertIn("fuel 11400 kg CRITICAL Center LEAK?", self.feed.status_text())

    def test_the_terrain_clearance_stand_in(self):
        radar = next(iter(self.feed.radar_management.radars.values()))
        self.assertIsInstance(radar, TerrainClearance)
        self.assertEqual((0.0, "UNKNOWN"), (radar.clearance_manager.min_clearance_m, radar.clearance_manager.master_level),
                         "the terrain display cannot draw a None clearance")
        self.feed.terrain = (182.88, "CAUTION")
        self.assertEqual((182.88, "CAUTION"), (radar.clearance_manager.min_clearance_m,
                                                radar.clearance_manager.master_level))
        self.feed.terrain = (None, "NONE")
        self.assertEqual((0.0, "UNKNOWN"), (radar.clearance_manager.min_clearance_m, radar.clearance_manager.master_level))

    def test_the_compass_points_are_the_fms_rose_while_the_bus_vouches_for_it(self):
        """The MFD Navigation page's letters (ICD v1.30): the rose in BCAST_FMS_FLIGHT_DATA, quantised as the bus
        carries it; nothing when the message is stale or the rose is not NORMAL."""
        self.assertEqual([], self.feed.compass_points(), "nothing heard yet")
        sent = m.BcastFmsFlightData(payload=flight_payload(rose_ssm=Ssm.NORMAL, rose_north=315.0, rose_east=45.0,
                                                           rose_south=135.0, rose_west=225.3))
        status, words = sent.encode()
        self.assertEqual(0, int(status), "encoded")
        _, heard = m.BcastFmsFlightData.decode(words)
        self.terminal.put(heard)
        quantised = round(225.3 * 65536 / 360) * 360 / 65536
        self.assertNotEqual(225.3, quantised)
        self.assertEqual([("N", 315.0), ("E", 45.0), ("S", 135.0), ("W", quantised)], self.feed.compass_points())
        self.terminal.put(heard, age=STALE_AFTER_S + 1.0)
        self.assertEqual([], self.feed.compass_points(), "stale")
        for ssm in (Ssm.NO_COMPUTED_DATA, Ssm.FAILURE_WARNING):
            self.terminal.put(m.BcastFmsFlightData(payload=flight_payload(rose_ssm=ssm, rose_north=315.0)))
            self.assertEqual([], self.feed.compass_points(), ssm.name)

    def test_the_nav_ring_range_is_the_mission_computers_scale_while_the_bus_vouches_for_it(self):
        """The MFD Navigation page's range ring (ICD v1.31): MSN_STATUS.nav_range in nm while the broadcast copy is
        fresh and the range is above 0; None (no ring) when stale or 0."""
        self.assertIsNone(self.feed.nav_ring_range(), "nothing heard yet")
        status = sample_mission_status()
        status.payload.nav_range = 40
        _, words = status.encode()
        _, heard = m.BcastMsnStatus.decode(words)
        self.terminal.put(heard)
        self.assertEqual(40, self.feed.nav_ring_range())
        self.terminal.put(heard, age=STALE_AFTER_S + 1.0)
        self.assertIsNone(self.feed.nav_ring_range(), "stale")
        status.payload.nav_range = 0
        self.terminal.put(status)
        self.assertIsNone(self.feed.nav_ring_range(), "0: no scale vouched for")


class EicasFeedTest(unittest.TestCase):
    """What eicas._poll_data() reads beyond the MFD's getters, from the same SystemsFeed."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_the_fms_getters_are_the_flight_data_feed(self):
        self.assertIsInstance(self.feed.fms, FlightDataFeed)
        self.assertIs(self.feed.fms, self.feed.fms_control)
        self.assertEqual({}, self.feed.fms.get_flight_data())
        self.assertEqual(0.7, self.feed.fms_control.get_tactical_status()["profile_limits"]["engine_power"],
                         "the EICAS compares the thrust unconditionally: NORMAL's power until the FMS says otherwise")
        self.terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(state=TerminalState.NORMAL, flight_mode=FmsFlightMode.COMBAT)))
        self.assertEqual(1.0, self.feed.fms_control.get_tactical_status()["profile_limits"]["engine_power"])

    def test_engine_readings_are_what_set_engine_readings_takes(self):
        self.assertEqual({}, self.feed.engine_readings())
        self.terminal.put(m.BcastEngEngineStatus(payload=m.EngEngineStatus(
            engine_1_ssm=Ssm.NORMAL, oil_pressure_1=61.237, oil_temperature_1=95.5, vibration_1=0.3124)))
        self.assertEqual({"oil_psi": 61.24, "oil_temp_c": 95.5, "vib": 0.312}, self.feed.engine_readings())
        self.terminal.put(m.BcastEngFuelStatus(payload=m.EngFuelStatus(main_left=9000.0, main_right=10000.0,
                                                                       center=20000.0, total=39000.0)))
        readings = self.feed.engine_readings()
        self.assertEqual((39000.0, -1000.0), (readings["total_kg"], readings["balance_kg"]),
                         "balance = Main Left - Main Right, the imbalance the EICAS alarms on")
        self.terminal.put(m.BcastEngEngineStatus(payload=m.EngEngineStatus(engine_1_ssm=Ssm.NO_COMPUTED_DATA)))
        self.assertEqual({"total_kg", "balance_kg"}, set(self.feed.engine_readings()),
                         "an invalid engine gives no oil readings")

    def test_weather_severity_from_the_scan_summary(self):
        self.assertEqual(("NONE", "NONE", False), self.feed.weather_severity())
        radar = self.feed.radar_management.radars["weather_radar"]
        self.assertIsInstance(radar, WeatherSeverity)
        self.assertEqual(([], False, "NONE"), (radar.windshear_proc.get_last_result(), radar.windshear_proc.has_microburst(),
                                               radar.turbulence_proc.max_category()))
        self.terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=4, mode=WeatherMode.WINDSHEAR,
                                                             max_shear=ShearSeverity.MODERATE, microburst=True,
                                                             max_turbulence=TurbulenceCategory.LIGHT)))
        self.assertEqual(("MODERATE", "LIGHT", True), self.feed.weather_severity())
        events = radar.windshear_proc.get_last_result()
        self.assertEqual(["MODERATE"], [e.severity for e in events])
        self.assertEqual("MODERATE", max(events, key=lambda e: e.severity_level()).severity, "what eicas.py does with the list")
        self.assertTrue(radar.windshear_proc.has_microburst())
        self.assertEqual("LIGHT", radar.turbulence_proc.max_category())
        self.terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=5, mode=WeatherMode.WINDSHEAR,
                                                             max_shear=ShearSeverity.SEVERE)), age=3.0)
        self.assertEqual(("NONE", "NONE", False), self.feed.weather_severity(), "stale data is no data")

    def test_the_alert_list_is_the_crew_alerting_terminal_s(self):
        """v1.25: the list is rebuilt from CAS_ALERTS in eicas.py's order, its numbers in the texts; a silent or not
        yet computed terminal is one caution saying so."""
        silent = [{"text": "CAS  ALERTS UNKNOWN", "severity": "CAUTION", "ts": 1000.0}]
        self.assertEqual(silent, self.feed.cas_alerts())
        self.terminal.put(m.EicasCasAlerts(payload=m.CasAlerts(state=TerminalState.INITIALIZING)))
        self.assertEqual(silent, self.feed.cas_alerts(), "nothing computed yet")
        self.terminal.put(m.EicasCasAlerts(payload=m.CasAlerts(
            state=TerminalState.NORMAL, computed=True, wx_light_turbulence=True, eng_egt_high=True, fcs_terrain=True,
            cmds_flares_low=True, fusion_hostile_tracks=True, flares_remaining=4, fused_hostile=5,
            gcas_terrain_clearance=-20.0)))
        self.assertEqual([("ENG  EGT HIGH", "WARNING"), ("FCS  TERRAIN  -20 ft clearance", "WARNING"),
                          ("CMDS  FLARES LOW (4)", "CAUTION"), ("FUSION  5 HOSTILE TRACKS", "WARNING"),
                          ("WX   LIGHT TURBULENCE", "ADVISORY")],
                         [(a["text"], a["severity"]) for a in self.feed.cas_alerts()])
        self.assertEqual({1000.0}, {a["ts"] for a in self.feed.cas_alerts()})
        self.terminal.put(m.EicasCasAlerts(payload=m.CasAlerts(computed=True, eng_egt_high=True)), age=3.0)
        self.assertEqual(silent, self.feed.cas_alerts(), "a stale list is no list")

    def test_the_sources_not_on_the_bus_yet(self):
        self.assertEqual([], self.feed.bit.self_tests, "no BITS section until the avionics terminal")
        self.assertEqual({}, self.feed.defensive.get_data())
        self.assertEqual({}, self.feed.sensors.get_data())
        self.assertEqual([], self.feed.fusion.get_threat_tracks())
        self.assertEqual({"tfr_radar", "weather_radar"}, set(self.feed.radar_management.radars))


class TargetingFeedTest(unittest.TestCase):
    """The MFD's targeting picture: RDR_TGT_STATUS and the RDR_TGT_TRACKS block as TargetingRadarDisplay draws them."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = RadarFeed(self.terminal, FakeCoordinator(), clock=lambda: 1000.0)

    def test_standby_until_the_radar_reports(self):
        data = self.feed.targeting_data()
        self.assertEqual(("STANDBY", [], 0, "NONE", 0),
                         (data["mode_name"], data["targets"], data["track_count"], data["lock_status"],
                          data["locked_track_id"]))
        self.assertAlmostEqual(100.0 / 1.852, data["range_nm"], msg="the targeting radar's 100 km")
        self.assertEqual("TGT: no data", self.feed.targeting_status_text())

    def test_targets_in_the_displays_vocabulary(self):
        self.terminal.put(m.BcastRdrTgtStatus(payload=m.RdrTgtStatus(
            state=TerminalState.NORMAL, mode=TargetingMode.TARGET_TRACK, track_count=2, lock_status=LockStatus.LOCKED,
            locked_track_id=2, lock_quality=0.8)))
        self.terminal.put_block(b.MfdRdrTgtTracks, sample_tracks(TargetingMode.TARGET_TRACK), 3)
        data = self.feed.targeting_data()
        self.assertEqual(("TARGET_TRACK", 2, "LOCKED", 2),
                         (data["mode_name"], data["track_count"], data["lock_status"], data["locked_track_id"]))
        one, two = data["targets"]
        self.assertEqual(1, one["id"])
        self.assertAlmostEqual(10.0, one["position"][0])
        self.assertAlmostEqual(0.0, one["position"][1])
        self.assertAlmostEqual(1000.0 / 1852.0, one["position"][2])
        self.assertEqual((0.0, 250.0, 0.0), one["velocity"])
        self.assertEqual(("FIXED_WING", None, "HOSTILE", False),
                         (one["classification"], one["identity"], one["threat"], one["locked"]))
        self.assertEqual(("ROTARY_WING", "FRIENDLY", True), (two["classification"], two["identity"], two["locked"]))
        self.assertAlmostEqual(-20.0, two["position"][1])
        self.assertIn("TGT NORMAL TARGET_TRACK  2 tracks  lock 2 LOCKED", self.feed.targeting_status_text())
        # Out of an operating mode the picture reads STANDBY; the last block stays until it is stale.
        self.terminal.put(m.BcastRdrTgtStatus(payload=m.RdrTgtStatus(state=TerminalState.STANDBY, mode=TargetingMode.NONE)))
        self.assertEqual("STANDBY", self.feed.targeting_data()["mode_name"])
        self.assertEqual(2, len(self.feed.targeting_data()["targets"]))
        self.terminal.put_block(b.MfdRdrTgtTracks, sample_tracks(), 4, age=3.0)
        self.assertEqual([], self.feed.targeting_data()["targets"], "stale data is no data")

    def test_the_symbol_vocabulary(self):
        for name in ("FIGHTER", "BOMBER", "HIGH_ALT", "DRONE", "STEALTH"):
            self.assertEqual("FIXED_WING", SYMBOL_CLASS[name], name)
        self.assertEqual("ROTARY_WING", SYMBOL_CLASS["HELICOPTER"])
        self.assertNotIn("MISSILE", SYMBOL_CLASS, "no missile shape: the display's '?'")
        self.assertNotIn("UNKNOWN", SYMBOL_CLASS)
        item = targeting_item(b.RdrTgtTracksTrack(track_id=9, x=-1852.0, y=1852.0, z=0.0, classification=TargetClass.MISSILE,
                                                  identity=IffIdentity.HOSTILE, threat=Threat.HOSTILE, stealth=True))
        self.assertEqual((9, (-1.0, 1.0, 0.0), None, "HOSTILE", True),
                         (item["id"], item["position"], item["classification"], item["identity"], item["stealth"]))


class AewcFeedTest(unittest.TestCase):
    """The MFD's AEWC picture: RDR_AEWC_STATUS and the RDR_AEWC_TRACKS block as AEWCRadarDisplay draws them."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = RadarFeed(self.terminal, FakeCoordinator(), clock=lambda: 1000.0)

    def test_standby_until_the_radar_reports(self):
        data = self.feed.aewc_data()
        self.assertEqual(("STANDBY", [], 0, 0, [], 0, []),
                         (data["mode_name"], data["targets"], data["track_count"], data["stealth_tracks"],
                          data["jammed_sectors"], data["priority_sector"], data["sectors"]))
        self.assertAlmostEqual(400.0 / 1.852, data["range_nm"], msg="the AEWC radar's 400 km")
        self.assertEqual("AEWC: no data", self.feed.aewc_status_text())

    def test_targets_sectors_and_the_draw_modes(self):
        self.terminal.put(m.BcastRdrAewcStatus(payload=m.RdrAewcStatus(
            state=TerminalState.NORMAL, mode=AewcMode.AEWC_SEARCH, track_count=2, stealth_tracks=1, jammed_sectors=0x08,
            priority_sector=1)))
        self.terminal.put_block(b.MfdRdrAewcTracks, sample_aewc(), 2)
        data = self.feed.aewc_data()
        self.assertEqual(("SEARCH", 2, 1, [4], 1), (data["mode_name"], data["track_count"], data["stealth_tracks"],
                                                   data["jammed_sectors"], data["priority_sector"]))
        one, two = data["targets"]
        self.assertEqual((1, "FIXED_WING", None, False, True, 1), (one["id"], one["classification"], one["identity"],
                                                                   one["is_stealth"], one["detected"], one["sector"]))
        self.assertAlmostEqual(130968.0 / 1852.0, one["position"][0])
        self.assertEqual((2, "FIXED_WING", True, False, 0, 9.0), (two["id"], two["classification"], two["is_stealth"],
                                                                  two["detected"], two["sector"], two["snr_db"]))
        self.assertAlmostEqual(10.0, two["position"][0])
        sectors = data["sectors"]
        self.assertEqual([0.0, 60.0, 120.0, 180.0, 240.0, 300.0], [s["azimuth_start"] for s in sectors])
        self.assertEqual((1, False, 0.25, 12.0, "NONE"), (sectors[0]["active_tracks"], sectors[0]["jammed"],
                                                         sectors[0]["dwell_fraction"], sectors[0]["priority_score"],
                                                         sectors[0]["jam_type"]))
        self.assertEqual((True, "DECEPTIVE", "FREQ_AGILITY", 0.2), (sectors[3]["jammed"], sectors[3]["jam_type"],
                                                                   sectors[3]["mitigation"], sectors[3]["severity"]))
        self.assertIn("AEWC NORMAL AEWC_SEARCH  2 tracks (1 stealth)  jammed 4", self.feed.aewc_status_text())
        for mode, name in ((AewcMode.AEWC_SURVEILLANCE, "SEARCH"), (AewcMode.SECTOR_SCAN, "SEARCH"),
                           (AewcMode.STEALTH_DETECTION, "SEARCH"), (AewcMode.AEWC_TRACK, "TRACK"),
                           (AewcMode.GROUND_MAPPING, "SEARCH"), (AewcMode.NONE, "STANDBY")):
            self.terminal.put(m.BcastRdrAewcStatus(payload=m.RdrAewcStatus(state=TerminalState.NORMAL, mode=mode)))
            self.assertEqual(name, self.feed.aewc_data()["mode_name"], mode.name)
        self.terminal.put_block(b.MfdRdrAewcTracks, sample_aewc(), 3, age=3.0)
        self.assertEqual(([], []), (self.feed.aewc_data()["targets"], self.feed.aewc_data()["sectors"]),
                         "stale data is no data")
        item = aewc_item(b.RdrAewcTracksTrack(track_id=7, x=-1852.0, y=1852.0, z=0.0, classification=TargetClass.UNKNOWN,
                                              identity=IffIdentity.FRIENDLY, threat=Threat.FRIENDLY))
        self.assertEqual((7, (-1.0, 1.0, 0.0), None, "FRIENDLY", False),
                         (item["id"], item["position"], item["classification"], item["identity"], item["is_stealth"]))


class TsdFeedTest(unittest.TestCase):
    """What tsd._poll_data() reads: the FMS getters' tactical systems and energy metrics, the fusion's tracks as
    to_tsd_dict() dictionaries, and the services not on the bus yet."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_the_tactical_status_grows_the_tsd_fields(self):
        tactical = self.feed.fms_control.get_tactical_status()
        self.assertNotIn("tactical_systems", tactical, "the TSD keeps its own defaults until the FMS status says")
        self.assertNotIn("energy_metrics", tactical)
        self.terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
            state=TerminalState.NORMAL, flight_mode=FmsFlightMode.COMBAT, countermeasures=CountermeasuresState.ACTIVE,
            targeting=TargetingState.ACTIVE, weapons=WeaponsState.ARMED, stealth_mode=False)))
        self.terminal.put(m.TsdFmsEnergy(payload=m.FmsEnergy(
            ssm=Ssm.NORMAL, specific_excess_power=42.5, max_sustained_turn_rate=12.3, max_instantaneous_turn_rate=20.1,
            max_climb_rate=6000.0, energy_advantage=425.0)))
        tactical = self.feed.fms_control.get_tactical_status()
        self.assertEqual({"countermeasures": "ACTIVE", "targeting": "ACTIVE", "weapons": "ARMED", "stealth_mode": "OFF"},
                         tactical["tactical_systems"])
        self.assertEqual({"specific_excess_power": 42.5, "max_sustained_turn_rate": 12.3,
                          "max_instantaneous_turn_rate": 20.1, "max_climb_rate_fpm": 6000.0, "energy_advantage": 425.0},
                         tactical["energy_metrics"])
        self.terminal.put(m.TsdFmsEnergy(payload=m.FmsEnergy(ssm=Ssm.NO_COMPUTED_DATA)))
        self.assertNotIn("energy_metrics", self.feed.fms_control.get_tactical_status())

    def test_the_position_reaches_the_navigation_group(self):
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload()))
        nav = self.feed.fms.get_flight_data()["navigation"]
        self.assertEqual((1.5, -2.25), (nav["latitude"], nav["longitude"]))
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload(position_ssm=Ssm.NO_COMPUTED_DATA)))
        self.assertNotIn("latitude", self.feed.fms.get_flight_data()["navigation"])

    def test_fused_tracks_are_the_pythons_tsd_dictionaries(self):
        self.assertEqual([], self.feed.fusion.get_fused_tracks())
        self.assertIsNone(self.feed.fused_summary())
        self.terminal.put_block(b.BcastRdrFusedTracks, sample_fused(), 5)
        tracks = self.feed.fusion.get_fused_tracks()
        self.assertEqual(2, len(tracks))
        self.assertIsInstance(tracks[0], FusedTrackView)
        d = tracks[0].to_tsd_dict()
        self.assertEqual({"bearing", "range_nm", "type", "hostile", "confidence", "sources", "track_id", "identity"},
                         set(d), "FusedTrack.to_tsd_dict()'s keys")
        self.assertAlmostEqual(45.0, d["bearing"])
        self.assertAlmostEqual(math.hypot(10.0, 10.0), d["range_nm"])
        self.assertEqual(("FIGHTER", True, ["targeting_radar"], 1, "UNKNOWN"),
                         (d["type"], d["hostile"], d["sources"], d["track_id"], d["identity"]))
        self.assertAlmostEqual(0.8, d["confidence"])
        self.assertAlmostEqual(180.0, tracks[1].to_tsd_dict()["bearing"])
        self.assertEqual([1], [t.track_id for t in self.feed.fusion.get_threat_tracks()])
        self.assertEqual((2, 1, 3), self.feed.fused_summary())
        self.assertIn("fused 2 (1 hostile)", self.feed.status_text())
        self.terminal.put_block(b.BcastRdrFusedTracks, sample_fused(), 6, age=3.0)
        self.assertEqual([], self.feed.fusion.get_fused_tracks(), "stale data is no data")

    def test_the_services_not_on_the_bus_yet(self):
        self.assertEqual({"route": []}, self.feed.mission.get_nav_data())
        self.assertEqual([], self.feed.defensive.get_rwr_contacts())


class SarFeedTest(unittest.TestCase):
    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = RadarFeed(self.terminal, FakeCoordinator(), clock=lambda: 1000.0)

    def status(self, mode=SarMode.STRIPMAP, scene_valid=True, nav_valid=True, image_seq=4):
        return m.BcastRdrSarStatus(payload=m.RdrSarStatus(state=TerminalState.NORMAL, mode=mode, scene_valid=scene_valid,
                                                          nav_valid=nav_valid, image_seq=image_seq))

    def test_no_data_is_standby(self):
        data = self.feed.sar_data()
        self.assertEqual(("STANDBY", b"", [], 5.0, 0), (data["mode_name"], data["image_data"], data["corner_points"],
                                                     data["range_nm"], data["image_seq"]))
        self.assertEqual("SAR: no data", self.feed.sar_status_text())

    def test_the_image_becomes_the_pgm_the_display_decodes(self):
        self.terminal.put(self.status())
        self.terminal.put_block(b.MfdRdrSarImage, sample_sar_image(), 3, age=1.5)
        data = self.feed.sar_data()
        self.assertEqual("STRIPMAP", data["mode_name"])
        pgm = data["image_data"]
        header = b"P5\n64 64\n255\n"
        self.assertTrue(pgm.startswith(header))
        self.assertEqual(len(header) + 4096, len(pgm))
        self.assertEqual([0, 1, 2, 3], list(pgm[len(header):len(header) + 4]), "row 0: the even column first")
        self.assertEqual(255, pgm[len(header) + 255])
        self.assertEqual((1.0, 16.0, 0.0, 4), (data["resolution"], data["pixel_size_m"], data["heading"],
                                                 data["image_seq"]))
        self.assertAlmostEqual(0.5, data["scan_progress"], msg="1.5 s into the 3 s to the next image")
        corners = data["corner_points"]
        self.assertEqual(4, len(corners))
        self.assertAlmostEqual(2000.0 / 1852.0, corners[0][0], msg="top-left: the near edge, 2 km east")
        self.assertAlmostEqual(512.0 / 1852.0, corners[0][1], msg="half the picture ahead")
        self.assertAlmostEqual(3024.0 / 1852.0, corners[2][0], msg="bottom-right: the far edge")
        self.assertAlmostEqual(-512.0 / 1852.0, corners[2][1])
        self.assertEqual(5.0, data["range_nm"], "1.2 x 1.66 nm is under the 5 nm floor")
        self.assertEqual([{"row": 10, "col": 20, "area": 57, "type": "ADDITION", "significant": True,
                           "confidence": 0.95, "log_ratio": 3.375}], data["changes"], "log_ratio in 1/16 steps")
        self.assertEqual(1, data["significant_changes"])
        self.assertEqual("SAR NORMAL STRIPMAP  image 4", self.feed.sar_status_text())

    def test_the_corners_turn_with_the_heading(self):
        east = sar_corners_nm(sample_sar_image(heading=90.0))
        # Heading east: the strip lies to the south; the top of the picture is east.
        self.assertAlmostEqual(512.0 / 1852.0, east[0][0])
        self.assertAlmostEqual(-2000.0 / 1852.0, east[0][1])
        self.assertAlmostEqual(-3024.0 / 1852.0, east[2][1])
        wide = sample_sar_image(mode=SarMode.SCANSAR)
        wide.pixel_size = 640.0
        wide.centre_cross = 2000.0 + 32.0 * 640.0
        self.terminal.put(self.status(mode=SarMode.SCANSAR))
        self.terminal.put_block(b.MfdRdrSarImage, wide, 1)
        data = self.feed.sar_data()
        self.assertEqual("SCANSAR", data["mode_name"])
        self.assertGreater(data["range_nm"], 25.0, "the range scale shows the 43 km far edge")

    def test_an_empty_block_and_a_waiting_radar(self):
        self.terminal.put(self.status(scene_valid=False, nav_valid=False, image_seq=0))
        self.terminal.put_block(b.MfdRdrSarImage, b.RdrSarImage(), 2)
        data = self.feed.sar_data()
        self.assertEqual(("STRIPMAP", b"", False, False), (data["mode_name"], data["image_data"], data["scene_valid"],
                                                          data["nav_valid"]))
        self.assertEqual("SAR NORMAL STRIPMAP  imaging  no scene  no fix", self.feed.sar_status_text())
        self.terminal.put(self.status(mode=SarMode.INTERFEROMETRIC))
        self.assertEqual("INTERFEROMETRIC", self.feed.sar_data()["mode_name"], "the MFD's enum has it; it draws standby")
        self.terminal.put(m.BcastRdrSarStatus(payload=m.RdrSarStatus(state=TerminalState.STANDBY, mode=SarMode.NONE,
                                                                      image_seq=4)))
        self.assertEqual("STANDBY", self.feed.sar_data()["mode_name"])
        self.assertEqual("SAR STANDBY NONE", self.feed.sar_status_text())
        self.assertEqual(sar_pgm(sample_sar_image())[:3], b"P5\n")


class SarChangeMarkingTest(unittest.TestCase):
    """Finishing plan C4: the significant change regions the radar finds are boxed on the picture the MFD draws."""

    def pgm(self):
        return b"P5\n64 64\n255\n" + bytes([100]) * 4096

    def region(self, row, col, area, kind="ADDITION", significant=True):
        return {"row": row, "col": col, "area": area, "type": kind, "significant": significant}

    def test_an_addition_is_boxed_white_a_removal_black_and_the_rest_is_the_radars(self):
        header = b"P5\n64 64\n255\n"
        marked = mark_change_regions(self.pgm(), [self.region(20, 30, 53), self.region(40, 10, 100, "REMOVAL")])
        self.assertEqual(len(self.pgm()), len(marked))
        self.assertTrue(marked.startswith(header))
        pixels = marked[len(header):]
        half = 5  # ceil(sqrt(53) / 2) + 1
        self.assertEqual(255, pixels[(20 - half) * 64 + 30], "the top edge of the addition's box")
        self.assertEqual(255, pixels[20 * 64 + 30 + half], "its right edge")
        self.assertEqual(100, pixels[20 * 64 + 30], "the inside is the radar's")
        self.assertEqual(0, pixels[(40 - 6) * 64 + 10], "the removal's box is black (half 6 for an area of 100)")
        self.assertEqual(100, pixels[0], "far from both")

    def test_a_region_that_is_not_significant_is_not_marked_and_the_edge_cuts_a_box(self):
        plain = self.pgm()
        self.assertEqual(plain, mark_change_regions(plain, [self.region(20, 30, 53, significant=False)]))
        edge = mark_change_regions(plain, [self.region(1, 1, 60)])
        self.assertEqual(len(plain), len(edge))
        self.assertNotEqual(plain, edge)


class SmsFeedTest(unittest.TestCase):
    """What sms._poll_data() reads: get_tactical_status()'s mode and tactical systems (its master arm is the weapons
    state, its ECM cell the countermeasures state, its signature the stealth bit), and the window's status line."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = FlightDataFeed(self.terminal)

    def test_no_status_leaves_the_sms_its_defaults(self):
        tactical = self.feed.get_tactical_status()
        self.assertEqual("UNKNOWN", tactical["mode"])
        self.assertNotIn("tactical_systems", tactical, "the SMS's .get('weapons', 'SAFE') keeps the master arm SAFE")
        self.assertEqual("FMS status: no data", self.feed.tactical_text())

    def test_the_tactical_systems_and_the_status_line_follow_the_fms_status(self):
        self.terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
            state=TerminalState.NORMAL, flight_mode=FmsFlightMode.EMERGENCY, countermeasures=CountermeasuresState.ACTIVE,
            targeting=TargetingState.READY, weapons=WeaponsState.READY, stealth_mode=False)))
        tactical = self.feed.get_tactical_status()
        self.assertEqual("EMERGENCY", tactical["mode"])
        self.assertEqual({"countermeasures": "ACTIVE", "targeting": "READY", "weapons": "READY", "stealth_mode": "OFF"},
                         tactical["tactical_systems"])
        self.assertEqual("FMS EMERGENCY: weapons READY, countermeasures ACTIVE, stealth OFF", self.feed.tactical_text())
        self.terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
            state=TerminalState.NORMAL, flight_mode=FmsFlightMode.STEALTH, countermeasures=CountermeasuresState.PASSIVE,
            targeting=TargetingState.PASSIVE, weapons=WeaponsState.SAFE, stealth_mode=True)))
        self.assertEqual("FMS STEALTH: weapons SAFE, countermeasures PASSIVE, stealth ON", self.feed.tactical_text())
        self.terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(state=TerminalState.NORMAL)), age=5.0)
        self.assertEqual("FMS status: no data", self.feed.tactical_text(), "stale")
        self.assertNotIn("tactical_systems", self.feed.get_tactical_status())


class MissionFeedTest(unittest.TestCase):
    """What the MFD's mission page and the TSD read from the mission computer: get_data(), get_oob(), get_nav_data()."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_names_come_back_from_their_words(self):
        self.assertEqual("IP", name_of((0x4950, 0, 0, 0)))
        self.assertEqual("TGT-0001", name_of((0x5447, 0x542D, 0x3030, 0x3031)))
        self.assertEqual("", name_of((0, 0, 0, 0)))

    def test_without_the_mission_computer_the_pages_get_what_the_service_gave_when_not_running(self):
        self.assertEqual({}, self.feed.mission_data())
        self.assertEqual({"route": []}, self.feed.nav_data())
        self.assertEqual({"summary": {}, "friendly": [], "enemy": [], "neutral": []}, self.feed.order_of_battle())
        self.terminal.put(m.BcastFmsFlightData(payload=flight_payload()))
        self.assertEqual({"current_position": {"lat": 1.5, "lon": -2.25, "alt_ft": 5000.0}}, self.feed.mission_data())

    def test_the_plan_and_the_status_become_the_pythons_dictionaries(self):
        self.terminal.put(sample_mission_status())
        self.terminal.put_block(b.BcastMsnPlan, sample_plan(), 3)
        data = self.feed.mission_data()
        self.assertEqual("INGRESS", data["phase"])
        route = data["route"]
        self.assertEqual(["IP", "TURN"], [w["name"] for w in route["route"]])
        self.assertEqual(("IP", 1.2, 10000.0, True), (route["route"][0]["type"], route["route"][0]["ete_min"],
                                                      route["route"][0]["alt_ft"], route["route"][0]["fly_over"]))
        self.assertEqual((0, "IP", 4.3, 359.0, 2), (route["active_index"], route["active_waypoint"]["name"],
                                                     route["distance_to_next_nm"], route["bearing_to_next_deg"],
                                                     route["waypoints_remaining"]))
        self.assertEqual(route, self.feed.nav_data())
        self.assertEqual(data["waypoints"], route["route"])
        target = data["targets"][0]
        self.assertEqual(("T0001", "BRIDGE", "ENGAGED", 1, "JDAM", 0.5, "T0001"),
                         (target["id"], target["type"], target["status"], target["priority"], target["weapon_system"],
                          target["track_quality"], target["name"]))
        self.assertEqual((0.045, 0.0, 0.0), target["position"])
        self.assertEqual(0.045, target["lat"])
        self.assertEqual(1, len(data["engaged"]))
        self.assertEqual({"FRIENDLY": 1, "ENEMY": 1, "NEUTRAL": 0}, data["oob_summary"])
        oob = self.feed.order_of_battle()
        self.assertEqual({"FRIENDLY": 1, "ENEMY": 1, "NEUTRAL": 0}, oob["summary"])
        self.assertEqual(("E001", "SAM_SITE", "Enemy", (0.13, 0.012, 0.0), "OPERATIONAL", 4, []),
                         tuple(oob["enemy"][0][k] for k in ("id", "type", "affiliation", "position", "status",
                                                             "threat_level", "capabilities")))
        self.assertEqual("F002", oob["friendly"][0]["id"], "the mission computer numbers units across affiliations")
        self.assertEqual([], oob["neutral"])
        self.assertIn("MSN INGRESS wp 1/2 tgt 1", self.feed.status_text())
        # The status's active index is the fresher: a waypoint passed since the plan loses its ETE.
        self.terminal.put(sample_mission_status(active_index=1))
        route = self.feed.nav_data()
        self.assertEqual((1, "TURN", None, 1), (route["active_index"], route["active_waypoint"]["name"],
                                                route["route"][0]["ete_min"], route["waypoints_remaining"]))
        # A stale status takes the plan with it.
        self.terminal.put(sample_mission_status(), age=5.0)
        self.assertEqual({"route": []}, self.feed.nav_data())
        self.assertNotIn("phase", self.feed.mission_data())


class DefensiveFeedTest(unittest.TestCase):
    """What eicas._poll_data() and tsd._poll_data() read from the defensive service: get_data() and get_rwr_contacts(),
    from the relayed status and the broadcast contacts block (v1.17)."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_without_the_terminal_the_displays_get_what_the_service_gave_when_not_running(self):
        self.assertEqual({}, self.feed.defensive.get_data())
        self.assertEqual([], self.feed.defensive.get_rwr_contacts())
        self.assertNotIn("DEF", self.feed.status_text())

    def test_the_status_and_the_block_become_the_services_dictionaries(self):
        self.terminal.put(sample_def_status())
        self.terminal.put_block(b.BcastDefRwrContacts, sample_rwr_contacts(), 4)
        data = self.feed.defensive.get_data()
        self.assertEqual((8, 0, "ACTIVE", True, 2), (data["chaff_remaining"], data["flares_remaining"], data["ecm_mode"],
                                                   data["jamming_active"], data["threat_count"]))
        contacts = self.feed.defensive.get_rwr_contacts()
        self.assertEqual(data["rwr_contacts"], contacts)
        self.assertEqual([{"contact_id": "SCEN-7", "bearing_deg": 30.0, "range_nm": 25.0, "band": "X", "threat_type": "SAM",
                           "priority": 1, "hostile": True},
                          {"contact_id": "FUS-3", "bearing_deg": 45.0, "range_nm": 14.1, "band": "X", "threat_type": "AIR",
                           "priority": 2, "hostile": True},
                          {"contact_id": "ESM-Ku-200", "bearing_deg": 200.2, "range_nm": 42.0, "band": "Ku",
                           "threat_type": "UNK", "priority": 3, "hostile": True}], contacts,
                         "RWRContact.to_dict(): the Python's ids and band letters, a tenth of a degree and a mile")
        self.assertIn("DEF chaff 8 flares 0 ECM ACTIVE rwr 2", self.feed.status_text())

    def test_stale_data_is_left_out(self):
        self.terminal.put(sample_def_status(), age=5.0)
        self.terminal.put_block(b.BcastDefRwrContacts, sample_rwr_contacts(), 4, age=5.0)
        self.assertEqual({}, self.feed.defensive.get_data())
        self.assertEqual([], self.feed.defensive.get_rwr_contacts())


class SensorFeedTest(unittest.TestCase):
    """What eicas._poll_data() reads from the sensor service: get_data()'s health and fused track count (v1.18)."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_without_the_terminal_the_eicas_gets_what_the_service_gave_when_not_running(self):
        self.assertEqual({}, self.feed.sensors.get_data())
        self.assertNotIn("SNS", self.feed.status_text())

    def test_the_status_becomes_the_services_dictionary_with_the_fused_count_from_the_block(self):
        self.terminal.put(sample_sns_status())
        self.terminal.put_block(b.BcastRdrFusedTracks, sample_fused(), 5)
        data = self.feed.sensors.get_data()
        self.assertEqual(("NOMINAL", 2, 14, []), (data["health"], data["fused_track_count"], data["sensor_contact_count"],
                                              data["sensor_contacts"]))
        self.assertEqual({"main_radar": {"is_active": True}, "terrain_following_radar": {"is_active": True},
                          "lidar": {"is_active": True}}, data["active_sensors"])
        self.assertEqual({"forward_looking_infrared", "missile_approach_warning", "electronic_support_measures"},
                         set(data["passive_sensors"]))
        self.assertIn("SNS NOMINAL 2 fused 14 ctc", self.feed.status_text())
        self.terminal.put(sample_sns_status(health=SensorHealth.DEGRADED, lidar=False))
        data = self.feed.sensors.get_data()
        self.assertEqual(("DEGRADED", False), (data["health"], data["active_sensors"]["lidar"]["is_active"]))

    def test_stale_data_is_left_out(self):
        self.terminal.put(sample_sns_status(), age=5.0)
        self.assertEqual({}, self.feed.sensors.get_data())


class PowerFeedTest(unittest.TestCase):
    """What the EICAS window hands eicas.set_system_readings() from the power management terminal, and
    PowerManagementSystem.get_data()'s snapshot (v1.19)."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_without_the_terminal_the_electrical_rows_stay_unknown(self):
        self.assertEqual({}, self.feed.system_readings())
        self.assertEqual({}, self.feed.power.get_data())
        self.assertNotIn("PWR", self.feed.status_text())

    def test_the_status_becomes_the_readings_and_the_snapshot(self):
        self.terminal.put(sample_pwr_status())
        self.assertEqual({"main_bus_v": 115.3, "ess_bus_v": 27.4, "gen1_ok": True, "gen2_ok": True},
                         self.feed.system_readings())
        data = self.feed.power.get_data()
        self.assertEqual((99.42, 100.0, 100.0, 231.4, 205.0, 20.3, 22.0, "OK", False),
                         (data["main_battery_charge"], data["emergency_battery_charge"], data["apu_battery_charge"],
                          data["generator_output"], data["total_power_consumption"], data["coolant_temp_c"],
                          data["cabin_temp_c"], data["thermal_status"], data["emergency_mode_active"]))
        self.assertAlmostEqual(26.4, data["power_balance"])
        self.assertIn("PWR gen 231 kW bal +26 main 99.4% cool 20.3C", self.feed.status_text())
        # The generator off: both generator rows FAIL, the Python's one generator being the EICAS's two.
        self.terminal.put(sample_pwr_status(generator_kw=0.0, online=False, main_charge=61.5, emergency=True))
        readings = self.feed.system_readings()
        self.assertEqual((False, False, 115.3), (readings["gen1_ok"], readings["gen2_ok"], readings["main_bus_v"]))
        self.assertIn("PWR gen 0 kW bal -205 main 61.5% cool 20.3C GEN OFF EMERG", self.feed.status_text())

    def test_stale_or_readingless_data_is_left_out(self):
        self.terminal.put(sample_pwr_status(), age=5.0)
        self.assertEqual({}, self.feed.system_readings())
        waiting = sample_pwr_status()
        waiting.payload.electrical_valid = False
        self.terminal.put(waiting)
        self.assertEqual(({}, {}), (self.feed.system_readings(), self.feed.power.get_data()))


class UtilitiesFeedTest(unittest.TestCase):
    """What the EICAS window hands eicas.set_system_readings() from the hydraulics and environmental control terminals,
    and the two controllers' get_status() dictionaries (v1.22)."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_without_the_terminals_the_rows_stay_unknown(self):
        self.assertEqual({}, self.feed.system_readings())
        self.assertEqual(({}, {}), (self.feed.hydraulics.get_status(), self.feed.ecs.get_status()))
        self.assertNotIn("HYD", self.feed.status_text())

    def test_the_statuses_become_the_rows_and_the_dictionaries(self):
        self.terminal.put(sample_hyd_status())
        self.terminal.put(sample_ecs_status())
        readings = self.feed.system_readings()
        self.assertEqual({"sys_a_psi", "sys_b_psi", "sys_c_psi", "cabin_temp_c", "cabin_alt_ft", "oxy_psi"}, set(readings))
        self.assertEqual((2900.0, 2950.0, 22.4), (readings["sys_a_psi"], readings["sys_b_psi"], readings["cabin_temp_c"]))
        self.assertEqual((3000.0, 1850.0), (readings["sys_c_psi"], readings["oxy_psi"]), "the utility system and the bottle (v1.39)")
        self.assertAlmostEqual(88.8, readings["cabin_alt_ft"], delta=1.0)  # the pressure altitude of 101.0 kPa
        hyd = self.feed.hydraulics.get_status()
        self.assertEqual(("Main hydraulic system", "OK", True),
                         (hyd["active_system"], hyd["pressure_status"], hyd["pressures_valid"]))
        ecs = self.feed.ecs.get_status()
        self.assertEqual((22.4, 101.0, 97.5), (ecs["temperature_c"], ecs["pressure_kpa"], ecs["air_quality_pct"]))
        self.assertEqual({"temperature": 22.4, "humidity": 50.0}, ecs["climate"])
        self.assertEqual({"oxygen_level": 21.3, "generation_rate": 1.0}, ecs["oxygen"])
        self.assertFalse(ecs["temperature_adjusting"] or ecs["pressure_adjusting"] or ecs["purification_active"])
        self.assertIn("HYD 2900/2950 psi MAIN OK", self.feed.status_text())
        self.assertIn("ECS 22.4C 101.0kPa O2 21.3%", self.feed.status_text())
        # The backup active with a reduced primary; the cabin without a reading.
        self.terminal.put(sample_hyd_status(primary=2450.0, active=HydraulicSystem.BACKUP, status=PressureStatus.OK))
        hyd = self.feed.hydraulics.get_status()
        self.assertEqual(("Backup hydraulic system", 2450.0), (hyd["active_system"], hyd["primary_psi"]))
        self.assertIn("HYD 2450/2950 psi BACKUP OK", self.feed.status_text())
        waiting = sample_ecs_status()
        waiting.payload.sensors_valid = False
        self.terminal.put(waiting)
        self.assertEqual({}, self.feed.ecs.get_status())
        self.assertNotIn("cabin_temp_c", self.feed.system_readings())

    def test_stale_data_is_left_out(self):
        self.terminal.put(sample_hyd_status(), age=5.0)
        self.terminal.put(sample_ecs_status(), age=5.0)
        self.assertEqual({}, self.feed.system_readings())
        self.assertEqual({}, self.feed.hydraulics.get_status())


class BriefingFeedTest(unittest.TestCase):
    """The mission briefing's texts for the panel under the TSD (finishing plan C4)."""

    def test_the_texts_and_the_panel(self):
        terminal = FakeTerminal()
        feed = SystemsFeed(terminal, clock=lambda: 1000.0)
        self.assertIsNone(feed.briefing())
        self.assertEqual("Mission briefing: no data", feed.briefing_text())
        terminal.put_block(b.TsdMsnBrief, b.MsnBrief(), 1)
        self.assertEqual("Mission briefing: empty", feed.briefing_text())
        objective = b.MsnBriefObjective(**{f"text_{i}": w for i, w in enumerate(pack("Hold the bridge", 12))})
        intel = b.MsnBriefIntelligence(**{f"text_{i}": w for i, w in enumerate(pack("SA-6 north", 12))},
                                       **{f"key_{i}": w for i, w in enumerate(pack("threat", 4))})
        terminal.put_block(b.TsdMsnBrief, b.MsnBrief(brief_seq=2, objective=[objective], intelligence=[intel]), 2)
        self.assertEqual({"objectives": ["Hold the bridge"], "rules": [], "intelligence": [("threat", "SA-6 north")]},
                         feed.briefing())
        self.assertEqual("Mission briefing\nObjective 1: Hold the bridge\nIntelligence threat: SA-6 north",
                         feed.briefing_text())


class AvionicsFeedTest(unittest.TestCase):
    """The EICAS's BITS rows and the LRU summary from the avionics terminal (v1.20)."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_without_the_terminal_there_are_no_rows(self):
        self.assertEqual([], self.feed.bit_results())
        self.assertEqual({}, self.feed.avionics_data())
        self.assertEqual([], self.feed.bit.self_tests, "the stand-in lists no test: eicas.py would write PASS for each")
        self.assertNotIn("AVN", self.feed.status_text())

    def test_one_row_per_self_test_with_its_worst_component(self):
        self.terminal.put(sample_avn_status())
        self.assertEqual(["POST-FCC: PASS", "POST-NAV: PASS"], self.feed.bit_results())
        self.terminal.put(sample_avn_status(nav=BitStatus.FAIL, overall=LruHealth.FAULT, faults=1, forced=1))
        self.assertEqual(["POST-FCC: PASS", "POST-NAV: FAIL"], self.feed.bit_results(), "one component of three failed")
        self.terminal.put(sample_avn_status(nav=BitStatus.ABORT))
        self.assertEqual(["POST-FCC: PASS", "POST-NAV: ABORT"], self.feed.bit_results())

    def test_the_summary_and_the_status_line(self):
        self.terminal.put(sample_avn_status(overall=LruHealth.FAULT, faults=3, forced=1))
        data = self.feed.avionics_data()
        self.assertEqual(("FAULT", 11, 3, 1, True), (data["overall_health"], data["lru_count"], data["fault_count"],
                                                     data["forced_count"], data["post_complete"]))
        self.assertEqual((1, 14, 1, 0), (data["ibit_runs"], data["ibit_pass"], data["ibit_fail"], data["ibit_abort"]))
        self.assertIn("AVN FAULT 3/11 faults", self.feed.status_text())

    def test_nothing_is_shown_before_the_power_on_test_or_when_stale(self):
        self.terminal.put(sample_avn_status(post_complete=False, bus_health_valid=False, overall=LruHealth.UNKNOWN))
        self.assertEqual(([], {}), (self.feed.bit_results(), self.feed.avionics_data()))
        self.terminal.put(sample_avn_status(), age=5.0)
        self.assertEqual(([], {}), (self.feed.bit_results(), self.feed.avionics_data()))

    def test_the_lru_table_names_every_slot(self):
        """Finishing plan C4: the masks' slots named, the catalogue's first and then the scenario's."""
        self.assertEqual([], self.feed.lru_table())
        self.assertEqual("LRU table: no data", self.feed.lru_text())
        status = sample_avn_status(overall=LruHealth.FAULT, faults=2, forced=1)
        status.payload.lru_count = 12
        status.payload.lru_fault_mask = 1 << 0
        status.payload.lru_degraded_mask = 1 << 11
        status.payload.lru_forced_mask = 1 << 0
        self.terminal.put(status)
        rows = self.feed.lru_table()
        self.assertEqual(12, len(rows))
        self.assertEqual(("FCC-1", "FAULT", True), rows[0])
        self.assertEqual(("FMS-1", "OK", False), rows[1])
        self.assertEqual(("SCENARIO-1", "DEGRADED", False), rows[11])
        self.assertIn("FCC-1 FAULT (forced)", self.feed.lru_text())
        self.assertEqual(3, len(self.feed.lru_text().splitlines()), "the title and two lines of six")

    def test_the_lru_names_are_the_avionics_catalogue(self):
        source = (Path(__file__).resolve().parents[2] / "ofp/partitions/avionics/src/avionics.cpp").read_text()
        catalogue = source[source.index("kCatalogue = {{"):source.index("}};", source.index("kCatalogue = {{"))]
        self.assertEqual(list(LRU_IDS), re.findall(r'\{"([A-Z0-9-]+)",', catalogue))

    def test_the_command_key_is_two_characters_a_word(self):
        fields = key_fields("flight_control_computer")
        self.assertEqual(12, len(fields))
        self.assertEqual((ord("f") << 8) | ord("l"), fields["key_0"])
        self.assertEqual(ord("r") << 8, fields["key_11"], "23 characters: the last word's low byte is the padding")
        command = m.AvnCmd(cmd_seq=1, command=AvionicsCommand.FORCE_FAULT, health=LruHealth.FAULT, **fields)
        status, words = command.encode()
        status, back = m.AvnCmd.decode(words)
        self.assertEqual(("flight_control_computer", AvionicsCommand.FORCE_FAULT, LruHealth.FAULT),
                         (key_text(back), back.command, back.health))
        self.assertEqual("exactly_twenty_four_char", key_text(m.AvnCmd(**key_fields("exactly_twenty_four_char_and_more"))))
        self.assertEqual("", key_text(m.AvnCmd(**key_fields(""))))
        self.assertEqual("caf?", key_text(m.AvnCmd(**key_fields("café"))), "outside printable ASCII")


class CommsFeedTest(unittest.TestCase):
    """What mfd.draw_comms_page reads: CommsService.get_data()'s radio, satcom and datalink dictionaries."""

    def setUp(self):
        self.terminal = FakeTerminal()
        self.feed = SystemsFeed(self.terminal, clock=lambda: 1000.0)

    def test_without_the_terminal_the_page_gets_nothing(self):
        self.assertEqual({}, self.feed.comms.get_data())
        self.assertNotIn("COM", self.feed.status_text())

    def test_the_link_status_becomes_the_three_dictionaries(self):
        self.terminal.put(sample_link())
        data = self.feed.comms.get_data()
        self.assertEqual({"frequency": 243.0, "mode": "USB", "volume": 50, "squelch": 3, "signal_strength": 42.0,
                          "active": True}, data["radio"])
        self.assertEqual({"connection_status": "connected", "signal_strength": 65.0, "data_rate_kbps": 120.0,
                          "latency_ms": 350.0, "satellite_id": 7}, data["satcom"])
        self.assertEqual({"link_status": "active", "mode": "LOS", "channel": 1, "packets_sent": 5,
                          "packets_received": 9, "error_rate": 0.3}, data["datalink"])
        self.assertIn("COM radio ACTIVE sat connected", self.feed.status_text())
        self.terminal.put(sample_link(connected=False))
        data = self.feed.comms.get_data()
        self.assertEqual(("acquiring", None, 0.0, "inactive"), (data["satcom"]["connection_status"],
                                                                 data["satcom"]["satellite_id"],
                                                                 data["satcom"]["data_rate_kbps"],
                                                                 data["datalink"]["link_status"]))


if __name__ == "__main__":
    unittest.main()
