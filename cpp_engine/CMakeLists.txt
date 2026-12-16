cmake_minimum_required(VERSION 3.16)
project(campus_collective_engine LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# Static core library (also usable by standalone C++ tests)
add_library(campus_engine_core STATIC engine.cpp)
target_include_directories(campus_engine_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})

# Standalone C++ unit test executable
add_executable(test_campus_engine test_engine.cpp)
target_link_libraries(test_campus_engine PRIVATE campus_engine_core)

# Python extension module via pybind11
find_package(Python COMPONENTS Interpreter Development.Module QUIET)
find_package(pybind11 CONFIG QUIET)

if(pybind11_FOUND)
    pybind11_add_module(campus_engine MODULE bindings.cpp engine.cpp)
    target_include_directories(campus_engine PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
    set_target_properties(campus_engine PROPERTIES
        LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.."
        RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.."
    )
else()
    message(STATUS "pybind11 CMake config not found; skipping Python extension target (run pip install pybind11 and pass -Dpybind11_DIR=...).")
endif()
