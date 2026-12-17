// The avionics partition process: terminal RT 1 on the bus.
//
//   fmofp_avionics [--port-base 51000] [--syncs 0] [--quiet]
//
// Each SYNCHRONIZE_WITH_DATA frame: take what arrived (AVN_MODE_CMD, AVN_CMD,
// the bus controller's AVN_BUS_HEALTH report), run Avionics::step(), and load
// AVN_STATUS and TERM_STATUS for the bus controller to collect. The status
// reaches the EICAS by relay.

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <fmofp/bc/schedule.hpp>
#include <fmofp/bus/status.hpp>
#include <fmofp/icd/messages.hpp>
#include <fmofp/icd/version.hpp>
#include <fmofp/avionics/avionics.hpp>
#include <fmofp/rt/rt_process.hpp>
#include <fmofp/version.hpp>

namespace {

using fmofp::Status;
namespace icd = fmofp::icd;
namespace bus = fmofp::bus;

constexpr std::uint8_t kRt = icd::AvnStatus::kRt;

struct Options {
    fmofp::rt::RtProcessConfig rt{};
    unsigned long syncs{0};
    bool quiet{false};
};

bool parse_number(const char* text, unsigned long max, unsigned long& out) {
    if (text == nullptr) {
        return false;
    }
    char* end = nullptr;
    const unsigned long v = std::strtoul(text, &end, 10);
    if (end == text || *end != '\0' || v > max) {
        return false;
    }
    out = v;
    return true;
}

bool parse(int argc, char** argv, Options& o) {
    o.rt.rt = kRt;
    for (int i = 1; i < argc; ++i) {
        const char* a = argv[i];
        const char* next = i + 1 < argc ? argv[i + 1] : nullptr;
        unsigned long v = 0;
        if (std::strcmp(a, "--port-base") == 0 && parse_number(next, 65000, v)) {
            o.rt.port_base = static_cast<std::uint16_t>(v);
            ++i;
        } else if (std::strcmp(a, "--syncs") == 0 && parse_number(next, 1000000000UL, v)) {
            o.syncs = v;
            ++i;
        } else if (std::strcmp(a, "--quiet") == 0) {
            o.quiet = true;
        } else {
            return false;
        }
    }
    return true;
}

template <typename Message>
bool take_fresh(bus::RemoteTerminal& terminal, Message& out) {
    typename Message::Words words{};
    std::uint8_t count = 0;
    bool fresh = false;
    if (terminal.get_received(Message::kSubaddress, words.data(), Message::kWords, count, fresh) != Status::kOk ||
        !fresh || count != Message::kWords) {
        return false;
    }
    return Message::decode(words, out) == Status::kOk;
}

template <typename Message>
Status load(bus::RemoteTerminal& terminal, const Message& message) {
    typename Message::Words words{};
    const Status s = message.encode(words);
    if (!fmofp::ok(s)) {
        return s;
    }
    return terminal.set_transmit(Message::kSubaddress, words.data(), Message::kWords);
}

Status load_outputs(bus::RemoteTerminal& terminal, const fmofp::avionics::Avionics& pm, bus::Word last_sync, bool link_failed) {
    Status result = load(terminal, pm.status());
    icd::TermStatus ts{};
    ts.state = pm.state();
    ts.healthy = !link_failed && pm.status().healthy;
    ts.last_cmd_seq = pm.status().last_cmd_seq;
    ts.cmd_rejected = pm.status().cmd_rejected;
    ts.bit_in_progress = pm.bit().in_progress;
    ts.bit_failed = pm.bit().failed || link_failed;
    ts.fault_count = pm.bit().fault_count;
    ts.icd_major = icd::kIcdMajor;
    ts.icd_minor = icd::kIcdMinor;
    ts.last_sync = last_sync;
    result = fmofp::worst(result, load(terminal, ts));
    return result;
}

fmofp::avionics::Avionics g_avionics;

}  // namespace

int main(int argc, char** argv) {
    if (fmofp::version_requested(argc, argv)) {
        fmofp::print_version("fmofp_avionics");
        return 0;
    }
    Options o;
    if (!parse(argc, argv, o)) {
        std::fprintf(stderr, "usage: fmofp_avionics [--port-base N] [--syncs N] [--quiet]\n");
        return 2;
    }

    fmofp::rt::RtProcess process;
    const Status init = process.init(o.rt);
    if (init != Status::kOk) {
        std::fprintf(stderr, "avionics: init failed: %s (port %u in use, or reserved by the OS?)\n", fmofp::to_string(init),
                     static_cast<unsigned>(o.rt.port_base + kRt));
        return 1;
    }
    if (g_avionics.init() != Status::kOk) {
        std::fprintf(stderr, "avionics: logic init failed\n");
        return 1;
    }
    bus::RemoteTerminal& terminal = process.terminal();
    (void)load_outputs(terminal, g_avionics, 0, process.link_failed());
    if (!o.quiet) {
        std::printf("avionics: RT %u on 127.0.0.1:%u\n", kRt, static_cast<unsigned>(o.rt.port_base + kRt));
    }

    unsigned long syncs = 0;
    std::uint32_t frame = 0;
    unsigned readings = 0;
    for (;;) {
        (void)process.poll(100 * fmofp::osal::kNsPerMs);
        if (process.controller_lost()) {
            std::fprintf(stderr, "avionics: no bus controller for %lld s, exiting\n",
                         static_cast<long long>(process.config().lost_after / fmofp::osal::kNsPerS));
            return 3;
        }
        bus::Word sync = 0;
        if (!terminal.take_sync(sync)) {
            if (terminal.take_reset_request()) {
                process.clear_link_fault();
                g_avionics.reset();
                (void)load_outputs(terminal, g_avionics, 0, process.link_failed());
            }
            continue;
        }
        ++syncs;
        ++frame;
        if (terminal.take_self_test_request()) {
            g_avionics.start_self_test();
        }
        terminal.set_bit(process.with_link(g_avionics.bit()));

        icd::AvnModeCmd mode_cmd{};
        if (take_fresh(terminal, mode_cmd)) {
            g_avionics.command_mode(mode_cmd);
        }
        icd::AvnCmd cmd{};
        if (take_fresh(terminal, cmd)) {
            g_avionics.command(cmd, frame);
        }
        icd::AvnLoads loads{};
        if (take_fresh(terminal, loads) && loads.payload.epoch != 0) {
            const auto& p = loads.payload;
            g_avionics.fitness().set_reading(0, p.flight_control_processor, p.flight_control_memory);
            g_avionics.fitness().set_reading(1, p.navigation_processor, p.navigation_memory);
            g_avionics.fitness().set_reading(2, p.avionics_processor, p.avionics_memory);
        }
        icd::AvnBusHealth report{};
        const bool have_report = take_fresh(terminal, report);
        if (have_report) {
            ++readings;
        }
        g_avionics.step(have_report ? &report : nullptr, frame);
        terminal.set_subsystem_flag(g_avionics.state() == icd::TerminalState::DEGRADED);
        (void)load_outputs(terminal, g_avionics, sync, process.link_failed());

        if (!o.quiet && syncs % 50 == 1) {
            std::uint16_t major = 0;
            std::uint8_t minor = 0;
            fmofp::bc::decode_sync_word(sync, major, minor);
            const icd::AvnStatus& st = g_avionics.status();
            std::printf("avionics: major frame %u, state %s, LRUs %s (%u of %u in fault, %u forced), POST %s, "
                        "initiated runs %u, reports %u\n",
                        major, icd::to_string(g_avionics.state()), icd::to_string(st.overall_health),
                        static_cast<unsigned>(st.fault_count), static_cast<unsigned>(st.lru_count),
                        static_cast<unsigned>(st.forced_count), st.post_complete ? "complete" : "pending",
                        static_cast<unsigned>(st.ibit_runs), readings);
        }
        if (o.syncs != 0 && syncs >= o.syncs) {
            break;
        }
    }

    const bus::RtCounters& c = terminal.counters();
    std::printf("avionics: syncs=%lu commands=%u receives=%u transmits=%u message_errors=%u state=%s readings=%u\n", syncs,
                c.commands, c.receives, c.transmits, c.message_errors, icd::to_string(g_avionics.state()), readings);
    return 0;
}
