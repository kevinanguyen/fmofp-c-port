# Hand-written unit tests. The generated per-message round-trip test lives in
# ../icd/CMakeLists.txt because it is produced there.
add_executable(ofp_tests
    status_test.cpp
    word_test.cpp
    command_word_test.cpp
    status_word_test.cpp
    transport_test.cpp
    block_test.cpp
    built_in_test_test.cpp
    osal_test.cpp
    remote_terminal_test.cpp
    schedule_test.cpp
    autopilot_test.cpp
    bus_controller_test.cpp
    flight_control_test.cpp
    gps_solver_test.cpp
    navigation_test.cpp
    flight_management_test.cpp
    weather_model_test.cpp
    weather_products_test.cpp
    weather_radar_test.cpp
    terrain_following_test.cpp
    target_processing_test.cpp
    targeting_radar_test.cpp
    track_fusion_test.cpp
    aewc_radar_test.cpp
    sar_radar_test.cpp
    engine_management_test.cpp
    mission_computer_test.cpp
    comms_computer_test.cpp
    defensive_systems_test.cpp
    sensor_management_test.cpp
    power_management_test.cpp
    flight_surfaces_test.cpp
    ecs_control_test.cpp
    hydraulic_controller_test.cpp
    airframe_manager_test.cpp
    flight_data_recorder_test.cpp
    rt_process_test.cpp
    avionics_test.cpp
    crew_alerting_test.cpp
    mission_allocation_test.cpp
    stores_management_test.cpp
    icd_messages_test.cpp)
add_dependencies(ofp_tests ofp_icd_generate)
target_link_libraries(ofp_tests PRIVATE
    ofp::bus ofp::osal ofp::icd ofp::bc ofp::rt_process ofp::fcs ofp::nav ofp::fms ofp::radar ofp::engine ofp::mission ofp::comms ofp::defensive ofp::sensor ofp::power ofp::surfaces ofp::ecs ofp::hydraulics ofp::airframe ofp::fdm ofp::avionics ofp::cas ofp::stores ofp::warnings
    Threads::Threads GTest::gtest GTest::gtest_main)
add_test(NAME ofp_tests COMMAND ofp_tests)
