"""Read-only service checks. Invoke locally on Mac or stream via SSH to the worker."""

import sys, base64, subprocess, json, os
from pathlib import Path


def may_move(role, access):
    return role == "pm" and access == "project-manager"


def token(name):
    p = Path.home() / ".config" / name
    if p.is_symlink() or p.stat().st_uid != os.getuid() or p.stat().st_mode & 0o077:
        raise PermissionError(name)
    return p.read_text().strip()


def request(route, auth, payload=None):
    if "\n" in auth or "\r" in auth:
        raise ValueError("invalid token")
    history = (
        payload is None
        and route == "9443/api/v1/repos/example/PocketShell/pulls?state=all&limit=50"
    )
    cmd = [
        "/usr/bin/curl",
        "-q",
        "-fsS",
        "--max-time",
        "30" if history else "12",
        "--header",
        "@-",
        "https://services.example.invalid:" + route,
    ]
    if payload:
        cmd += [
            "-H",
            "Content-Type: application/json",
            "--data-binary",
            json.dumps(payload),
        ]

    def fetch():
        return json.loads(
            subprocess.check_output(
                cmd, input=("Authorization: " + auth + "\n").encode()
            )
        )

    try:
        return fetch()
    except subprocess.CalledProcessError as error:
        if not history or error.returncode != 28:
            raise
        return fetch()  # New process: discard partial JSON, resend header via stdin.
