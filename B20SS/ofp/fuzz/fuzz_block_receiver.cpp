// Fuzz target: bus::BlockReceiver collecting a block from descriptors and segments in any order, of any version
// and index, as a broadcast or relay may deliver them (punch list C5). The first byte chooses the storage's
// capacity; then each op byte feeds a descriptor (4 words) or a segment (32 words) from the bytes that follow.
// Nothing may read or write outside the storage, and a complete block must fit it.
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>

#include <fmofp/bus/block.hpp>

namespace {

void require(bool ok) {
    if (!ok) {
        std::abort();
    }
}

constexpr std::size_t kMaxCapacity = fmofp::bus::kMaxBlockPayloadWords;

// Reads `count` words from the input, big-endian, zero-filled past its end.
void take_words(const std::uint8_t* data, std::size_t size, std::size_t& at, fmofp::bus::Word* out,
                std::size_t count) {
    for (std::size_t i = 0; i < count; ++i) {
        const unsigned hi = at < size ? data[at] : 0U;
        const unsigned lo = at + 1 < size ? data[at + 1] : 0U;
        out[i] = static_cast<fmofp::bus::Word>((hi << 8U) | lo);
        at += 2;
    }
}

}  // namespace

extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) {
    if (size == 0) {
        return 0;
    }
    // Storage exactly as large as asked: ASan sees any write past it.
    static std::array<fmofp::bus::Word, kMaxCapacity> storage{};
    const auto capacity = static_cast<std::uint16_t>(1U + (static_cast<unsigned>(data[0]) * 31U) % kMaxCapacity);
    fmofp::bus::BlockReceiver receiver;
    if (receiver.init(storage.data(), capacity) != fmofp::Status::kOk) {
        return 0;
    }
    std::size_t at = 1;
    std::array<fmofp::bus::Word, fmofp::bus::kBlockSegmentWords> words{};
    while (at < size) {
        const std::uint8_t op = data[at];
        ++at;
        if ((op & 1U) == 0U) {
            take_words(data, size, at, words.data(), fmofp::bus::kBlockDescriptorWords);
            (void)receiver.feed_descriptor(words.data());
        } else {
            take_words(data, size, at, words.data(), fmofp::bus::kBlockSegmentWords);
            (void)receiver.feed_segment(words.data());
        }
        if (receiver.complete()) {
            require(receiver.length() <= capacity);
            volatile fmofp::bus::Word sum = 0;
            for (std::uint16_t i = 0; i < receiver.length(); ++i) {
                sum = static_cast<fmofp::bus::Word>(sum + receiver.payload()[i]);
            }
        }
    }
    return 0;
}
