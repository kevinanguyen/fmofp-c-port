// The fly-by-wire NORMAL law (the flight simulator's FS2b): its signs, its holds, its protections and its
// schedule, frame by frame against a law that sees no motion, so each term shows alone. The closed loop with the
// JSBSim aircraft is test_fcs_normal_law.py's.
#include <gtest/gtest.h>

#include <cmath>

#include <fmofp/fcs/control_laws.hpp>

namespace {

using fmofp::fcs::NormalLaw;
using fmofp::fcs::NormalLawGains;
using fmofp::fcs::NormalLawInputs;
using fmofp::fcs::SurfaceDemand;

constexpr double kDt = 0.02;
constexpr double kPi = 3.14159265358979323846;

// Straight and level at the reference airspeed.
NormalLawInputs level() {
    NormalLawInputs in{};
    in.pitch_deg = 3.0;
    in.airspeed_kt = 250.0;
    in.altitude_ft = 10000.0;
    in.aoa_deg = 3.0;
    in.nz_g = 1.0;
    in.beta_valid = true;
    return in;
}

NormalLaw engaged(const NormalLawInputs& in, SurfaceDemand present = SurfaceDemand{}) {
    NormalLaw law;
    law.engage(in, present);
    return law;
}

TEST(NormalLaw, EngagesWithoutAJumpAndHoldsWhatItFound) {
    const NormalLawInputs in = level();
    SurfaceDemand trimmed{};
    trimmed.elevator = -7.0;  // the surfaces where the previous law left them
    trimmed.ailerons = 1.5;
    trimmed.rudder = -2.0;
    NormalLaw law = engaged(in, trimmed);
    const SurfaceDemand out = law.step(in, kDt);
    EXPECT_DOUBLE_EQ(-7.0, out.elevator);
    EXPECT_DOUBLE_EQ(1.5, out.ailerons);
    EXPECT_DOUBLE_EQ(-2.0, out.rudder);
    EXPECT_DOUBLE_EQ(3.0, law.pitch_hold_deg());
    EXPECT_DOUBLE_EQ(0.0, law.bank_hold_deg());
}

TEST(NormalLaw, AftStickCommandsANoseUpRateAndUpElevator) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_pitch_pct = 50.0;
    const SurfaceDemand out = law.step(in, kDt);
    EXPECT_NEAR(0.5 * law.gains().max_pitch_rate_dps, law.pitch_rate_demand_dps(), 1e-9);
    EXPECT_GT(out.elevator, 0.0) << "elevator + is nose up";
    in.stick_pitch_pct = -50.0;
    EXPECT_LT(law.step(in, kDt).elevator, 0.0);
}

TEST(NormalLaw, CentredTheStickHoldsTheAttitudeItCameBackAt) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_pitch_pct = 40.0;
    (void)law.step(in, kDt);
    in.pitch_deg = 8.0;  // the nose came up
    in.stick_pitch_pct = 1.0;  // inside the detent
    (void)law.step(in, kDt);
    EXPECT_DOUBLE_EQ(8.0, law.pitch_hold_deg());
    in.pitch_deg = 7.0;  // it sags: the law asks for nose up
    (void)law.step(in, kDt);
    EXPECT_NEAR(law.gains().k_theta * 1.0, law.pitch_rate_demand_dps(), 1e-9);
}

TEST(NormalLaw, RightStickCommandsARightRollAndHoldsTheBank) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_roll_pct = 100.0;
    EXPECT_GT(law.step(in, kDt).ailerons, 0.0) << "ailerons + roll right";
    EXPECT_NEAR(law.gains().max_roll_rate_dps, law.roll_rate_demand_dps(), 1e-9);
    in.roll_deg = 20.0;
    in.stick_roll_pct = 0.0;
    (void)law.step(in, kDt);
    EXPECT_DOUBLE_EQ(20.0, law.bank_hold_deg());
    EXPECT_NEAR(0.0, law.roll_rate_demand_dps(), 1e-9);
}

TEST(NormalLaw, BeyondThirtyThreeDegreesCentredItRollsBackToThirtyThree) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_roll_pct = 80.0;
    (void)law.step(in, kDt);
    in.roll_deg = 45.0;
    in.stick_roll_pct = 0.0;
    (void)law.step(in, kDt);
    EXPECT_DOUBLE_EQ(33.0, law.bank_hold_deg());
    EXPECT_LT(law.roll_rate_demand_dps(), 0.0);
}

TEST(NormalLaw, FullStickNeverRollsPastSixty) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_roll_pct = 100.0;
    in.roll_deg = 62.0;
    (void)law.step(in, kDt);
    EXPECT_LT(law.roll_rate_demand_dps(), 0.0);
    in.stick_roll_pct = -100.0;
    in.roll_deg = -62.0;
    (void)law.step(in, kDt);
    EXPECT_GT(law.roll_rate_demand_dps(), 0.0);
}

TEST(NormalLaw, TheAngleOfAttackProtectionOverridesTheStickAndTheHoldGivesWay) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_pitch_pct = 100.0;
    in.aoa_deg = 13.0;  // one degree past aoa_max
    (void)law.step(in, kDt);
    EXPECT_NEAR(-law.gains().k_aoa, law.pitch_rate_demand_dps(), 1e-9);
    in.stick_pitch_pct = 0.0;
    in.pitch_deg = 20.0;
    (void)law.step(in, kDt);  // centred at 20 deg: hold 20 ...
    in.pitch_deg = 19.0;
    (void)law.step(in, kDt);  // ... but the protection pushes, so the hold follows down
    EXPECT_DOUBLE_EQ(19.0, law.pitch_hold_deg());
}

TEST(NormalLaw, TheLoadFactorAndPitchAttitudeAreProtected) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.stick_pitch_pct = 100.0;
    in.nz_g = 2.7;
    (void)law.step(in, kDt);
    EXPECT_LT(law.pitch_rate_demand_dps(), 0.0) << "past nz_max";
    in.nz_g = 1.0;
    in.pitch_deg = 31.0;
    (void)law.step(in, kDt);
    EXPECT_LT(law.pitch_rate_demand_dps(), 0.0) << "past pitch_max";
    in.stick_pitch_pct = -100.0;
    in.pitch_deg = -16.0;
    (void)law.step(in, kDt);
    EXPECT_GT(law.pitch_rate_demand_dps(), 0.0) << "past pitch_min";
    in.pitch_deg = 0.0;
    in.nz_g = -1.2;
    (void)law.step(in, kDt);
    EXPECT_GT(law.pitch_rate_demand_dps(), 0.0) << "past nz_min";
}

TEST(NormalLaw, ACoordinatedTurnsRatesAreAskedFor) {
    // 30 deg of bank at 300 kt true: turn rate g tan(30) / V = 2.08 deg/s; the body sees sin and cos of it.
    const double v = 300.0;
    const double omega = 9.80665 * std::tan(30.0 * kPi / 180.0) / (v * 0.514444) * 180.0 / kPi;
    EXPECT_NEAR(omega * 0.5, NormalLaw::turn_pitch_rate_dps(30.0, v), 1e-9);
    EXPECT_NEAR(omega * std::cos(30.0 * kPi / 180.0), NormalLaw::turn_yaw_rate_dps(30.0, v), 1e-9);
    EXPECT_DOUBLE_EQ(0.0, NormalLaw::turn_pitch_rate_dps(0.0, v));
    EXPECT_NEAR(300.0 * 1.2, NormalLaw::true_airspeed_kt(300.0, 10000.0), 1e-9);
}

TEST(NormalLaw, SideslipAndYawRateDriveTheRudderTheRightWay) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.beta_deg = 2.0;  // the wind from the right: the nose is left of the path
    EXPECT_GT(law.step(in, kDt).rudder, 0.0) << "rudder + nose right";
    NormalLaw damper = engaged(level());
    in = level();
    in.r_dps = 3.0;  // yawing right, wings level
    EXPECT_LT(damper.step(in, kDt).rudder, 0.0);
    NormalLaw pedals = engaged(level());
    in = level();
    in.pedals_pct = 40.0;
    EXPECT_NEAR(40.0 * pedals.gains().pedal_gain, pedals.step(in, kDt).rudder, 1e-9);
}

TEST(NormalLaw, TheIntegratorsTrimAndStopAtFullTravel) {
    NormalLawInputs in = level();
    NormalLaw law = engaged(in);
    in.q_dps = -1.0;  // a steady nose-down rate the law did not ask for
    SurfaceDemand out{};
    for (int i = 0; i < 50; ++i) {
        out = law.step(in, kDt);
    }
    const double integral = out.elevator - law.gains().kq * (law.pitch_rate_demand_dps() - in.q_dps);
    EXPECT_GT(integral, 1.0) << "the trim grows nose up";
    for (int i = 0; i < 100000; ++i) {
        out = law.step(in, kDt);
    }
    EXPECT_DOUBLE_EQ(100.0, out.elevator) << "and stops at the stop";
}

TEST(NormalLaw, TheGainsScaleWithDynamicPressure) {
    NormalLawInputs fast = level();
    fast.airspeed_kt = 500.0;  // four times the dynamic pressure: a quarter of the gain
    NormalLawInputs slow = level();
    NormalLaw at_ref = engaged(slow);
    NormalLaw at_fast = engaged(fast);
    slow.stick_pitch_pct = fast.stick_pitch_pct = 100.0;
    const double ref = at_ref.step(slow, kDt).elevator;
    const double quarter = at_fast.step(fast, kDt).elevator;
    EXPECT_NEAR(ref / 4.0, quarter, 0.05 * ref);
    NormalLawGains g{};
    EXPECT_DOUBLE_EQ(0.25, g.min_schedule);
}

}  // namespace
