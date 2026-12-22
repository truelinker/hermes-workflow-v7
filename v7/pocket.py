"""PocketShell-only supervisor. No changes to legacy boards or active workers."""

import fcntl, os, time, sys, json, re, shlex, subprocess as sp
from pathlib import Path
from flow import SSH, BASE, save

P = BASE / "pocket-state.json"
ROOT = "/home/example/projects/PocketShell"
H = "/home/example/.local/bin/hermes"


def decision(status, error, attempt, age, idle):
    if status == "running":
        return "inspect" if idle >= 300 or age >= 1200 else "wait"
    if status == "ready":
        return "dispatch" if age < 900 else "inspect"
    if status in ("todo", "scheduled", "triage") and age > 1200:
        return "inspect"
    if status in ("done", "review"):
        return "review"
    if status in ("blocked", "triage", "failed"):
        if attempt >= 2 or re.search(
            r"permission denied|forbidden|access denied|unauthorized|host key verification|authentication failed",
            error or "",
            re.I,
        ):
            return "pm"
        if attempt or re.search(
            r"context|too many tokens|length exceeded|truncat|capacity|max.turns",
            error or "",
            re.I,
        ):
            return "split"
        return "retry"
    return "wait"


def remote(args):
    return sp.check_output(SSH[:-1] + [shlex.join(args)], text=True, timeout=35)


def kb(*args):
    return json.loads(
        remote([H, "kanban", "--board", "pocketshell-v7", *args, "--json"])
    )


def pulse(t):
    code = """import sqlite3,pathlib,sys,time,json
p=pathlib.Path.home()/'.hermes/kanban/boards/pocketshell-v7/kanban.db'
c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)
r=c.execute('select status,created_at,started_at,last_heartbeat_at,current_run_id,last_failure_error from tasks where id=?',(sys.argv[1],)).fetchone();print(json.dumps([time.time(),*r]))"""
    return json.loads(remote(["python3", "-c", code, t]))


def feature(ref):
    import roadmap

    return max(
        (k for _, k, *_ in roadmap.plan if ref.startswith(k)), key=len, default=None
    )


def next_feature(board, manifest, plan=None):
    import roadmap

    for _, key, *_ in roadmap.plan if plan is None else plan:
        if (
            board.get(key) != "Done"
            or manifest.get(key, {}).get("lane", "Done") != "Done"
        ):
            return key


def current_feature():
    import roadmap as r, pocket_nas as n

    cols = {int(x["id"]): x["title"] for x in n.rpc("getColumns", project_id=2)}
    board = {}
    for x in n.rpc("getAllTasks", project_id=2, status_id=1):
        ref = x.get("reference") or ""
        if not ref.startswith("Roadmap:"):
            continue
        key = ref.split(":", 1)[1]
        if key in board:
            raise ValueError("duplicate " + key)
        board[key] = cols[int(x["column_id"])]
    if set(board) != {k for _, k, *_ in r.plan}:
        raise ValueError("reconcile missing or unexpected feature")
    return next_feature(board, json.loads(r.P.read_text()))


def project_rule(ref):
    return "Do not change project files."


def enqueue(st, ref, goal, steps, depth=0):
    if (
        not re.fullmatch(r"PS-[0-9]{3}[a-z0-9.-]*", ref)
        or not 0 < len(goal.encode()) <= 1800
        or len(steps) > 3
        or any(
            not isinstance(x, str) or not 0 < len(x.encode()) < len(goal.encode())
            for x in steps
        )
    ):
        raise ValueError("task budget")
    if depth > 2:
        raise ValueError("correction depth exhausted")
    outstanding = sum(
        not (m.get("accepted") or m.get("superseded") or m.get("covered_by"))
        for m in st["tasks"].values()
    )
    if outstanding + len(st.get("pending", [])) >= 96:
        raise ValueError("outstanding capacity exhausted")
    if ref in st["tasks"]:
        if st["tasks"][ref]["goal"] != goal:
            raise ValueError("ref reused")
        return
    if st.get("active"):
        raise ValueError("active leaf")
    expected = current_feature()
    if not expected or feature(ref) != expected:
        raise ValueError("sequential gate: finish " + str(expected) + " before " + ref)
    if any(v.get("accepted") for v in st["tasks"].values()):
        import pocket_nas as n

        tip = n.git("rev-parse", "refs/remotes/forgejo/main")
        if any(
            n.stage_for("done", {"accepted": sha}, tip) != "Done"
            for sha in n.replays().values()
        ):
            raise RuntimeError("integration pending: merge stacked PRs before dispatch")
        if any(
            n.stage_for("done", v, tip) != "Done"
            for v in st["tasks"].values()
            if v.get("accepted") and not v.get("superseded")
        ):
            raise RuntimeError("integration pending: merge backlog before dispatch")
    rows = kb("list")
    if any(
        x["status"] in ("running", "ready", "review") and x["title"] != ref
        for x in rows
    ):
        raise RuntimeError("reconcile prior leaf")
    body = (
        goal
        + "\nOnly edit the specified files in "
        + ROOT
        + " on the current task branch. No credentials, network, push, deployment, merges or approval. "
        + project_rule(ref)
        + " No Apple SDK or Swift compiler on Linux; Mac PM runs iOS tests. Commit only scoped files and report SHA and checks using kanban_complete. If unable, block with exact reason. Limit reads to task files; aim for 4 tool rounds."
    )
    x = kb(
        "create",
        "--workspace",
        "dir:" + ROOT,
        "--created-by",
        "pm-v7",
        "--assignee",
        "qwen4-worker",
        "--max-runtime",
        "1200",
        "--max-retries",
        "1",
        "--idempotency-key",
        "pocketshell-" + ref,
        "--body",
        body,
        ref,
    )
    t = x["id"]
    row = kb("show", t)["task"]
    if (
        row["created_by"] != "pm-v7"
        or row["title"] != ref
        or row["body"] != body
        or row["assignee"] != "qwen4-worker"
    ):
        raise RuntimeError("identity")
    st["tasks"][ref] = dict(id=t, goal=goal, steps=steps, depth=depth)
    st["active"] = ref
    save(P, st)


def signal(event, now, progress, result, busy):
    if event["action"] in ("hold", "complete", "wait", "dispatch"):
        return event
    if busy:
        return {"action": "build", "watch": int(now) // 1200}
    return dict(event, progress=progress, result=result, watch=int(now) // 300)


def tick(st):
    event = step(st)
    if event.get("action") in ("plan", "review"):
        import pocket_nas as n

        event["protected_tip"] = n.git("rev-parse", "refs/remotes/forgejo/main")

    def stamp(p):
        try:
            return p.stat().st_mtime_ns
        except FileNotFoundError:
            return 0

    busy = sp.run(["pgrep", "-x", "xcodebuild"], stdout=sp.DEVNULL).returncode == 0
    result = signal(
        event,
        time.time(),
        stamp(Path.home() / "projects/PocketShell/PROGRESS.md"),
        stamp(BASE / "pocket-build.exit"),
        busy,
    )
    if not busy and event["action"] != "complete":
        import watchdesk as desk

        inquiry = desk.read("inquiry")
        reply = desk.read("reply")
        if inquiry and (
            reply.get("id") != inquiry["id"] or reply.get("status") == "working"
        ):
            result = dict(
                result,
                inquiry=inquiry["id"],
                owner=inquiry["owner"],
                check=int(time.time()) // 300,
            )
    return result


def step(st):
    ref = st.get("active")
    now = int(time.time())
    if not ref:
        return {"action": st.get("phase", "plan"), "checkpoint": st.get("checkpoint")}
    m = st["tasks"][ref]
    t = m["id"]
    clock, s, beg, start, beat, run, err = pulse(t)
    age = clock - (start or beg)
    idle = clock - (beat or start or beg)
    if s in ("blocked", "triage"):
        data = kb("show", t)
        err = (
            str(err)
            + str(data["runs"][-1:] or "")[-1500:]
            + str(data["comments"][-1:])[-600:]
        )
    a = decision(s, err, m["depth"], age, idle)
    if a == "dispatch" or (s == "running" and age >= 1200):
        if any(
            x["created_by"] != "pm-v7"
            or x["assignee"] != "qwen4-worker"
            or x["id"] != t
            for x in kb("list")
            if x["status"] == "ready"
        ):
            raise RuntimeError("unexpected queue entry")
        kb("dispatch", "--max", "1")
        s = pulse(t)[1]
    if a in ("retry", "split") and s == "blocked":
        steps = m["steps"] if a == "split" else [m["goal"]]
        if steps:
            suffix = "s" if a == "split" else "r"
            st["active"] = None
            st["pending"] = [
                dict(
                    ref=ref + suffix + str(i),
                    goal=g,
                    steps=[] if a == "split" else m["steps"],
                    depth=m["depth"] + 1,
                )
                for i, g in enumerate(steps)
            ] + st.get("pending", [])
            m["superseded"] = True
            save(P, st)
            advance(st)
            return {"action": a, "new": st["active"]}
        a = "pm"
    return dict(ref=ref, id=t, status=s, action=a, run=run)


def advance(st):
    if st.get("active") or not st.get("pending"):
        return
    spec = st["pending"].pop(0)
    try:
        enqueue(st, **spec)
    except Exception:
        st["pending"].insert(0, spec)
        raise


def monitor(st):
    try:
        advance(st)
        return tick(st)
    except (ValueError, RuntimeError, sp.SubprocessError, OSError) as exc:
        # A failed preflight must wake PM, not suppress its investigation.
        reason = (
            str(exc)
            if str(exc)
            in ("outstanding capacity exhausted", "correction depth exhausted")
            else type(exc).__name__
        )
        return dict(
            action="dispatch_blocked",
            reason=reason,
            ref=st.get("active")
            or next((x["ref"] for x in st.get("pending", [])), None),
            watch=int(time.time()) // 300,
        )


def replan(st, ref, reason):
    m = st["tasks"][ref]
    if (
        st.get("active") != ref
        or m["depth"] < 2
        or m.get("accepted")
        or m.get("superseded")
        or not reason.strip()
    ):
        raise ValueError("need exhausted rejected active leaf")
    _, status, _, _, _, run, _ = pulse(m["id"])
    if run or status not in ("done", "blocked", "failed"):
        raise ValueError("not terminal")
    m["replan"] = {"reason": reason, "siblings": st.get("pending", [])}
    st.update(active=None, pending=[], phase="plan")


def main():
    os.umask(0o077)
    with (BASE / "pocket.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        st = json.loads(P.read_text()) if P.exists() else dict(tasks={})
        cmd = sys.argv[1]
        if cmd == "add":
            enqueue(st, **json.loads(Path(sys.argv[2]).read_text()))
        elif cmd == "replan":
            replan(st, *sys.argv[2:])
            save(P, st)
        elif cmd == "correct":
            ref, goal = sys.argv[2:]
            m = st["tasks"][ref]
            if (
                st.get("active") != ref
                or pulse(m["id"])[1] not in ("done", "review", "blocked", "triage")
                or m["depth"] >= 2
                or len(goal.encode()) >= len(m["goal"].encode())
            ):
                raise ValueError("PM replanning required")
            m["superseded"] = True
            st["active"] = None
            st["pending"] = [
                dict(ref=ref + "c", goal=goal, steps=[], depth=m["depth"] + 1)
            ] + st.get("pending", [])
            save(P, st)
        elif cmd == "accept":
            ref, sha = sys.argv[2:]
            m = st["tasks"][ref]
            if (
                st.get("active") != ref
                or pulse(m["id"])[1] not in ("done", "review", "blocked", "triage")
                or not re.fullmatch("[0-9a-f]{40}", sha)
            ):
                raise ValueError("check active and SHA")
            repo = Path.home() / "projects/PocketShell"
            sp.run(
                ["git", "-C", repo, "merge-base", "--is-ancestor", sha, "HEAD"],
                check=True,
            )
            import pocket_submit

            m["pr"] = pocket_submit.require_pr(ref, sha)
            m["accepted"] = sha
            st.update(active=None, checkpoint=ref, phase="plan")
            save(P, st)
        elif cmd == "cover":
            import pocket_nas as n

            ref, *refs = sys.argv[2:]
            tasks = st["tasks"]
            m = tasks[ref]
            if (
                st.get("active")
                or st.get("pending")
                or m.get("covered_by")
                or feature(ref) != current_feature()
            ):
                raise ValueError("not idle or outside current feature")
            tip = n.git("rev-parse", "forgejo/main")
            stages = {k: n.stage_for("done", tasks[k], tip) for k in refs}
            m["covered_by"] = refs
            if not n.covered(ref, tasks, stages):
                raise ValueError("need merged replacements for rejected work")
            save(P, st)
            print("replacement coverage recorded", ref, refs)
            return
        elif cmd == "resume":
            if (
                st["phase"] != "hold"
                or st.get("active")
                or st.get("pending")
                or current_feature() != sys.argv[2]
            ):
                raise ValueError("verify next feature before resume")
            st["phase"] = "plan"
            save(P, st)
        elif cmd == "next":
            print(current_feature() or "complete")
            return
        elif cmd == "finish":
            if sys.argv[2] == "complete" and current_feature():
                raise ValueError("unfinished roadmap")
            if (
                st.get("active")
                or st.get("pending")
                or sys.argv[2] not in ("complete", "hold")
            ):
                raise ValueError("finish only when idle")
            st["phase"] = sys.argv[2]
            save(P, st)
        elif cmd == "status":
            print(json.dumps(st))
            return
        elif cmd == "tick":
            print(json.dumps(monitor(st), sort_keys=True))
            return
        else:
            raise ValueError(cmd)
        advance(st)
        print(json.dumps(tick(st), sort_keys=True))


if __name__ == "__main__":
    main()
