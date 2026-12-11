#include <fmofp/bus/built_in_test.hpp>

#include <algorithm>

namespace fmofp::bus {

void BuiltInTest::reset() noexcept {
    failing_since_.fill(0U);
    in_progress_ = false;
    failed_ = false;
    fault_count_ = 0U;
    first_fault_ = BitFault::kNone;
}

void BuiltInTest::latch(BitFault fault) noexcept {
    if (!failed_) {
        first_fault_ = fault;
        if (fault_count_ < 255U) {
            ++fault_count_;
        }
    }
    failed_ = true;
}

void BuiltInTest::watch_input(std::size_t slot, bool failure_warning, std::uint32_t frame) noexcept {
    if (slot >= kMaxBitInputs) {
        return;
    }
    if (!failure_warning) {
        failing_since_[slot] = 0U;
        return;
    }
    if (failing_since_[slot] == 0U) {
        failing_since_[slot] = frame + 1U;  // + 1 so that frame 0 is not "none"
        return;
    }
    // Frames failing, this one included: from (failing_since_ - 1) to frame.
    if (frame + 2U - failing_since_[slot] >= kInputFailedFrames) {
        latch(BitFault::kInputFailed);
    }
}

void BuiltInTest::check_finite(bool all_finite) noexcept {
    if (!all_finite) {
        latch(BitFault::kNonFiniteOutput);
    }
}

void BuiltInTest::finish(bool known_answer_ok) noexcept {
    in_progress_ = false;
    if (known_answer_ok) {
        failed_ = false;  // a passing self test releases the latch; a cause still present latches again
        first_fault_ = BitFault::kNone;
        failing_since_.fill(0U);
    } else {
        latch(BitFault::kKnownAnswer);
    }
}

BitWord BuiltInTest::word() const noexcept {
    BitWord w;
    w.in_progress = in_progress_;
    w.failed = failed_;
    w.fault_count = fault_count_;
    return w;
}

void LinkWatch::clear() noexcept {
    recent_.fill(0U);
    stored_ = 0U;
    next_ = 0U;
    failed_ = false;
    // seen_ keeps the running count: only datagrams after the clear count against the terminal.
}

void LinkWatch::update(std::uint32_t bad_total, std::uint32_t frame) noexcept {
    // A count that went backwards (the process started again) starts over from it.
    const std::uint32_t added = bad_total >= seen_ ? bad_total - seen_ : 0U;
    seen_ = bad_total;
    for (std::uint32_t i = 0; i < std::min(added, kLinkFaultCount); ++i) {
        recent_[next_] = frame;
        next_ = (next_ + 1U) % kLinkFaultCount;
        if (stored_ < kLinkFaultCount) {
            ++stored_;
        }
    }
    if (added == 0U || stored_ < kLinkFaultCount) {
        return;
    }
    const std::uint32_t oldest = recent_[next_];  // the slot written longest ago
    if (frame - oldest < kLinkFaultFrames) {
        failed_ = true;
    }
}

}  // namespace fmofp::bus
