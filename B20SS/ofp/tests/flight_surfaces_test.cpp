// The flight surfaces terminal against flightSurfaceService.py: Surface.step's
// rate limit and clamp, the sync from the sensed roll, pitch and angle of attack
// (the ailerons opposed, the elevators, the slats' threshold), the manual
// controls' detents and clamps, the frame with its freshness and state, the
// command sequence rule, the outputs.
#include <gtest/gtest.h>

#include <cmath>
#include <cstdint>
#include <limits>

#include <fmofp/surfaces/flight_surfaces.hpp>

namespace {

using fmofp::Status;
using namespace fmofp::surfaces;  // NOLINT: test
using namespace fmofp::icd;       // NOLINT: test

PlantSensors sensed(double roll, double pitch, double aoa) {
    PlantSensors s{};
    s.roll_ssm = Ssm::NORMAL;
    s.pitch_ssm = Ssm::NORMAL;
    s.aoa_ssm = Ssm::NORMAL;
    s.roll = roll;
    s.pitch = pitch;
    s.angle_of_attack = aoa;
    return s;
}

FsfCmd command(std::uint8_t seq, SurfaceCommand what, double value = 0.0, TrimAxis axis = TrimAxis::PITCH) {
    FsfCmd c{};
    c.cmd_seq = seq;
    c.command = what;
    c.value = value;
    c.axis = axis;
    return c;
}

double cmd_of(const FlightSurfaces& fs, SurfaceId id) { return fs.surface(id).cmd; }
double pos_of(const FlightSurfaces& fs, SurfaceId id) { return fs.surface(id).position; }

TEST(Surface, StepsTowardTheCommandAtItsRateAndStopsOnIt) {
    Surface s;
    s.rate_deg_s = 60.0;
    s.limit_lo = -25.0;
    s.limit_hi = 25.0;
    s.cmd = 10.0;
    for (int i = 1; i <= 8; ++i) {
        s.step(0.02);
        EXPECT_NEAR(1.2 * i, s.position, 1e-12);
    }
    s.step(0.02);  // the last 0.4, not a full 1.2
    EXPECT_DOUBLE_EQ(10.0, s.position);
    s.step(0.02);
    EXPECT_DOUBLE_EQ(10.0, s.position);
    s.cmd = -3.0;
    s.step(0.02);
    EXPECT_DOUBLE_EQ(8.8, s.position);
    s.step(0.05);  // the Python's dt was the measured time: a longer step moves further
    EXPECT_DOUBLE_EQ(5.8, s.position);
}

TEST(Surface, StaysWithinItsLimits) {
    Surface s;
    s.rate_deg_s = 60.0;
    s.limit_lo = -25.0;
    s.limit_hi = 25.0;
    s.cmd = 100.0;
    for (int i = 0; i < 100; ++i) {
        s.step(0.02);
        EXPECT_LE(s.position, 25.0);
    }
    EXPECT_DOUBLE_EQ(25.0, s.position);
    s.cmd = -100.0;
    for (int i = 0; i < 100; ++i) {
        s.step(0.02);
        EXPECT_GE(s.position, -25.0);
    }
    EXPECT_DOUBLE_EQ(-25.0, s.position);
    Surface flap;
    flap.rate_deg_s = 5.0;
    flap.limit_lo = 0.0;
    flap.limit_hi = 30.0;
    flap.cmd = -5.0;  // below the lower limit: the surface rests on it
    flap.step(0.02);
    EXPECT_DOUBLE_EQ(0.0, flap.position);
}

TEST(FlightSurfaces, InitIsTheServicesConstructor) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    EXPECT_EQ(TerminalState::INITIALIZING, fs.state());
    const Surface& ail = fs.surface(SurfaceId::AILERON_L);
    EXPECT_EQ((60.0), ail.rate_deg_s);
    EXPECT_EQ((-25.0), ail.limit_lo);
    EXPECT_EQ((25.0), ail.limit_hi);
    EXPECT_EQ(50.0, fs.surface(SurfaceId::ELEVATOR_R).rate_deg_s);
    EXPECT_EQ(30.0, fs.surface(SurfaceId::ELEVATOR_R).limit_hi);
    EXPECT_EQ(40.0, fs.surface(SurfaceId::RUDDER).rate_deg_s);
    EXPECT_EQ(5.0, fs.surface(SurfaceId::FLAP_L).rate_deg_s);
    EXPECT_EQ(0.0, fs.surface(SurfaceId::FLAP_R).limit_lo);
    EXPECT_EQ(30.0, fs.surface(SurfaceId::FLAP_R).limit_hi);
    EXPECT_EQ(20.0, fs.surface(SurfaceId::SLAT_L).limit_hi);
    EXPECT_EQ(5.0, fs.surface(SurfaceId::SLAT_R).rate_deg_s);
    EXPECT_EQ(30.0, fs.surface(SurfaceId::SPEEDBRAKE).rate_deg_s);
    EXPECT_EQ(60.0, fs.surface(SurfaceId::SPEEDBRAKE).limit_hi);
    for (std::size_t i = 0; i < kSurfaceCount; ++i) {
        const Surface& s = fs.surface(static_cast<SurfaceId>(i));
        EXPECT_EQ(0.0, s.position);
        EXPECT_EQ(0.0, s.cmd);
        EXPECT_TRUE(s.healthy);
    }
    EXPECT_EQ(0.0, fs.flap_cmd());
    EXPECT_EQ(0.0, fs.trim(TrimAxis::YAW));
    EXPECT_TRUE(fs.all_healthy());
    EXPECT_TRUE(fs.status().healthy);
    EXPECT_FALSE(fs.status().sensors_valid);
    EXPECT_EQ(CmdStatus::NONE, fs.status().surface_cmd_status);
    EXPECT_EQ(Ssm::NORMAL, fs.positions().aileron_l_ssm);
    EXPECT_EQ(Ssm::NORMAL, fs.positions().speedbrake_ssm);
}

TEST(FlightSurfaces, AileronsOpposeTheRollAndElevatorsThePitch) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.sync_from_fcc(20.0, 5.0, 2.0);
    EXPECT_DOUBLE_EQ(-10.0, cmd_of(fs, SurfaceId::AILERON_L));  // a right roll raises the left aileron
    EXPECT_DOUBLE_EQ(10.0, cmd_of(fs, SurfaceId::AILERON_R));
    EXPECT_DOUBLE_EQ(4.0, cmd_of(fs, SurfaceId::ELEVATOR_L));  // a raised nose lowers the elevators: 5 * 0.8
    EXPECT_DOUBLE_EQ(4.0, cmd_of(fs, SurfaceId::ELEVATOR_R));
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::RUDDER));  // the sync never touches the rudder
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::SLAT_L));
    // The clamps: a roll beyond 50 degrees and a pitch beyond 37.5 saturate the commands.
    fs.sync_from_fcc(80.0, -60.0, 2.0);
    EXPECT_DOUBLE_EQ(-25.0, cmd_of(fs, SurfaceId::AILERON_L));
    EXPECT_DOUBLE_EQ(25.0, cmd_of(fs, SurfaceId::AILERON_R));
    EXPECT_DOUBLE_EQ(-30.0, cmd_of(fs, SurfaceId::ELEVATOR_L));
    fs.sync_from_fcc(-80.0, 60.0, 2.0);
    EXPECT_DOUBLE_EQ(25.0, cmd_of(fs, SurfaceId::AILERON_L));
    EXPECT_DOUBLE_EQ(-25.0, cmd_of(fs, SurfaceId::AILERON_R));
    EXPECT_DOUBLE_EQ(30.0, cmd_of(fs, SurfaceId::ELEVATOR_R));
}

TEST(FlightSurfaces, SlatsExtendAboveEightDegreesOfAngleOfAttack) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.sync_from_fcc(0.0, 0.0, 8.0);  // not above: in
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::SLAT_L));
    EXPECT_FALSE(fs.slats_extended());
    fs.sync_from_fcc(0.0, 0.0, 8.01);
    EXPECT_DOUBLE_EQ(20.0, cmd_of(fs, SurfaceId::SLAT_L));
    EXPECT_DOUBLE_EQ(20.0, cmd_of(fs, SurfaceId::SLAT_R));
    EXPECT_TRUE(fs.slats_extended());
    fs.sync_from_fcc(0.0, 0.0, 7.9);  // no hysteresis
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::SLAT_R));
    EXPECT_FALSE(fs.slats_extended());
}

TEST(FlightSurfaces, FlapDetentsWithTiesToTheLower) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    const struct {
        double asked;
        double detent;
    } cases[] = {{15.0, 15.0}, {10.0, 5.0}, {22.0, 15.0}, {23.0, 30.0}, {22.5, 15.0}, {2.5, 0.0}, {-3.0, 0.0},
                 {100.0, 30.0}, {7.4, 5.0}, {7.6, 5.0}, {12.0, 15.0}};
    for (const auto& c : cases) {
        fs.set_flaps(c.asked);
        EXPECT_EQ(c.detent, fs.flap_cmd()) << c.asked;
        EXPECT_EQ(c.detent, cmd_of(fs, SurfaceId::FLAP_L)) << c.asked;
        EXPECT_EQ(c.detent, cmd_of(fs, SurfaceId::FLAP_R)) << c.asked;
    }
}

TEST(FlightSurfaces, SpeedbrakeRudderAndTrimClamp) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.set_speedbrake(50.0);
    EXPECT_DOUBLE_EQ(30.0, cmd_of(fs, SurfaceId::SPEEDBRAKE));
    fs.set_speedbrake(150.0);
    EXPECT_DOUBLE_EQ(60.0, cmd_of(fs, SurfaceId::SPEEDBRAKE));
    fs.set_speedbrake(-10.0);
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::SPEEDBRAKE));
    fs.set_rudder(12.5);
    EXPECT_DOUBLE_EQ(12.5, cmd_of(fs, SurfaceId::RUDDER));
    fs.set_rudder(45.0);
    EXPECT_DOUBLE_EQ(30.0, cmd_of(fs, SurfaceId::RUDDER));
    fs.set_rudder(-45.0);
    EXPECT_DOUBLE_EQ(-30.0, cmd_of(fs, SurfaceId::RUDDER));
    EXPECT_TRUE(fs.set_trim(TrimAxis::PITCH, 12.0));
    EXPECT_DOUBLE_EQ(10.0, fs.trim(TrimAxis::PITCH));
    EXPECT_TRUE(fs.set_trim(TrimAxis::YAW, -12.0));
    EXPECT_DOUBLE_EQ(-10.0, fs.trim(TrimAxis::YAW));
    EXPECT_TRUE(fs.set_trim(TrimAxis::ROLL, 3.25));
    EXPECT_DOUBLE_EQ(3.25, fs.trim(TrimAxis::ROLL));
    EXPECT_FALSE(fs.set_trim(static_cast<TrimAxis>(3), 1.0));  // set_trim('bogus', 1.0): ignored
    EXPECT_DOUBLE_EQ(0.0, fs.trim(static_cast<TrimAxis>(3)));
    // The trim is applied with the commands, in a frame: setting it alone changes no command.
    EXPECT_DOUBLE_EQ(-30.0, cmd_of(fs, SurfaceId::RUDDER));
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::ELEVATOR_L));
}

TEST(FlightSurfaces, AFrameSyncsAndStepsOnce) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    const PlantSensors s = sensed(20.0, 5.0, 10.0);
    fs.step(&s, 1);
    EXPECT_EQ(TerminalState::NORMAL, fs.state());
    EXPECT_TRUE(fs.status().sensors_valid);
    EXPECT_DOUBLE_EQ(-1.2, pos_of(fs, SurfaceId::AILERON_L));  // 60 deg/s x 0.02 s toward -10
    EXPECT_DOUBLE_EQ(1.2, pos_of(fs, SurfaceId::AILERON_R));
    EXPECT_DOUBLE_EQ(1.0, pos_of(fs, SurfaceId::ELEVATOR_L));  // 50 x 0.02 toward +4
    EXPECT_DOUBLE_EQ(0.1, pos_of(fs, SurfaceId::SLAT_L));       // 5 x 0.02 toward 20
    EXPECT_TRUE(fs.status().slats_extended);
    for (std::uint32_t frame = 2; frame <= 9; ++frame) {
        fs.step(&s, frame);
    }
    EXPECT_DOUBLE_EQ(-10.0, pos_of(fs, SurfaceId::AILERON_L));
    EXPECT_DOUBLE_EQ(4.0, pos_of(fs, SurfaceId::ELEVATOR_R));
    EXPECT_NEAR(0.9, pos_of(fs, SurfaceId::SLAT_R), 1e-12);
    EXPECT_DOUBLE_EQ(-10.0, fs.positions().aileron_l);
    EXPECT_DOUBLE_EQ(10.0, fs.positions().aileron_r);
    EXPECT_DOUBLE_EQ(4.0, fs.positions().elevator_l);
    EXPECT_NEAR(0.9, fs.positions().slat_l, 1e-12);
    EXPECT_EQ(Ssm::NORMAL, fs.positions().slat_l_ssm);
}

TEST(FlightSurfaces, StateFollowsTheSensorsAndTheSurfacesKeepMoving) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.step(nullptr, 1);
    EXPECT_EQ(TerminalState::INITIALIZING, fs.state());
    const PlantSensors s = sensed(20.0, 0.0, 10.0);
    fs.step(&s, 2);
    EXPECT_EQ(TerminalState::NORMAL, fs.state());
    fs.step(nullptr, 3);
    fs.step(nullptr, 4);
    EXPECT_EQ(TerminalState::NORMAL, fs.state());  // two frames old: still fresh
    EXPECT_TRUE(fs.status().sensors_valid);
    fs.step(nullptr, 5);
    EXPECT_EQ(TerminalState::DEGRADED, fs.state());  // three frames: stale
    EXPECT_FALSE(fs.status().sensors_valid);
    // The levelling law lets go: the ailerons, three steps out, are on their way back to neutral. The slats keep
    // their last command.
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::AILERON_L));
    EXPECT_NEAR(-1.2 * 2, pos_of(fs, SurfaceId::AILERON_L), 1e-12);
    EXPECT_NEAR(0.1 * 4, pos_of(fs, SurfaceId::SLAT_L), 1e-12);
    fs.step(&s, 6);
    EXPECT_EQ(TerminalState::NORMAL, fs.state());
    // A copy whose roll is not NORMAL is no data: no sync, and stale after three frames.
    PlantSensors bad = sensed(-40.0, 0.0, 10.0);
    bad.roll_ssm = Ssm::FAILURE_WARNING;
    fs.step(&bad, 7);
    EXPECT_DOUBLE_EQ(-10.0, cmd_of(fs, SurfaceId::AILERON_L));
    fs.step(&bad, 8);
    fs.step(&bad, 9);
    EXPECT_EQ(TerminalState::DEGRADED, fs.state());
}

// A levelling command held on an attitude nobody measures any more would roll and pitch the aircraft on and on.
TEST(FlightSurfaces, WithoutAnAttitudeTheLevellingLawLetsGo) {
    for (const bool failed : {false, true}) {  // the copies stop, or come with a roll marked failed
        FlightSurfaces fs;
        ASSERT_EQ(Status::kOk, fs.init());
        const PlantSensors s = sensed(30.0, -10.0, 2.0);
        for (std::uint32_t f = 1; f <= 50; ++f) {
            fs.step(&s, f);
        }
        EXPECT_DOUBLE_EQ(-15.0, pos_of(fs, SurfaceId::AILERON_L));
        EXPECT_DOUBLE_EQ(-8.0, pos_of(fs, SurfaceId::ELEVATOR_L));
        PlantSensors bad = s;
        bad.roll_ssm = Ssm::FAILURE_WARNING;
        for (std::uint32_t f = 51; f <= 100; ++f) {
            fs.step(failed ? &bad : nullptr, f);
        }
        for (const SurfaceId id :
             {SurfaceId::AILERON_L, SurfaceId::AILERON_R, SurfaceId::ELEVATOR_L, SurfaceId::ELEVATOR_R}) {
            EXPECT_DOUBLE_EQ(0.0, pos_of(fs, id));
        }
        // What the computer commands and the trim still move the surfaces.
        fmofp::icd::FcsSurfaceStatus fcs{};
        fcs.ailerons_ssm = Ssm::NORMAL;
        fcs.ailerons = 40.0;
        ASSERT_TRUE(fs.set_trim(TrimAxis::PITCH, 2.0));
        fs.step(nullptr, 101, &fcs);
        EXPECT_DOUBLE_EQ(10.0, cmd_of(fs, SurfaceId::AILERON_L));
        EXPECT_DOUBLE_EQ(-2.0, cmd_of(fs, SurfaceId::ELEVATOR_L));
        // The attitude back, the law has the hands-off axes again.
        fs.step(&s, 102);
        EXPECT_DOUBLE_EQ(-8.0 - 2.0, cmd_of(fs, SurfaceId::ELEVATOR_L));
    }
}

// FCS_SURFACE_STATUS (v1.36): a commanded or steered axis is the computer's, a hands-off one the levelling law's.
TEST(FlightSurfaces, TheComputersCommandsTakeAnAxisAndTrimShiftsIt) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    const PlantSensors s = sensed(20.0, 5.0, 2.0);
    fmofp::icd::FcsSurfaceStatus fcs{};
    fcs.ailerons_ssm = fcs.elevator_ssm = fcs.rudder_ssm = Ssm::NORMAL;
    fcs.flaps_ssm = fcs.spoilers_ssm = Ssm::NORMAL;
    fcs.ailerons = 40.0;  // roll right: left trailing edge down
    fcs.rudder = -50.0;
    fcs.flaps = 50.0;
    fcs.spoilers = 100.0;
    fs.step(&s, 1, &fcs);
    EXPECT_DOUBLE_EQ(10.0, cmd_of(fs, SurfaceId::AILERON_L));
    EXPECT_DOUBLE_EQ(-10.0, cmd_of(fs, SurfaceId::AILERON_R));
    EXPECT_DOUBLE_EQ(4.0, cmd_of(fs, SurfaceId::ELEVATOR_L)) << "the elevator is hands off: the law";
    EXPECT_DOUBLE_EQ(-15.0, cmd_of(fs, SurfaceId::RUDDER));
    EXPECT_DOUBLE_EQ(15.0, cmd_of(fs, SurfaceId::FLAP_L));
    EXPECT_DOUBLE_EQ(60.0, cmd_of(fs, SurfaceId::SPEEDBRAKE));
    // Steered to 0 %: still the computer's.
    fcs.ailerons = 0.0;
    fcs.elevator_steered = true;
    fs.step(&s, 2, &fcs);
    EXPECT_DOUBLE_EQ(-10.0, cmd_of(fs, SurfaceId::AILERON_L)) << "0 % unsteered is hands off";
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::ELEVATOR_L));
    ASSERT_TRUE(fs.set_trim(TrimAxis::PITCH, 2.0));  // nose up: trailing edge up
    ASSERT_TRUE(fs.set_trim(TrimAxis::ROLL, 3.0));
    ASSERT_TRUE(fs.set_trim(TrimAxis::YAW, 1.0));
    fs.set_rudder(5.0);
    fs.step(&s, 3, &fcs);
    EXPECT_DOUBLE_EQ(-2.0, cmd_of(fs, SurfaceId::ELEVATOR_R));
    EXPECT_DOUBLE_EQ(-7.0, cmd_of(fs, SurfaceId::AILERON_L));
    EXPECT_DOUBLE_EQ(-9.0, cmd_of(fs, SurfaceId::RUDDER));  // -15 + 5 + 1
    // The computer not heard for three periods: the law has both axes, FSF_CMD's deflections stand.
    fs.step(&s, 3 + fmofp::surfaces::kCommandStaleFrames);
    EXPECT_DOUBLE_EQ(6.0, cmd_of(fs, SurfaceId::RUDDER));
    EXPECT_DOUBLE_EQ(0.0, cmd_of(fs, SurfaceId::FLAP_L));
    EXPECT_DOUBLE_EQ(2.0, cmd_of(fs, SurfaceId::ELEVATOR_L));  // +4 of the law, 2 of trim
}

// A non-finite value changed nothing and was still answered ACCEPTED (SET_TRIM alone refused it); all refuse it now.
TEST(FlightSurfaces, NonFiniteValuesAreRefused) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.command(command(1, SurfaceCommand::SET_FLAPS, 15.0), 10);
    ASSERT_EQ(CmdStatus::ACCEPTED, fs.status().surface_cmd_status);
    fs.command(command(2, SurfaceCommand::SET_FLAPS, std::numeric_limits<double>::quiet_NaN()), 11);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fs.status().surface_cmd_status);
    EXPECT_EQ(15.0, fs.flap_cmd());
    fs.command(command(3, SurfaceCommand::SET_SPEEDBRAKE, std::numeric_limits<double>::infinity()), 12);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fs.status().surface_cmd_status);
    fs.command(command(4, SurfaceCommand::SET_RUDDER, -std::numeric_limits<double>::infinity()), 13);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fs.status().surface_cmd_status);
}

TEST(FlightSurfaces, CommandsFollowTheSequenceRuleAndReportTheirOutcome) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.command(command(1, SurfaceCommand::SET_FLAPS, 15.0), 10);
    EXPECT_EQ(CmdStatus::ACCEPTED, fs.status().surface_cmd_status);
    EXPECT_EQ(15.0, fs.status().flap_cmd);
    fs.command(command(1, SurfaceCommand::SET_FLAPS, 30.0), 11);  // the same sequence: ignored
    EXPECT_EQ(15.0, fs.flap_cmd());
    fs.command(command(0, SurfaceCommand::SET_FLAPS, 30.0), 12);  // 0 is no command
    EXPECT_EQ(15.0, fs.flap_cmd());
    fs.command(command(2, SurfaceCommand::SET_SPEEDBRAKE, 50.0), 13);
    EXPECT_DOUBLE_EQ(30.0, cmd_of(fs, SurfaceId::SPEEDBRAKE));
    fs.command(command(3, SurfaceCommand::SET_RUDDER, -12.5), 14);
    EXPECT_DOUBLE_EQ(-12.5, cmd_of(fs, SurfaceId::RUDDER));
    fs.command(command(4, SurfaceCommand::SET_TRIM, 4.0, TrimAxis::YAW), 15);
    EXPECT_EQ(CmdStatus::ACCEPTED, fs.status().surface_cmd_status);
    EXPECT_DOUBLE_EQ(4.0, fs.status().trim_yaw);
    EXPECT_DOUBLE_EQ(0.0, fs.status().trim_pitch);
    fs.command(command(5, SurfaceCommand::SET_TRIM, 12.0, TrimAxis::PITCH), 16);
    EXPECT_DOUBLE_EQ(10.0, fs.status().trim_pitch);
    fs.command(command(6, SurfaceCommand::NONE), 17);
    EXPECT_EQ(CmdStatus::REJECTED_INVALID, fs.status().surface_cmd_status);
    EXPECT_EQ(15.0, fs.flap_cmd());  // nothing else changed
    fs.command(command(7, SurfaceCommand::SET_FLAPS, 10.0), 18);
    EXPECT_EQ(CmdStatus::ACCEPTED, fs.status().surface_cmd_status);
    EXPECT_EQ(5.0, fs.status().flap_cmd);
    // The flaps travel at 5 deg/s toward the detent, frame by frame.
    const PlantSensors s = sensed(0.0, 0.0, 2.0);
    for (std::uint32_t frame = 19; frame < 19 + 20; ++frame) {
        fs.step(&s, frame);
    }
    EXPECT_NEAR(2.0, fs.positions().flap_l, 1e-12);
    EXPECT_NEAR(2.0, fs.positions().flap_r, 1e-12);
}

TEST(FlightSurfaces, ModeCommandSelfTestAndReset) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    FsfModeCmd mode{};
    mode.cmd_seq = 1;
    mode.requested_state = TerminalState::STANDBY;
    fs.command_mode(mode);
    EXPECT_EQ(TerminalState::STANDBY, fs.state());
    EXPECT_FALSE(fs.status().cmd_rejected);
    EXPECT_EQ(1, fs.status().last_cmd_seq);
    mode.cmd_seq = 2;
    mode.requested_state = TerminalState::INITIALIZING;  // not a commandable state
    fs.command_mode(mode);
    EXPECT_TRUE(fs.status().cmd_rejected);
    EXPECT_EQ(TerminalState::STANDBY, fs.state());
    fs.start_self_test();
    EXPECT_TRUE(fs.bit().in_progress);
    const PlantSensors s = sensed(0.0, 0.0, 2.0);
    for (std::uint32_t frame = 1; frame <= kSelfTestFrames + 1; ++frame) {
        fs.step(&s, frame);
    }
    EXPECT_FALSE(fs.bit().in_progress);
    EXPECT_FALSE(fs.bit().failed);
    fs.set_flaps(30.0);
    fs.reset();
    EXPECT_EQ(TerminalState::INITIALIZING, fs.state());
    EXPECT_EQ(0.0, fs.flap_cmd());
    EXPECT_EQ(0.0, pos_of(fs, SurfaceId::AILERON_L));
    EXPECT_EQ(CmdStatus::NONE, fs.status().surface_cmd_status);
}

TEST(FlightSurfaces, OutputsEncode) {
    FlightSurfaces fs;
    ASSERT_EQ(Status::kOk, fs.init());
    fs.set_flaps(15.0);
    fs.set_speedbrake(100.0);
    const PlantSensors s = sensed(-30.0, 10.0, 12.0);
    for (std::uint32_t frame = 1; frame <= 300; ++frame) {
        fs.step(&s, frame);
    }
    FsfPositions::Words words{};
    ASSERT_EQ(Status::kOk, fs.positions().encode(words));
    FsfPositions back{};
    ASSERT_EQ(Status::kOk, FsfPositions::decode(words, back));
    EXPECT_NEAR(15.0, back.aileron_l, 0.005);
    EXPECT_NEAR(-15.0, back.aileron_r, 0.005);
    EXPECT_NEAR(8.0, back.elevator_l, 0.005);
    EXPECT_NEAR(15.0, back.flap_l, 0.005);
    EXPECT_NEAR(20.0, back.slat_r, 0.005);
    EXPECT_NEAR(60.0, back.speedbrake, 0.005);
    EXPECT_EQ(Ssm::NORMAL, back.rudder_ssm);
    FsfStatus::Words status_words{};
    ASSERT_EQ(Status::kOk, fs.status().encode(status_words));
    FsfStatus st{};
    ASSERT_EQ(Status::kOk, FsfStatus::decode(status_words, st));
    EXPECT_EQ(TerminalState::NORMAL, st.state);
    EXPECT_EQ(15.0, st.flap_cmd);
    EXPECT_TRUE(st.sensors_valid);
    EXPECT_TRUE(st.slats_extended);
    EXPECT_TRUE(st.healthy);
}

TEST(FlightSurfacesBuiltInTest, TheKnownAnswerTestPasses) { EXPECT_TRUE(FlightSurfaces::known_answer_test()); }

TEST(FlightSurfacesBuiltInTest, ASelfTestEndsNotFailedAndHealthy) {
    FlightSurfaces x;
    ASSERT_EQ(fmofp::Status::kOk, x.init());
    const PlantSensors in = sensed(0.0, 0.0, 2.0);
    x.start_self_test();
    EXPECT_TRUE(x.bit().in_progress);
    for (std::uint32_t f = 1; f <= fmofp::surfaces::kSelfTestFrames + 2; ++f) {
        x.step(&in, f);
    }
    EXPECT_FALSE(x.bit().in_progress);
    EXPECT_FALSE(x.bit().failed);
    EXPECT_EQ(0U, x.bit().fault_count);
    EXPECT_TRUE(x.status().healthy);
}

TEST(FlightSurfacesBuiltInTest, AnInputThePlantMarksFailedForASecondFailsTheBuiltInTest) {
    FlightSurfaces x;
    ASSERT_EQ(fmofp::Status::kOk, x.init());
    PlantSensors bad = sensed(0.0, 0.0, 2.0);
    bad.aoa_ssm = Ssm::FAILURE_WARNING;
    for (std::uint32_t f = 1; f < 50; ++f) {
        x.step(&bad, f);
    }
    EXPECT_TRUE(x.status().healthy) << "49 frames are not yet a second";
    x.step(&bad, 50);
    EXPECT_FALSE(x.status().healthy);
    EXPECT_TRUE(x.bit().failed);
    EXPECT_EQ(1U, x.bit().fault_count);

    // A self test with the producer mended releases it.
    const PlantSensors good = sensed(0.0, 0.0, 2.0);
    x.start_self_test();
    for (std::uint32_t f = 51; f < 70; ++f) {
        x.step(&good, f);
    }
    EXPECT_TRUE(x.status().healthy);
    EXPECT_FALSE(x.bit().failed);

    // And a reset does too.
    for (std::uint32_t f = 70; f < 120; ++f) {
        x.step(&bad, f);
    }
    EXPECT_TRUE(x.bit().failed);
    x.reset();
    EXPECT_FALSE(x.bit().failed);
    EXPECT_TRUE(x.status().healthy);
}

TEST(FlightSurfacesBuiltInTest, StaleInputDegradesButStaysHealthy) {
    FlightSurfaces x;
    ASSERT_EQ(fmofp::Status::kOk, x.init());
    const PlantSensors in = sensed(0.0, 0.0, 2.0);
    for (std::uint32_t f = 1; f <= 2; ++f) {
        x.step(&in, f);
    }
    EXPECT_EQ(TerminalState::NORMAL, x.state());
    for (std::uint32_t f = 3; f < 500; ++f) {
        x.step(nullptr, f);
    }
    EXPECT_EQ(TerminalState::DEGRADED, x.state());
    EXPECT_TRUE(x.status().healthy);
    EXPECT_FALSE(x.bit().failed);
}

}  // namespace
