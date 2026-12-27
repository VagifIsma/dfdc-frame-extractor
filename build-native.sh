#!/bin/sh
set -eu
cd "$(dirname "$0")"
c++ -O3 -std=c++17 -Wall -Wextra -shared -fPIC \
  $(python3-config --includes) -I/usr/include/opencv4 frameFilter.cpp \
  -o "_frames$(python3-config --extension-suffix)" \
  -lopencv_videoio -lopencv_imgcodecs -lopencv_core
