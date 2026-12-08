#!/bin/bash
set -e

envsubst '${NEWS_HOST} ${WEB_FRONT_HOST} ${WEB_BACK_HOST} ${SMP_HOST} ${BL_APP_HOST} ${BL_WEB_HOST}' \
  < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf

if [ "${ENABLE_PCAP:-0}" = "1" ]; then
  mkdir -p /pcaps
  IFACE=$(ip -4 -o addr show | awk '/10\.60\./ {print $2; exit}')
  IFACE=${IFACE:-any}
  tcpdump -i "$IFACE" -U -w /pcaps/team1.pcap "port 3000 or port 5000 or port 5001 or port 7000 or port 8080 or port 8081" >/dev/null 2>&1 &
fi

exec nginx -g "daemon off;"
