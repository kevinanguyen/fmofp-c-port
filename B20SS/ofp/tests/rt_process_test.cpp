// The socket loop every partition runs around its terminal (partitions/common): what it does with a datagram
// that is not a command for it. The bus controller's tests cover the commands it does answer.
#include <gtest/gtest.h>

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>

#include <fmofp/bus/command_word.hpp>
#include <fmofp/bus/transport.hpp>
#include <fmofp/osal/clock.hpp>
#include <fmofp/osal/udp.hpp>
#include <fmofp/rt/rt_process.hpp>

#include "free_port_base.hpp"

namespace {

using fmofp::Status;
using fmofp::osal::kNsPerMs;
using fmofp::rt::RtProcess;
using fmofp::rt::RtProcessConfig;

// Beside the bus controller tests' 52000, or just below it if Windows has reserved the block.
const std::uint16_t kPortBase = fmofp::test::free_port_base(52300);
constexpr std::uint8_t kRt = 24;            // a free address

RtProcessConfig config() {
    RtProcessConfig c;
    c.rt = kRt;
    c.port_base = kPortBase;
    return c;
}

// The test stands where the bus controller would: at port_base + 32.
class RtProcessTest : public ::testing::Test {
protected:
    void SetUp() override {
        ASSERT_EQ(Status::kOk, fmofp::osal::init());
        ASSERT_EQ(Status::kOk, controller_.open(static_cast<std::uint16_t>(kPortBase + 32)));
    }

    void send(const std::uint8_t* bytes, std::size_t length) {
        ASSERT_EQ(Status::kOk, controller_.send_to(static_cast<std::uint16_t>(kPortBase + kRt), bytes, length));
    }

    void send(const fmofp::bus::Frame& frame) {
        std::array<std::uint8_t, fmofp::bus::kMaxFrameBytes> bytes{};
        std::size_t length = 0;
        ASSERT_EQ(Status::kOk, fmofp::bus::encode_frame(frame, bytes.data(), bytes.size(), length));
        send(bytes.data(), length);
    }

    // True when the terminal answered within 50 ms.
    bool answered() {
        std::array<std::uint8_t, fmofp::osal::kMaxDatagramBytes> bytes{};
        std::size_t length = 0;
        return controller_.receive(bytes.data(), bytes.size(), length, 50 * kNsPerMs, nullptr) == Status::kOk;
    }

    fmofp::osal::UdpSocket controller_;
};

TEST_F(RtProcessTest, RefusesAnAddressThatIsNotATerminals) {
    RtProcess process;
    EXPECT_EQ(Status::kNotReady, process.poll(kNsPerMs)) << "not initialised";
    RtProcessConfig bad = config();
    bad.rt = fmofp::bus::kBroadcastRt;
    EXPECT_EQ(Status::kInvalidArgument, process.init(bad));
    EXPECT_EQ(Status::kNotReady, process.poll(kNsPerMs));
    ASSERT_EQ(Status::kOk, process.init(config()));
    EXPECT_EQ(Status::kTimeout, process.poll(kNsPerMs)) << "nothing has been sent";
    EXPECT_EQ(kRt, process.config().rt);
    process.shutdown();
    EXPECT_EQ(Status::kNotReady, process.poll(kNsPerMs));
}

TEST_F(RtProcessTest, CountsWhatIsNotAFrameForATerminalAndAnswersNothing) {
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(config()));

    // Bytes that are no frame at all.
    const std::array<std::uint8_t, 3> junk{0x01, 0x02, 0x03};
    send(junk.data(), junk.size());
    EXPECT_EQ(Status::kOk, process.poll(100 * kNsPerMs)) << "a datagram was handled, valid or not";
    EXPECT_EQ(1U, process.stats().datagrams);
    EXPECT_EQ(1U, process.stats().bad_frames);

    // A well-formed frame of the wrong kind: a terminal's reply, not a controller's command.
    fmofp::bus::Frame reply;
    reply.type = fmofp::bus::FrameType::kRtToBc;
    reply.word_count = 1;
    send(reply);
    EXPECT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    EXPECT_EQ(2U, process.stats().bad_frames);

    // A command for another terminal: decoded, ignored, not an error.
    fmofp::bus::CommandWord other;
    other.rt = 7;
    other.transmit = true;
    other.subaddress = 29;
    other.count_or_mode = 5;
    fmofp::bus::Frame command;
    command.type = fmofp::bus::FrameType::kBcToRt;
    command.word_count = 1;
    ASSERT_EQ(Status::kOk, fmofp::bus::encode_command_word(other, command.words[0]));
    send(command);
    EXPECT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    EXPECT_EQ(3U, process.stats().datagrams);
    EXPECT_EQ(2U, process.stats().bad_frames);
    EXPECT_EQ(0U, process.stats().replies);
    EXPECT_FALSE(answered()) << "none of the three drew a reply";

    // The same command for this terminal is answered.
    other.rt = kRt;
    ASSERT_EQ(Status::kOk, fmofp::bus::encode_command_word(other, command.words[0]));
    send(command);
    EXPECT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    EXPECT_EQ(1U, process.stats().replies);
    EXPECT_EQ(0U, process.stats().send_failures);
    EXPECT_TRUE(answered());
}


TEST_F(RtProcessTest, RepeatedUnusableDatagramsLatchALinkFaultUntilCleared) {
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(config()));
    const std::array<std::uint8_t, 3> junk{0x01, 0x02, 0x03};
    for (int i = 0; i < 2; ++i) {
        send(junk.data(), junk.size());
        ASSERT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    }
    EXPECT_FALSE(process.link_failed()) << "two are not yet a pattern";
    send(junk.data(), junk.size());
    ASSERT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    EXPECT_TRUE(process.link_failed()) << "three within a second of bus";

    fmofp::bus::BitWord partition_bit;
    EXPECT_TRUE(process.with_link(partition_bit).failed) << "the link fault reaches the BIT word";
    process.clear_link_fault();
    EXPECT_FALSE(process.link_failed());
    EXPECT_FALSE(process.with_link(partition_bit).failed);
    send(junk.data(), junk.size());
    ASSERT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    EXPECT_FALSE(process.link_failed()) << "only datagrams after the reset count";
}

TEST_F(RtProcessTest, OnlyAPassingSelfTestReleasesALinkFault) {
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(config()));
    const std::array<std::uint8_t, 3> junk{0x01, 0x02, 0x03};
    for (int i = 0; i < 3; ++i) {
        send(junk.data(), junk.size());
        ASSERT_EQ(Status::kOk, process.poll(100 * kNsPerMs));
    }
    fmofp::bus::BitWord idle;
    fmofp::bus::BitWord running;
    running.in_progress = true;
    fmofp::bus::BitWord failed;
    failed.failed = true;
    EXPECT_TRUE(process.with_link(idle).failed) << "no self test has run";
    EXPECT_TRUE(process.with_link(running).failed) << "still running";
    EXPECT_TRUE(process.with_link(failed).failed) << "it failed";
    EXPECT_TRUE(process.with_link(idle).failed) << "a reset of the partition's word is not a pass";
    EXPECT_TRUE(process.with_link(running).failed);
    EXPECT_FALSE(process.with_link(idle).failed) << "it passed";
    EXPECT_FALSE(process.link_failed());
}

TEST_F(RtProcessTest, ALostControllerIsNoticedAfterTheConfiguredSilence) {
    RtProcessConfig c = config();
    c.lost_after = 100 * kNsPerMs;
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(c));
    EXPECT_FALSE(process.controller_lost());
    EXPECT_EQ(Status::kTimeout, process.poll(40 * kNsPerMs));
    EXPECT_EQ(Status::kTimeout, process.poll(40 * kNsPerMs));
    EXPECT_FALSE(process.controller_lost()) << "80 ms of the 100";
    const std::array<std::uint8_t, 3> junk{0x01, 0x02, 0x03};
    send(junk.data(), junk.size());
    ASSERT_EQ(Status::kOk, process.poll(40 * kNsPerMs));
    EXPECT_EQ(Status::kTimeout, process.poll(40 * kNsPerMs));
    EXPECT_EQ(Status::kTimeout, process.poll(40 * kNsPerMs));
    EXPECT_FALSE(process.controller_lost()) << "any datagram, even junk, ends the silence";
    EXPECT_EQ(Status::kTimeout, process.poll(40 * kNsPerMs));
    EXPECT_TRUE(process.controller_lost());
    ASSERT_EQ(Status::kOk, process.init(c));
    EXPECT_FALSE(process.controller_lost()) << "init starts the count again";
}

TEST_F(RtProcessTest, AZeroLimitNeverLosesTheController) {
    RtProcessConfig c = config();
    c.lost_after = 0;
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(c));
    for (int i = 0; i < 5; ++i) {
        EXPECT_EQ(Status::kTimeout, process.poll(20 * kNsPerMs));
    }
    EXPECT_FALSE(process.controller_lost());
}

TEST_F(RtProcessTest, TheDefaultLimitIsThirtySeconds) {
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(config()));
    EXPECT_EQ(30 * fmofp::osal::kNsPerS, process.config().lost_after);
}

#ifdef _WIN32
#define FMOFP_TEST_SETENV(name, value) (void)_putenv_s(name, value)
#else
#define FMOFP_TEST_SETENV(name, value) (void)setenv(name, value, 1)
#endif

TEST_F(RtProcessTest, TheEnvironmentOverridesTheLimitWhenItIsAPlainNumber) {
    const struct {
        const char* text;
        std::int64_t seconds;
    } cases[] = {{"5", 5}, {"0", 0}, {"120", 120}, {"", 30}, {"abc", 30}, {"-3", 30}, {"4x", 30}, {"99999999", 30}};
    for (const auto& c : cases) {
        FMOFP_TEST_SETENV("FMOFP_BUS_LOST_S", c.text);
        RtProcess process;
        ASSERT_EQ(Status::kOk, process.init(config())) << c.text;
        EXPECT_EQ(c.seconds * fmofp::osal::kNsPerS, process.config().lost_after) << "FMOFP_BUS_LOST_S=" << c.text;
    }
    FMOFP_TEST_SETENV("FMOFP_BUS_LOST_S", "");
}

}  // namespace

// Anything on the machine can write a well-formed command to a terminal's port; only the controller's counts.
TEST_F(RtProcessTest, ACommandFromAnyoneButTheControllerIsNotObeyed) {
    RtProcess process;
    ASSERT_EQ(Status::kOk, process.init(config()));
    fmofp::osal::UdpSocket stranger;
    ASSERT_EQ(Status::kOk, stranger.open(0));
    fmofp::bus::Frame frame{};
    frame.type = fmofp::bus::FrameType::kBcToRt;
    frame.word_count = 2;
    fmofp::bus::CommandWord cw{};
    cw.rt = kRt;
    cw.subaddress = 5;
    cw.count_or_mode = 1;
    ASSERT_EQ(Status::kOk, fmofp::bus::encode_command_word(cw, frame.words[0]));
    frame.words[1] = 0xBEEF;
    std::array<std::uint8_t, fmofp::bus::kMaxFrameBytes> bytes{};
    std::size_t length = 0;
    ASSERT_EQ(Status::kOk, fmofp::bus::encode_frame(frame, bytes.data(), bytes.size(), length));
    ASSERT_EQ(Status::kOk, stranger.send_to(static_cast<std::uint16_t>(kPortBase + kRt), bytes.data(), length));
    EXPECT_EQ(Status::kOk, process.poll(200 * kNsPerMs));
    EXPECT_EQ(1U, process.stats().strangers);
    EXPECT_EQ(0U, process.terminal().counters().receives);
    EXPECT_FALSE(answered());

    send(bytes.data(), length);  // the same bytes from the controller's port
    EXPECT_EQ(Status::kOk, process.poll(200 * kNsPerMs));
    EXPECT_EQ(1U, process.terminal().counters().receives);
}
