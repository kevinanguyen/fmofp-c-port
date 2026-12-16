#include <gtest/gtest.h>

#include <cmath>

#include <fmofp/fms/flight_management.hpp>
#include <fmofp/icd/messages.hpp>

namespace {

using fmofp::Status;
using fmofp::fms::apply_autopilot_targets;
using fmofp::fms::apply_thrust;
using fmofp::fms::Attitude;
using fmofp::fms::AttitudeRequest;
using fmofp::fms::AutopilotTargets;
using fmofp::fms::bearing_from_nose;
using fmofp::fms::energy_maneuverability;
using fmofp::fms::energy_state;
using fmofp::fms::EnergyMetrics;
using fmofp::fms::FlightManagement;
using fmofp::fms::limit_attitude;
using fmofp::fms::LimitedAttitude;
using fmofp::fms::mach_number;
using fmofp::fms::maneuver_request;
using fmofp::fms::profile;
using fmofp::fms::tactical_systems;
using fmofp::fms::ThrustState;
using fmofp::icd::CmdStatus;
using fmofp::icd::CountermeasuresState;
using fmofp::icd::FmsAttitudeCmd;
using fmofp::icd::FmsAttitudeIn;
using fmofp::icd::FmsControlCmd;
using fmofp::icd::FmsFlightMode;
using fmofp::icd::FmsFlightModeCmd;
using fmofp::icd::FmsManeuverCmd;
using fmofp::icd::FmsModeCmd;
using fmofp::icd::FmsNavSolution;
using fmofp::icd::FmsNavUpdateCmd;
using fmofp::icd::BcastPlantSensors;
using fmofp::icd::GearPosition;
using fmofp::icd::Maneuver;
using fmofp::icd::Ssm;
using fmofp::icd::TargetingState;
using fmofp::icd::TerminalState;
using fmofp::icd::WeaponsState;

TEST(Profiles, AreTheFlightProfilesOfFmsControl) {
    EXPECT_DOUBLE_EQ(30.0, profile(FmsFlightMode::NORMAL).max_bank_angle);
    EXPECT_DOUBLE_EQ(3.0, profile(FmsFlightMode::NORMAL).turn_rate_limit);
    EXPECT_DOUBLE_EQ(80.0, profile(FmsFlightMode::COMBAT).max_bank_angle);
    EXPECT_DOUBLE_EQ(9.0, profile(FmsFlightMode::COMBAT).max_g_force);
    EXPECT_DOUBLE_EQ(0.6, profile(FmsFlightMode::STEALTH).engine_power);
    EXPECT_DOUBLE_EQ(22.0, profile(FmsFlightMode::TRAINING).max_aoa);
    EXPECT_DOUBLE_EQ(85.0, profile(FmsFlightMode::EMERGENCY).max_pitch_angle);
    EXPECT_DOUBLE_EQ(25.0, profile(FmsFlightMode::EMERGENCY).turn_rate_limit);

    const auto combat = tactical_systems(FmsFlightMode::COMBAT);
    EXPECT_EQ(CountermeasuresState::READY, combat.countermeasures);
    EXPECT_EQ(TargetingState::ACTIVE, combat.targeting);
    EXPECT_EQ(WeaponsState::ARMED, combat.weapons);
    EXPECT_FALSE(combat.stealth_mode);
    const auto stealth = tactical_systems(FmsFlightMode::STEALTH);
    EXPECT_EQ(CountermeasuresState::PASSIVE, stealth.countermeasures);
    EXPECT_TRUE(stealth.stealth_mode);
    const auto emergency = tactical_systems(FmsFlightMode::EMERGENCY);
    EXPECT_EQ(CountermeasuresState::ACTIVE, emergency.countermeasures);
    EXPECT_EQ(TargetingState::READY, emergency.targeting);
    EXPECT_EQ(WeaponsState::READY, emergency.weapons);
    const auto training = tactical_systems(FmsFlightMode::TRAINING);
    EXPECT_EQ(CountermeasuresState::STANDBY, training.countermeasures);
    EXPECT_EQ(WeaponsState::SAFE, training.weapons);
}

TEST(LimitAttitude, HoldsEachValueToTheProfileAndSaysWhich) {
    // BREAK_RIGHT in NORMAL: roll 60 -> 30, roll rate 40 -> 9, yaw rate 10 -> 3.
    AttitudeRequest r;
    r.roll_present = r.roll_rate_present = r.yaw_rate_present = true;
    r.value.roll = 60.0;
    r.value.roll_rate = 40.0;
    r.value.yaw_rate = 10.0;
    const Attitude current{2.0, 1.5, 270.0, 0.0, 0.0, 0.0};
    LimitedAttitude l = limit_attitude(r, current, profile(FmsFlightMode::NORMAL));
    EXPECT_DOUBLE_EQ(30.0, l.applied.roll);
    EXPECT_DOUBLE_EQ(9.0, l.applied.roll_rate);
    EXPECT_DOUBLE_EQ(3.0, l.applied.yaw_rate);
    EXPECT_DOUBLE_EQ(1.5, l.applied.pitch);  // absent: the current value
    EXPECT_DOUBLE_EQ(270.0, l.applied.yaw);
    EXPECT_DOUBLE_EQ(0.0, l.applied.pitch_rate);
    EXPECT_TRUE(l.bank_limited);
    EXPECT_TRUE(l.roll_rate_limited);
    EXPECT_TRUE(l.yaw_rate_limited);
    EXPECT_FALSE(l.pitch_limited);
    EXPECT_FALSE(l.pitch_rate_limited);

    // The same in COMBAT fits the envelope.
    l = limit_attitude(r, current, profile(FmsFlightMode::COMBAT));
    EXPECT_DOUBLE_EQ(60.0, l.applied.roll);
    EXPECT_DOUBLE_EQ(40.0, l.applied.roll_rate);
    EXPECT_DOUBLE_EQ(10.0, l.applied.yaw_rate);
    EXPECT_FALSE(l.bank_limited || l.roll_rate_limited || l.yaw_rate_limited);

    // Limits keep the sign; a current value over the limit is limited too.
    AttitudeRequest left;
    left.pitch_present = left.pitch_rate_present = true;
    left.value.pitch = -50.0;
    left.value.pitch_rate = -100.0;
    l = limit_attitude(left, Attitude{-40.0, 0.0, 0.0, 0.0, 0.0, 0.0}, profile(FmsFlightMode::NORMAL));
    EXPECT_DOUBLE_EQ(-20.0, l.applied.pitch);
    EXPECT_DOUBLE_EQ(-6.0, l.applied.pitch_rate);
    EXPECT_DOUBLE_EQ(-30.0, l.applied.roll);
    EXPECT_TRUE(l.pitch_limited && l.pitch_rate_limited && l.bank_limited);
}

TEST(Thrust, FollowsSetThrustIncludingTheAfterburnerThatNeverLights) {
    ThrustState t;
    EXPECT_DOUBLE_EQ(0.5, t.thrust);
    EXPECT_EQ(50, t.throttle_position);
    // Without the afterburner the most it allows is 0.9, and 0.9 is not above 0.9,
    // so set_thrust alone can never light it.
    EXPECT_DOUBLE_EQ(0.9, apply_thrust(t, 0.95));
    EXPECT_EQ(90, t.throttle_position);
    EXPECT_FALSE(t.afterburner);
    EXPECT_DOUBLE_EQ(0.1, apply_thrust(t, 0.0));
    EXPECT_EQ(10, t.throttle_position);
    EXPECT_DOUBLE_EQ(0.29, apply_thrust(t, 0.29));
    EXPECT_EQ(28, t.throttle_position);  // int(28.999999999999996), as in Python
    // Lit by other means, it stays lit down to 0.85 and allows 1.0.
    t.afterburner = true;
    EXPECT_DOUBLE_EQ(1.0, apply_thrust(t, 1.2));
    EXPECT_TRUE(t.afterburner);
    EXPECT_DOUBLE_EQ(0.87, apply_thrust(t, 0.87));
    EXPECT_TRUE(t.afterburner);
    EXPECT_DOUBLE_EQ(0.84, apply_thrust(t, 0.84));
    EXPECT_FALSE(t.afterburner);
}

TEST(Autopilot, LimitsThePresentTargetsAsSetAutopilotTargets) {
    AutopilotTargets t;
    FmsNavUpdateCmd cmd{};
    cmd.altitude_present = cmd.airspeed_present = cmd.heading_present = cmd.vertical_speed_present = true;
    cmd.altitude = 70000.0;
    cmd.airspeed = 50.0;
    cmd.heading = 725.0;
    cmd.vertical_speed = -9000.0;
    apply_autopilot_targets(t, cmd);
    EXPECT_DOUBLE_EQ(60000.0, t.altitude_ft);
    EXPECT_DOUBLE_EQ(100.0, t.airspeed_kt);
    EXPECT_DOUBLE_EQ(5.0, t.heading_deg);
    EXPECT_DOUBLE_EQ(-8000.0, t.vertical_speed_fpm);
    FmsNavUpdateCmd only_heading{};
    only_heading.heading_present = true;
    only_heading.heading = -10.0;
    apply_autopilot_targets(t, only_heading);
    EXPECT_DOUBLE_EQ(350.0, t.heading_deg);
    EXPECT_DOUBLE_EQ(60000.0, t.altitude_ft);  // absent: unchanged
}

TEST(Maneuvers, AreTheRequestsExecuteManeuverMakes) {
    AttitudeRequest r;
    EXPECT_EQ(CmdStatus::COMPLETED, maneuver_request(Maneuver::BREAK_LEFT, 0.0, profile(FmsFlightMode::NORMAL), r));
    EXPECT_TRUE(r.roll_present && r.roll_rate_present && r.yaw_rate_present && !r.pitch_present);
    EXPECT_DOUBLE_EQ(-60.0, r.value.roll);
    EXPECT_DOUBLE_EQ(-40.0, r.value.roll_rate);
    EXPECT_DOUBLE_EQ(-10.0, r.value.yaw_rate);
    EXPECT_EQ(CmdStatus::COMPLETED, maneuver_request(Maneuver::MAXIMUM_CLIMB, 0.0, profile(FmsFlightMode::TRAINING), r));
    EXPECT_DOUBLE_EQ(45.0, r.value.pitch);
    EXPECT_EQ(CmdStatus::COMPLETED, maneuver_request(Maneuver::DIVE, 0.0, profile(FmsFlightMode::NORMAL), r));
    EXPECT_DOUBLE_EQ(-30.0, r.value.pitch);  // the default angle
    EXPECT_EQ(CmdStatus::COMPLETED, maneuver_request(Maneuver::DIVE, -12.5, profile(FmsFlightMode::NORMAL), r));
    EXPECT_DOUBLE_EQ(-12.5, r.value.pitch);
    EXPECT_EQ(CmdStatus::COMPLETED,
              maneuver_request(Maneuver::DEFENSIVE_SPLIT_S, 0.0, profile(FmsFlightMode::NORMAL), r));
    EXPECT_DOUBLE_EQ(180.0, r.value.roll);
    EXPECT_DOUBLE_EQ(-80.0, r.value.pitch);
    EXPECT_EQ(CmdStatus::NOT_IMPLEMENTED, maneuver_request(Maneuver::BARREL_ROLL, 0.0, profile(FmsFlightMode::NORMAL), r));
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, maneuver_request(Maneuver::NONE, 0.0, profile(FmsFlightMode::NORMAL), r));
}

TEST(Derived, MachEnergyStateAndEnergyManeuverability) {
    EXPECT_DOUBLE_EQ(450.0 / (661.4788 * 0.98), mach_number(450.0));
    // 450 kt at 30 000 ft: kinetic 0.5 x 15000 x 231.498^2, potential 15000 x 9.81 x 9144.
    const double v = 450.0 * 0.51444;
    const double expected = (0.5 * 15000.0 * v * v + 15000.0 * 9.81 * 30000.0 * 0.3048) / 1e10 * 100.0;
    EXPECT_DOUBLE_EQ(expected, energy_state(450.0, 30000.0));
    EXPECT_LT(energy_state(1000.0, 60000.0), 100.0);  // the envelope never reaches the cap
    EXPECT_DOUBLE_EQ(100.0, energy_state(5000.0, 60000.0));  // but the cap is there

    const EnergyMetrics m = energy_maneuverability(30000.0, 450.0, 2.0, profile(FmsFlightMode::COMBAT));
    const double rho = 1.225 * std::exp(-30000.0 * 0.3048 / 10000.0);
    const double drag = 0.5 * rho * v * v * (0.02 + 0.02) * 30.0;
    const double weight = 15000.0 * 9.81;
    EXPECT_NEAR(v * (150000.0 - drag) / weight, m.specific_excess_power, 1e-9);
    const double twr = 150000.0 / weight;
    EXPECT_NEAR(9.81 * std::sqrt(twr * twr - 1.0) / v * 180.0 / 3.141592653589793, m.max_sustained_turn_rate, 1e-9);
    EXPECT_NEAR(9.81 * std::sqrt(81.0 - 1.0) / v * 180.0 / 3.141592653589793, m.max_instantaneous_turn_rate, 1e-9);
    EXPECT_NEAR(m.specific_excess_power * 196.85, m.max_climb_rate_fpm, 1e-9);
    EXPECT_NEAR(m.specific_excess_power * 10.0, m.energy_advantage, 1e-9);
    // NORMAL's 0.7 engine power gives a thrust/weight ratio below 1: no sustained turn.
    EXPECT_DOUBLE_EQ(0.0, energy_maneuverability(30000.0, 450.0, 2.0, profile(FmsFlightMode::NORMAL)).max_sustained_turn_rate);
}

BcastPlantSensors sensors() {
    BcastPlantSensors s{};
    for (Ssm* ssm : {&s.payload.altitude_ssm, &s.payload.airspeed_ssm, &s.payload.pitch_ssm, &s.payload.roll_ssm,
                     &s.payload.heading_ssm, &s.payload.vertical_speed_ssm, &s.payload.aoa_ssm, &s.payload.g_ssm}) {
        *ssm = Ssm::NORMAL;
    }
    s.payload.altitude = 30000.0;
    s.payload.airspeed = 450.0;
    s.payload.heading = 90.0;
    s.payload.vertical_speed = -300.0;
    s.payload.angle_of_attack = 2.0;
    s.payload.g_force = 1.0;
    return s;
}

FmsAttitudeIn attitude(double roll, double pitch, double yaw) {
    FmsAttitudeIn a{};
    a.payload.roll_ssm = a.payload.pitch_ssm = a.payload.yaw_ssm = Ssm::NORMAL;
    a.payload.roll = roll;
    a.payload.pitch = pitch;
    a.payload.yaw = yaw;
    return a;
}

FmsNavSolution nav(double lat, double lon, double alt) {
    FmsNavSolution n{};
    n.payload.position_ssm = n.payload.altitude_ssm = Ssm::NORMAL;
    n.payload.gps_valid = true;
    n.payload.latitude = lat;
    n.payload.longitude = lon;
    n.payload.altitude = alt;
    return n;
}

TEST(FlightManagement, FlightDataFollowsItsInputsAndTheirValidity) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    EXPECT_EQ(TerminalState::INITIALIZING, fm.state());
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().airspeed_ssm);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.attitude_status().roll_ssm);
    EXPECT_EQ(CmdStatus::NONE, fm.attitude_status().status);
    EXPECT_DOUBLE_EQ(30000.0, fm.nav_update_status().altitude);  // the Python's initial targets
    EXPECT_DOUBLE_EQ(450.0, fm.nav_update_status().airspeed);
    EXPECT_DOUBLE_EQ(0.5, fm.control_status().thrust);
    EXPECT_EQ(GearPosition::UP, fm.control_status().gear);

    const BcastPlantSensors s = sensors();
    const FmsAttitudeIn a = attitude(-10.0, 2.5, -90.0);
    const FmsNavSolution n = nav(0.01, 0.02, 29950.0);
    fm.step(&s, &a, &n, 1);
    EXPECT_EQ(TerminalState::NORMAL, fm.state());
    const auto& d = fm.flight_data();
    EXPECT_EQ(Ssm::NORMAL, d.roll_ssm);
    EXPECT_DOUBLE_EQ(-10.0, d.roll);
    EXPECT_DOUBLE_EQ(2.5, d.pitch);
    EXPECT_DOUBLE_EQ(90.0, d.heading);
    EXPECT_DOUBLE_EQ(450.0, d.airspeed);
    EXPECT_DOUBLE_EQ(450.0, d.ground_speed);
    EXPECT_DOUBLE_EQ(mach_number(450.0), d.mach);
    EXPECT_DOUBLE_EQ(30000.0, d.altitude);
    EXPECT_DOUBLE_EQ(29950.0, d.nav_altitude);
    EXPECT_DOUBLE_EQ(0.01, d.latitude);
    EXPECT_DOUBLE_EQ(0.02, d.longitude);
    EXPECT_EQ(Ssm::NORMAL, d.position_ssm);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, d.track_ssm);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, d.sideslip_ssm);
    EXPECT_EQ(Ssm::NORMAL, d.energy_ssm);
    EXPECT_DOUBLE_EQ(energy_state(450.0, 29950.0), d.energy_state);
    EXPECT_EQ(Ssm::NORMAL, fm.energy().ssm);
    EXPECT_EQ(FmsFlightMode::NORMAL, d.flight_mode);

    // The attitude stops: its fields go NCD after three frames, the rest stays.
    fm.step(&s, nullptr, nullptr, 2);
    fm.step(&s, nullptr, nullptr, 3);
    EXPECT_EQ(Ssm::NORMAL, fm.flight_data().roll_ssm);
    fm.step(&s, nullptr, nullptr, 4);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().roll_ssm);
    EXPECT_EQ(Ssm::NORMAL, fm.flight_data().airspeed_ssm);
    EXPECT_EQ(Ssm::NORMAL, fm.flight_data().position_ssm);  // 10 Hz: fresh for 15 frames
    for (std::uint32_t frame = 5; frame <= 16; ++frame) {
        fm.step(&s, nullptr, nullptr, frame);
    }
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().position_ssm);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().energy_ssm);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.energy().ssm);

    // The sensors stop: DEGRADED, and NORMAL again when they return.
    fm.step(nullptr, nullptr, nullptr, 17);
    fm.step(nullptr, nullptr, nullptr, 18);
    fm.step(nullptr, nullptr, nullptr, 19);
    EXPECT_EQ(TerminalState::DEGRADED, fm.state());
    fm.step(&s, nullptr, nullptr, 20);
    EXPECT_EQ(TerminalState::NORMAL, fm.state());
}

TEST(CompassRose, BearingFromNoseWrapsIntoZeroTo360) {
    EXPECT_DOUBLE_EQ(270.0, bearing_from_nose(0.0, 90.0));    // a negative difference
    EXPECT_DOUBLE_EQ(0.0, bearing_from_nose(90.0, 90.0));
    EXPECT_DOUBLE_EQ(10.0, bearing_from_nose(0.0, 350.0));
    EXPECT_DOUBLE_EQ(0.0, bearing_from_nose(360.0, 0.0));     // 360 is 0
    EXPECT_DOUBLE_EQ(0.0, bearing_from_nose(0.0, 360.0));
    EXPECT_DOUBLE_EQ(0.0, bearing_from_nose(720.0, 0.0));     // a turn and more
    EXPECT_DOUBLE_EQ(90.0, bearing_from_nose(810.0, 0.0));
    EXPECT_DOUBLE_EQ(270.0, bearing_from_nose(0.0, 450.0));
    EXPECT_DOUBLE_EQ(350.0, bearing_from_nose(-10.0, 0.0));
    EXPECT_DOUBLE_EQ(350.0, bearing_from_nose(-370.0, 0.0));
    const double b = bearing_from_nose(0.0, 1e-17);  // rounds up to 360 before the wrap's guard
    EXPECT_GE(b, 0.0);
    EXPECT_LT(b, 360.0);
}

TEST(CompassRose, FollowsTheHeadingInTheFlightData) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().rose_ssm);  // no heading yet

    BcastPlantSensors s = sensors();
    std::uint32_t frame = 1;
    const auto fly = [&](double heading) {
        s.payload.heading = heading;
        fm.step(&s, nullptr, nullptr, frame++);
        return fm.flight_data();
    };

    auto d = fly(0.0);
    EXPECT_EQ(Ssm::NORMAL, d.rose_ssm);
    EXPECT_DOUBLE_EQ(0.0, d.rose_north);
    EXPECT_DOUBLE_EQ(90.0, d.rose_east);
    EXPECT_DOUBLE_EQ(180.0, d.rose_south);
    EXPECT_DOUBLE_EQ(270.0, d.rose_west);

    d = fly(90.0);
    EXPECT_EQ(Ssm::NORMAL, d.rose_ssm);
    EXPECT_DOUBLE_EQ(270.0, d.rose_north);
    EXPECT_DOUBLE_EQ(0.0, d.rose_east);
    EXPECT_DOUBLE_EQ(90.0, d.rose_south);
    EXPECT_DOUBLE_EQ(180.0, d.rose_west);

    d = fly(350.0);
    EXPECT_EQ(Ssm::NORMAL, d.rose_ssm);
    EXPECT_DOUBLE_EQ(10.0, d.rose_north);
    EXPECT_DOUBLE_EQ(100.0, d.rose_east);

    // A heading the sensors do not vouch for: nothing vouched for, and the fields at zero.
    s.payload.heading_ssm = Ssm::NO_COMPUTED_DATA;
    d = fly(45.0);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, d.rose_ssm);
    EXPECT_DOUBLE_EQ(0.0, d.rose_north);
    s.payload.heading_ssm = Ssm::NORMAL;
    EXPECT_EQ(Ssm::NORMAL, fly(45.0).rose_ssm);

    // The sensors stop: the rose goes stale with them after three frames.
    const std::uint32_t last = frame - 1;
    fm.step(nullptr, nullptr, nullptr, last + 1);
    fm.step(nullptr, nullptr, nullptr, last + 2);
    EXPECT_EQ(Ssm::NORMAL, fm.flight_data().rose_ssm);
    fm.step(nullptr, nullptr, nullptr, last + 3);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().rose_ssm);
}

TEST(FlightManagement, CommandsFollowTheSequenceRuleAndTheModeInForce) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    const BcastPlantSensors s = sensors();
    const FmsAttitudeIn a = attitude(5.0, 1.0, 0.0);
    fm.step(&s, &a, nullptr, 1);

    // A maneuver in NORMAL is limited; absent fields keep the measured attitude.
    FmsManeuverCmd m{};
    m.cmd_seq = 1;
    m.maneuver = Maneuver::BREAK_RIGHT;
    fm.command_maneuver(m);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.maneuver_status().status);
    EXPECT_EQ(Maneuver::BREAK_RIGHT, fm.maneuver_status().maneuver);
    EXPECT_EQ(1, fm.maneuver_status().last_cmd_seq);
    EXPECT_DOUBLE_EQ(30.0, fm.attitude_status().roll);
    EXPECT_DOUBLE_EQ(1.0, fm.attitude_status().pitch);
    EXPECT_DOUBLE_EQ(9.0, fm.attitude_status().roll_rate);
    EXPECT_DOUBLE_EQ(3.0, fm.attitude_status().yaw_rate);
    EXPECT_TRUE(fm.attitude_status().bank_limited);
    EXPECT_EQ(Ssm::NORMAL, fm.attitude_status().roll_ssm);
    EXPECT_EQ(0, fm.attitude_status().last_cmd_seq);  // that is FMS_ATTITUDE_CMD's

    // The same seq again is ignored; BARREL_ROLL is not implemented and changes nothing.
    m.maneuver = Maneuver::BARREL_ROLL;
    fm.command_maneuver(m);
    EXPECT_EQ(Maneuver::BREAK_RIGHT, fm.maneuver_status().maneuver);
    m.cmd_seq = 2;
    fm.command_maneuver(m);
    EXPECT_EQ(CmdStatus::NOT_IMPLEMENTED, fm.maneuver_status().status);
    EXPECT_DOUBLE_EQ(30.0, fm.attitude_status().roll);

    // COMBAT: the flight mode command changes the limits and the tactical systems.
    FmsFlightModeCmd mode{};
    mode.cmd_seq = 1;
    mode.flight_mode = FmsFlightMode::COMBAT;
    fm.command_flight_mode(mode);
    fm.step(&s, &a, nullptr, 2);
    EXPECT_EQ(FmsFlightMode::COMBAT, fm.status().flight_mode);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.status().flight_mode_status);
    EXPECT_EQ(1, fm.status().flight_mode_cmd_seq);
    EXPECT_EQ(WeaponsState::ARMED, fm.status().weapons);
    EXPECT_EQ(FmsFlightMode::COMBAT, fm.flight_data().flight_mode);
    FmsAttitudeCmd att{};
    att.cmd_seq = 1;
    att.roll_present = att.pitch_present = att.roll_rate_present = true;
    att.roll = 45.0;
    att.pitch = 10.0;
    att.roll_rate = 50.0;
    fm.command_attitude(att);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.attitude_status().status);
    EXPECT_EQ(1, fm.attitude_status().last_cmd_seq);
    EXPECT_DOUBLE_EQ(45.0, fm.attitude_status().roll);
    EXPECT_DOUBLE_EQ(10.0, fm.attitude_status().pitch);
    EXPECT_DOUBLE_EQ(50.0, fm.attitude_status().roll_rate);
    EXPECT_DOUBLE_EQ(0.0, fm.attitude_status().yaw_rate);  // rates not sent are 0, the idle value
    EXPECT_FALSE(fm.attitude_status().bank_limited || fm.attitude_status().roll_rate_limited);

    // Autopilot targets and thrust/gear.
    FmsNavUpdateCmd nav_cmd{};
    nav_cmd.cmd_seq = 1;
    nav_cmd.altitude_present = nav_cmd.airspeed_present = true;
    nav_cmd.altitude = 70000.0;
    nav_cmd.airspeed = 50.0;
    fm.command_nav_update(nav_cmd);
    fm.step(&s, &a, nullptr, 3);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.nav_update_status().status);
    EXPECT_DOUBLE_EQ(60000.0, fm.nav_update_status().altitude);
    EXPECT_DOUBLE_EQ(100.0, fm.nav_update_status().airspeed);
    EXPECT_DOUBLE_EQ(0.0, fm.nav_update_status().heading);
    FmsControlCmd ctl{};
    ctl.cmd_seq = 1;
    ctl.thrust_present = ctl.gear_present = true;
    ctl.thrust = 0.95;
    ctl.gear = GearPosition::DOWN;
    fm.command_control(ctl);
    fm.step(&s, &a, nullptr, 4);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.control_status().status);
    EXPECT_DOUBLE_EQ(0.9, fm.control_status().thrust);
    EXPECT_EQ(90, fm.control_status().throttle_position);
    EXPECT_FALSE(fm.control_status().afterburner);
    EXPECT_EQ(GearPosition::DOWN, fm.control_status().gear);
    ctl.cmd_seq = 2;
    ctl.gear = GearPosition::IN_TRANSIT;
    fm.command_control(ctl);
    fm.step(&s, &a, nullptr, 5);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fm.control_status().status);
    EXPECT_EQ(GearPosition::DOWN, fm.control_status().gear);  // nothing applied
    EXPECT_DOUBLE_EQ(0.9, fm.control_status().thrust);

    // Terminal state commands.
    FmsModeCmd tcmd{};
    tcmd.cmd_seq = 1;
    tcmd.requested_state = TerminalState::FAILURE;
    fm.command_mode(tcmd);
    EXPECT_TRUE(fm.status().cmd_rejected);
    EXPECT_EQ(TerminalState::NORMAL, fm.state());
    tcmd.cmd_seq = 2;
    tcmd.requested_state = TerminalState::MAINTENANCE;
    fm.command_mode(tcmd);
    EXPECT_FALSE(fm.status().cmd_rejected);
    EXPECT_EQ(TerminalState::MAINTENANCE, fm.state());
}

// C24.1: a command with none of its fields present asks for nothing and is refused, not COMPLETED, and leaves
// what is in force alone (the Python reported SUCCESS and echoed the attitude back).
// An undefined maneuver was refused but echoed in the status; the status reports NONE for it now.
TEST(FlightManagement, AnUndefinedManeuverIsRefusedAndNotEchoed) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    FmsManeuverCmd m{};
    m.cmd_seq = 1;
    m.maneuver = static_cast<Maneuver>(250);
    ASSERT_FALSE(fmofp::icd::is_valid(m.maneuver));
    fm.command_maneuver(m);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fm.maneuver_status().status);
    EXPECT_EQ(Maneuver::NONE, fm.maneuver_status().maneuver);
    EXPECT_EQ(1, fm.maneuver_status().last_cmd_seq);
}

TEST(FlightManagement, AttitudeCommandsAreHeldUntilReleased) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    const BcastPlantSensors s = sensors();
    const FmsAttitudeIn a = attitude(5.0, 1.0, 0.0);
    fm.step(&s, &a, nullptr, 1);

    FmsAttitudeCmd c{};
    c.cmd_seq = 1;
    c.roll_present = true;
    c.roll = 20.0;
    fm.command_attitude(c);
    EXPECT_TRUE(fm.attitude_status().roll_engaged);
    EXPECT_FALSE(fm.attitude_status().pitch_engaged) << "not named";

    // A second axis leaves the first held, at its value and not at the measured one.
    c = FmsAttitudeCmd{};
    c.cmd_seq = 2;
    c.pitch_present = true;
    c.pitch = 4.0;
    fm.command_attitude(c);
    EXPECT_TRUE(fm.attitude_status().roll_engaged);
    EXPECT_TRUE(fm.attitude_status().pitch_engaged);
    EXPECT_DOUBLE_EQ(20.0, fm.attitude_status().roll);

    c = FmsAttitudeCmd{};
    c.cmd_seq = 3;
    c.disengage = true;
    c.roll_present = true;
    fm.command_attitude(c);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.attitude_status().status);
    EXPECT_FALSE(fm.attitude_status().roll_engaged);
    EXPECT_TRUE(fm.attitude_status().pitch_engaged) << "only the axis named";
    c = FmsAttitudeCmd{};
    c.cmd_seq = 4;
    c.disengage = true;
    fm.command_attitude(c);
    EXPECT_FALSE(fm.attitude_status().pitch_engaged) << "none named: all";
}

TEST(FlightManagement, ARateAloneRollsToTheEnvelopesLimitAndAYawRateIsHeld) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    const BcastPlantSensors s = sensors();
    const FmsAttitudeIn a = attitude(5.0, 1.0, 0.0);
    fm.step(&s, &a, nullptr, 1);

    FmsAttitudeCmd c{};
    c.cmd_seq = 1;
    c.roll_rate_present = true;
    c.roll_rate = -5.0;
    c.yaw_rate_present = true;
    c.yaw_rate = 2.0;
    fm.command_attitude(c);
    EXPECT_TRUE(fm.attitude_status().roll_engaged);
    EXPECT_TRUE(fm.attitude_status().roll_rate_engaged);
    EXPECT_DOUBLE_EQ(-30.0, fm.attitude_status().roll) << "NORMAL's bank limit";
    EXPECT_FALSE(fm.attitude_status().yaw_engaged) << "no yaw angle";
    EXPECT_TRUE(fm.attitude_status().yaw_rate_engaged);

    c = FmsAttitudeCmd{};
    c.cmd_seq = 2;
    c.pitch_present = true;
    fm.command_attitude(c);
    EXPECT_TRUE(fm.attitude_status().yaw_rate_engaged) << "pitch says nothing about the turn";
    c = FmsAttitudeCmd{};
    c.cmd_seq = 3;
    c.roll_present = true;
    fm.command_attitude(c);
    EXPECT_FALSE(fm.attitude_status().yaw_rate_engaged) << "levelling the wings ends the turn";
    EXPECT_DOUBLE_EQ(0.0, fm.attitude_status().yaw_rate);
}

TEST(FlightManagement, ATighterFlightModeBindsWhatIsHeld) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    FmsFlightModeCmd mode{};
    mode.cmd_seq = 1;
    mode.flight_mode = FmsFlightMode::COMBAT;
    fm.command_flight_mode(mode);
    FmsAttitudeCmd c{};
    c.cmd_seq = 1;
    c.roll_present = true;
    c.roll = 70.0;
    fm.command_attitude(c);
    ASSERT_DOUBLE_EQ(70.0, fm.attitude_status().roll);
    mode.cmd_seq = 2;
    mode.flight_mode = FmsFlightMode::NORMAL;
    fm.command_flight_mode(mode);
    EXPECT_DOUBLE_EQ(30.0, fm.attitude_status().roll);
    EXPECT_TRUE(fm.attitude_status().bank_limited);
    EXPECT_TRUE(fm.attitude_status().roll_engaged);
}

TEST(FlightManagement, TheLastCommandOwnsTheAxisBetweenAttitudeAndAutopilot) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    FmsNavUpdateCmd nav{};
    nav.cmd_seq = 1;
    nav.heading_present = true;
    nav.heading = 90.0;
    nav.altitude_present = true;
    nav.altitude = 20000.0;
    nav.airspeed_present = true;
    nav.airspeed = 400.0;
    fm.command_nav_update(nav);

    FmsManeuverCmd dive{};
    dive.cmd_seq = 1;
    dive.maneuver = Maneuver::DIVE;
    fm.command_maneuver(dive);
    EXPECT_TRUE(fm.attitude_status().pitch_engaged);
    EXPECT_FALSE(fm.nav_update_status().altitude_engaged);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged) << "a dive does not take the heading";
    EXPECT_TRUE(fm.nav_update_status().airspeed_engaged);

    FmsManeuverCmd brk{};
    brk.cmd_seq = 2;
    brk.maneuver = Maneuver::BREAK_LEFT;
    fm.command_maneuver(brk);
    EXPECT_FALSE(fm.nav_update_status().heading_engaged);
    EXPECT_TRUE(fm.attitude_status().pitch_engaged) << "the dive is still held";

    nav = FmsNavUpdateCmd{};
    nav.cmd_seq = 2;
    nav.heading_present = true;
    nav.heading = 180.0;
    fm.command_nav_update(nav);
    EXPECT_FALSE(fm.attitude_status().roll_engaged);
    EXPECT_FALSE(fm.attitude_status().yaw_rate_engaged);
    EXPECT_TRUE(fm.attitude_status().pitch_engaged);
    nav.cmd_seq = 3;
    nav.heading_present = false;
    nav.altitude_present = true;
    nav.altitude = 18000.0;
    fm.command_nav_update(nav);
    EXPECT_FALSE(fm.attitude_status().pitch_engaged);
}

TEST(FlightManagement, CommandsWithNoFieldPresentAreRejected) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    const BcastPlantSensors s = sensors();
    const FmsAttitudeIn a = attitude(5.0, 1.0, 0.0);
    fm.step(&s, &a, nullptr, 1);

    // An attitude that lands, then an empty one: refused, the attitude in force unchanged.
    FmsAttitudeCmd att{};
    att.cmd_seq = 1;
    att.roll_present = true;
    att.roll = 20.0;
    fm.command_attitude(att);
    ASSERT_EQ(CmdStatus::COMPLETED, fm.attitude_status().status);
    FmsAttitudeCmd empty_att{};
    empty_att.cmd_seq = 2;
    fm.command_attitude(empty_att);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fm.attitude_status().status);
    EXPECT_EQ(2, fm.attitude_status().last_cmd_seq);  // taken and answered
    EXPECT_DOUBLE_EQ(20.0, fm.attitude_status().roll);

    // An empty attitude first, on a fresh FMS: refused, and nothing is declared commanded.
    FlightManagement fresh;
    ASSERT_EQ(Status::kOk, fresh.init());
    fresh.step(&s, &a, nullptr, 1);
    fresh.command_attitude(empty_att);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fresh.attitude_status().status);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fresh.attitude_status().roll_ssm);

    // Navigation targets: one that lands, then an empty one, refused with the targets kept.
    FmsNavUpdateCmd nav{};
    nav.cmd_seq = 1;
    nav.heading_present = true;
    nav.heading = 90.0;
    fm.command_nav_update(nav);
    fm.step(&s, &a, nullptr, 2);
    ASSERT_EQ(CmdStatus::COMPLETED, fm.nav_update_status().status);
    FmsNavUpdateCmd empty_nav{};
    empty_nav.cmd_seq = 2;
    fm.command_nav_update(empty_nav);
    fm.step(&s, &a, nullptr, 3);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fm.nav_update_status().status);
    EXPECT_EQ(2, fm.nav_update_status().last_cmd_seq);
    EXPECT_DOUBLE_EQ(90.0, fm.nav_update_status().heading);

    // A present field of value 0 is a command, not an empty one.
    FmsAttitudeCmd level{};
    level.cmd_seq = 3;
    level.roll_present = true;
    level.roll = 0.0;
    fm.command_attitude(level);
    EXPECT_EQ(CmdStatus::COMPLETED, fm.attitude_status().status);
    EXPECT_DOUBLE_EQ(0.0, fm.attitude_status().roll);
}

TEST(FlightManagement, TheKnownAnswerTestPasses) { EXPECT_TRUE(FlightManagement::known_answer_test()); }

TEST(FlightManagement, ASelfTestEndsPassedAndHealthy) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    const BcastPlantSensors s = sensors();
    fm.start_self_test();
    for (std::uint32_t f = 1; f < 20; ++f) {
        fm.step(&s, nullptr, nullptr, f);
    }
    EXPECT_FALSE(fm.bit().in_progress);
    EXPECT_FALSE(fm.bit().failed);
    EXPECT_EQ(0U, fm.bit().fault_count);
    EXPECT_TRUE(fm.status().healthy);
    EXPECT_DOUBLE_EQ(0.5, fm.control_status().thrust) << "the test's thrust is a scratch copy";
}

TEST(FlightManagement, ASensorThePlantMarksFailedForASecondFailsTheBuiltInTest) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    BcastPlantSensors bad = sensors();
    bad.payload.airspeed_ssm = Ssm::FAILURE_WARNING;
    for (std::uint32_t f = 1; f < 50; ++f) {
        fm.step(&bad, nullptr, nullptr, f);
    }
    EXPECT_TRUE(fm.status().healthy) << "49 frames are not yet a second";
    fm.step(&bad, nullptr, nullptr, 50);
    EXPECT_FALSE(fm.status().healthy);
    EXPECT_TRUE(fm.bit().failed);
    EXPECT_EQ(1U, fm.bit().fault_count);

    // A self test with the producer mended releases it; so does a reset.
    const BcastPlantSensors good = sensors();
    fm.start_self_test();
    for (std::uint32_t f = 51; f < 70; ++f) {
        fm.step(&good, nullptr, nullptr, f);
    }
    EXPECT_TRUE(fm.status().healthy);
    EXPECT_FALSE(fm.bit().failed);
    for (std::uint32_t f = 70; f < 120; ++f) {
        fm.step(&bad, nullptr, nullptr, f);
    }
    EXPECT_FALSE(fm.status().healthy);
    fm.reset();
    EXPECT_TRUE(fm.status().healthy);
}

TEST(FlightManagement, AHeadingWithoutValidityLeavesTheBuiltInTestAlone) {
    // The heading feeds the compass rose, which says itself whether it holds; it is not watched.
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    BcastPlantSensors s = sensors();
    s.payload.heading_ssm = Ssm::FAILURE_WARNING;
    for (std::uint32_t f = 1; f < 120; ++f) {
        fm.step(&s, nullptr, nullptr, f);
    }
    EXPECT_TRUE(fm.status().healthy);
    EXPECT_FALSE(fm.bit().failed);
}

TEST(FlightManagement, StaleSensorsDegradeButStayHealthy) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    const BcastPlantSensors s = sensors();
    fm.step(&s, nullptr, nullptr, 1);
    for (std::uint32_t f = 2; f < 200; ++f) {
        fm.step(nullptr, nullptr, nullptr, f);
    }
    EXPECT_EQ(TerminalState::DEGRADED, fm.state());
    EXPECT_TRUE(fm.status().healthy);
}

}  // namespace

TEST(FlightManagement, ATargetGivenIsFlownUntilDisengaged) {
    fmofp::fms::FlightManagement fm;
    ASSERT_EQ(fmofp::Status::kOk, fm.init());
    fmofp::icd::FmsNavUpdateCmd c{};
    c.cmd_seq = 1;
    c.heading_present = true;
    c.heading = 90.0;
    c.altitude_present = true;
    c.altitude = 22000.0;
    fm.command_nav_update(c);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged);
    EXPECT_TRUE(fm.nav_update_status().altitude_engaged);
    EXPECT_FALSE(fm.nav_update_status().vertical_speed_engaged);
    EXPECT_FALSE(fm.nav_update_status().airspeed_engaged);

    c = fmofp::icd::FmsNavUpdateCmd{};
    c.cmd_seq = 2;
    c.vertical_speed_present = true;
    c.vertical_speed = 1000.0;
    c.airspeed_present = true;
    c.airspeed = 420.0;
    fm.command_nav_update(c);
    EXPECT_FALSE(fm.nav_update_status().altitude_engaged) << "a vertical speed alone lets the altitude go";
    EXPECT_TRUE(fm.nav_update_status().vertical_speed_engaged);
    EXPECT_TRUE(fm.nav_update_status().airspeed_engaged);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged);

    c = fmofp::icd::FmsNavUpdateCmd{};
    c.cmd_seq = 3;
    c.disengage = true;
    c.heading_present = true;
    fm.command_nav_update(c);
    EXPECT_FALSE(fm.nav_update_status().heading_engaged);
    EXPECT_TRUE(fm.nav_update_status().airspeed_engaged);
    EXPECT_EQ(fmofp::icd::CmdStatus::COMPLETED, fm.nav_update_status().status);

    c.cmd_seq = 4;
    c.heading_present = false;
    fm.command_nav_update(c);
    EXPECT_FALSE(fm.nav_update_status().airspeed_engaged);
    EXPECT_FALSE(fm.nav_update_status().vertical_speed_engaged);
}

TEST(FlightManagement, TheRouteIsFollowedUntilItEndsOrIsTakenOver) {
    FlightManagement fm;
    ASSERT_EQ(fmofp::Status::kOk, fm.init());
    const fmofp::icd::BcastPlantSensors s = sensors();
    fmofp::icd::BcastMsnStatus msn{};
    msn.payload.route_active = true;
    msn.payload.position_valid = true;
    msn.payload.bearing_to_next = 90.0;
    msn.payload.altitude_to_next = 24000.0;

    fmofp::icd::FmsNavUpdateCmd c{};
    c.cmd_seq = 1;
    c.route = true;
    fm.command_nav_update(c);
    EXPECT_EQ(fmofp::icd::CmdStatus::REJECTED_STATE, fm.nav_update_status().status) << "no mission computer heard";
    EXPECT_FALSE(fm.nav_update_status().route_engaged);

    fm.step(&s, nullptr, nullptr, 1, &msn);
    c.cmd_seq = 2;
    c.heading_present = true;
    fm.command_nav_update(c);
    EXPECT_EQ(fmofp::icd::CmdStatus::REJECTED_INVALID, fm.nav_update_status().status) << "a heading and the route";

    c.cmd_seq = 3;
    c.heading_present = false;
    fm.command_nav_update(c);
    EXPECT_EQ(fmofp::icd::CmdStatus::COMPLETED, fm.nav_update_status().status);
    EXPECT_TRUE(fm.nav_update_status().route_engaged);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged);
    EXPECT_TRUE(fm.nav_update_status().altitude_engaged);
    msn.payload.bearing_to_next = 135.0;
    msn.payload.altitude_to_next = 26000.0;
    fm.step(&s, nullptr, nullptr, 2, &msn);
    EXPECT_DOUBLE_EQ(135.0, fm.nav_update_status().heading);
    EXPECT_DOUBLE_EQ(26000.0, fm.nav_update_status().altitude);

    // An altitude given takes over from the route's; the heading stays on the route.
    c = fmofp::icd::FmsNavUpdateCmd{};
    c.cmd_seq = 4;
    c.altitude_present = true;
    c.altitude = 15000.0;
    fm.command_nav_update(c);
    msn.payload.bearing_to_next = 180.0;
    fm.step(&s, nullptr, nullptr, 3, &msn);
    EXPECT_TRUE(fm.nav_update_status().route_engaged);
    EXPECT_DOUBLE_EQ(180.0, fm.nav_update_status().heading);
    EXPECT_DOUBLE_EQ(15000.0, fm.nav_update_status().altitude);

    // The route flown to its end: the last heading and altitude are held.
    msn.payload.route_active = false;
    msn.payload.bearing_to_next = 0.0;
    fm.step(&s, nullptr, nullptr, 4, &msn);
    EXPECT_FALSE(fm.nav_update_status().route_engaged);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged);
    EXPECT_DOUBLE_EQ(180.0, fm.nav_update_status().heading);

    // Taken up again, then lost with the mission computer.
    msn.payload.route_active = true;
    fm.step(&s, nullptr, nullptr, 5, &msn);
    c = fmofp::icd::FmsNavUpdateCmd{};
    c.cmd_seq = 5;
    c.route = true;
    fm.command_nav_update(c);
    EXPECT_TRUE(fm.nav_update_status().route_engaged);
    fm.step(&s, nullptr, nullptr, 5 + fmofp::fms::kMissionStaleFrames);
    EXPECT_FALSE(fm.nav_update_status().route_engaged);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged);
}

TEST(FlightManagement, AHeadingOrARollEndsTheRouteAndDisengageStopsIt) {
    FlightManagement fm;
    ASSERT_EQ(fmofp::Status::kOk, fm.init());
    const fmofp::icd::BcastPlantSensors s = sensors();
    fmofp::icd::BcastMsnStatus msn{};
    msn.payload.route_active = true;
    msn.payload.position_valid = true;
    msn.payload.bearing_to_next = 90.0;
    fm.step(&s, nullptr, nullptr, 1, &msn);
    std::uint8_t seq = 0;
    const auto engage = [&fm, &seq]() {
        fmofp::icd::FmsNavUpdateCmd c{};
        c.cmd_seq = ++seq;
        c.route = true;
        fm.command_nav_update(c);
        return fm.nav_update_status().route_engaged;
    };
    ASSERT_TRUE(engage());
    EXPECT_FALSE(fm.nav_update_status().altitude_engaged) << "a waypoint without an altitude leaves it alone";

    fmofp::icd::FmsNavUpdateCmd c{};
    c.cmd_seq = ++seq;
    c.heading_present = true;
    c.heading = 10.0;
    fm.command_nav_update(c);
    EXPECT_FALSE(fm.nav_update_status().route_engaged);

    ASSERT_TRUE(engage());
    fmofp::icd::FmsAttitudeCmd a{};
    a.cmd_seq = 1;
    a.roll_present = true;
    a.roll = 10.0;
    fm.command_attitude(a);
    EXPECT_FALSE(fm.nav_update_status().route_engaged);

    ASSERT_TRUE(engage());
    EXPECT_FALSE(fm.attitude_status().roll_engaged) << "the route takes the axis back";
    c = fmofp::icd::FmsNavUpdateCmd{};
    c.cmd_seq = ++seq;
    c.disengage = true;
    c.route = true;
    fm.command_nav_update(c);
    EXPECT_FALSE(fm.nav_update_status().route_engaged);
    EXPECT_TRUE(fm.nav_update_status().heading_engaged) << "the heading in force is held";
}

// ICD v1.41: the ground speed and the track are the sensed ones when the plant sends them.
TEST(FlightManagement, GroundSpeedAndTrackAreTheSensedOnesWhenThePlantSendsThem) {
    FlightManagement fm;
    ASSERT_EQ(Status::kOk, fm.init());
    BcastPlantSensors s = sensors();
    s.payload.ground_speed_ssm = Ssm::NORMAL;
    s.payload.track_ssm = Ssm::NORMAL;
    s.payload.ground_speed = 433.5;
    s.payload.track = 94.25;
    const FmsAttitudeIn a = attitude(0.0, 0.0, -90.0);
    const FmsNavSolution n = nav(0.01, 0.02, 29950.0);
    fm.step(&s, &a, &n, 1);
    EXPECT_DOUBLE_EQ(433.5, fm.flight_data().ground_speed);
    EXPECT_EQ(Ssm::NORMAL, fm.flight_data().track_ssm);
    EXPECT_NEAR(94.25, fm.flight_data().track, 0.01);
    s.payload.ground_speed_ssm = Ssm::FAILURE_WARNING;  // a plant that sends none: the airspeed stands in, no track
    s.payload.track_ssm = Ssm::FAILURE_WARNING;
    fm.step(&s, &a, &n, 2);
    EXPECT_DOUBLE_EQ(450.0, fm.flight_data().ground_speed);
    EXPECT_EQ(Ssm::NO_COMPUTED_DATA, fm.flight_data().track_ssm);
}
