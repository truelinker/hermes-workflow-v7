"""Product scope, separate from V7 worker attempts. No dispatch."""

import json, sys, fcntl, os, collections
import pocket_nas as n, pocket, flow

P = pocket.BASE / "pocket-roadmap.json"
plan = [
    (1, "PS-001", "iOS project and simulator build", "Backlog", ""),
    (1, "PS-002", "Host list: add, edit and delete", "Backlog", ""),
    (1, "PS-003", "Host model and saved-host round trip", "Backlog", ""),
    (1, "PS-004", "Device key and Keychain storage", "Backlog", ""),
    (1, "PS-005", "Server identity and interactive PTY", "Backlog", ""),
    (1, "PS-006", "SSH connection lifecycle", "Backlog", ""),
    (1, "PS-007", "Terminal rendering and resize", "Backlog", ""),
    (1, "PS-008", "Keyboard, copy and paste", "Backlog", ""),
    (1, "PS-009", "Disconnect and reconnect", "Backlog", ""),
    (1, "PS-010", "Linux SSH acceptance — handshake regression", "Backlog", ""),
    (1, "PS-010b", "Rerun SSH buffer boundary regression", "Backlog", ""),
    (1, "PS-011", "macOS SSH acceptance", "Backlog", ""),
    (1, "PS-012", "MVP acceptance and regression suite", "Backlog", ""),
    (2, "PS-201", "Independent tabs", "Backlog", ""),
    (2, "PS-202", "tmux session recovery", "Backlog", ""),
    (2, "PS-203", "Command snippets", "Backlog", ""),
    (2, "PS-204", "Opt-in history with secret exclusion", "Backlog", ""),
    (2, "PS-205", "Themes and fonts", "Backlog", ""),
    (2, "PS-206", "Face ID lock", "Backlog", ""),
    (2, "PS-207", "Scoped SFTP browser", "Backlog", ""),
    (3, "PS-301", "Agent health and execution queue", "Backlog", ""),
    (3, "PS-302", "CPU, RAM and GPU metrics", "Backlog", ""),
    (3, "PS-303", "Agent logs", "Backlog", ""),
    (3, "PS-304", "Forgejo PR dashboard", "Backlog", ""),
    (3, "PS-305", "Kanboard dashboard", "Backlog", ""),
    (3, "PS-306", "Confirmed agent restart controls", "Backlog", ""),
    (4, "PS-401", "Submit PM requests", "Backlog", ""),
    (4, "PS-402", "Review and approval decisions", "Backlog", ""),
    (4, "PS-403", "Notifications", "Backlog", ""),
    (4, "PS-404", "View test evidence", "Backlog", ""),
    (4, "PS-405", "End-to-end mobile acceptance", "Backlog", ""),
]


def stage(status, proof):
    return {
        "done": "Done" if proof else "Review",
        "blocked": "Waiting",
        "running": "In Progress",
    }.get(status, "Backlog")


def sync():
    n.run(True)


if __name__ == "__main__":
    os.umask(0o077)
    with (pocket.BASE / "pocket.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        sync()
