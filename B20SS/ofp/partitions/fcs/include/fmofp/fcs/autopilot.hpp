#ifndef FMOFP_FCS_AUTOPILOT_HPP
#define FMOFP_FCS_AUTOPILOT_HPP

#include <fmofp/icd/messages.hpp>

// The autopilot's steering (ICD v1.33): from the sensed flight state and the targets the flight management
// system says are engaged, the aileron and elevator deflections that fly them. Heading goes to a bank angle and
// the bank to the ailerons; altitude goes to a vertical speed, the vertical speed to a pitch angle and the pitch to
// the elevator. Airspeed is the engine computer's autothrottle, not here. The attitude the flight management system
// holds (ICD v1.34) is flown the same way: roll to the ailerons, pitch to the elevator, yaw to the rudder. Pure: no
// bus, no clock, no state.

namespace fmofp::fcs {

constexpr double kBankPerHeadingDeg = 2.0;    // bank asked per degree of heading error
constexpr double kMaxBankDeg = 30.0;
constexpr double kAileronPerBankDeg = 1.0;    // percent of travel per degree of bank error
constexpr double kMaxAileronPct = 30.0;
constexpr double kFpmPerAltitudeFt = 6.0;     // vertical speed asked per foot of altitude error
constexpr double kDefaultClimbFpm = 3000.0;   // the rate to a target altitude when none is given
constexpr double kMaxPitchDeg = 15.0;
constexpr double kElevatorPerPitchDeg = 1.5;  // percent of travel per degree of pitch error
constexpr double kMaxElevatorPct = 25.0;
constexpr double kFpmPerKt = 101.2686;        // 1 kt straight up, in ft/min
constexpr double kMinSteeringKt = 100.0;
constexpr double kRudderPerYawDeg = 2.0;      // percent of travel per degree of yaw error
constexpr double kMaxRudderPct = 30.0;
constexpr double kFullRudderPct = 100.0;      // a commanded yaw rate may use the whole rudder
// The turn rate a percent of travel gives (the flight model's aircraft): what a commanded rate limits.
constexpr double kRollDpsPerPct = 1.2;
constexpr double kPitchDpsPerPct = 0.6;
constexpr double kYawDpsPerPct = 0.3;

struct AutopilotDemand {
    double ailerons{0.0};  // percent of travel, + rolls right
    double elevator{0.0};  // percent of travel, + pitches up
    double rudder{0.0};    // percent of travel, + yaws right
};

// An axis whose sensed values cannot be used is left neutral.
AutopilotDemand autopilot_demand(const icd::PlantSensors& s, const icd::FmsNavUpdateStatus& targets) noexcept;
// The held attitude (FMS_ATTITUDE_STATUS). Only the axes it says are engaged are steered.
AutopilotDemand attitude_demand(const icd::PlantSensors& s, const icd::FmsAttitudeStatus& hold) noexcept;

}  // namespace fmofp::fcs

#endif
