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
        self.health_url = f"http://{self.host}:5001/health"
        self.base = f"http://{self.host}:5000"

    def check(self):
        try:
            r = requests.get(self.health_url, timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Service unreachable", str(e))
        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Health HTTP {r.status_code}")
        self.cquit(Status.OK)

    def put(self, flag_id: str, flag: str, vuln: str):
        uname = f"op_{secrets.token_hex(5)}"
        pwd = secrets.token_hex(8)
        try:
            r = requests.post(
                f"{self.base}/api/auth/register",
                json={
                    "username": uname,
                    "password": pwd,
                    "role": "operator",
                    "full_name": "Checker Operator",
                    "contact": flag,
                },
                timeout=6,
            )
            if r.status_code != 201:
                self.cquit(Status.MUMBLE, f"Register HTTP {r.status_code}")
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during put", str(e))

        self.cquit(Status.OK, uname, f"{uname}:{pwd}")

    def get(self, flag_id: str, flag: str, vuln: str):
        uname, pwd = flag_id.split(":", 1)
        try:
            r = requests.post(
                f"{self.base}/api/auth/login",
                json={"username": uname, "password": pwd},
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Login HTTP {r.status_code}")
            token = r.json().get("token")
            hdrs = {"Authorization": f"Bearer {token}"}

            r = requests.get(f"{self.base}/api/auth/profile", headers=hdrs, timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during get", str(e))

        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Profile HTTP {r.status_code}")
        if flag not in r.text:
            self.cquit(Status.CORRUPT, "Flag missing in user profile")
        self.cquit(Status.OK)


if __name__ == "__main__":
    c = Checker(sys.argv[2])
    try:
        c.action(sys.argv[1], *sys.argv[3:])
    except c.get_check_finished_exception():
        cquit(Status(c.status), c.public, c.private)
