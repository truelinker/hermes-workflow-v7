import json, re, collections
import pocket, pocket_nas as n

rpc = n.rpc


def root(k, t):
    while t.get(k, {}).get("depth", 0):
        prev = re.sub(r"(c|r[0-9]+)$", "", k)
        if prev == k or not t.get(prev, {}).get("superseded"):
            break
        k = prev
    return k


def parent(k, p):
    return p[max((a for a in p if k.startswith(a)), key=len)]


names = {
    "002b": "Preserve host identity through edits and deletion",
    "002d": "Show validation errors in the host editor",
    "002e": "Test saved hosts across edits, deletion and relaunch",
    "003": "Validate SSH host fields",
    "004a": "Test saved login replacement and deletion",
    "004b": "Verify saved credentials with a live SSH session",
    "006a": "Test authentication rejection",
    "006b": "Clear connecting status on cancellation",
    "006c": "Test disconnect during a live session",
    "007a": "Verify remote output in the terminal buffer",
    "007b": "Test ANSI overwrite and erase",
    "007c": "Preserve terminal contents on resize",
    "007d": "Check terminal layout after rotation",
    "007e": "Verify remote PTY dimensions after resize",
    "008a": "Verify keyboard input reaches the remote shell",
    "008b": "Test toolbar key sequences",
    "012a": "Check host boundaries and JSON round trips",
}


def gate(target, verified, children):
    if target == "Done" and (not verified or any(x != "Done" for x in children)):
        return "Review"
    return target


def integrated(text, main):
    shas = re.findall(r"\b[a-f0-9]{7,40}\b", text)
    return bool(shas) and all(
        n.stage_for(
            "done", {"accepted": n.git("rev-parse", "--verify", s + "^{commit}")}, main
        )
        == "Done"
        for s in shas
    )


from concurrent.futures import ThreadPoolExecutor

lanes = [
    "M1 · SSH Terminal MVP",
    "M2 · Advanced Terminal",
    "M3 · Agent Monitoring",
    "M4 · Mobile Agent Management",
]


def native(stage):
    return {"Backlog": 0, "Waiting": 0, "In Progress": 1, "Review": 1, "Done": 2}[stage]


def objectives(t):
    return {root(k, t): k for k, v in t.items() if not v.get("superseded")}


def layout():
    rows = sorted(
        rpc("getAllSwimlanes", project_id=2), key=lambda x: int(x["position"])
    )
    if [x["name"] for x in rows if int(x["is_active"])] != lanes:
        raise ValueError("check milestone lanes")
    return {i + 1: int(x["id"]) for i, x in enumerate(rows) if int(x["is_active"])}


def subs(i):
    return rpc("getAllSubtasks", task_id=i)


def collect(ids):
    with ThreadPoolExecutor(5) as pool:
        return dict(zip(ids, pool.map(subs, ids)))


def snapshot():
    ls = layout()
    cols = {int(x["id"]): x["title"] for x in rpc("getColumns", project_id=2)}
    rows = rpc("getAllTasks", project_id=2, status_id=1)
    ss = collect([int(x["id"]) for x in rows])
    print(
        "Features",
        len(rows),
        dict(collections.Counter(cols[int(x["column_id"])] for x in rows)),
    )
    for m, i in ls.items():
        xs = [x for x in rows if int(x["swimlane_id"]) == i]
        print(
            lanes[m - 1],
            len(xs),
            dict(collections.Counter(cols[int(x["column_id"])] for x in xs)),
        )
        for x in xs:
            if cols[int(x["column_id"])] in ("Waiting", "Review", "In Progress"):
                print(x["id"], x["title"], cols[int(x["column_id"])])
    for uid in [2, 3]:
        print(
            "PM checks" if uid == 2 else "Qwen subtasks",
            dict(
                collections.Counter(
                    a["status_name"]
                    for group in ss.values()
                    for a in group
                    if int(a["user_id"]) == uid
                )
            ),
        )
    return rows


checks = {
    "PS-005": [
        "Verify a pinned SSH session and interactive PTY",
        "Verify rejection of a changed host key",
    ],
    "PS-001": ["Build and launch the iOS simulator target"],
    "PS-010": ["Verify the Linux SSH handshake and PTY data"],
    "PS-010b": ["Run the SSH buffer boundary regression"],
    "PS-011": ["Verify the macOS SSH session and data integrity"],
    "PS-012": ["Run the complete MVP regression suite"],
    "PS-009": ["Check reconnect without stale input or leaked sessions"],
}


def prkeys(title, keys):
    found = set()
    for group in re.findall(
        r"\bPS-([0-9]{3}[a-z0-9.-]*(?:/[0-9]{3}[a-z0-9.-]*)*)", title
    ):
        for ref in group.split("/"):
            match = max(
                (k for k in keys if ("PS-" + ref).startswith(k)), key=len, default=None
            )
            if match:
                found.add(match)
    return found


def cardlinks(keys):
    from pocket_submit import api

    result = collections.defaultdict(list)
    for pr in api("/pulls?state=all&limit=50"):
        if pr["base"]["ref"] != "main" or not pr["merged"]:
            continue
        num = int(pr["number"])
        for key in prkeys(pr["title"], keys):
            result[key].append(
                f"[PR #{num}](https://services.example.invalid:9443/example/PocketShell/pulls/{num})"
            )
    return result


def apply(tasks, items, cols):
    import roadmap

    ls = layout()
    users = rpc("getProjectUsers", project_id=2)
    if users.get("2") != "pm" or users.get("3") != "qwen4-worker":
        raise ValueError("assignee drift")
    by = {x["reference"]: x for x in items}
    assert len(by) == len(items)
    parents = {key: int(by["Roadmap:" + key]["id"]) for _, key, *_ in roadmap.plan}
    t = json.loads(pocket.P.read_text())["tasks"]
    stages = {r: s for r, _, s, _ in tasks}
    file = pocket.BASE / "pocket-native.json"
    registry = json.loads(file.read_text()) if file.exists() else {}
    titles = pocket.BASE / "pocket-titles.json"
    labels = json.loads(titles.read_text()) if titles.exists() else {}
    changes = json.loads(roadmap.P.read_text())
    tip = n.git("rev-parse", "forgejo/main")
    wanted = collections.defaultdict(list)
    archive = {}
    for k, last in objectives(t).items():
        parent_id = parent(k, parents)
        r = "V7:" + t[k]["id"]
        x = by.get(r)
        if x and not x["title"].startswith(f"[#{parent_id}] "):
            raise ValueError("check parent " + k)
        title = x["title"].split("] ", 1)[1] if x else labels.get(k) or names.get(k[3:])
        if not title:
            raise ValueError("missing objective title " + k)
        stage = stages["V7:" + t[last]["id"]]
        wanted[parent_id].append((r, title, 3, native(stage)))
        if x and int(x["is_active"]):
            archive[r] = x
    current = collect(list(parents.values()))
    links = cardlinks(parents)
    for m, key, title, initial, detail in roadmap.plan:
        x = by["Roadmap:" + key]
        pid = parents[key]
        dest = ls[m]
        info = changes.get(key, {})
        target = info.get("lane", initial)
        if (
            int(x["project_id"]) != 2
            or not int(x["is_active"])
            or x["title"] != f"M{m} · {key} · {title}"
        ):
            raise ValueError("feature drift")
        if links[key]:
            desc = x["description"]
            missing = [a for a in links[key] if a not in desc]
            if missing:
                updated = desc.rstrip() + "\n\nMerged: " + ", ".join(missing)
                if rpc("getTask", task_id=pid)["description"] != desc:
                    raise ValueError("concurrent edit")
                rpc("updateTask", id=pid, description=updated)
                if rpc("getTask", task_id=pid)["description"] != updated:
                    raise ValueError("link readback")
        if target == "Done":
            target = gate(
                target,
                integrated(info.get("evidence", detail), tip),
                ["Done" if w[3] == 2 else "Review" for w in wanted[pid]],
            )
        for index, text in enumerate(checks.get(key, ["Verify and accept: " + title])):
            wanted[pid].append((f"check:{key}:{index}", text, 2, native(target)))
        rows = current[pid]
        changed = False
        for ref, text, owner, status in wanted[pid]:
            entry = registry.get(ref)
            hits = [
                a
                for a in rows
                if (int(a["id"]) == entry["id"] if entry else a["title"] == text)
            ]
            if len(hits) > 1 or (entry and not hits):
                raise ValueError("check subtask " + ref)
            if not hits:
                sid = rpc(
                    "createSubtask",
                    task_id=pid,
                    title=text,
                    user_id=owner,
                    status=status,
                )
                if not sid:
                    raise ValueError(ref)
                changed = True
            else:
                a = hits[0]
                sid = int(a["id"])
                if int(a["task_id"]) != pid or a["title"] != text:
                    raise ValueError("subtask drift")
                if (int(a["status"]), int(a["user_id"])) != (status, owner):
                    rpc(
                        "updateSubtask",
                        id=sid,
                        task_id=pid,
                        status=status,
                        user_id=owner,
                        title=text,
                    )
                    changed = True
            registry[ref] = {"id": int(sid), "parent": pid}
        if changed:
            rows = subs(pid)
        for ref, text, owner, status in wanted[pid]:
            matches = [
                a
                for a in rows
                if int(a["id"]) == registry[ref]["id"]
                and a["title"] == text
                and int(a["status"]) == status
                and int(a["user_id"]) == owner
                and int(a["task_id"]) == pid
            ]
            if len(matches) != 1:
                raise ValueError("readback " + ref)
        if len({registry[w[0]]["id"] for w in wanted[pid]}) != len(wanted[pid]):
            raise ValueError("duplicate mapping")
        if target == "Done" and any(int(a["status"]) != 2 for a in rows):
            target = "Review"
        if int(x["swimlane_id"]) != dest or int(x["column_id"]) != cols[target]:
            rpc(
                "moveTaskPosition",
                project_id=2,
                task_id=pid,
                column_id=cols[target],
                position=1,
                swimlane_id=dest,
            )
            y = rpc("getTask", task_id=pid)
            if (y["reference"], int(y["column_id"]), int(y["swimlane_id"])) != (
                x["reference"],
                cols[target],
                dest,
            ):
                raise ValueError("move " + key)
        if changed or not file.exists():
            pocket.save(file, registry)
    pocket.save(file, registry)
    for ref, x in archive.items():
        if int(x["project_id"]) != 2 or ref not in registry:
            raise ValueError("archive scope")
        rpc("closeTask", task_id=int(x["id"]))
        if int(rpc("getTask", task_id=int(x["id"]))["is_active"]):
            raise ValueError("archive " + ref)
    print(
        "Verified",
        len(parents),
        "features",
        sum(map(len, wanted.values())),
        "subtasks; archived",
        len(archive),
    )


if __name__ == "__main__":
    snapshot()
