cmake_minimum_required(VERSION 3.20)

project(RISE_National_Resilience_and_Infrastructure_Simulation_Environment
    VERSION 1.2.0
    DESCRIPTION "National infrastructure resilience simulation tools"
    LANGUAGES CXX
)

add_executable(rise_metrics main.cpp)
target_compile_features(rise_metrics PRIVATE cxx_std_17)

if(MSVC)
    target_compile_options(rise_metrics PRIVATE /W4 /permissive-)
else()
    target_compile_options(rise_metrics PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
endif()

enable_testing()
add_test(NAME native_metrics_self_test COMMAND rise_metrics --self-test)