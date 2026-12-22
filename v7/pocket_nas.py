"""Preview by default. --apply mirrors enrolled work only. Never push main."""

import base64, fcntl, json, os, re, subprocess as sp, sys
from pathlib import Path
import services as s, pocket

HOME = Path.home()
ROOT = HOME / "projects/PocketShell"
NAME = "example/PocketShell"
URL = "ssh://git@services.example.invalid:2223/" + NAME + ".git"


def find(rows):
    ids = [int(x["id"]) for x in rows if x["name"] == "PocketShell"]
    if len(ids) != 1 or ids[0] <= 1:
        raise ValueError("Expected one separate PocketShell project")
    return ids[0]


def valid(x):
    return (
        x.get("full_name") == NAME
        and x.get("private") is True
        and x.get("permissions", {}).get("push") is True
        and x.get("default_branch") == "main"
    )


def lane(status, m):
    if m.get("superseded") or (
        status == "done" and re.fullmatch("[a-f0-9]{40}", m.get("accepted") or "")
    ):
        return "Done"
    return {
        "done": "Review",
        "review": "Review",
        "ready": "Backlog",
        "running": "In Progress",
    }.get(status, "Waiting")


def git(*args):
    env = dict(
        os.environ,
        GIT_SSH_COMMAND="ssh -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=~/.ssh/forgejo_hosts -i ~/.ssh/forgejo_pm",
    )
    return sp.check_output(
        ["git", "-C", ROOT, *args], env=env, text=True, timeout=60
    ).strip()


def rpc(method, **params):
    token = s.token("kanboard-pm/token")
    auth = "Basic " + base64.b64encode(("pm:" + token).encode()).decode()
    r = s.request(
        "10443/jsonrpc.php",
        auth,
        dict(jsonrpc="2.0", method=method, id=1, params=params),
    )
    if r.get("id") != 1 or "result" not in r:
        raise RuntimeError(method)
    return r["result"]


def replays():
    path = pocket.BASE / "pocket-replay.json"
    return json.loads(path.read_text()) if path.exists() else {}


def stage_for(status, m, main):
    sha = m.get("accepted")
    if sha:
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("bad SHA")
        sha = replays().get(sha, sha)
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("bad mapped SHA")
        try:
            git("merge-base", "--is-ancestor", sha, main)
        except sp.CalledProcessError as ex:
            if ex.returncode != 1:
                raise
            return "Review"
    return lane(status, m)


def covered(ref, tasks, stages):
    m = tasks[ref]
    refs = m.get("covered_by")
    key = pocket.feature(ref)
    return bool(
        key
        and m.get("replan")
        and not m.get("accepted")
        and not m.get("superseded")
        and refs
        and all(
            r != ref
            and pocket.feature(r) == key
            and tasks.get(r, {}).get("accepted")
            and not tasks[r].get("superseded")
            and stages.get(r) == "Done"
            for r in refs
        )
    )


def plan(main):
    state = json.loads(pocket.P.read_text())
    rows = {x["id"]: x for x in pocket.kb("list")}
    out = []
    for ref, m in state["tasks"].items():
        x = rows[m["id"]]
        if (
            x["title"] != ref
            or x["created_by"] != "pm-v7"
            or x["assignee"] != "qwen4-worker"
        ):
            raise ValueError("scope drift")
        title = ref + (" (superseded)" if m.get("superseded") else "")
        out.append(
            (
                "V7:" + x["id"],
                title,
                stage_for(x["status"], m, main),
                m.get("accepted", ""),
            )
        )
    stages = {k: x[2] for k, x in zip(state["tasks"], out)}
    return [
        (r, title, "Done" if covered(k, state["tasks"], stages) else stage, sha)
        for k, (r, title, stage, sha) in zip(state["tasks"], out)
    ]


def title_matches(old, new):
    return old == new or new == old + " (superseded)"


def run(apply):
    if not apply:
        return print("preview", plan("refs/remotes/forgejo/main"))
    me = rpc("getMe")
    pid = find(rpc("getMyProjects"))
    project = rpc("getProjectById", project_id=pid)
    if (
        me["username"] != "pm"
        or project["name"] != "PocketShell"
        or int(project["is_everybody_allowed"])
        or rpc("getProjectUserRole", project_id=pid, user_id=int(me["id"]))
        != "project-manager"
    ):
        raise ValueError("Kanboard identity/access")
    cols = {x["title"]: int(x["id"]) for x in rpc("getColumns", project_id=pid)}
    if set(cols) != {"Backlog", "Waiting", "In Progress", "Review", "Done"}:
        raise ValueError("column mapping")

    def repo():
        return s.request(
            "9443/api/v1/repos/" + NAME, "token " + s.token("v7-forgejo/pm")
        )

    if not valid(repo()):
        raise ValueError("Forgejo identity, privacy or write permission")
    if pid != 2:
        raise ValueError("project ID changed")
    branch = s.request(
        "9443/api/v1/repos/" + NAME + "/branches/main",
        "token " + s.token("v7-forgejo/pm"),
    )
    if not branch["protected"]:
        raise ValueError("protected branch required")
    if git("remote", "get-url", "forgejo") != URL:
        raise ValueError("remote mismatch")
    sha = branch["commit"]["id"]
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid branch")
    if git("rev-parse", "refs/remotes/forgejo/main") != sha:
        git("fetch", "forgejo", "main")
    if git("rev-parse", "refs/remotes/forgejo/main") != sha:
        raise ValueError("main changed; retry")
    tasks = plan(sha)
    print("verified private main", sha)

    def inventory():
        return [
            x
            for flag in (0, 1)
            for x in rpc("getAllTasks", project_id=pid, status_id=flag)
        ]

    items = inventory()
    import pocket_lanes

    pocket_lanes.apply(tasks, items, cols)


if __name__ == "__main__":
    with (pocket.BASE / "pocket.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        run(sys.argv[1:] == ["--apply"])
