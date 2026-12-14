// The autopilot's steering (ICD v1.33) and the flight control computer's use of it.
#include <gtest/gtest.h>

#include <fmofp/fcs/autopilot.hpp>
#include <fmofp/fcs/flight_control.hpp>

namespace {

using fmofp::fcs::autopilot_demand;
using fmofp::fcs::FlightControl;
using fmofp::icd::BcastPlantSensors;
using fmofp::icd::CmdStatus;
using fmofp::icd::ControlSurface;
using fmofp::icd::FcsSurfaceCmd;
using fmofp::icd::FmsNavUpdateStatus;
using fmofp::icd::PlantSensors;
using fmofp::icd::Ssm;

PlantSensors level() {
    PlantSensors s{};
    s.altitude_ssm = Ssm::NORMAL;
    s.airspeed_ssm = Ssm::NORMAL;
    s.pitch_ssm = Ssm::NORMAL;
    s.roll_ssm = Ssm::NORMAL;
    s.heading_ssm = Ssm::NORMAL;
    s.altitude = 20000.0;
    s.airspeed = 400.0;
    s.heading = 350.0;
    return s;
}

TEST(Autopilot, NothingEngagedMovesNothing) {
    const auto d = autopilot_demand(level(), FmsNavUpdateStatus{});
    EXPECT_DOUBLE_EQ(0.0, d.ailerons);
    EXPECT_DOUBLE_EQ(0.0, d.elevator);
}

TEST(Autopilot, AHeadingBanksTheShortWayWithinItsLimit) {
    FmsNavUpdateStatus t{};
    t.heading_engaged = true;
    t.heading = 5.0;  // 15 degrees to the right, through north
    EXPECT_DOUBLE_EQ(30.0, autopilot_demand(level(), t).ailerons);
    t.heading = 340.0;  // 10 to the left
    EXPECT_DOUBLE_EQ(-20.0, autopilot_demand(level(), t).ailerons);
    PlantSensors banked = level();
    banked.roll = -20.0;
    EXPECT_DOUBLE_EQ(0.0, autopilot_demand(banked, t).ailerons) << "at the bank asked for";
    banked.roll_ssm = Ssm::NO_COMPUTED_DATA;
    EXPECT_DOUBLE_EQ(0.0, autopilot_demand(banked, t).ailerons);
}

TEST(Autopilot, AnAltitudeClimbsAndLevelsOff) {
    FmsNavUpdateStatus t{};
    t.altitude_engaged = true;
    t.altitude = 25000.0;
    EXPECT_GT(autopilot_demand(level(), t).elevator, 0.0);
    t.altitude = 15000.0;
    EXPECT_LT(autopilot_demand(level(), t).elevator, 0.0);
    t.altitude = 20000.0;
    EXPECT_DOUBLE_EQ(0.0, autopilot_demand(level(), t).elevator);
}

TEST(Autopilot, AVerticalSpeedAloneIsHeld) {
    FmsNavUpdateStatus t{};
    t.vertical_speed_engaged = true;
    t.vertical_speed = -1500.0;
    EXPECT_LT(autopilot_demand(level(), t).elevator, 0.0);
    t.vertical_speed = 0.0;
    EXPECT_DOUBLE_EQ(0.0, autopilot_demand(level(), t).elevator);
    PlantSensors no_airspeed = level();
    no_airspeed.airspeed_ssm = Ssm::FAILURE_WARNING;
    t.vertical_speed = 1500.0;
    EXPECT_DOUBLE_EQ(0.0, autopilot_demand(no_airspeed, t).elevator);
}

TEST(Autopilot, TheFlightComputerOwnsTheSurfacesItSteers) {
    FlightControl fc;
    ASSERT_EQ(fmofp::Status::kOk, fc.init());
    BcastPlantSensors s{};
    s.payload = level();
    FmsNavUpdateStatus t{};
    t.heading_engaged = true;
    t.heading = 90.0;
    fc.autopilot(t, 1);
    fc.step(&s, nullptr, nullptr, 1);
    EXPECT_DOUBLE_EQ(30.0, fc.surfaces().ailerons);

    FcsSurfaceCmd c{};
    c.cmd_seq = 1;
    c.surface = ControlSurface::AILERONS;
    c.position = -10.0;
    fc.command_surface(c);
    EXPECT_EQ(CmdStatus::REJECTED_STATE, fc.surfaces().last_cmd_status);
    EXPECT_DOUBLE_EQ(30.0, fc.surfaces().ailerons);
    c.cmd_seq = 2;
    c.surface = ControlSurface::ELEVATOR;
    fc.command_surface(c);
    EXPECT_EQ(CmdStatus::COMPLETED, fc.surfaces().last_cmd_status) << "no vertical mode: the elevator is free";

    t.heading_engaged = false;
    fc.autopilot(t, 2);
    fc.step(&s, nullptr, nullptr, 2);
    EXPECT_DOUBLE_EQ(0.0, fc.surfaces().ailerons) << "let go at neutral";
    EXPECT_DOUBLE_EQ(-10.0, fc.surfaces().elevator) << "the hand's command stays";
    c.cmd_seq = 3;
    c.surface = ControlSurface::AILERONS;
    fc.command_surface(c);
    EXPECT_EQ(CmdStatus::COMPLETED, fc.surfaces().last_cmd_status);
}

TEST(Autopilot, SilentTargetsAndSilentSensorsLeaveTheSurfaceNeutral) {
    FlightControl fc;
    ASSERT_EQ(fmofp::Status::kOk, fc.init());
    BcastPlantSensors s{};
    s.payload = level();
    FmsNavUpdateStatus t{};
    t.heading_engaged = true;
    t.heading = 90.0;
    fc.autopilot(t, 1);
    fc.step(&s, nullptr, nullptr, 1);
    for (std::uint32_t f = 2; f < 10; ++f) {
        fc.step(nullptr, nullptr, nullptr, f);
    }
    EXPECT_DOUBLE_EQ(0.0, fc.surfaces().ailerons) << "stale sensors";
    fc.step(&s, nullptr, nullptr, 10);
    EXPECT_DOUBLE_EQ(30.0, fc.surfaces().ailerons);
    fc.step(&s, nullptr, nullptr, 1 + fmofp::fcs::kAutopilotStaleFrames);
    EXPECT_DOUBLE_EQ(0.0, fc.surfaces().ailerons) << "the FMS stopped saying";
}

}  // namespace
