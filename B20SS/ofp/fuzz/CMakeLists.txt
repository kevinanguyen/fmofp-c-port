# Fuzz targets for the parsers that take bytes from outside a program (punch list C5): the datagram decoder every
# program runs first, a remote terminal handling whatever arrives at its port, the block receiver.
#
# With OFP_FUZZ=ON (clang; preset linux-clang-fuzz) each target links libFuzzer under AddressSanitizer and
# UndefinedBehaviorSanitizer: run `fuzz_transport -max_total_time=60` and the like. Otherwise each target links
# fuzz_driver.cpp, which replays a fixed set of pseudo-random inputs, and runs as an ordinary test under ctest, on
# every build and every host.
set(OFP_FUZZ_TARGETS transport remote_terminal block_receiver)

foreach(name IN LISTS OFP_FUZZ_TARGETS)
    if(OFP_FUZZ)
        add_executable(fuzz_${name} fuzz_${name}.cpp)
        # The sanitizers and the coverage instrumentation come with ofp::warnings (cmake/flight_code.cmake).
        target_link_options(fuzz_${name} PRIVATE -fsanitize=fuzzer)
    else()
        add_executable(fuzz_${name} fuzz_${name}.cpp fuzz_driver.cpp)
        add_test(NAME fuzz_${name} COMMAND fuzz_${name} --iterations 20000)
    endif()
    target_link_libraries(fuzz_${name} PRIVATE ofp::bus ofp::warnings)
endforeach()
