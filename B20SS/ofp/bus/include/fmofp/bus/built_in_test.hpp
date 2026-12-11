// The built-in test every partition runs (production punch list H1; root CLAUDE.md section 8, 2026-12-05).
//
// Until then a partition's test could not fail: its self test ended on a timer and TERM_STATUS.healthy stayed true
// for good, so the avionics LRU table, the EICAS's BITS rows and the bus-health report were built on a signal that
// could not change. A BuiltInTest fails, and latches, on what a partition can see for itself:
//
//   continuous, every frame
//     - an input whose producer marks it FAILURE_WARNING for a second (kInputFailedFrames) or more;
//     - an output that came out NaN or infinite;
//   initiated, when a self test is commanded
//     - the partition's known-answer test: its own logic on a fixed input against a stored answer.
//
// Stale or missing inputs are not failures: they make a terminal DEGRADED (or keep it INITIALIZING), which is a
// statement about its inputs, not about itself. A radar waiting for its first command stays healthy.
// A latched fault is released by reset() (init, RESET_REMOTE_TERMINAL) or by a passing self test; a fault whose
// cause persists latches again. Malformed commands are the socket loop's to watch (LinkWatch, below).
#ifndef FMOFP_BUS_BUILT_IN_TEST_HPP
#define FMOFP_BUS_BUILT_IN_TEST_HPP

#include <array>
#include <cstddef>
#include <cstdint>

#include <fmofp/bus/remote_terminal.hpp>

namespace fmofp::bus {

enum class BitFault : std::uint8_t {
    kNone = 0,
    kInputFailed = 1,      // a producer said its data failed, for a second
    kNonFiniteOutput = 2,  // a value about to leave the partition was NaN or infinite
    kKnownAnswer = 3,      // the self test's known answer came out different
};

constexpr std::uint32_t kInputFailedFrames = 50;  // one second of minor frames
constexpr std::size_t kMaxBitInputs = 8;

class BuiltInTest {
public:
    // Everything clear and the latch released.
    void reset() noexcept;

    // Continuous: `slot` names one input (0 .. kMaxBitInputs-1), `failure_warning` whether its producer marks it
    // FAILURE_WARNING this frame. A slot that says so for kInputFailedFrames frames in a row latches kInputFailed.
    void watch_input(std::size_t slot, bool failure_warning, std::uint32_t frame) noexcept;
    // Continuous: false latches kNonFiniteOutput. Call with the outputs' finiteness before they are published.
    void check_finite(bool all_finite) noexcept;

    // Initiated: start() marks the test in progress; finish() ends it with the known-answer result. A pass
    // releases a latched fault, a failure latches kKnownAnswer.
    void start() noexcept { in_progress_ = true; }
    [[nodiscard]] bool running() const noexcept { return in_progress_; }
    void finish(bool known_answer_ok) noexcept;

    [[nodiscard]] bool failed() const noexcept { return failed_; }
    [[nodiscard]] BitFault first_fault() const noexcept { return first_fault_; }
    // The word the terminal returns to mode code 19 (TRANSMIT_BIT_WORD).
    [[nodiscard]] BitWord word() const noexcept;

private:
    void latch(BitFault fault) noexcept;

    std::array<std::uint32_t, kMaxBitInputs> failing_since_{};  // frame + 1 of the first FAILURE_WARNING; 0 = none
    bool in_progress_{false};
    bool failed_{false};
    std::uint8_t fault_count_{0};  // latches since the last reset, saturating
    BitFault first_fault_{BitFault::kNone};
};

// The socket loop's half: datagrams a terminal could not use (bad commands answered with silence, frames that do
// not decode). kLinkFaultCount of them within kLinkFaultFrames latch a fault until clear().
constexpr std::uint32_t kLinkFaultCount = 3;
constexpr std::uint32_t kLinkFaultFrames = 50;

class LinkWatch {
public:
    void clear() noexcept;
    // `bad_total` is the running count of unusable datagrams, `frame` the terminal's sync count.
    void update(std::uint32_t bad_total, std::uint32_t frame) noexcept;
    [[nodiscard]] bool failed() const noexcept { return failed_; }

private:
    std::array<std::uint32_t, kLinkFaultCount> recent_{};  // frames of the last kLinkFaultCount bad datagrams
    std::uint32_t seen_{0};                                // bad_total at the last update
    std::uint32_t stored_{0};                              // how many of recent_ are filled
    std::size_t next_{0};
    bool failed_{false};
};

}  // namespace fmofp::bus

#endif
