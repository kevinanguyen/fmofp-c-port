#ifndef FMOFP_FCS_CONTROL_LAWS_HPP
#define FMOFP_FCS_CONTROL_LAWS_HPP

// The fly-by-wire NORMAL law (the flight simulator's FS2b, FLIGHT_SIM.md; ICD v1.30's fcs_law NORMAL).
//
// New flight logic, not a port: the Python had no control laws. Pure and frame by frame, as the rest of the
// partition: no heap, no clock, no bus. Units are degrees, degrees per second, knots, g and percent of surface
// travel, in FCS_SURFACE_STATUS's signs (ailerons + roll right, elevator + nose up, rudder + nose right).
//
// Pitch: the stick commands a pitch rate (full aft = max_pitch_rate). Centred (inside the detent) the law holds the
//   pitch attitude it had when the stick came back, plus the pitch rate a coordinated turn needs at that bank. The
//   elevator is a proportional-integral loop on the pitch-rate error; the integrator is the automatic trim.
// Roll: the stick commands a roll rate (full = max_roll_rate). Centred the law holds the bank it had, up to
//   bank_hold_max (beyond it, it rolls back to bank_hold_max); it never commands past bank_max.
// Yaw: a yaw damper toward the yaw rate of a coordinated turn, sideslip fed back with an integrator (an engine out is
//   trimmed away), and the pedals on top.
// Protections, on the pitch-rate demand: angle of attack (aoa_max), load factor (nz_min..nz_max) and pitch attitude
//   (pitch_min..pitch_max), each a limit that grows as the aircraft nears it. While a protection holds the demand
//   below what the attitude hold asks, the held attitude follows the aircraft down, so the law does not pull back
//   into the limit once it lets go.
// The loop gains scale with (ref_airspeed / airspeed)^2, the surfaces' authority falling with dynamic pressure.

namespace fmofp::fcs {

struct NormalLawGains {
    double max_pitch_rate_dps{5.0};
    double max_roll_rate_dps{15.0};
    double detent_pct{2.0};          // |stick| at or under this is centred
    double k_theta{0.6};             // deg/s of pitch rate per deg of attitude error
    double kq{15.0};                  // % elevator per deg/s of pitch-rate error, at ref_airspeed
    double kiq{10.0};                 // % elevator per deg of integrated pitch-rate error, at ref_airspeed
    double k_phi{0.8};               // deg/s of roll rate per deg of bank error
    double kp{10.0};                  // % aileron per deg/s of roll-rate error
    double kip{4.0};
    double kr{25.0};                 // % rudder per deg/s of yaw-rate error
    double kbeta{4.0};               // % rudder per deg of sideslip
    double kibeta{2.0};
    double pedal_gain{0.5};          // % rudder per % pedal
    double ref_airspeed_kt{250.0};
    double min_schedule{0.25};
    double max_schedule{4.0};
    double aoa_max_deg{12.0};
    double k_aoa{3.0};               // deg/s of pitch rate allowed per deg below aoa_max
    double nz_max{2.5};
    double nz_min{-1.0};
    double k_nz{6.0};                // deg/s per g
    double pitch_max_deg{30.0};
    double pitch_min_deg{-15.0};
    double bank_hold_max_deg{33.0};
    double bank_max_deg{60.0};
};

// What the law reads each frame. `beta_valid` false leaves the sideslip terms out.
struct NormalLawInputs {
    double pitch_deg{0.0};
    double roll_deg{0.0};
    double airspeed_kt{0.0};
    double altitude_ft{0.0};
    double aoa_deg{0.0};
    double nz_g{1.0};
    double p_dps{0.0};
    double q_dps{0.0};
    double r_dps{0.0};
    double beta_deg{0.0};
    bool beta_valid{false};
    double stick_pitch_pct{0.0};
    double stick_roll_pct{0.0};
    double pedals_pct{0.0};
};

struct SurfaceDemand {
    double ailerons{0.0};
    double elevator{0.0};
    double rudder{0.0};
};

class NormalLaw {
public:
    explicit NormalLaw(const NormalLawGains& gains = NormalLawGains{}) noexcept : gains_(gains) {}

    // Engages the law on the aircraft as it is, its integrators at the surfaces' present deflections, so the
    // surfaces do not jump.
    void engage(const NormalLawInputs& in, const SurfaceDemand& present) noexcept;

    // One frame of dt seconds.
    [[nodiscard]] SurfaceDemand step(const NormalLawInputs& in, double dt) noexcept;

    [[nodiscard]] const NormalLawGains& gains() const noexcept { return gains_; }
    [[nodiscard]] double pitch_hold_deg() const noexcept { return theta_ref_; }
    [[nodiscard]] double bank_hold_deg() const noexcept { return phi_ref_; }
    [[nodiscard]] double pitch_rate_demand_dps() const noexcept { return q_demand_; }
    [[nodiscard]] double roll_rate_demand_dps() const noexcept { return p_demand_; }

    // The pitch rate (deg/s) and yaw rate a coordinated level turn at this bank and airspeed needs.
    static double turn_pitch_rate_dps(double roll_deg, double tas_kt) noexcept;
    static double turn_yaw_rate_dps(double roll_deg, double tas_kt) noexcept;
    // The true airspeed from the calibrated one and the altitude (2 % a thousand feet, the pilot's rule).
    static double true_airspeed_kt(double calibrated_kt, double altitude_ft) noexcept;

private:
    NormalLawGains gains_;
    double theta_ref_{0.0};
    double phi_ref_{0.0};
    bool pitch_held_{true};
    bool roll_held_{true};
    double i_elevator_{0.0};
    double i_ailerons_{0.0};
    double i_rudder_{0.0};
    double q_demand_{0.0};
    double p_demand_{0.0};
};

}  // namespace fmofp::fcs

#endif
