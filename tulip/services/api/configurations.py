#!/usr/bin/env python
# -*- coding: utf-8 -*-

# This file is part of Flower.
#
# Copyright ©2018 Nicolò Mazzucato
# Copyright ©2018 Antonio Groza
# Copyright ©2018 Brunello Simone
# Copyright ©2018 Alessio Marotta
# DO NOT ALTER OR REMOVE COPYRIGHT NOTICES OR THIS FILE HEADER.
#
# Flower is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Flower is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Flower.  If not, see <https://www.gnu.org/licenses/>.

import os
from pathlib import Path

traffic_dir = Path(os.getenv("TULIP_TRAFFIC_DIR", "/traffic"))
dump_pcaps_dir = Path(os.getenv("DUMP_PCAPS", "/traffic"))
tick_length = os.getenv("TICK_LENGTH", 2*60*1000)
flag_lifetime = os.getenv("FLAG_LIFETIME", 5)
start_date = os.getenv("TICK_START", "2018-06-27T13:00:00+02:00")
flag_regex = os.getenv("FLAG_REGEX", "[A-Z0-9]{31}=")
vm_ip = os.getenv("VM_IP", "10.60.1.10")
visualizer_url = os.getenv("VISUALIZER_URL", "http://127.0.0.1:1337")

def _parse_services_map(raw: str, default_ip: str):
    parsed = []
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry or "=" not in entry:
            continue
        addr, name = entry.split("=", 1)
        addr = addr.strip()
        name = name.strip()
        if ":" in addr:
            ip, port_s = addr.rsplit(":", 1)
        else:
            ip, port_s = default_ip, addr
        if port_s.isdigit():
            parsed.append({"ip": ip.strip(), "port": int(port_s), "name": name})
    return parsed

_raw_services = os.getenv(
    "SERVICES_MAP",
    f"{vm_ip}:3000=DNK_news,{vm_ip}:5000=DNK_web_front,{vm_ip}:5001=DNK_web_back,{vm_ip}:7000=SMP,{vm_ip}:8080=DNK_blackLine_api,{vm_ip}:8081=DNK_blackLine_web",
)
services = _parse_services_map(_raw_services, vm_ip)
services += [{"ip": vm_ip, "port": -1, "name": "other"}]
