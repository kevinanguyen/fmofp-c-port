#include <fmofp/fcs/autopilot.hpp>

#include <algorithm>
#include <cmath>

namespace fmofp::fcs {
namespace {

constexpr double kDegPerRad = 57.29577951308232;

bool usable(icd::Ssm ssm, double value) noexcept { return ssm == icd::Ssm::NORMAL && std::isfinite(value); }

double limit(double value, double most) noexcept { return std::max(-most, std::min(most, value)); }

// The shortest turn from `heading` to `target`, degrees, + to the right.
double turn_to(double target, double heading) noexcept {
    double error = std::fmod(target - heading, 360.0);
    if (error > 180.0) {
        error -= 360.0;
    } else if (error < -180.0) {
        error += 360.0;
    }
    return error;
}

// The most travel a commanded rate allows, within the surface's own limit.
double travel(bool rate_given, double rate, double dps_per_pct, double most) noexcept {
    return rate_given ? std::min(most, std::fabs(rate) / dps_per_pct) : most;
}

}  // namespace

AutopilotDemand autopilot_demand(const icd::PlantSensors& s, const icd::FmsNavUpdateStatus& targets) noexcept {
    AutopilotDemand out{};
    if (targets.heading_engaged && usable(s.heading_ssm, s.heading) && usable(s.roll_ssm, s.roll)) {
        const double bank = limit(turn_to(targets.heading, s.heading) * kBankPerHeadingDeg, kMaxBankDeg);
        out.ailerons = limit((bank - s.roll) * kAileronPerBankDeg, kMaxAileronPct);
    }
    const bool altitude = targets.altitude_engaged && usable(s.altitude_ssm, s.altitude);
    if ((altitude || (!targets.altitude_engaged && targets.vertical_speed_engaged)) &&
        usable(s.pitch_ssm, s.pitch) && usable(s.airspeed_ssm, s.airspeed)) {
        double rate = targets.vertical_speed;
        if (altitude) {
            const bool given = targets.vertical_speed_engaged && std::fabs(targets.vertical_speed) > 0.0;
            const double most = given ? std::fabs(targets.vertical_speed) : kDefaultClimbFpm;
            rate = limit((targets.altitude - s.altitude) * kFpmPerAltitudeFt, most);
        }
        const double along = std::max(kMinSteeringKt, s.airspeed) * kFpmPerKt;
        const double pitch = limit(std::asin(limit(rate / along, 1.0)) * kDegPerRad, kMaxPitchDeg);
        out.elevator = limit((pitch - s.pitch) * kElevatorPerPitchDeg, kMaxElevatorPct);
    }
    return out;
}

AutopilotDemand attitude_demand(const icd::PlantSensors& s, const icd::FmsAttitudeStatus& hold) noexcept {
    AutopilotDemand out{};
    if (hold.roll_engaged && usable(s.roll_ssm, s.roll)) {
        const double most = travel(hold.roll_rate_engaged, hold.roll_rate, kRollDpsPerPct, kMaxAileronPct);
        out.ailerons = limit((hold.roll - s.roll) * kAileronPerBankDeg, most);
    }
    if (hold.pitch_engaged && usable(s.pitch_ssm, s.pitch)) {
        const double most = travel(hold.pitch_rate_engaged, hold.pitch_rate, kPitchDpsPerPct, kMaxElevatorPct);
        out.elevator = limit((hold.pitch - s.pitch) * kElevatorPerPitchDeg, most);
    }
    if (hold.yaw_engaged && usable(s.heading_ssm, s.heading)) {
        const double most = travel(hold.yaw_rate_engaged, hold.yaw_rate, kYawDpsPerPct, kMaxRudderPct);
        out.rudder = limit(turn_to(hold.yaw, s.heading) * kRudderPerYawDeg, most);
    } else if (!hold.yaw_engaged && hold.yaw_rate_engaged) {
        out.rudder = limit(hold.yaw_rate / kYawDpsPerPct, kFullRudderPct);
    }
    return out;
}

}  // namespace fmofp::fcs
