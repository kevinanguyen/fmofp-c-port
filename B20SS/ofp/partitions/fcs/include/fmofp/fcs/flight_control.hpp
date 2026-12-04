#ifndef FMOFP_FCS_FLIGHT_CONTROL_HPP
#define FMOFP_FCS_FLIGHT_CONTROL_HPP

#include <array>
#include <cstdint>

#include <fmofp/bus/remote_terminal.hpp>
#include <fmofp/fcs/control_laws.hpp>
#include <fmofp/bus/status.hpp>
#include <fmofp/icd/messages.hpp>

// The flight control partition's logic, ported from
// Systems/flightControlSys (groundCollisionAvoidanceSys.py and
// performaneMonitoring.py) and the FCS command handling the ICD defines.
// Everything here is pure: inputs are ICD messages, outputs are ICD messages,
// and nothing touches the bus or the clock, so the tests can drive it frame
// by frame. The random-walk "flight computer" of the Python is simulation,
// not flight logic; it lives in the plant terminal, not here.

namespace fmofp::fcs {

// groundCollisionAvoidanceSys.py module constants.
struct GcasThresholds {
    double pullup_vs_fpm{-4000.0};   // PULLUP when vs <= this ...
    double pullup_alt_ft{2000.0};    // ... and altitude < this
    double sink_vs_fpm{-2000.0};     // SINK RATE when vs <= this
    double terrain_ft{500.0};        // TERRAIN when clearance < this
    double alt_low_ft{200.0};        // ALT LOW when altitude < this (and no TERRAIN)
};

// performaneMonitoring.PerformanceMonitor.LIMITS: an exceedance while |value| > limit.
struct EnvelopeLimits {
    double g{9.0};
    double aoa_deg{25.0};
    double roll_deg{60.0};
    double pitch_deg{45.0};
    double vs_fpm{6000.0};
};

// Sensor data older than this many frames is treated as absent (ICD README
// section 4: stale after 3 periods; FCS_SENSORS is 50 Hz, one per frame).
constexpr std::uint32_t kSensorStaleFrames = 3;
// FCS_TERRAIN, the terrain-following radar's guidance, is 10 Hz.
constexpr std::uint32_t kTerrainStaleFrames = 15;
// BCAST_ENG_ENGINE_STATUS, the engine computer's status heard by broadcast, is 5 Hz.
constexpr std::uint32_t kEngineStaleFrames = 30;
// The pilot station's input (FCS_PILOT_INPUT) and the rate gyros (FCS_RATES), both 50 Hz, are stale after three
// frames, as the sensors are (v1.30, the flight simulator's FS2a).
constexpr std::uint32_t kPilotStaleFrames = 3;
constexpr std::uint32_t kRatesStaleFrames = 3;
// The partition's frame, the laws' time step (50 Hz).
constexpr double kFrameSeconds = 0.02;
// FCS_PERF_STATUS.fuel_efficiency's largest encodable value.
constexpr double kMaxFuelEfficiency = 65.535;

// The terrain clearance the ground collision avoidance function works with:
// the radar's minimum clearance over the profile ahead, or none at all, which
// is what the Python's GCAS had whenever the TFR gave it nothing.
struct TerrainClearance {
    bool valid{false};
    double feet{0.0};
};

// The engines' total fuel flow the envelope monitor's fuel efficiency divides
// by, from ENG_ENGINE_STATUS, or none: performaneMonitoring read it from the
// engine control unit, which the C++ hears by broadcast from the engine computer.
struct EngineFuelFlow {
    bool valid{false};
    double kgh{0.0};
};

class FlightControl {
public:
    [[nodiscard]] Status init() noexcept;

    // The partition's frame. `sensors` is the FCS_SENSORS received this frame,
    // `terrain` the FCS_TERRAIN and `engine` the BCAST_ENG_ENGINE_STATUS, each
    // null if none arrived; `frame` is the partition's own frame count.
    void step(const icd::FcsSensors* sensors, const icd::FcsTerrain* terrain, const icd::BcastEngEngineStatus* engine,
              std::uint32_t frame) noexcept;

    // The flight control law's frame (v1.30, FS2a), after step(). `pilot_input` is the FCS_PILOT_INPUT received
    // this frame and `gyros` the FCS_RATES, each null if none arrived. The law is the one the pilot station asks for
    // while its input is fresh and vouched for and the computer is NORMAL or DEGRADED, SURFACE otherwise. NORMAL
    // (FS2b, control_laws.hpp) is flown while the sensors and rate gyros it needs are fresh and vouched for, and
    // falls back to DIRECT when they are not; it engages on the surfaces as they are. Under DIRECT the ailerons, elevator and rudder follow the stick
    // and pedals percent for percent; leaving DIRECT puts those three back to neutral, so a lost stick cannot hold a
    // deflection. FCS_SURFACE_STATUS.law reports the law flown.
    void fly(const icd::FcsPilotInput* pilot_input, const icd::FcsRates* gyros, std::uint32_t frame) noexcept;

    // Commands, each applied only when its cmd_seq is new (ICD README section 5). Under a law other than SURFACE,
    // an FCS_SURFACE_CMD for the ailerons, elevator or rudder is refused (REJECTED_STATE); flaps and spoilers
    // are still taken.
    void command_mode(const icd::FcsModeCmd& cmd) noexcept;
    void command_surface(const icd::FcsSurfaceCmd& cmd) noexcept;

    // Mode code effects, relayed by the process from its RemoteTerminal.
    void reset() noexcept;
    void start_self_test() noexcept;

    [[nodiscard]] const icd::FcsStatus& status() const noexcept { return status_; }
    [[nodiscard]] const icd::FcsAttitude& attitude() const noexcept { return attitude_; }
    [[nodiscard]] const icd::FcsGcasAlerts& gcas() const noexcept { return gcas_; }
    [[nodiscard]] const icd::FcsPerfStatus& perf() const noexcept { return perf_; }
    [[nodiscard]] const icd::FcsSurfaceStatus& surfaces() const noexcept { return surfaces_; }
    [[nodiscard]] icd::TerminalState state() const noexcept { return status_.state; }
    [[nodiscard]] bus::BitWord bit() const noexcept { return bit_; }
    [[nodiscard]] icd::FcsLaw law() const noexcept { return surfaces_.law; }
    // The rate gyros as last received, and whether they are fresh this frame (for FS2b's laws).
    [[nodiscard]] const icd::PlantRates& rates() const noexcept { return last_rates_; }
    [[nodiscard]] bool rates_fresh() const noexcept { return rates_fresh_; }
    [[nodiscard]] const NormalLaw& normal_law() const noexcept { return normal_; }

    // The two decision functions, exposed so tests can table them against the Python.
    static icd::FcsGcasAlerts evaluate_gcas(const icd::PlantSensors& s, const TerrainClearance& clearance,
                                            const GcasThresholds& t) noexcept;
    static icd::FcsPerfStatus evaluate_envelope(const icd::PlantSensors& s, const EngineFuelFlow& fuel,
                                                const EnvelopeLimits& l) noexcept;

private:
    void produce_outputs(bool sensors_valid, bool terrain_valid, bool engine_valid) noexcept;
    void invalidate_outputs() noexcept;

    icd::FcsStatus status_{};
    icd::FcsAttitude attitude_{};
    icd::FcsGcasAlerts gcas_{};
    icd::FcsPerfStatus perf_{};
    icd::FcsSurfaceStatus surfaces_{};
    icd::PlantSensors last_sensors_{};
    bool have_sensors_{false};
    std::uint32_t last_sensor_frame_{0};
    icd::RdrTfrGuidance last_terrain_{};
    bool have_terrain_{false};
    std::uint32_t last_terrain_frame_{0};
    icd::EngEngineStatus last_engine_{};
    bool have_engine_{false};
    std::uint32_t last_engine_frame_{0};
    // The NORMAL law's inputs from the last sensors, rates and pilot input; false when one it needs is missing.
    [[nodiscard]] bool normal_inputs(bool sensors_fresh, NormalLawInputs& in) const noexcept;

    NormalLaw normal_{};
    icd::PilotInput last_pilot_{};
    bool have_pilot_{false};
    std::uint32_t last_pilot_frame_{0};
    icd::PlantRates last_rates_{};
    bool have_rates_{false};
    std::uint32_t last_rates_frame_{0};
    bool rates_fresh_{false};
    std::uint32_t self_test_started_{0};
    bool self_test_running_{false};
    bus::BitWord bit_{};
    bus::CommandSequence mode_seq_{};
    bus::CommandSequence surface_seq_{};
    GcasThresholds gcas_thresholds_{};
    EnvelopeLimits limits_{};
};

}  // namespace fmofp::fcs

#endif
