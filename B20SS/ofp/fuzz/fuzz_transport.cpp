// Fuzz target: bus::decode_frame, the first thing every program does with a datagram (punch list C5).
// Whatever the bytes, decoding must not read or write out of bounds, and a frame it accepts must encode back to the
// same bytes and decode to the same frame.
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>

#include <fmofp/bus/transport.hpp>

namespace {

void require(bool ok) {
    if (!ok) {
        std::abort();
    }
}

}  // namespace

extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) {
    fmofp::bus::Frame frame{};
    if (fmofp::bus::decode_frame(data, size, frame) != fmofp::Status::kOk) {
        return 0;
    }
    require(frame.word_count <= fmofp::bus::kMaxFrameWords);
    std::array<std::uint8_t, fmofp::bus::kMaxFrameBytes> bytes{};
    std::size_t length = 0;
    require(fmofp::bus::encode_frame(frame, bytes.data(), bytes.size(), length) == fmofp::Status::kOk);
    require(length == size);
    require(std::memcmp(bytes.data(), data, size) == 0);
    fmofp::bus::Frame again{};
    require(fmofp::bus::decode_frame(bytes.data(), length, again) == fmofp::Status::kOk);
    require(again.type == frame.type && again.flags == frame.flags && again.transaction == frame.transaction &&
            again.word_count == frame.word_count);
    require(std::memcmp(again.words.data(), frame.words.data(), frame.word_count * sizeof(frame.words[0])) == 0);
    return 0;
}
