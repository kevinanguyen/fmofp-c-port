// Fuzz target: a remote terminal handling whatever arrives at its port (punch list C5). Any local program can send
// a partition a datagram, and anything that gets past bus::decode_frame (fuzzed on its own, fuzz_transport.cpp)
// reaches RemoteTerminal::handle as rt_process hands it on. Each input here is a series of frames built straight
// from the bytes: a type byte, a flags byte, a word count and the words. Nothing may read or write out of bounds,
// every reply the terminal asks to send must encode, and a reply must be an RT-to-BC frame.
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>

#include <fmofp/bus/remote_terminal.hpp>
#include <fmofp/bus/transport.hpp>

namespace {

void require(bool ok) {
    if (!ok) {
        std::abort();
    }
}

}  // namespace

extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) {
    // One terminal per input: a fresh state makes every crash reproduce from its input alone.
    static fmofp::bus::RemoteTerminal terminal;
    require(terminal.init(5) == fmofp::Status::kOk);  // the FCS's address, which has relays and broadcasts
    require(terminal.accept_broadcast(10) == fmofp::Status::kOk);
    require(terminal.accept_broadcast(25) == fmofp::Status::kOk);
    std::size_t at = 0;
    while (at + 3 <= size) {
        fmofp::bus::Frame in{};
        // Mostly BC-to-RT, the only type a terminal serves; now and then another, which it must turn away.
        in.type = (data[at] & 0x0FU) != 0U ? fmofp::bus::FrameType::kBcToRt
                                            : static_cast<fmofp::bus::FrameType>(1U + data[at] % 7U);
        in.flags = static_cast<std::uint8_t>(data[at + 1] & 0x01U);  // the parity-error flag, sometimes
        in.word_count = static_cast<std::uint8_t>(data[at + 2] % (fmofp::bus::kMaxFrameWords + 1U));
        at += 3;
        for (std::size_t i = 0; i < in.word_count; ++i) {
            const unsigned hi = at < size ? data[at] : 0U;
            const unsigned lo = at + 1 < size ? data[at + 1] : 0U;
            in.words[i] = static_cast<fmofp::bus::Word>((hi << 8U) | lo);
            at += 2;
        }
        {
            fmofp::bus::Frame reply{};
            bool reply_needed = false;
            (void)terminal.handle(in, reply, reply_needed);
            if (reply_needed) {
                require(reply.type == fmofp::bus::FrameType::kRtToBc);
                std::array<std::uint8_t, fmofp::bus::kMaxFrameBytes> bytes{};
                std::size_t written = 0;
                require(fmofp::bus::encode_frame(reply, bytes.data(), bytes.size(), written) == fmofp::Status::kOk);
            }
            fmofp::bus::Word sync = 0;
            (void)terminal.take_sync(sync);
            (void)terminal.take_reset_request();
            (void)terminal.take_self_test_request();
        }
    }
    return 0;
}
