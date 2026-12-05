// A main for the fuzz targets where libFuzzer is not linked (GCC, MinGW, the ordinary test build): it runs the
// target over the files named on the command line, then over pseudo-random inputs from a fixed seed, so ctest
// reruns exactly the same inputs every time. Half of the random inputs start with the bus's magic word, so the
// transport's header check does not turn them all away. A crash or abort in the target fails the test.
//
//   fuzz_<name> [--iterations N] [--seed S] [file ...]
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size);

namespace {

std::uint64_t g_state = 0;

std::uint64_t next() {  // xorshift64*
    g_state ^= g_state >> 12U;
    g_state ^= g_state << 25U;
    g_state ^= g_state >> 27U;
    return g_state * 0x2545F4914F6CDD1DULL;
}

bool run_file(const char* path) {
    std::FILE* f = std::fopen(path, "rb");
    if (f == nullptr) {
        std::fprintf(stderr, "fuzz: cannot open %s\n", path);
        return false;
    }
    std::vector<std::uint8_t> bytes;
    int c = 0;
    while ((c = std::fgetc(f)) != EOF) {
        bytes.push_back(static_cast<std::uint8_t>(c));
    }
    std::fclose(f);
    (void)LLVMFuzzerTestOneInput(bytes.data(), bytes.size());
    return true;
}

}  // namespace

int main(int argc, char** argv) {
    unsigned long iterations = 20000;
    std::uint64_t seed = 0x5EED1553ULL;
    unsigned files = 0;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--iterations") == 0 && i + 1 < argc) {
            iterations = std::strtoul(argv[++i], nullptr, 10);
        } else if (std::strcmp(argv[i], "--seed") == 0 && i + 1 < argc) {
            seed = std::strtoull(argv[++i], nullptr, 10);
        } else if (!run_file(argv[i])) {
            return 2;
        } else {
            ++files;
        }
    }
    g_state = seed == 0 ? 1 : seed;
    std::vector<std::uint8_t> input;
    for (unsigned long n = 0; n < iterations; ++n) {
        const std::size_t size = static_cast<std::size_t>(next() % 600U);
        input.resize(size);
        for (std::size_t i = 0; i < size; ++i) {
            input[i] = static_cast<std::uint8_t>(next() >> 56U);
        }
        if (size >= 8 && (next() & 1U) != 0U) {
            input[0] = 0x15;  // the frame magic, 0x1553
            input[1] = 0x53;
            input[2] = static_cast<std::uint8_t>(1U + next() % 7U);  // a frame type that exists
            const std::size_t words = (size - 8) / 2;
            input[6] = 0;  // a word count that matches the length, most of the time
            input[7] = static_cast<std::uint8_t>((next() % 4U) != 0U ? words : next() % 40U);
        }
        (void)LLVMFuzzerTestOneInput(input.data(), input.size());
    }
    std::printf("fuzz: %u files and %lu random inputs, no failure\n", files, iterations);
    return 0;
}
