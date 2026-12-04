#include <fmofp/fcs/control_laws.hpp>

#include <algorithm>
#include <cmath>

namespace fmofp::fcs {

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kG = 9.80665;               // m/s2
constexpr double kMpsPerKt = 0.514444;
constexpr double kMinAirspeedKt = 60.0;      // below this the turn terms and the schedule stop growing
constexpr double kMaxTurnBankDeg = 70.0;
constexpr double kFullTravel = 100.0;

double rad(double deg) noexcept { return deg * kPi / 180.0; }
double deg(double rad_value) noexcept { return rad_value * 180.0 / kPi; }
double travel(double pct) noexcept { return std::clamp(pct, -kFullTravel, kFullTravel); }
bool centred(double stick_pct, double detent) noexcept { return std::fabs(stick_pct) <= detent; }

}  // namespace

double NormalLaw::true_airspeed_kt(double calibrated_kt, double altitude_ft) noexcept {
    return calibrated_kt * (1.0 + 0.02 * std::max(0.0, altitude_ft) / 1000.0);
}

double NormalLaw::turn_pitch_rate_dps(double roll_deg, double tas_kt) noexcept {
    const double phi = rad(std::clamp(roll_deg, -kMaxTurnBankDeg, kMaxTurnBankDeg));
    const double v = std::max(kMinAirspeedKt, tas_kt) * kMpsPerKt;
    // A level turn at bank phi turns at g tan(phi) / V; the body sees sin(phi) of it as pitch rate.
    return deg(kG / v * std::sin(phi) * std::sin(phi) / std::cos(phi));
}

double NormalLaw::turn_yaw_rate_dps(double roll_deg, double tas_kt) noexcept {
    const double phi = rad(std::clamp(roll_deg, -kMaxTurnBankDeg, kMaxTurnBankDeg));
    const double v = std::max(kMinAirspeedKt, tas_kt) * kMpsPerKt;
    return deg(kG / v * std::sin(phi));  // the turn rate g tan(phi) / V, of which the body sees cos(phi) as yaw rate
}

void NormalLaw::engage(const NormalLawInputs& in, const SurfaceDemand& present) noexcept {
    theta_ref_ = std::clamp(in.pitch_deg, gains_.pitch_min_deg, gains_.pitch_max_deg);
    phi_ref_ = std::clamp(in.roll_deg, -gains_.bank_hold_max_deg, gains_.bank_hold_max_deg);
    pitch_held_ = true;
    roll_held_ = true;
    i_elevator_ = travel(present.elevator);
    i_ailerons_ = travel(present.ailerons);
    i_rudder_ = travel(present.rudder);
    q_demand_ = 0.0;
    p_demand_ = 0.0;
}

SurfaceDemand NormalLaw::step(const NormalLawInputs& in, double dt) noexcept {
    const NormalLawGains& g = gains_;
    const double speed = std::max(kMinAirspeedKt, in.airspeed_kt);
    const double ratio = g.ref_airspeed_kt / speed;
    const double schedule = std::clamp(ratio * ratio, g.min_schedule, g.max_schedule);
    const double tas = true_airspeed_kt(speed, in.altitude_ft);

    // Pitch: rate command, attitude hold.
    const bool pitch_centred = centred(in.stick_pitch_pct, g.detent_pct);
    double q_dem = turn_pitch_rate_dps(in.roll_deg, tas);
    if (pitch_centred) {
        if (!pitch_held_) {
            theta_ref_ = std::clamp(in.pitch_deg, g.pitch_min_deg, g.pitch_max_deg);
        }
        q_dem += g.k_theta * (theta_ref_ - in.pitch_deg);
    } else {
        q_dem += travel(in.stick_pitch_pct) / kFullTravel * g.max_pitch_rate_dps;
        q_dem = std::min(q_dem, g.k_theta * (g.pitch_max_deg - in.pitch_deg));
        q_dem = std::max(q_dem, g.k_theta * (g.pitch_min_deg - in.pitch_deg));
    }
    pitch_held_ = pitch_centred;
    const double wanted = q_dem;
    q_dem = std::min(q_dem, g.k_aoa * (g.aoa_max_deg - in.aoa_deg));
    q_dem = std::min(q_dem, g.k_nz * (g.nz_max - in.nz_g));
    q_dem = std::max(q_dem, g.k_nz * (g.nz_min - in.nz_g));
    if (pitch_centred && q_dem < wanted) {
        theta_ref_ = std::min(theta_ref_, in.pitch_deg);  // a protection is pushing: the hold gives way
    }
    q_demand_ = q_dem;
    const double q_error = q_dem - in.q_dps;

    // Roll: rate command, bank hold.
    const bool roll_centred = centred(in.stick_roll_pct, g.detent_pct);
    double p_dem = 0.0;
    if (roll_centred) {
        if (!roll_held_) {
            phi_ref_ = in.roll_deg;
        }
        phi_ref_ = std::clamp(phi_ref_, -g.bank_hold_max_deg, g.bank_hold_max_deg);
        p_dem = g.k_phi * (phi_ref_ - in.roll_deg);
    } else {
        p_dem = travel(in.stick_roll_pct) / kFullTravel * g.max_roll_rate_dps;
    }
    roll_held_ = roll_centred;
    p_dem = std::min(p_dem, g.k_phi * (g.bank_max_deg - in.roll_deg));
    p_dem = std::max(p_dem, g.k_phi * (-g.bank_max_deg - in.roll_deg));
    p_demand_ = p_dem;
    const double p_error = p_dem - in.p_dps;

    // Yaw: damper toward the coordinated turn's yaw rate, the sideslip fed back, the pedals.
    const double r_error = turn_yaw_rate_dps(in.roll_deg, tas) - in.r_dps;
    const double beta = in.beta_valid ? in.beta_deg : 0.0;

    // Proportional-integral, each integrator held inside full travel (no wind-up past the stops).
    i_elevator_ = travel(i_elevator_ + schedule * g.kiq * q_error * dt);
    i_ailerons_ = travel(i_ailerons_ + schedule * g.kip * p_error * dt);
    if (in.beta_valid) {
        i_rudder_ = travel(i_rudder_ + schedule * g.kibeta * beta * dt);
    }
    SurfaceDemand out{};
    out.elevator = travel(i_elevator_ + schedule * g.kq * q_error);
    out.ailerons = travel(i_ailerons_ + schedule * g.kp * p_error);
    out.rudder = travel(i_rudder_ + schedule * (g.kr * r_error + g.kbeta * beta) +
                        g.pedal_gain * travel(in.pedals_pct));
    return out;
}

}  // namespace fmofp::fcs
