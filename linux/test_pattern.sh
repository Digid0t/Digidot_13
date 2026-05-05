#!/usr/bin/env bash
# Sendet ein FFmpeg-Testbild an den Beamer. Beenden: Strg+C.
set -eu

if ! command -v am7xxx-play >/dev/null; then
    echo "FEHLER: am7xxx-play nicht im PATH."
    echo "        Installation:"
    echo "          sudo apt install libusb-1.0-0-dev libavformat-dev libavcodec-dev \\"
    echo "                           libavdevice-dev libswscale-dev cmake build-essential git"
    echo "          git clone https://git.ao2.it/libam7xxx.git"
    echo "          cd libam7xxx && mkdir build && cd build && cmake .. && make && sudo make install"
    exit 1
fi

am7xxx-play -f lavfi -i "testsrc=size=854x480:rate=15"
