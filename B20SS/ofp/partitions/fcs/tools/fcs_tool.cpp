// fmofp_fcs_tool: the flight control partition's logic stepped from stdin, one frame a line, so a Python harness
// can fly the plant's JSBSim aircraft with the real laws faster than real time (the flight simulator's FS2b,
// B20SS/fmofp_bus/tests/test_fcs_normal_law.py). Test support, not flight code.
//
// One frame per line; the sensors, the rates and the pilot's input all vouched for (NORMAL), as fresh this frame:
//   frame <pitch> <roll> <heading> <airspeed_kt> <altitude_ft> <aoa> <nz> <vs_fpm> <p> <q> <r> <beta|nan>
//         <law 0|1|2> <stick_pitch> <stick_roll> <pedals>
//     -> <law flown> <ailerons> <elevator> <rudder> <pitch_rate_demand> <roll_rate_demand>
//   surface <1 ailerons|2 elevator|3 rudder|4 flaps|5 spoilers> <percent>   -> <cmd_status>
// Every number is printed with 17 significant digits.

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <fmofp/fcs/flight_control.hpp>

namespace {

namespace icd = fmofp::icd;
using icd::Ssm;

bool read(std::istringstream& in, std::vector<double>& out, std::size_t count) {
    out.clear();
    std::string token;
    while (out.size() < count && in >> token) {
        out.push_back(token == "nan" ? std::nan("") : std::stod(token));
    }
    return out.size() == count;
}

}  // namespace

int main() {
    fmofp::fcs::FlightControl fc;
    if (fc.init() != fmofp::Status::kOk) {
        return 1;
    }
    std::uint32_t frame = 0;
    std::uint8_t seq = 0;
    std::string line;
    std::vector<double> a;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string cmd;
        if (!(in >> cmd) || cmd.empty() || cmd[0] == '#') {
            continue;
        }
        if (cmd == "frame" && read(in, a, 16)) {
            ++frame;
            icd::FcsSensors s{};
            icd::PlantSensors& p = s.payload;
            p.altitude_ssm = p.airspeed_ssm = p.pitch_ssm = p.roll_ssm = p.heading_ssm = Ssm::NORMAL;
            p.vertical_speed_ssm = p.aoa_ssm = p.g_ssm = p.flaps_ssm = Ssm::NORMAL;
            p.gear = icd::GearPosition::UP;
            p.pitch = a[0];
            p.roll = a[1];
            p.heading = a[2];
            p.airspeed = a[3];
            p.altitude = a[4];
            p.angle_of_attack = a[5];
            p.g_force = a[6];
            p.vertical_speed = a[7];
            icd::FcsRates r{};
            r.payload.roll_rate_ssm = r.payload.pitch_rate_ssm = r.payload.yaw_rate_ssm = Ssm::NORMAL;
            r.payload.roll_rate = a[8];
            r.payload.pitch_rate = a[9];
            r.payload.yaw_rate = a[10];
            r.payload.sideslip_ssm = std::isnan(a[11]) ? Ssm::NO_COMPUTED_DATA : Ssm::NORMAL;
            r.payload.sideslip = std::isnan(a[11]) ? 0.0 : a[11];
            icd::FcsPilotInput pilot{};
            pilot.payload.inputs_ssm = Ssm::NORMAL;
            pilot.payload.law_request = static_cast<icd::FcsLaw>(static_cast<int>(a[12]));
            pilot.payload.stick_pitch = a[13];
            pilot.payload.stick_roll = a[14];
            pilot.payload.pedals = a[15];
            fc.step(&s, nullptr, nullptr, frame);
            fc.fly(&pilot, &r, frame);
            const icd::FcsSurfaceStatus& out = fc.surfaces();
            std::printf("%d %.17g %.17g %.17g %.17g %.17g\n", static_cast<int>(out.law), out.ailerons, out.elevator,
                        out.rudder, fc.normal_law().pitch_rate_demand_dps(), fc.normal_law().roll_rate_demand_dps());
        } else if (cmd == "surface" && read(in, a, 2)) {
            icd::FcsSurfaceCmd c{};
            c.cmd_seq = ++seq;
            c.surface = static_cast<icd::ControlSurface>(static_cast<int>(a[0]));
            c.position = a[1];
            fc.command_surface(c);
            std::printf("%d\n", static_cast<int>(fc.surfaces().last_cmd_status));
        } else {
            std::printf("? %s\n", line.c_str());
        }
        std::fflush(stdout);
    }
    return 0;
}
