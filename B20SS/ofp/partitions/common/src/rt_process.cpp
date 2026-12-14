#include <fmofp/rt/rt_process.hpp>

#include <array>
#include <cstddef>
#include <cstdlib>
#include <string_view>

#include <fmofp/bus/transport.hpp>

namespace fmofp::rt {

namespace {

constexpr osal::Nanoseconds kLongestLostAfterSeconds = 86400;  // a day: a longer number is a typing mistake

// FMOFP_BUS_LOST_S in whole seconds, or `fallback` when it is not set or is not a plain number.
osal::Nanoseconds lost_after_from_environment(osal::Nanoseconds fallback) noexcept {
    const char* const value = std::getenv("FMOFP_BUS_LOST_S");
    if (value == nullptr || *value == '\0') {
        return fallback;
    }
    osal::Nanoseconds seconds = 0;
    for (const char digit : std::string_view{value}) {
        if (digit < '0' || digit > '9' || seconds > kLongestLostAfterSeconds) {
            return fallback;
        }
        seconds = seconds * 10 + (digit - '0');
    }
    return seconds > kLongestLostAfterSeconds ? fallback : seconds * osal::kNsPerS;
}

}  // namespace

Status RtProcess::init(const RtProcessConfig& cfg) noexcept {
    shutdown();
    const Status t = terminal_.init(cfg.rt);
    if (t != Status::kOk) {
        return t;
    }
    config_ = cfg;
    config_.lost_after = lost_after_from_environment(cfg.lost_after);
    silence_ = 0;
    stats_ = RtProcessStats{};
    link_ = bus::LinkWatch{};
    self_test_seen_ = false;
    const Status o = osal::init();
    if (o != Status::kOk) {
        return o;
    }
    return socket_.open(static_cast<std::uint16_t>(config_.port_base + config_.rt));
}

void RtProcess::shutdown() noexcept { socket_.close(); }

void RtProcess::watch_link() noexcept {
    // Unusable datagrams: commands the terminal answered with silence (message errors) and frames it could not
    // take at all (bad_frames), timed by the syncs it has seen.
    const bus::RtCounters& c = terminal_.counters();
    link_.update(c.message_errors + stats_.bad_frames, c.syncs);
}

Status RtProcess::poll(osal::Nanoseconds timeout) noexcept {
    if (!socket_.is_open()) {
        return Status::kNotReady;
    }
    std::array<std::uint8_t, osal::kMaxDatagramBytes> bytes{};
    std::size_t length = 0;
    std::uint16_t from_port = 0;
    const Status r = socket_.receive(bytes.data(), bytes.size(), length, timeout, &from_port);
    if (r == Status::kTimeout) {
        silence_ += timeout;
        return Status::kTimeout;
    }
    silence_ = 0;
    ++stats_.datagrams;
    if (r != Status::kOk) {
        ++stats_.bad_frames;
        return Status::kOk;
    }

    bus::Frame in;
    if (bus::decode_frame(bytes.data(), length, in) != Status::kOk) {
        ++stats_.bad_frames;
        watch_link();
        return Status::kOk;
    }
    // Only the controller commands a terminal. Anything else on the machine could write the same bytes.
    if (from_port != static_cast<std::uint16_t>(config_.port_base + config_.bc_port_offset)) {
        ++stats_.strangers;
        return Status::kOk;
    }
    bus::Frame reply;
    bool reply_needed = false;
    const Status handled = terminal_.handle(in, reply, reply_needed);
    if (handled != Status::kOk) {
        ++stats_.bad_frames;
    }
    watch_link();
    if (handled != Status::kOk) {
        return Status::kOk;
    }
    if (!reply_needed) {
        return Status::kOk;
    }

    std::array<std::uint8_t, bus::kMaxFrameBytes> out{};
    std::size_t out_length = 0;
    if (bus::encode_frame(reply, out.data(), out.size(), out_length) != Status::kOk ||
        socket_.send_to(static_cast<std::uint16_t>(config_.port_base + config_.bc_port_offset), out.data(),
                        out_length) != Status::kOk) {
        ++stats_.send_failures;
        return Status::kOk;
    }
    ++stats_.replies;
    return Status::kOk;
}

}  // namespace fmofp::rt
