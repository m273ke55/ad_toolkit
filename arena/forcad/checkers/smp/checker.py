#!/usr/bin/env python3
import secrets
import sys
import requests
from checklib import BaseChecker, Status, cquit


class Checker(BaseChecker):
    vulns: int = 1
    timeout: int = 10
    uses_attack_data: bool = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.base = f"http://{self.host}:7000"

    def check(self):
        try:
            r = requests.get(f"{self.base}/health", timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Service unreachable", str(e))
        if r.status_code != 200 or "OK" not in r.text:
            self.cquit(Status.MUMBLE, f"Health HTTP {r.status_code}")
        self.cquit(Status.OK)

    def put(self, flag_id: str, flag: str, vuln: str):
        uname = f"p_{secrets.token_hex(5)}"
        pwd = secrets.token_hex(8)
        try:
            r = requests.post(
                f"{self.base}/api/register",
                json={"username": uname, "password": pwd},
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Register HTTP {r.status_code}")
            token = r.json().get("token")
            hdrs = {"Authorization": f"Bearer {token}"}

            r = requests.post(
                f"{self.base}/api/pigeons",
                headers=hdrs,
                json={
                    "name": f"pg_{secrets.token_hex(3)}",
                    "color": "gray",
                    "age": 2,
                    "description": "courier",
                },
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Pigeon HTTP {r.status_code}")
            pid = r.json().get("id")

            r = requests.post(
                f"{self.base}/api/messages",
                headers=hdrs,
                json={
                    "pigeon_id": pid,
                    "recipient_username": uname,
                    "subject": "secret",
                    "content": flag,
                },
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Send message HTTP {r.status_code}")
            mid = r.json().get("id")
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during put", str(e))

        if not mid:
            self.cquit(Status.MUMBLE, "Missing message id")

        self.cquit(Status.OK, uname, str(mid))

    def get(self, flag_id: str, flag: str, vuln: str):
        try:
            r = requests.get(
                f"{self.base}/api/messages",
                params={"message_id": flag_id},
                timeout=6,
            )
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during get", str(e))

        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Get message HTTP {r.status_code}")
        if flag not in r.text:
            self.cquit(Status.CORRUPT, "Flag missing in pigeon message")
        self.cquit(Status.OK)


if __name__ == "__main__":
    c = Checker(sys.argv[2])
    try:
        c.action(sys.argv[1], *sys.argv[3:])
    except c.get_check_finished_exception():
        cquit(Status(c.status), c.public, c.private)
