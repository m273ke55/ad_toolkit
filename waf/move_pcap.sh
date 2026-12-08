#!/bin/sh
# Called by tcpdump -z when a rotating pcap file is closed.
# Atomically moves the finished pcap into /pcaps/ so Tulip assembler ingests it cleanly.
SRC="$1"
BASE=$(basename "$SRC")
if [ -s "$SRC" ]; then
    mv "$SRC" "/pcaps/$BASE"
else
    rm -f "$SRC"
fi
