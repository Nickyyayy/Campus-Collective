cmake_minimum_required(VERSION 3.16)
project(campus_collective_engine LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Stage 2: find_package(pybind11 REQUIRED) and build Python extension module.
# Placeholder static/object target for project structure completeness in Stage 1.
add_library(campus_engine STATIC engine.cpp)
target_include_directories(campus_engine PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
