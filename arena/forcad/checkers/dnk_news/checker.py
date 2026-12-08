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
        self.base = f"http://{self.host}:3000"

    def check(self):
        try:
            r = requests.get(f"{self.base}/", timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Service unreachable", str(e))
        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Index returned HTTP {r.status_code}")
        self.cquit(Status.OK)

    def put(self, flag_id: str, flag: str, vuln: str):
        s = requests.Session()
        uname = f"chk_{secrets.token_hex(5)}"
        pwd = secrets.token_hex(8)
        try:
            r = s.post(
                f"{self.base}/register",
                data={
                    "username": uname,
                    "password": pwd,
                    "email": f"{uname}@dnk.space",
                    "is_journalist": "on",
                },
                timeout=6,
            )
            if r.status_code not in (200, 302):
                self.cquit(Status.MUMBLE, f"Register HTTP {r.status_code}")

            r = s.post(
                f"{self.base}/login",
                data={"username": uname, "password": pwd},
                timeout=6,
            )
            if r.status_code not in (200, 302):
                self.cquit(Status.MUMBLE, f"Login HTTP {r.status_code}")

            r = s.post(
                f"{self.base}/news/create",
                data={
                    "title": f"Report {secrets.token_hex(4)}",
                    "content": flag,
                    "category": "Орбитальная добыча",
                    "is_private": "on",
                },
                timeout=6,
                allow_redirects=True,
            )
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during put", str(e))

        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Create news HTTP {r.status_code}")
        if flag not in r.text:
            self.cquit(Status.CORRUPT, "Flag missing after creation")

        article_path = "/" + r.url.split("/", 3)[-1] if "://" in r.url else "/"
        self.cquit(Status.OK, uname, f"{uname}:{pwd}:{article_path}")

    def get(self, flag_id: str, flag: str, vuln: str):
        parts = flag_id.split(":", 2)
        uname, pwd = parts[0], parts[1]
        article_path = parts[2] if len(parts) > 2 else "/"
        s = requests.Session()
        try:
            r = s.post(
                f"{self.base}/login",
                data={"username": uname, "password": pwd},
                timeout=6,
                allow_redirects=True,
            )
            if r.status_code != 200:
                self.cquit(Status.MUMBLE, f"Login HTTP {r.status_code}")
            r = s.get(f"{self.base}{article_path}", timeout=6)
        except requests.RequestException as e:
            self.cquit(Status.DOWN, "Connection error during get", str(e))

        if r.status_code != 200:
            self.cquit(Status.MUMBLE, f"Article HTTP {r.status_code}")
        if flag not in r.text:
            self.cquit(Status.CORRUPT, "Flag not found in private news")
        self.cquit(Status.OK)


if __name__ == "__main__":
    c = Checker(sys.argv[2])
    try:
        c.action(sys.argv[1], *sys.argv[3:])
    except c.get_check_finished_exception():
        cquit(Status(c.status), c.public, c.private)
