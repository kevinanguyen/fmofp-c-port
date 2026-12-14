#ifndef FMOFP_RT_RT_PROCESS_HPP
#define FMOFP_RT_RT_PROCESS_HPP

#include <cstdint>

#include <fmofp/bus/built_in_test.hpp>
#include <fmofp/bus/remote_terminal.hpp>
#include <fmofp/bus/status.hpp>
#include <fmofp/osal/clock.hpp>
#include <fmofp/osal/udp.hpp>

// The socket end of a terminal: receives the bus controller's datagrams,
// hands them to the RemoteTerminal, and sends back whatever it answers.
// Every partition process owns one of these and calls poll() in its loop;
// the partition's own work happens when terminal().take_sync() fires.

namespace fmofp::rt {

// How long a partition waits for the bus controller before it gives up. A launcher that was killed, or a
// controller that exited, leaves the partitions running for ever otherwise (production readiness finding 5).
constexpr osal::Nanoseconds kDefaultLostAfter = 30 * osal::kNsPerS;

struct RtProcessConfig {
    std::uint8_t rt{0};
    std::uint16_t port_base{51000};
    std::uint8_t bc_port_offset{32};
    // Silence from the controller, counted in the time poll() waited, after which controller_lost() is true; 0
    // turns the check off. FMOFP_BUS_LOST_S (whole seconds, 0 = off) overrides it at init(): a controller held
    // under a debugger is not a lost one.
    osal::Nanoseconds lost_after{kDefaultLostAfter};
};

struct RtProcessStats {
    std::uint32_t datagrams{0};
    std::uint32_t replies{0};
    std::uint32_t bad_frames{0};  // not a decodable BC-to-RT frame
    std::uint32_t send_failures{0};
    std::uint32_t strangers{0};   // good frames from a port that is not the controller's: not obeyed
};

class RtProcess {
public:
    [[nodiscard]] Status init(const RtProcessConfig& cfg) noexcept;
    void shutdown() noexcept;

    // Waits up to `timeout` for one datagram and handles it. kTimeout when
    // nothing arrived; kOk when a datagram was processed, valid or not.
    [[nodiscard]] Status poll(osal::Nanoseconds timeout) noexcept;

    // True once nothing has arrived for config().lost_after (any datagram, valid or not, ends the silence). The
    // partition's main exits when it is, so a partition never outlives its bus.
    [[nodiscard]] bool controller_lost() const noexcept {
        return config_.lost_after > 0 && silence_ >= config_.lost_after;
    }

    [[nodiscard]] bus::RemoteTerminal& terminal() noexcept { return terminal_; }
    [[nodiscard]] const bus::RemoteTerminal& terminal() const noexcept { return terminal_; }
    [[nodiscard]] const RtProcessStats& stats() const noexcept { return stats_; }
    [[nodiscard]] const RtProcessConfig& config() const noexcept { return config_; }

    // The link half of the built-in test (bus/built_in_test.hpp): repeated datagrams the terminal could not use
    // (bad commands, frames that do not decode) latch a fault until clear_link_fault(), which the process calls
    // on RESET_REMOTE_TERMINAL. A partition's main ORs it into TERM_STATUS.healthy and its BIT word.
    // with_link() is called once a frame with the partition's own word: a self test seen to end in a pass
    // releases the link's fault too, as it does the partition's.
    [[nodiscard]] bool link_failed() const noexcept { return link_.failed(); }
    void clear_link_fault() noexcept { link_.clear(); }
    [[nodiscard]] bus::BitWord with_link(bus::BitWord partition_bit) noexcept {
        if (self_test_seen_ && !partition_bit.in_progress && !partition_bit.failed) {
            link_.clear();
        }
        self_test_seen_ = partition_bit.in_progress;
        partition_bit.failed = partition_bit.failed || link_.failed();
        return partition_bit;
    }

private:
    void watch_link() noexcept;

    RtProcessConfig config_{};
    osal::UdpSocket socket_{};
    bus::RemoteTerminal terminal_{};
    RtProcessStats stats_{};
    osal::Nanoseconds silence_{0};
    bus::LinkWatch link_{};
    bool self_test_seen_{false};
};

}  // namespace fmofp::rt

#endif
