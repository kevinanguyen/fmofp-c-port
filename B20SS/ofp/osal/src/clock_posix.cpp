#include <cerrno>
#include <ctime>

#include <fmofp/osal/clock.hpp>

namespace fmofp::osal {

namespace {

constexpr Nanoseconds kNsPerSecond = kNsPerS;

timespec to_timespec(Nanoseconds t) noexcept {
    timespec ts{};
    ts.tv_sec = static_cast<time_t>(t / kNsPerSecond);
    ts.tv_nsec = static_cast<long>(t % kNsPerSecond);
    return ts;
}

}  // namespace

Nanoseconds now() noexcept {
    timespec ts{};
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        return 0;
    }
    return static_cast<Nanoseconds>(ts.tv_sec) * kNsPerSecond + static_cast<Nanoseconds>(ts.tv_nsec);
}

Status sleep_until(Nanoseconds deadline) noexcept {
    for (int attempt = 0; attempt < 1000; ++attempt) {
#if defined(__APPLE__)
        // Darwin has relative nanosleep only. Recompute after each signal.
        const Nanoseconds current = now();
        if (deadline <= current) {
            return Status::kOk;
        }
        const timespec ts = to_timespec(deadline - current);
        const int rc = nanosleep(&ts, nullptr) == 0 ? 0 : errno;
#else
        const timespec ts = to_timespec(deadline);
        const int rc = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, nullptr);
#endif
        if (rc == 0) {
            return Status::kOk;
        }
        if (rc != EINTR) {
            return Status::kIoError;
        }
    }
    return Status::kIoError;
}

}  // namespace fmofp::osal
