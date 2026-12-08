#!/bin/bash
set -e

if [ "${ENABLE_PCAP:-1}" = "1" ]; then
  mkdir -p /pcaps
  IFACE="${PCAP_IFACE:-any}"
  BPF="${PCAP_FILTER:-tcp}"
  tcpdump -i "$IFACE" -U -w /pcaps/traffic.pcap "$BPF" >/dev/null 2>&1 &
fi

exec nginx -g "daemon off;"
