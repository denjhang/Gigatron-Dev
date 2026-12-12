cmake_minimum_required(VERSION 3.16)
project(midi_converter LANGUAGES CXX)
set(MIDIFILE ../../third_party/midifile)
add_executable(midi_converter midi_converter.cpp ini_parser.cpp
    ${MIDIFILE}/src/Binasc.cpp ${MIDIFILE}/src/MidiEvent.cpp
    ${MIDIFILE}/src/MidiEventList.cpp ${MIDIFILE}/src/MidiFile.cpp
    ${MIDIFILE}/src/MidiMessage.cpp ${MIDIFILE}/src/Options.cpp)
target_include_directories(midi_converter PRIVATE ${MIDIFILE}/include)
target_compile_features(midi_converter PRIVATE cxx_std_17)
if(MINGW)
    # Avoid picking up Git Bash's incompatible C++ runtime on Windows.
    target_link_options(midi_converter PRIVATE -static)
endif()
