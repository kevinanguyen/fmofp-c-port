// A port base for a test's bus that can actually be bound on this machine, as fmofp_bus/tests/_support.py's
// free_port_base does for the Python tests. Windows reserves blocks of a hundred UDP ports at boot (Hyper-V, WSL,
// Docker: `netsh int ipv4 show excludedportrange protocol=udp`), a different set on each machine and after each
// restart, and a bind inside one fails although no process holds the port (CLAUDE.md section 6).
#ifndef FMOFP_TESTS_FREE_PORT_BASE_HPP
#define FMOFP_TESTS_FREE_PORT_BASE_HPP

#include <array>
#include <cstdint>

#include <fmofp/osal/udp.hpp>

namespace fmofp::test {

// A test's bus uses port_base + 0 to + 34, and the tests bind their own clients at + 40 to + 43.
constexpr std::uint16_t kTestBusPorts = 44;

inline bool bus_ports_free(std::uint16_t port_base) {
    if (osal::init() != Status::kOk) {
        return false;
    }
    std::array<osal::UdpSocket, kTestBusPorts> probes;
    for (std::uint16_t i = 0; i < kTestBusPorts; ++i) {
        if (probes[i].open(static_cast<std::uint16_t>(port_base + i)) != Status::kOk) {
            return false;
        }
    }
    return true;  // the probes close as they go out of scope
}

// `preferred` when every port of the test's bus can be bound there, else the first of a few bases below it that
// can (the same offsets as the Python helper); `preferred` again if none can, so the test fails with its own
// message.
inline std::uint16_t free_port_base(std::uint16_t preferred) {
    constexpr std::array<int, 4> kOffsets{-150, -100, -200, -250};
    constexpr int kBasesBack = 12;
    if (bus_ports_free(preferred)) {
        return preferred;
    }
    for (int back = 0; back < kBasesBack; ++back) {
        for (const int offset : kOffsets) {
            const int base = static_cast<int>(preferred) + offset - 500 * back;
            if (base > 1024 && bus_ports_free(static_cast<std::uint16_t>(base))) {
                return static_cast<std::uint16_t>(base);
            }
        }
    }
    return preferred;
}

}  // namespace fmofp::test

#endif
