// The built-in test every partition runs (bus/built_in_test.hpp, production punch list H1).
#include <gtest/gtest.h>

#include <cstdint>

#include <fmofp/bus/built_in_test.hpp>

namespace {

using fmofp::bus::BitFault;
using fmofp::bus::BuiltInTest;
using fmofp::bus::kInputFailedFrames;
using fmofp::bus::kLinkFaultFrames;
using fmofp::bus::LinkWatch;

TEST(BuiltInTest, StartsClearAndHealthy) {
    BuiltInTest bit;
    bit.reset();
    EXPECT_FALSE(bit.failed());
    EXPECT_FALSE(bit.running());
    EXPECT_EQ(BitFault::kNone, bit.first_fault());
    EXPECT_EQ(0U, bit.word().fault_count);
}

TEST(BuiltInTest, AnInputMarkedFailedForASecondLatches) {
    BuiltInTest bit;
    bit.reset();
    for (std::uint32_t f = 100; f < 100 + kInputFailedFrames - 1; ++f) {
        bit.watch_input(2, true, f);
    }
    EXPECT_FALSE(bit.failed()) << "one frame short of a second";
    bit.watch_input(2, true, 100 + kInputFailedFrames - 1);
    EXPECT_TRUE(bit.failed());
    EXPECT_EQ(BitFault::kInputFailed, bit.first_fault());
    EXPECT_TRUE(bit.word().failed);
    EXPECT_EQ(1U, bit.word().fault_count);
    bit.watch_input(2, false, 200);
    EXPECT_TRUE(bit.failed()) << "latched: a recovered input does not release it";
}

TEST(BuiltInTest, AnInterruptedFailureStartsCountingAgain) {
    BuiltInTest bit;
    bit.reset();
    for (std::uint32_t f = 0; f < kInputFailedFrames - 1; ++f) {
        bit.watch_input(0, true, f);
    }
    bit.watch_input(0, false, kInputFailedFrames - 1);  // one good frame
    for (std::uint32_t f = kInputFailedFrames; f < 2 * kInputFailedFrames - 1; ++f) {
        bit.watch_input(0, true, f);
    }
    EXPECT_FALSE(bit.failed());
    bit.watch_input(7, true, 0);   // other slots count apart
    bit.watch_input(99, true, 0);  // and a slot out of range is ignored
    EXPECT_FALSE(bit.failed());
}

TEST(BuiltInTest, ANonFiniteOutputLatchesAtOnce) {
    BuiltInTest bit;
    bit.reset();
    bit.check_finite(true);
    EXPECT_FALSE(bit.failed());
    bit.check_finite(false);
    EXPECT_TRUE(bit.failed());
    EXPECT_EQ(BitFault::kNonFiniteOutput, bit.first_fault());
    bit.check_finite(false);
    EXPECT_EQ(1U, bit.word().fault_count) << "one latch, however often its cause repeats";
}

TEST(BuiltInTest, TheSelfTestFailsOnAWrongAnswerAndAPassReleasesTheLatch) {
    BuiltInTest bit;
    bit.reset();
    bit.start();
    EXPECT_TRUE(bit.running());
    EXPECT_TRUE(bit.word().in_progress);
    bit.finish(false);
    EXPECT_FALSE(bit.running());
    EXPECT_TRUE(bit.failed());
    EXPECT_EQ(BitFault::kKnownAnswer, bit.first_fault());
    bit.start();
    bit.finish(true);
    EXPECT_FALSE(bit.failed());
    EXPECT_EQ(BitFault::kNone, bit.first_fault());
    EXPECT_EQ(1U, bit.word().fault_count) << "the count of latches stays until a reset";
    bit.check_finite(false);
    EXPECT_EQ(2U, bit.word().fault_count);
    bit.reset();
    EXPECT_FALSE(bit.failed());
    EXPECT_EQ(0U, bit.word().fault_count);
}

TEST(LinkWatch, ThreeBadDatagramsWithinASecondLatch) {
    LinkWatch link;
    link.clear();
    link.update(0, 10);
    link.update(1, 10);
    link.update(2, 20);
    EXPECT_FALSE(link.failed());
    link.update(3, 10 + kLinkFaultFrames - 1);
    EXPECT_TRUE(link.failed());
    link.clear();
    EXPECT_FALSE(link.failed());
    link.update(3, 500);
    EXPECT_FALSE(link.failed()) << "only datagrams after the clear count";
}

TEST(LinkWatch, BadDatagramsSpreadOutDoNotLatch) {
    LinkWatch link;
    link.clear();
    for (std::uint32_t n = 1; n <= 10; ++n) {
        link.update(n, n * kLinkFaultFrames);
    }
    EXPECT_FALSE(link.failed());
    link.update(14, 1000);  // four at once
    EXPECT_TRUE(link.failed());
}

TEST(LinkWatch, ACountThatGoesBackStartsOver) {
    LinkWatch link;
    link.clear();
    link.update(50, 0);
    EXPECT_TRUE(link.failed()) << "fifty at once";
    link.clear();
    link.update(0, 10);  // a new process
    link.update(1, 11);
    EXPECT_FALSE(link.failed());
}

}  // namespace
