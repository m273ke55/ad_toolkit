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
        self.api_health = f"http://{self.host}:8080/healthz"
        self.base = f"http://{self.host}:8081"

    def check(self):
        try:
            r = requests.get(self.api_health, timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Service unreachable", str(e))
        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"healthz HTTP {r.status_code}")
        self.cquit(Status.OK)

    def put(self, flag_id: str, flag: str, vuln: str):
        email = f"u_{secrets.token_hex(5)}@dnk.local"
        pwd = secrets.token_hex(8)
        try:
            r = requests.post(
                f"{self.base}/api/auth/register",
                json={"email": email, "password": pwd, "role": "fleet", "name": "Checker"},
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Register HTTP {r.status_code}")

            r = requests.post(
                f"{self.base}/api/auth/login",
                json={"email": email, "password": pwd},
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Login HTTP {r.status_code}")
            jwt_tok = r.json().get("jwt")
            hdrs = {"Authorization": f"Bearer {jwt_tok}"}

            r = requests.put(
                f"{self.base}/api/profile/secrets",
                headers=hdrs,
                json={"profile_flag": flag},
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Put secret HTTP {r.status_code}")
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during put", str(e))

        self.cquit(Status.OK, email, f"{email}:{pwd}")

    def get(self, flag_id: str, flag: str, vuln: str):
        email, pwd = flag_id.split(":", 1)
        try:
            r = requests.post(
                f"{self.base}/api/auth/login",
                json={"email": email, "password": pwd},
                timeout=6,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Login HTTP {r.status_code}")
            jwt_tok = r.json().get("jwt")
            hdrs = {"Authorization": f"Bearer {jwt_tok}"}

            r = requests.get(f"{self.base}/api/profile/secrets", headers=hdrs, timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during get", str(e))

        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Get secret HTTP {r.status_code}")
        if flag not in r.text:
            self.cquit(Status.CORRUPT, "Flag missing in profile secrets")
        self.cquit(Status.OK)


if __name__ == "__main__":
    c = Checker(sys.argv[2])
    try:
        c.action(sys.argv[1], *sys.argv[3:])
    except c.get_check_finished_exception():
        cquit(Status(c.status), c.public, c.private)
