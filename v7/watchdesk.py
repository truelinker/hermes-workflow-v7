"""Monitor owns snapshots and inquiries. PM owns corrective actions. Relay only forwards."""

import json, time, sys, os, fcntl, re, secrets, subprocess as sp, collections
from pathlib import Path
import pocket as p

D = p.BASE / "watchdesk"
H = Path.home() / ".hermes"
OUT = H / "profiles/monitor-agent/cron/output/MONITOR_JOB_ID"


def read(k):
    f = D / (k + ".json")
    return json.loads(f.read_text()) if f.exists() else {}


def save(k, x):
    p.save(D / (k + ".json"), x)


def decide(a, b, age):
    if b["phase"] == "complete":
        return "complete"
    if b["phase"] == "hold":
        return "PM"
    if not a:
        return "baseline"
    if age < 1050:
        return "early"
    if any(
        a.get(k) != b.get(k)
        for k in ("feature", "main", "checkpoint", "done", "merged", "open")
    ):
        return "progress"
    return "Qwen" if b["worker"] == "running" else "PM"


def follow(i, r, now, feature):
    if not i:
        return "none"
    if feature != i["feature"]:
        return "advanced"
    if i["id"] == r.get("id"):
        if r.get("status") in ("fixed", "help"):
            return r["status"]
        if r.get("status") == "working" and now - r.get("at", 0) < 1050:
            return "working"
    return "escalate" if now - i["at"] >= 1050 else "pending"


def snapshot():
    import pocket_lanes as l, pocket_submit as a, roadmap

    s = json.loads(p.P.read_text())
    ref = s.get("active")
    tid = s["tasks"][ref]["id"] if ref else None
    queue = p.kb("list")
    live = [t for t in queue if t["status"] == "running"]
    assert len(live) <= 1
    if live and live[0]["id"] != tid:
        raise ValueError("worker identity mismatch")
    worker = next((t["status"] for t in queue if t["id"] == tid), "idle")
    cols = {int(c["id"]): c["title"] for c in l.rpc("getColumns", project_id=2)}
    rows = [
        x
        for x in l.rpc("getAllTasks", project_id=2, status_id=1)
        if (x.get("reference") or "").startswith("Roadmap:")
    ]
    board = {x["reference"][8:]: cols[int(x["column_id"])] for x in rows}
    assert len(rows) == len(board) == len(roadmap.plan)
    key = p.next_feature(board, json.loads(roadmap.P.read_text()))
    ss = l.collect([int(x["id"]) for x in rows])
    q = [int(t["status"]) for v in ss.values() for t in v if int(t["user_id"]) == 3]
    m = next((m for m, k, *_ in roadmap.plan if k == key), None)
    ms = [board[k] for n, k, *_ in roadmap.plan if n == m]
    prs = a.api("/pulls?state=open&limit=50")
    tip = a.api("/branches/main")["commit"]["id"]
    return dict(
        feature=key,
        card=next((x["id"] for x in rows if x["reference"][8:] == key), None),
        phase=s["phase"],
        checkpoint=s.get("checkpoint"),
        ref=ref,
        tid=tid,
        worker=worker,
        live=len(live),
        main=tip[:12],
        open=[[x["number"], x["head"]["sha"][:10]] for x in prs],
        done=list(board.values()).count("Done"),
        counts=dict(collections.Counter(board.values())),
        milestone=[m, ms.count("Done"), len(ms)],
        qwen=[q.count(2), len(q)],
        build=sp.run(["pgrep", "-x", "xcodebuild"], stdout=sp.DEVNULL).returncode == 0,
    )


def check():
    b = snapshot()
    now = int(time.time())
    old = read("last")
    i = read("inquiry")
    r = read("reply")
    state = follow(i, r, now, b["feature"])
    decision = decide(old.get("data"), b, now - old.get("at", 0))
    clock = read("feature_clock")
    key = b["feature"] if b["phase"] != "complete" else None
    if clock.get("feature") != key or not clock:
        same = key and old.get("data", {}).get("feature") == key
        clock = dict(feature=key, since=old["at"] if same else now)
    age = max(0, now - clock["since"])
    due = bool(key and now - clock.get("asked", clock["since"]) >= 3600)
    if state == "advanced" or (state == "fixed" and (decision == "progress" or due)):
        save("inquiry", {})
        i = {}
    if due and not i:
        decision = "PM"
    if decision in ("PM", "Qwen") and (
        not i or state == "fixed" and now - r.get("at", now) > 1050
    ):
        i = dict(
            id=secrets.token_hex(6),
            at=now,
            feature=b["feature"],
            owner=decision,
            ref=b["ref"],
            tid=b["tid"],
        )
        save("inquiry", i)
        state = "pending"
        if due:
            i.update(
                reason="feature_age",
                note="Same feature unfinished for at least one hour despite any merges. Diagnose delays, name remaining acceptance gaps, consolidate related work within worker limits, reuse valid evidence and report next observable outcome or exact blocker. Preserve required checks and sequential execution.",
            )
            save("inquiry", i)
        if decision == "Qwen":
            task = p.kb("show", b["tid"])["task"]
            tag = "V7 inquiry " + i["id"]
            if (
                task["status"] == "running"
                and task["title"] == b["ref"]
                and task["assignee"] == "qwen4-worker"
                and task["created_by"] == "pm-v7"
            ):
                p.remote(
                    [
                        p.H,
                        "kanban",
                        "--board",
                        "pocketshell-v7",
                        "comment",
                        "--author",
                        "monitor-agent",
                        b["tid"],
                        tag
                        + ": Diagnose delay on this task only. Report cause, safe scoped correction and evidence or exact blocker via task handoff. No extra work or permissions.",
                    ]
                )
                i["posted"] = any(
                    tag in str(c) for c in p.kb("show", b["tid"])["comments"]
                )
                save("inquiry", i)
    if due and i and i["owner"] == "PM":
        clock["asked"] = now
    save("feature_clock", clock)
    if decision != "early":
        save("last", dict(at=now, data=b))
    print(
        json.dumps(
            dict(
                previous=old,
                current=b,
                decision=decision,
                inquiry=i,
                response=r,
                followup=state,
                feature_age_seconds=age,
            )
        )
    )


def extract(text):
    if "## Response\n" not in text:
        return ""
    msg = text.rsplit("## Response\n", 1)[1].strip()
    lines = msg.splitlines()
    if (
        len(lines) != 4
        or len(msg) > 1850
        or re.search(r"@|https?://|/Users/|[\w-]{36,}", msg)
    ):
        return ""
    return (
        msg
        if all(
            a.startswith(b)
            for a, b in zip(
                lines,
                [
                    "**Current status**",
                    "**PM:**",
                    ("**Worker (Glimmer 1.5):**", "**Qwen:**"),
                    "**Blocking:**",
                ],
            )
        )
        else ""
    )


def relay():
    last = read("sent")
    files = sorted(OUT.glob("*.md"))
    now = time.time()
    f = files[-1] if files else None
    if not f or now - f.stat().st_mtime > 1800:
        if (
            now - read("start").get("at", now) > 1800
            and now - last.get("alert", 0) > 1800
        ):
            print(
                "Monitor Agent report overdue. Please check the PocketShell monitor job."
            )
            save("sent", dict(last, alert=now))
        return
    if f.name == last.get("file") or now - f.stat().st_mtime < 2:
        return
    raw = f.read_text()
    msg = extract(raw)
    if msg:
        print(msg)
    elif raw.rsplit("## Response\n", 1)[-1].strip() != "[SILENT]":
        print(
            "Monitor Agent did not produce a valid PocketShell report. Please check the monitoring job."
        )
    save("sent", {"file": f.name})


if __name__ == "__main__":
    os.umask(0o077)
    D.mkdir(exist_ok=True)
    with (D / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cmd = sys.argv[1]
        if cmd == "check":
            if not read("start"):
                save("start", {"at": int(time.time())})
            check()
        elif cmd == "relay":
            relay()
        elif cmd == "inbox":
            print(json.dumps([read("inquiry"), read("reply")]))
        elif cmd == "reply":
            ident, status, note = sys.argv[2:]
            assert (
                ident == read("inquiry")["id"]
                and status in ("working", "fixed", "help")
                and 10 < len(note) < 600
            )
            save("reply", dict(id=ident, status=status, note=note, at=int(time.time())))
        else:
            raise ValueError(cmd)
