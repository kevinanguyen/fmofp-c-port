"""What the MFD's pages read from the aircraft's systems, made from the MFD terminal's bus data.

mfd.py's systems, communications and mission pages import a getter inside the
page function and read a dictionary or a list from the object it returns:
get_gcas().get_alerts(), get_performance_monitor().get_exceedances(),
get_engine_control_unit().get_data(), get_comms_service().get_data(),
get_mission_service().get_data() and .get_oob(); its terrain picture reads the
terrain-following radar's clearance manager through
get_radar_management_system(). SystemsFeed answers all of them from
BCAST_FCS_GCAS_ALERTS, BCAST_FCS_PERF_STATUS and BCAST_FMS_FLIGHT_DATA, the
flight computer's and the FMS's messages broadcast to the displays (ICD v1.7;
the MFD had copies of its own in v1.6), from BCAST_ENG_ENGINE_STATUS and
BCAST_ENG_FUEL_STATUS, the engine computer's (v1.8), and from the clearance the
radar feed hands it. A page whose producer is not on the bus yet
(communications, mission) gets what the Python gave it when that service was
not running: an empty dictionary. Nothing here touches Qt or imports FMOFP: the
window points the getters at the feed's stand-ins.

eicas.py polls more of them (v1.9): the FMS and the FMS control
(get_flight_data(), get_tactical_status()['profile_limits']['engine_power']),
the built-in test controller, the defensive, sensor and radar data fusion
services, and the weather radar's wind shear and turbulence processors through
the radar management system. The same feed answers those: the FMS getters are
the PFD's FlightDataFeed, the weather severities come from BCAST_RDR_WX_SCAN,
and the services whose terminals do not exist yet answer as they did when they
were not running. The oil readings, the fuel quantity and the left-right
balance have no getter: the EICAS takes them through set_engine_readings(),
and engine_readings() is what the window hands it each tick.

tsd._poll_data() (v1.11) polls the FMS getters too, and the radar data fusion's
get_fused_tracks(), whose tracks it draws from their to_tsd_dict(); the mission
service's get_nav_data() and the defensive service's get_rwr_contacts() answer
empty until those terminals exist. The fused tracks are the BCAST_RDR_FUSED_TRACKS
block's, and the EICAS's hostile count comes from the same block.

From v1.17 the defensive service's getters answer from the defensive systems
terminal (RT 22): get_data() from DEF_STATUS, relayed to the EICAS as
EICAS_DEF_STATUS (the countermeasures, the ECM mode, the contact count), and
get_rwr_contacts() from the BCAST_DEF_RWR_CONTACTS block both the EICAS and
the TSD hear, each record turned back into RWRContact.to_dict()'s dictionary
(the Python's contact ids, bands as its letters).

From v1.18 the sensor service's get_data() answers from the sensor management
terminal (RT 10): SNS_STATUS, relayed to the EICAS as EICAS_SNS_STATUS, gives the
health, the six sensors' states and the contact count; the fused track count is
the fused tracks block's, which the EICAS already hears (the Python read it from
the radar data fusion).

From v1.19 the EICAS's electrical rows come from the power management terminal
(RT 8): PWR_STATUS, relayed to the EICAS as EICAS_PWR_STATUS, gives the main bus
voltage, the auxiliary 28 V bus (shown as the essential bus) and the generator's
state (both GEN rows), which the window hands to eicas.set_system_readings() each
tick as it does the engine readings; power_data() is PowerManagementSystem.get_data()'s
snapshot for whatever reads it (the status line today).

From v1.22 the EICAS's hydraulic rows SYS A and SYS B come from the hydraulics
terminal (RT 19): HYD_STATUS, relayed as EICAS_HYD_STATUS, gives the primary and
backup systems' pressures (SYS C has no system behind it in hydrConfig.xml and stays
unknown), and its ECS rows from the environmental control terminal (RT 4):
ECS_STATUS, relayed as EICAS_ECS_STATUS, gives the cabin temperature and the cabin
pressure, shown as a pressure altitude (OXY PSI stays unknown: the Python's oxygen
model is a concentration, not a bottle pressure). Both go in through
set_system_readings(); hydraulics_data() and ecs_data() are the two controllers'
get_status() dictionaries.
From v1.20 the EICAS's BITS rows come from the avionics terminal (RT 1):
AVN_STATUS, relayed to the EICAS as EICAS_AVN_STATUS, carries the power-on self
test's results. eicas.py wrote "<id>: PASS" for every self test it found in a
BuiltInTestController without reading a result, so the stand-in keeps an empty
test list (the display invents nothing) and the window sets the rows from
bit_results() each tick: one row per self test, with its worst component's
status. avionics_data() is the LRU monitor's summary for the status line.
From v1.25 the crew alert list is the crew alerting terminal's (RT 26): eicas.py
decided it in its own poll; CAS_ALERTS, relayed as EICAS_CAS_ALERTS, carries one
bit per alert, and cas_alerts() rebuilds the display's alert dictionaries from
it (fmofp_bus/cas_alerts.py); the window puts them in place of its own.
"""

import math
import time
from types import SimpleNamespace

from fmofp_bus import cas_alerts
from fmofp_bus.avionics import LRU_IDS
from fmofp_bus.briefing import unpack
from fmofp_bus.icd import blocks as b
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import Ssm
from fmofp_display.flight_feed import FlightDataFeed
from fmofp_display.terminal import STALE_AFTER_S

STATIONS = 11  # sms.py _build_default_loadout's stations, SMS_STATUS's station words
# store_kind enum names to sms.py's _Store name, weight and store_type.
STORE_KINDS = {"MK_82": ("MK-82", 227, "WEAPON"), "JDAM": ("JDAM", 910, "WEAPON"), "JASSM": ("JASSM", 1021, "WEAPON"),
               "ALE_55": ("ALE-55", 8, "DECOY"), "AN_ALQ": ("AN/ALQ", 180, "POD")}

HYDRAULIC_SYSTEM_NAMES = {"PRIMARY": "Main hydraulic system", "BACKUP": "Backup hydraulic system"}  # hydrConfig.xml


def pressure_altitude_ft(cabin_pressure_kpa):
    """The ISA pressure altitude of a cabin pressure: the CAB ALT the EICAS shows for the ECS's pressure reading."""
    ratio = max(0.0, cabin_pressure_kpa) / 101.325
    return 145366.45 * (1.0 - ratio ** 0.190284)

# performaneMonitoring.PerformanceMonitor.LIMITS, in the order of FCS_PERF_STATUS's exceedance bits:
# (bit, the parameter name the Python reported, the limit).
LIMITS = (
    ("exceed_g", "g_force", 9.0),
    ("exceed_aoa", "angle_of_attack", 25.0),
    ("exceed_roll", "roll", 60.0),
    ("exceed_pitch", "pitch", 45.0),
    ("exceed_vertical_speed", "vertical_speed", 6000.0),
)


def _valid(ssm):
    return ssm == Ssm.NORMAL


BRIEF_STALE_S = 15.0  # the briefing is republished every 300 frames (6 s)


def _text(record, prefix, words):
    """The text in prefix_0 ... prefix_n (the packing of MSN_BRIEF_CMD)."""
    return unpack([getattr(record, f"{prefix}_{i}") for i in range(words)])


class TerrainClearance:
    """Stands in for the terrain-following radar object mfd._read_tfr_clearance() looks for.

    It walks the radar management system's radars for an instance of the
    tfr_radar class and reads clearance_manager.min_clearance_m and
    .master_level. The window installs this class as that class, and an
    instance of it as the one radar, so the lookup finds the feed's clearance.

    While the radar provides no clearance the stand-in reports 0 m with the
    level UNKNOWN rather than None: the MFD hands the value to the terrain
    display, which compares it with its bands and cannot draw a None (the
    Python's own defect; the radar window makes the same substitution).
    """

    def __init__(self, feed):
        self.feed = feed

    @property
    def clearance_manager(self):
        return self

    @property
    def min_clearance_m(self):
        clearance_m = self.feed.terrain[0]
        return 0.0 if clearance_m is None else clearance_m

    @property
    def master_level(self):
        clearance_m, level = self.feed.terrain
        return "UNKNOWN" if clearance_m is None else level


class WeatherSeverity:
    """Stands in for the weather radar object eicas._poll_data() looks for among the radar management system's radars.

    It reads radar.windshear_proc.get_last_result() (a list of events with
    .severity and .severity_level()) and .has_microburst(), and
    radar.turbulence_proc.max_category(). The scan summary the radar broadcasts
    (BCAST_RDR_WX_SCAN) carries the strongest severity, the strongest category
    and the microburst flag of the last scan, so one event of the strongest
    severity stands for the result list. The window installs this class as the
    weather_radar class and an instance of it as one of the radars, so the
    isinstance lookup finds it.
    """

    def __init__(self, feed):
        self.feed = feed

    @property
    def windshear_proc(self):
        return self

    @property
    def turbulence_proc(self):
        return self

    def get_last_result(self):
        shear, _, _ = self.feed.weather_severity()
        return [] if shear == "NONE" else [ShearEvent(shear)]

    def has_microburst(self):
        return self.feed.weather_severity()[2]

    def max_category(self):
        return self.feed.weather_severity()[1]


class ShearEvent:
    """As much of weather_processor's wind shear event as the EICAS reads."""

    LEVELS = {"NONE": 0, "LOW": 1, "MODERATE": 2, "SEVERE": 3}

    def __init__(self, severity):
        self.severity = severity

    def severity_level(self):
        return self.LEVELS.get(self.severity, 0)


class FusedTrackView:
    """One track of the fused tracks block, as much of radar_data_fusion.FusedTrack as the TSD and the EICAS read:
    to_tsd_dict() (bearing and range from the aircraft, the type, hostile or not, the confidence, the sources, the
    id and the identity) and the threat for get_threat_tracks(). Positions are metres east, north and up of the
    aircraft, as the Python's were. The dictionary carries no velocity, as the Python's did not, so the TSD draws
    no vector on a fused track."""

    def __init__(self, record):
        self.track_id = record.track_id
        self.position_m = (record.x, record.y, record.z)
        self.velocity_ms = (record.velocity_east, record.velocity_north, record.velocity_up)
        self.confidence = record.confidence
        self.classification = record.classification.name
        self.identity = record.identity.name
        self.threat = record.threat.name
        self.sources = [name for flag, name in ((record.from_targeting, "targeting_radar"),
                                                 (record.from_aewc, "aewc_radar")) if flag]

    @property
    def range_m(self):
        x, y, z = self.position_m
        return math.sqrt(x * x + y * y + z * z)

    @property
    def range_nm(self):
        return self.range_m / 1852.0

    @property
    def bearing_deg(self):
        x, y, _ = self.position_m
        return math.degrees(math.atan2(x, y)) % 360.0

    def is_hostile(self):
        return self.threat == "HOSTILE"

    def to_tsd_dict(self):
        return {"bearing": self.bearing_deg, "range_nm": self.range_nm, "type": self.classification,
                "hostile": self.is_hostile(), "confidence": self.confidence, "sources": list(self.sources),
                "track_id": self.track_id, "identity": self.identity}


# ---- the mission computer's plan, in the dictionaries missionService.py returned ----

AFFILIATION_NAMES = {"FRIENDLY": "Friendly", "ENEMY": "Enemy", "NEUTRAL": "Neutral", "UNKNOWN": "Unknown"}
AFFILIATION_PREFIX = {"FRIENDLY": "F", "ENEMY": "E", "NEUTRAL": "N", "UNKNOWN": "U"}


# rwr_band enum names to defensiveService.BAND_NAMES' strings (and THREAT_DB's '?').
BAND_LETTERS = {"UNKNOWN": "?", "L": "L", "S": "S", "C": "C", "X": "X", "KU": "Ku", "K": "K", "KA": "Ka"}


def rwr_contact_dict(record):
    """RWRContact.to_dict() from a DEF_RWR_CONTACTS record: the id the Python gave the contact (FUS-<track>,
    ESM-<band>-<whole bearing>, SCEN-<number>), bearing and range to a tenth, the band's letters."""
    band = BAND_LETTERS.get(record.band.name, "?")
    if record.source.name == "ESM":
        contact_id = f"ESM-{band}-{record.id}"
    elif record.source.name == "SCENARIO":
        contact_id = f"SCEN-{record.id}"
    else:
        contact_id = f"FUS-{record.id}"
    return {"contact_id": contact_id, "bearing_deg": round(record.bearing, 1), "range_nm": round(record.range, 1),
            "band": band, "threat_type": record.threat_type.name, "priority": record.priority,
            "hostile": record.hostile}


def name_of(words):
    """Eight ASCII characters from four words, the first of each pair in the high byte, 0 padding."""
    chars = []
    for word in words:
        for code in ((word >> 8) & 0xFF, word & 0xFF):
            if code == 0:
                return "".join(chars)
            chars.append(chr(code))
    return "".join(chars)


def waypoint_dict(record, passed):
    """handleRoute.Waypoint.to_dict(): the keys the MFD's route tab and the TSD read; ete_min None once passed."""
    return {"id": record.id, "name": name_of((record.name_0, record.name_1, record.name_2, record.name_3)),
            "lat": record.latitude, "lon": record.longitude, "alt_ft": record.altitude, "type": record.type.name,
            "speed_kts": None, "fly_over": record.fly_over,
            "ete_min": None if passed or record.passed else record.ete}


def target_dict(record):
    """targeting.Target.to_dict(): the Python's T0001-style id, the kind and status by name."""
    tid = f"T{record.id:04d}"
    return {"id": tid, "type": record.kind.name, "position": (record.latitude, record.longitude, record.altitude),
            "priority": record.priority, "status": record.status.name, "track_quality": round(record.track_quality, 2),
            "weapon_system": None if record.weapon.name == "NONE" else record.weapon.name,
            "speed_kts": record.speed, "heading_deg": record.heading, "name": tid,
            "lat": record.latitude, "lon": record.longitude, "alt_ft": record.altitude}


def unit_dict(record):
    """orderOfBattle.Unit.to_dict(): an id by affiliation (E001, F001, N001), the kind and status by name, the
    position tuple the TSD projects; the capabilities list is not carried."""
    affiliation = record.affiliation.name
    return {"id": f"{AFFILIATION_PREFIX[affiliation]}{record.id:03d}", "type": record.kind.name,
            "affiliation": AFFILIATION_NAMES[affiliation],
            "position": (record.latitude, record.longitude, record.altitude), "capabilities": [],
            "status": record.status.name, "threat_level": record.threat_level, "speed_kts": record.speed,
            "heading_deg": record.heading}


class SystemsFeed:
    """Stands in for the systems the MFD's pages, the EICAS and the TSD poll."""

    def __init__(self, terminal, stale_after_s=STALE_AFTER_S, clock=time.time):
        self.terminal = terminal
        self.stale_after_s = stale_after_s
        self.clock = clock
        # (metres, level name) for the terrain picture; the window sets it from the radar feed's guidance.
        self.terrain = (None, "UNKNOWN")
        # The stores management status this terminal hears: the SMS display's relay; the MFD's is MFD_SMS_STORES (v1.27).
        self.stores_message = m.DspSmsStores
        # The objects the pages' getters return.
        self.gcas = SimpleNamespace(get_alerts=self.get_alerts)
        self.performance = SimpleNamespace(get_exceedances=self.get_exceedances)
        self.engine = SimpleNamespace(get_data=self.engine_data)
        self.comms = SimpleNamespace(get_data=self.comms_data)
        self.mission = SimpleNamespace(get_data=self.mission_data, get_oob=self.order_of_battle,
                                       get_nav_data=self.nav_data)
        self.radar_management = SimpleNamespace(radars={"tfr_radar": TerrainClearance(self),
                                                        "weather_radar": WeatherSeverity(self)})
        # What eicas.py polls beyond the MFD's getters.
        self.flight = FlightDataFeed(terminal, stale_after_s)
        self.fms = self.flight            # get_flightManagementSystem(): get_flight_data()
        self.fms_control = self.flight    # get_fms_control(): get_tactical_status()
        self.bit = SimpleNamespace(self_tests=[])  # BuiltInTestController(): no results until the avionics terminal
        self.defensive = SimpleNamespace(get_data=self.defensive_data, get_rwr_contacts=self.rwr_contacts)
        self.sensors = SimpleNamespace(get_data=self.sensor_data)
        self.power = SimpleNamespace(get_data=self.power_data)
        self.hydraulics = SimpleNamespace(get_status=self.hydraulics_data)
        self.ecs = SimpleNamespace(get_status=self.ecs_data)
        self.fusion = SimpleNamespace(get_threat_tracks=self.threat_tracks, get_fused_tracks=self.fused_tracks)

    def get_alerts(self):
        """GCAS.get_alerts(): the Python's alert dictionaries, rebuilt from the bits and values of MFD_GCAS_ALERTS."""
        message = self.terminal.fresh(m.BcastFcsGcasAlerts, self.stale_after_s)
        if message is None:
            return []
        p = message.payload
        now = self.clock()
        alerts = []
        if p.pullup:
            alerts.append({"severity": 1, "code": "PULLUP", "message": f"PULL UP  VS {p.vertical_speed:.0f} fpm", "ts": now})
        elif p.sink_rate:
            alerts.append({"severity": 1, "code": "SINK RATE", "message": f"SINK RATE  {p.vertical_speed:.0f} fpm",
                           "ts": now})
        if p.terrain:
            alerts.append({"severity": 1, "code": "TERRAIN", "message": f"TERRAIN  {p.terrain_clearance:.0f} ft clearance",
                           "ts": now})
        if p.alt_low:
            alerts.append({"severity": 2, "code": "ALT LOW", "message": f"ALT LOW  {p.altitude:.0f} ft", "ts": now})
        return alerts

    def get_exceedances(self):
        """PerformanceMonitor.get_exceedances(): one row per exceedance bit, with the magnitude the bus carries."""
        message = self.terminal.fresh(m.BcastFcsPerfStatus, self.stale_after_s)
        if message is None:
            return []
        p = message.payload
        values = {"g_force": p.g_force if _valid(p.g_ssm) else None,
                  "angle_of_attack": p.angle_of_attack if _valid(p.aoa_ssm) else None}
        flight = self.terminal.fresh(m.BcastFmsFlightData, self.stale_after_s)
        if flight is not None:
            f = flight.payload
            values["roll"] = f.roll if _valid(f.roll_ssm) else None
            values["pitch"] = f.pitch if _valid(f.pitch_ssm) else None
            values["vertical_speed"] = f.vertical_speed if _valid(f.vertical_speed_ssm) else None
        now = self.clock()
        out = []
        for bit, parameter, limit in LIMITS:
            if getattr(p, bit):
                value = values.get(parameter)
                out.append({"parameter": parameter, "value": round(abs(value), 2) if value is not None else float("nan"),
                            "limit": limit, "ts": now})
        return out

    def compass_points(self):
        """The Navigation page's cardinal points, [(letter, degrees clockwise from the top of the circle)]: the
        compass rose the FMS carries in BCAST_FMS_FLIGHT_DATA (v1.30), whose places turn with the heading. The frozen
        page drew four fixed letters and read nothing; here no letter is drawn while the bus does not vouch for it."""
        flight = self.terminal.fresh(m.BcastFmsFlightData, self.stale_after_s)
        if flight is None or not _valid(flight.payload.rose_ssm):
            return []
        p = flight.payload
        return [("N", p.rose_north), ("E", p.rose_east), ("S", p.rose_south), ("W", p.rose_west)]

    def nav_ring_range(self):
        """The Navigation page's range ring, in nautical miles: the scale the mission computer carries in
        BCAST_MSN_STATUS (`nav_range`, v1.31), or None while the message is stale or the scale is 0 (not vouched for),
        when the page draws no ring. The frozen page drew a fixed circle and read nothing."""
        status = self.mission_status()
        if status is None or status.payload.nav_range <= 0:
            return None
        return int(status.payload.nav_range)

    def engine_data(self):
        """EngineControlUnit.get_data(): the ECU's snapshot dictionary, from engine 1 of BCAST_ENG_ENGINE_STATUS.

        The Python simulated one engine and its pages show one; the first
        engine stands for it. Empty while the engine computer is silent or
        reports the engine as NO_COMPUTED_DATA, as the dictionary was empty
        before the ECU's first pass.
        """
        message = self.terminal.fresh(m.BcastEngEngineStatus, self.stale_after_s)
        if message is None or not _valid(message.payload.engine_1_ssm):
            return {}
        p = message.payload
        return {"thrust_pct": round(p.thrust_1, 2), "n1_pct": round(p.n1_1, 2), "n2_pct": round(p.n2_1, 2),
                "egt_c": round(p.egt_1, 1), "ff_kgh": round(p.fuel_flow_1, 1), "oil_psi": round(p.oil_pressure_1, 2),
                "oil_temp_c": round(p.oil_temperature_1, 2), "vibration": round(p.vibration_1, 3),
                "compressor_eff": round(p.compressor_efficiency_1, 2), "timestamp": self.clock()}

    def fuel_data(self):
        """The tanks of BCAST_ENG_FUEL_STATUS (FuelSystem.get_fuel_status()'s name-to-kg dictionary plus the monitor's
        flags), or empty while the engine computer is silent."""
        message = self.terminal.fresh(m.BcastEngFuelStatus, self.stale_after_s)
        if message is None:
            return {}
        p = message.payload
        return {"Main Left": p.main_left, "Main Right": p.main_right, "Center": p.center, "total": p.total,
                "burn_rate_kgh": p.burn_rate, "transferred_kg": p.transferred,
                "low": [name for name, bit in (("Main Left", p.low_left), ("Main Right", p.low_right),
                                               ("Center", p.low_center)) if bit],
                "critical": [name for name, bit in (("Main Left", p.critical_left), ("Main Right", p.critical_right),
                                                    ("Center", p.critical_center)) if bit],
                "leak_suspected": p.leak_suspected}

    def comms_data(self):
        """CommsService.get_data(): the radio, satcom and datalink dictionaries from the relayed COM_LINK_STATUS
        (MFD_COM_LINK_STATUS); empty until it arrives, when the MFD's page shows dashes as it did without the
        service."""
        link = self.terminal.fresh(m.MfdComLinkStatus, self.stale_after_s)
        if link is None:
            return {}
        p = link.payload
        connected = p.satcom_state.name == "CONNECTED"
        return {"radio": {"frequency": p.frequency, "mode": p.radio_mode.name, "volume": p.volume,
                          "squelch": p.squelch, "signal_strength": p.radio_signal, "active": p.radio_active},
                "satcom": {"connection_status": p.satcom_state.name.lower(),
                           "signal_strength": p.satcom_signal if connected else 0.0,
                           "data_rate_kbps": p.data_rate if connected else 0.0,
                           "latency_ms": p.latency if connected else 0.0,
                           "satellite_id": p.satellite_id if connected and p.satellite_id else None},
                "datalink": {"link_status": p.datalink_state.name.lower(), "mode": p.datalink_mode.name,
                             "channel": p.channel, "packets_sent": p.packets_sent,
                             "packets_received": p.packets_received, "error_rate": p.error_rate}}

    def mission_status(self):
        """The fresh BCAST_MSN_STATUS, or None while the mission computer is not heard."""
        return self.terminal.fresh(m.BcastMsnStatus, self.stale_after_s)

    def mission_plan(self):
        """The latest complete MSN_PLAN block, kept as long as the mission status is fresh: the plan is
        republished only when it changes (and every three seconds while a route is flown)."""
        if self.mission_status() is None:
            return None
        return self.terminal.latest_block(b.BcastMsnPlan)[0]

    def route_data(self):
        """RouteManager.get_nav_data(): the route as Waypoint dictionaries, the active index (the status's, which is
        fresher than the plan's), the active waypoint, the distance and bearing to it and the waypoints remaining;
        {"route": []} without the mission computer, when the TSD draws no waypoints, as with the service not
        running."""
        status = self.mission_status()
        plan = self.mission_plan()
        if status is None or plan is None:
            return {"route": []}
        s = status.payload
        route = [waypoint_dict(w, i < s.active_index) for i, w in enumerate(plan.waypoint)]
        active = route[s.active_index] if s.active_index < len(route) else None
        return {"route": route, "active_index": s.active_index, "active_waypoint": active,
                "distance_to_next_nm": round(s.distance_to_next, 1) if active is not None else None,
                "bearing_to_next_deg": round(s.bearing_to_next, 1) if active is not None else None,
                "waypoints_remaining": max(0, len(route) - s.active_index)}

    def defensive_data(self):
        """DefensiveService.get_data(): the countermeasures, the ECM mode, the contact count and the contacts, from
        the relayed DEF_STATUS (EICAS_DEF_STATUS) and the broadcast contacts block; nothing until the status arrives,
        when the EICAS shows its own defaults (full countermeasures, ECM standby, no contacts), as it did with the
        service not running."""
        message = self.terminal.fresh(m.EicasDefStatus, self.stale_after_s)
        if message is None:
            return {}
        p = message.payload
        return {"chaff_remaining": p.chaff_remaining, "flares_remaining": p.flares_remaining,
                "ecm_mode": p.ecm_mode.name, "jamming_active": p.jamming_active, "rwr_contacts": self.rwr_contacts(),
                "threat_count": p.contact_count}

    def sensor_data(self):
        """SensorService.get_data(): the health, the six sensors' states and the contact count from the relayed
        SNS_STATUS (EICAS_SNS_STATUS), the fused track count from the fused tracks block the EICAS already hears (the
        Python read it from the radar data fusion; ICD README section 2); nothing until the status arrives, when the
        EICAS reads the health as UNKNOWN and no fused tracks, as it did with the service not running."""
        message = self.terminal.fresh(m.EicasSnsStatus, self.stale_after_s)
        if message is None:
            return {}
        p = message.payload
        active = {"main_radar": p.main_radar_active, "terrain_following_radar": p.tfr_radar_active,
                  "lidar": p.lidar_active}
        passive = {"forward_looking_infrared": p.flir_active, "missile_approach_warning": p.maws_active,
                   "electronic_support_measures": p.esm_active}
        return {"active_sensors": {name: {"is_active": on} for name, on in active.items()},
                "passive_sensors": {name: {"is_active": on} for name, on in passive.items()},
                "fused_track_count": len(self.fused_tracks()), "sensor_contacts": [],
                "sensor_contact_count": p.contact_count, "health": p.health.name}

    def power_data(self):
        """PowerManagementSystem.get_data(): monitor()'s snapshot (the three batteries' charge, the generator output,
        the consumption and the balance, the bus voltages, frequency and power factor, the coolant and cabin
        temperatures) from the relayed PWR_STATUS (EICAS_PWR_STATUS), plus the component states the Python kept
        beside it; empty until the status arrives with a reading, as pms_data was before the first pass."""
        message = self.terminal.fresh(m.EicasPwrStatus, self.stale_after_s)
        if message is None or not message.payload.electrical_valid:
            return {}
        p = message.payload
        return {"main_battery_charge": p.main_battery_charge, "emergency_battery_charge": p.emergency_battery_charge,
                "apu_battery_charge": p.apu_battery_charge, "generator_output": p.generator_output,
                "total_power_consumption": p.total_power_consumption, "power_balance": p.power_balance,
                "main_bus_voltage": p.main_bus_voltage, "aux_bus_voltage": p.aux_bus_voltage,
                "generator_frequency": p.generator_frequency, "power_factor": p.power_factor,
                "coolant_temp_c": p.coolant_temp, "cabin_temp_c": p.cabin_temp,
                "generator_online": p.generator_online, "emergency_mode_active": p.emergency_mode_active,
                "apu_running": p.apu_running, "thermal_status": p.thermal_status.name}

    def system_readings(self):
        """What eicas.set_system_readings() takes from the terminals: the power management terminal's (v1.19: the main
        bus voltage as main_bus_v, the auxiliary 28 V bus as the essential bus ess_bus_v, the one generator's state as
        both generator rows gen1_ok and gen2_ok, online while its output is above zero), the hydraulics terminal's
        (v1.22: sys_a_psi the primary system, sys_b_psi the backup; no sys_c_psi) and the environmental control
        terminal's (v1.22: cabin_temp_c, and cabin_alt_ft as the pressure altitude of the cabin pressure), each from
        its relayed status while it is fresh and has a reading (ICD README section 2). set_system_readings marks each
        key valid, so they age out like everything else."""
        readings = {}
        message = self.terminal.fresh(m.EicasPwrStatus, self.stale_after_s)
        if message is not None and message.payload.electrical_valid:
            p = message.payload
            readings.update({"main_bus_v": p.main_bus_voltage, "ess_bus_v": p.aux_bus_voltage,
                             "gen1_ok": p.generator_online, "gen2_ok": p.generator_online})
        readings.update(self.hydraulic_readings())
        readings.update(self.ecs_readings())
        return readings

    def stores_status(self):
        """The stores management terminal's status (v1.26), relayed as DSP_SMS_STORES, while it is fresh; None
        otherwise."""
        message = self.terminal.fresh(self.stores_message, self.stale_after_s)
        return None if message is None else message.payload

    def stores_stations(self):
        """The eleven stations of the stores management terminal as sms.py's _Store fields: (name, weight_kg,
        qty, state, store_type) per station, None for a station with no store; None while the terminal is not
        heard."""
        p = self.stores_status()
        if p is None:
            return None
        out = []
        for n in range(1, STATIONS + 1):
            kind = getattr(p, f"station_{n}_kind").name
            if kind not in STORE_KINDS:
                out.append(None)
                continue
            name, weight_kg, store_type = STORE_KINDS[kind]
            out.append((name, weight_kg, getattr(p, f"station_{n}_qty"), getattr(p, f"station_{n}_state").name,
                        store_type))
        return out

    def cas_alerts(self):
        """The crew alert list (v1.25): the crew alerting terminal's (RT 26) decision, relayed as EICAS_CAS_ALERTS,
        as the frozen EICAS's alert dictionaries in its order; while the terminal is not heard, one caution saying
        so (fmofp_bus.cas_alerts.SILENT_TEXT), never an empty list that would read as no alerts."""
        message = self.terminal.fresh(m.EicasCasAlerts, self.stale_after_s)
        if message is None or not message.payload.computed:
            return cas_alerts.silent_list(self.clock())
        return cas_alerts.alert_list(message.payload, self.clock())

    def hydraulic_readings(self):
        """The hydraulic rows: SYS A the primary system's pressure, SYS B the backup's, from the relayed HYD_STATUS
        while it is fresh and has a reading. The EICAS models A and B from the load factor in its own poll; the
        window re-applies these right after each poll (app.make_eicas)."""
        message = self.terminal.fresh(m.EicasHydStatus, self.stale_after_s)
        if message is None or not message.payload.pressures_valid:
            return {}
        return {"sys_a_psi": message.payload.primary_psi, "sys_b_psi": message.payload.backup_psi,
                "sys_c_psi": message.payload.utility_psi}

    def ecs_readings(self):
        """The ECS rows: CAB TEMP the cabin temperature, CAB ALT the pressure altitude of the cabin pressure, from the
        relayed ECS_STATUS while it is fresh and has a reading, and OXY PSI the oxygen bottle's pressure (v1.39: the
        Python's OxygenControl models a concentration, so the pressure is the plant's)."""
        message = self.terminal.fresh(m.EicasEcsStatus, self.stale_after_s)
        if message is None or not message.payload.sensors_valid:
            return {}
        return {"cabin_temp_c": message.payload.temperature,
                "cabin_alt_ft": pressure_altitude_ft(message.payload.pressure),
                "oxy_psi": message.payload.oxygen_psi}

    def hydraulics_data(self):
        """HydraulicSystemController.get_status(), from the relayed HYD_STATUS: the active system's description (as
        hydrConfig.xml names it), the pressure status and both pressures; empty while the terminal is silent."""
        message = self.terminal.fresh(m.EicasHydStatus, self.stale_after_s)
        if message is None:
            return {}
        p = message.payload
        return {"active_system": HYDRAULIC_SYSTEM_NAMES[p.active_system.name],
                "pressure_status": p.pressure_status.name, "primary_psi": p.primary_psi,
                "backup_psi": p.backup_psi, "pressures_valid": p.pressures_valid}

    def ecs_data(self):
        """ECSControl.get_status(), from the relayed ECS_STATUS: the readings, the climate and oxygen sub-components'
        state, and what the three checks found; empty while the terminal is silent or has no reading, as the
        Python's getters answered None without a sensor source."""
        message = self.terminal.fresh(m.EicasEcsStatus, self.stale_after_s)
        if message is None or not message.payload.sensors_valid:
            return {}
        p = message.payload
        return {"temperature_c": p.temperature, "pressure_kpa": p.pressure, "air_quality_pct": p.air_quality,
                "climate": {"temperature": p.climate_temperature, "humidity": p.humidity},
                "oxygen": {"oxygen_level": p.oxygen_level, "generation_rate": p.oxygen_rate},
                "temperature_adjusting": p.temperature_adjusting, "pressure_adjusting": p.pressure_adjusting,
                "purification_active": p.purification_active}

    def avionics_data(self):
        """The avionics terminal's summary from the relayed AVN_STATUS (EICAS_AVN_STATUS): LRUStatusMonitor's
        overall_health(), its fault, forced and table counts (get_status()'s keys where it had them), whether the
        power-on self test is complete and the last initiated run's counts; empty until the status arrives with a
        bus health report behind it."""
        message = self.terminal.fresh(m.EicasAvnStatus, self.stale_after_s)
        if message is None or not message.payload.bus_health_valid:
            return {}
        p = message.payload
        return {"overall_health": p.overall_health.name, "lru_count": p.lru_count, "fault_count": p.fault_count,
                "forced_count": p.forced_count, "post_complete": p.post_complete, "ibit_runs": p.ibit_runs,
                "ibit_pass": p.ibit_pass, "ibit_fail": p.ibit_fail, "ibit_abort": p.ibit_abort}

    def lru_table(self):
        """The avionics terminal's LRU table from the relayed AVN_STATUS, one (id, health, forced) a slot: FAULT or
        DEGRADED from the slot masks, else OK; empty while the status is stale or has no bus health report behind it."""
        message = self.terminal.fresh(m.EicasAvnStatus, self.stale_after_s)
        if message is None or not message.payload.bus_health_valid:
            return []
        p = message.payload
        rows = []
        for slot in range(p.lru_count):
            name = LRU_IDS[slot] if slot < len(LRU_IDS) else f"SCENARIO-{slot - len(LRU_IDS) + 1}"
            health = ("FAULT" if p.lru_fault_mask >> slot & 1
                      else "DEGRADED" if p.lru_degraded_mask >> slot & 1 else "OK")
            rows.append((name, health, bool(p.lru_forced_mask >> slot & 1)))
        return rows

    def lru_text(self):
        """The LRU table as the panel under the EICAS prints it, six entries a line."""
        rows = self.lru_table()
        if not rows:
            return "LRU table: no data"
        cells = [f"{name} {health}{' (forced)' if forced else ''}" for name, health, forced in rows]
        return "LRU table\n" + "\n".join("   ".join(cells[i:i + 6]) for i in range(0, len(cells), 6))

    def bit_results(self):
        """The EICAS's BITS rows (v1.20): "<id>: <status>" for each self test of bitsConfig.xml, the status the
        worst of its three components' (FAIL over ABORT over PASS), from the relayed AVN_STATUS once the power-on
        self test is complete; empty before that and when the status is stale, so the display shows no row it
        cannot stand behind (ICD README section 2)."""
        message = self.terminal.fresh(m.EicasAvnStatus, self.stale_after_s)
        if message is None or not message.payload.post_complete:
            return []
        p = message.payload
        rows = []
        for test_id, results in (("POST-FCC", (p.post_fcc_cpu, p.post_fcc_memory, p.post_fcc_databus)),
                                 ("POST-NAV", (p.post_nav_cpu, p.post_nav_sensors, p.post_nav_gps_receiver))):
            names = {r.name for r in results}
            status = next((s for s in ("FAIL", "ABORT", "PENDING") if s in names), "PASS")
            rows.append(f"{test_id}: {status}")
        return rows

    def briefing(self):
        """The mission briefing's texts from the MSN_BRIEF relayed to the TSD (v1.42): {"objectives": [...],
        "rules": [...], "intelligence": [(key, value), ...]}; None while no briefing is heard. The mission computer
        republishes it every 300 frames, so it goes stale only when that stops."""
        block, _, age = self.terminal.latest_block(b.TsdMsnBrief)
        if block is None or age is None or age > BRIEF_STALE_S:
            return None
        return {"objectives": [_text(r, "text", 12) for r in block.objective],
                "rules": [_text(r, "text", 12) for r in block.roe],
                "intelligence": [(_text(r, "key", 4), _text(r, "text", 12)) for r in block.intelligence]}

    def briefing_text(self):
        """The briefing as the panel under the TSD prints it."""
        brief = self.briefing()
        if brief is None:
            return "Mission briefing: no data"
        lines = [f"Objective {i}: {text}" for i, text in enumerate(brief["objectives"], 1)]
        lines += [f"Rule {i}: {text}" for i, text in enumerate(brief["rules"], 1)]
        lines += [f"Intelligence {key}: {value}" for key, value in brief["intelligence"]]
        return "\n".join(["Mission briefing"] + lines) if lines else "Mission briefing: empty"

    def fused_tracks(self):
        """RadarDataFusion.get_fused_tracks(): the tracks of the last fused tracks block the bus delivered whole, while
        it is fresh; empty when the fusion is silent, as the Python's table was with the fusion not running."""
        block, _, age = self.terminal.latest_block(b.BcastRdrFusedTracks)
        if block is None or age is None or age > self.stale_after_s:
            return []
        return [FusedTrackView(record) for record in block.track]

    def threat_tracks(self):
        """RadarDataFusion.get_threat_tracks(): the fused tracks assessed HOSTILE (the EICAS counts them)."""
        return [track for track in self.fused_tracks() if track.is_hostile()]

    def fused_summary(self):
        """(tracks, hostile, epoch) of the last fused tracks block, or None while there is none."""
        block, _, age = self.terminal.latest_block(b.BcastRdrFusedTracks)
        if block is None or age is None or age > self.stale_after_s:
            return None
        return len(block.track), block.hostile_count, block.epoch

    def weather_severity(self):
        """(wind shear severity, turbulence category, microburst) of the last weather scan, as the names eicas.py
        grades, from BCAST_RDR_WX_SCAN; NONE, NONE, False while the radar is silent."""
        scan = self.terminal.fresh(m.BcastRdrWxScan, self.stale_after_s)
        if scan is None:
            return "NONE", "NONE", False
        p = scan.payload
        return p.max_shear.name, p.max_turbulence.name, bool(p.microburst)

    def engine_readings(self):
        """What eicas.set_engine_readings() takes: the oil pressure, oil temperature and vibration of engine 1 (the
        EICAS's ECU override copies them but never marks them valid: eicas.py left them UNKNOWN for want of a feed)
        and the fuel quantity and left-right balance of the tanks, which have no getter at all. Only what the bus
        vouches for is present; set_engine_readings marks each key valid, so they age out like everything else."""
        readings = {}
        engine = self.engine_data()
        if engine:
            readings.update(oil_psi=engine["oil_psi"], oil_temp_c=engine["oil_temp_c"], vib=engine["vibration"])
        fuel = self.fuel_data()
        if fuel:
            readings.update(total_kg=fuel["total"], balance_kg=fuel["Main Left"] - fuel["Main Right"])
        return readings

    def mission_data(self):
        """MissionService.get_data(): the position from the FMS flight data (as the service copied it), and from the
        mission computer the phase, the route (get_nav_data's dictionary), the targets by priority, the engaged
        ones and the order-of-battle summary. The position alone while the mission computer is not heard: the
        MFD then shows MISSION UNKNOWN and "No waypoints loaded", as with the service not running."""
        out = {}
        flight = self.terminal.fresh(m.BcastFmsFlightData, self.stale_after_s)
        if flight is not None and _valid(flight.payload.position_ssm):
            f = flight.payload
            position = {"lat": f.latitude, "lon": f.longitude}
            if _valid(f.altitude_ssm):
                position["alt_ft"] = f.altitude
            out["current_position"] = position
        status = self.mission_status()
        if status is None:
            return out
        s = status.payload
        plan = self.mission_plan()
        targets = [target_dict(t) for t in plan.target] if plan is not None else []
        out["phase"] = s.phase.name
        out["route"] = self.route_data()
        out["waypoints"] = out["route"]["route"]
        out["active_waypoint"] = s.active_index
        out["targets"] = targets
        out["engaged"] = [t for t in targets if t["status"] == "ENGAGED"]
        out["threats"] = []
        out["oob_summary"] = {"FRIENDLY": s.friendly_units, "ENEMY": s.enemy_units, "NEUTRAL": s.neutral_units}
        return out

    def order_of_battle(self):
        """MissionService.get_oob(): the summary counts and the units by affiliation (an unknown affiliation with
        the neutral ones, as the Python filed it); empty without the mission computer."""
        status = self.mission_status()
        plan = self.mission_plan()
        if status is None or plan is None:
            return {"summary": {}, "friendly": [], "enemy": [], "neutral": []}
        s = status.payload
        units = [unit_dict(u) for u in plan.unit]
        return {"summary": {"FRIENDLY": s.friendly_units, "ENEMY": s.enemy_units, "NEUTRAL": s.neutral_units},
                "friendly": [u for u in units if u["affiliation"] == "Friendly"],
                "enemy": [u for u in units if u["affiliation"] == "Enemy"],
                "neutral": [u for u in units if u["affiliation"] not in ("Friendly", "Enemy")]}

    def nav_data(self):
        """MissionService.get_nav_data(): the route for the TSD's waypoint symbols."""
        return self.route_data()

    def rwr_contacts(self):
        """DefensiveService.get_rwr_contacts(): the contacts of the last BCAST_DEF_RWR_CONTACTS block delivered whole,
        in its order (by priority), while it is fresh; none when the terminal is silent."""
        block, _, age = self.terminal.latest_block(b.BcastDefRwrContacts)
        if block is None or age is None or age > self.stale_after_s:
            return []
        return [rwr_contact_dict(record) for record in block.contact]

    def status_text(self):
        parts = []
        alerts = self.terminal.fresh(m.BcastFcsGcasAlerts, self.stale_after_s)
        if alerts is not None:
            text = f"GCAS {alerts.payload.status.name}"
            codes = [a["code"] for a in self.get_alerts()]
            if codes:
                text += " " + ",".join(codes)
            parts.append(text)
        exceedances = self.get_exceedances()
        if exceedances:
            parts.append("exceed " + ",".join(e["parameter"] for e in exceedances))
        defensive = self.defensive_data()
        if defensive:
            parts.append(f"DEF chaff {defensive['chaff_remaining']} flares {defensive['flares_remaining']} "
                         f"ECM {defensive['ecm_mode']} rwr {defensive['threat_count']}")
        sensors = self.sensor_data()
        if sensors:
            parts.append(f"SNS {sensors['health']} {sensors['fused_track_count']} fused "
                         f"{sensors['sensor_contact_count']} ctc")
        power = self.power_data()
        if power:
            text = (f"PWR gen {power['generator_output']:.0f} kW bal {power['power_balance']:+.0f} "
                    f"main {power['main_battery_charge']:.1f}% cool {power['coolant_temp_c']:.1f}C")
            if not power["generator_online"]:
                text += " GEN OFF"
            if power["emergency_mode_active"]:
                text += " EMERG"
            parts.append(text)
        hydraulics = self.hydraulics_data()
        if hydraulics and hydraulics["pressures_valid"]:
            parts.append(f"HYD {hydraulics['primary_psi']:.0f}/{hydraulics['backup_psi']:.0f} psi "
                         f"{hydraulics['active_system'].split()[0].upper()} {hydraulics['pressure_status']}")
        ecs = self.ecs_data()
        if ecs:
            parts.append(f"ECS {ecs['temperature_c']:.1f}C {ecs['pressure_kpa']:.1f}kPa "
                         f"O2 {ecs['oxygen']['oxygen_level']:.1f}%")
        avionics = self.avionics_data()
        if avionics:
            parts.append(f"AVN {avionics['overall_health']} {avionics['fault_count']}/{avionics['lru_count']} faults")
        position = self.mission_data().get("current_position")
        if position is not None:
            parts.append(f"pos {position['lat']:.4f} {position['lon']:.4f}")
        engine = self.engine_data()
        if engine:
            parts.append(f"ENG N1 {engine['n1_pct']:.1f}% EGT {engine['egt_c']:.0f}C")
        fuel = self.fuel_data()
        if fuel:
            text = f"fuel {fuel['total']:.0f} kg"
            if fuel["critical"]:
                text += " CRITICAL " + ",".join(fuel["critical"])
            elif fuel["low"]:
                text += " LOW " + ",".join(fuel["low"])
            if fuel["leak_suspected"]:
                text += " LEAK?"
            parts.append(text)
        fused = self.fused_summary()
        if fused is not None:
            parts.append(f"fused {fused[0]} ({fused[1]} hostile)")
        mission = self.mission_status()
        if mission is not None:
            s = mission.payload
            text = f"MSN {s.phase.name}"
            if s.route_active:
                text += f" wp {s.active_index + 1}/{s.waypoint_count}"
            if s.target_count:
                text += f" tgt {s.target_count}"
            parts.append(text)
        comms = self.comms_data()
        if comms:
            parts.append(f"COM radio {'ACTIVE' if comms['radio']['active'] else 'SQUELCH'} "
                         f"sat {comms['satcom']['connection_status']}")
        return "  ".join(parts) if parts else "FCS: no data"
