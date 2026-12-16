#include <fmofp/airframe/airframe_manager.hpp>

namespace fmofp::airframe {

namespace {

using icd::TerminalState;

bool commandable(TerminalState s) noexcept {
    return s == TerminalState::STANDBY || s == TerminalState::NORMAL || s == TerminalState::TEST ||
           s == TerminalState::MAINTENANCE || s == TerminalState::CALIBRATION;
}

}  // namespace

Status AirframeManager::init() noexcept {
    reading_ = icd::PlantAirframe{};
    have_reading_ = false;
    reading_frame_ = 0;
    passes_ = 0;
    gear_state_ = icd::GearState::UNKNOWN;  // UNKNOWN until something commands it
    fms_gear_ = icd::GearPosition::UNKNOWN;
    have_fms_gear_ = false;
    sensed_gear_ = icd::GearPosition::UNKNOWN;
    sensed_frame_ = 0;
    cmd_status_ = icd::CmdStatus::NONE;
    status_ = icd::AfrStatus{};
    status_.state = TerminalState::INITIALIZING;
    status_.healthy = true;
    self_test_started_ = 0;
    self_test_running_ = false;
    bit_.reset();
    mode_seq_ = bus::CommandSequence{};
    cmd_seq_ = bus::CommandSequence{};
    fill_status(0);
    return Status::kOk;
}

void AirframeManager::reset() noexcept { (void)init(); }

void AirframeManager::start_self_test() noexcept {
    self_test_running_ = true;
    bit_.start();
}

bool AirframeManager::sensors_fresh(std::uint32_t frame) const noexcept {
    return have_reading_ && frame >= reading_frame_ && frame - reading_frame_ < kSensorStaleFrames;
}

icd::GearState AirframeManager::control_landing_gear(GearCommand what) noexcept {
    // target = "DEPLOYED" if command == "deploy" else "RETRACTED"; the same state again is no action.
    const icd::GearState target = what == GearCommand::DEPLOY ? icd::GearState::DEPLOYED : icd::GearState::RETRACTED;
    gear_state_ = target;
    return gear_state_;
}

void AirframeManager::follow_fms_gear(const icd::FmsControlStatus* fms) noexcept {
    // The FMS's gear command drives control_landing_gear when it changes: DOWN deploys, UP retracts; UNKNOWN and
    // IN_TRANSIT command nothing.
    if (fms != nullptr && (!have_fms_gear_ || fms->gear != fms_gear_)) {
        fms_gear_ = fms->gear;
        have_fms_gear_ = true;
        if (fms->gear == icd::GearPosition::DOWN) {
            (void)control_landing_gear(GearCommand::DEPLOY);
        } else if (fms->gear == icd::GearPosition::UP) {
            (void)control_landing_gear(GearCommand::RETRACT);
        }
    }
}

void AirframeManager::step(const icd::PlantAirframe* sensors, const icd::FmsControlStatus* fms,
                           std::uint32_t frame, const icd::PlantSensors* flight) noexcept {
    if (flight != nullptr) {
        sensed_gear_ = flight->gear;
        sensed_frame_ = frame;
    }
    if (sensors != nullptr && sensors->epoch != 0) {
        const bool new_reading = !have_reading_ || sensors->epoch != reading_.epoch;
        reading_ = *sensors;
        have_reading_ = true;
        reading_frame_ = frame;
        if (new_reading && passes_ < 0xFFFFFFFFU) {
            ++passes_;  // monitor_airframe: the readings logged, nothing judged
        }
    }
    follow_fms_gear(fms);
    const bool fresh = sensors_fresh(frame);

    if (self_test_running_) {
        if (self_test_started_ == 0) {
            self_test_started_ = frame == 0 ? 1 : frame;
        } else if (frame - self_test_started_ >= kSelfTestFrames) {
            self_test_running_ = false;
            self_test_started_ = 0;
            bit_.finish(known_answer_test());
        }
    }

    if (status_.state == TerminalState::INITIALIZING && fresh) {
        status_.state = TerminalState::NORMAL;
    } else if (status_.state == TerminalState::NORMAL && !fresh) {
        status_.state = TerminalState::DEGRADED;
    } else if (status_.state == TerminalState::DEGRADED && fresh) {
        status_.state = TerminalState::NORMAL;
    }
    status_.mode_transition = false;
    fill_status(frame);
}

bool AirframeManager::known_answer_test() noexcept {
    // The FMS's gear DOWN deploys the gear, the same field again commands nothing (a retract by hand stands),
    // and UP retracts a gear deployed by hand. A wrong answer is a fault in this partition's own logic.
    AirframeManager t;
    (void)t.init();  // cannot fail: it only sets members
    icd::FmsControlStatus fms{};
    fms.gear = icd::GearPosition::DOWN;
    t.follow_fms_gear(&fms);
    const bool deployed = t.gear_state() == icd::GearState::DEPLOYED;
    const bool retracted = t.control_landing_gear(GearCommand::RETRACT) == icd::GearState::RETRACTED;
    t.follow_fms_gear(&fms);
    const bool unchanged = t.gear_state() == icd::GearState::RETRACTED;
    (void)t.control_landing_gear(GearCommand::DEPLOY);
    fms.gear = icd::GearPosition::UP;
    t.follow_fms_gear(&fms);
    // The limits: a strain over its limit and a temperature off the range raise their flags, a nominal reading none.
    t.have_reading_ = true;
    t.reading_.wing_root_strain = 1600.0;
    t.reading_.fuselage_strain = 950.0;
    t.reading_.leading_edge_temp = 130.0;
    t.fill_status(1);
    const bool judged = t.status_.wing_root_overstress && t.status_.fuselage_overstress && t.status_.leading_edge_out_of_range;
    t.reading_.wing_root_strain = 400.0;
    t.reading_.fuselage_strain = 300.0;
    t.reading_.leading_edge_temp = 10.0;
    t.fill_status(2);
    const bool nominal = !t.status_.wing_root_overstress && !t.status_.fuselage_overstress && !t.status_.leading_edge_out_of_range;
    return deployed && retracted && unchanged && t.gear_state() == icd::GearState::RETRACTED && judged && nominal;
}

void AirframeManager::command_mode(const icd::AfrModeCmd& cmd) noexcept {
    if (!mode_seq_.accept(cmd.cmd_seq)) {
        return;
    }
    status_.last_cmd_seq = cmd.cmd_seq;
    if (!commandable(cmd.requested_state)) {
        status_.cmd_rejected = true;
        return;
    }
    status_.cmd_rejected = false;
    status_.state = cmd.requested_state;
    status_.mode_transition = false;
}

void AirframeManager::command(const icd::AfrCmd& cmd, std::uint32_t frame) noexcept {
    if (!cmd_seq_.accept(cmd.cmd_seq)) {
        return;
    }
    cmd_status_ = icd::CmdStatus::ACCEPTED;
    switch (cmd.command) {
        case icd::AirframeCommand::GEAR_DEPLOY:
            (void)control_landing_gear(GearCommand::DEPLOY);
            break;
        case icd::AirframeCommand::GEAR_RETRACT:
            (void)control_landing_gear(GearCommand::RETRACT);
            break;
        case icd::AirframeCommand::NONE:
        default:
            cmd_status_ = icd::CmdStatus::REJECTED_INVALID;
            break;
    }
    fill_status(frame);
}

void AirframeManager::fill_status(std::uint32_t frame) noexcept {
    status_.gear_state = gear_state_;
    const bool sensed = frame >= sensed_frame_ && frame - sensed_frame_ < kGearStaleFrames;
    status_.gear_position = sensed ? sensed_gear_ : icd::GearPosition::UNKNOWN;
    status_.afr_cmd_status = cmd_status_;
    status_.sensors_valid = sensors_fresh(frame);
    status_.healthy = !bit_.failed();
    status_.wing_root_strain = reading_.wing_root_strain;
    status_.fuselage_strain = reading_.fuselage_strain;
    status_.leading_edge_temp = reading_.leading_edge_temp;
    status_.wing_root_overstress = have_reading_ && reading_.wing_root_strain > kWingRootLimitUe;
    status_.fuselage_overstress = have_reading_ && reading_.fuselage_strain > kFuselageLimitUe;
    status_.leading_edge_out_of_range = have_reading_ && (reading_.leading_edge_temp < kLeadingEdgeMinC ||
                                                           reading_.leading_edge_temp > kLeadingEdgeMaxC);
}

}  // namespace fmofp::airframe
