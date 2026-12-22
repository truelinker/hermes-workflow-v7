"""Merge an independently reviewed head only. No approval API here."""

import json, subprocess, sys, fcntl, re
import pocket, pocket_nas as n

route = "9443/api/v1/repos/" + n.NAME


def eligible(pr, reviews, accepted, base):
    head = pr["head"]["sha"]
    if (
        pr["user"]["login"] != "qwen4-worker"
        or pr["state"] != "open"
        or pr["draft"]
        or not pr["mergeable"]
        or pr["base"]["ref"] != "main"
        or pr["base"]["sha"] != base
        or pr["head"]["repo"]["full_name"] != n.NAME
        or head not in accepted
    ):
        return False
    current = [
        r
        for r in reviews
        if not r.get("dismissed")
        and r["state"] in ("APPROVED", "REQUEST_CHANGES", "CHANGES_REQUESTED")
    ]
    return not any(r["state"] != "APPROVED" for r in current) and any(
        r["user"]["login"] == "pm" and r["commit_id"] == head for r in current
    )


def owner_ok(reviews, head):
    live = [r for r in reviews if not r.get("dismissed", True)]
    return not any(
        r["state"] in ("REQUEST_CHANGES", "CHANGES_REQUESTED") for r in live
    ) and any(
        r["user"]["login"] == "example"
        and r["state"] == "APPROVED"
        and r["commit_id"] == head
        for r in live
    )


def run(apply):
    auth = "token " + n.s.token("v7-forgejo/pm")

    def get(path):
        return n.s.request(route + path, auth)

    if (
        not n.valid(get(""))
        or n.s.request("9443/api/v1/user", auth)["login"] != "pm"
        or n.git("remote", "get-url", "forgejo") != n.URL
    ):
        raise ValueError("scope")
    branch = get("/branches/main")
    base = branch["commit"]["id"]
    if not branch["protected"]:
        raise ValueError("protection")
    accepted = {
        x["accepted"]
        for x in json.loads(pocket.P.read_text())["tasks"].values()
        if x.get("accepted") and not x.get("superseded")
    }
    replay = n.replays()
    accepted = {replay.get(x, x) for x in accepted}
    for row in sorted(
        get("/pulls?state=open&limit=50"), key=lambda x: int(x["number"])
    ):
        path = "/pulls/" + str(int(row["number"]))
        pr = get(path)
        head = pr["head"]["sha"]
        reviews = get(path + "/reviews")
        num = int(row["number"])
        if (
            not re.fullmatch("[0-9a-f]{40}", head)
            or pr["state"] != "open"
            or pr["draft"]
            or not pr["mergeable"]
            or pr["base"]["ref"] != "main"
            or pr["base"]["sha"] != base
            or pr["head"]["repo"]["full_name"] != n.NAME
        ):
            continue
        if pr["user"]["login"] == "pm":
            if not owner_ok(reviews, head):
                continue
        elif not eligible(pr, reviews, accepted, base):
            continue
        if num in (2, 3, 4) and not get("/pulls/" + str(num - 1))["merged"]:
            continue
        n.git("fetch", "forgejo", "main", "refs/heads/" + pr["head"]["ref"])
        if n.git("rev-parse", "forgejo/main") != base:
            raise ValueError("main moved")
        fork = n.git("merge-base", base, head)
        if n.git("rev-parse", fork + "^{tree}") != n.git("rev-parse", base + "^{tree}"):
            continue
        if n.git("rev-list", "--merges", fork + ".." + head):
            continue
        if pr["user"]["login"] == "qwen4-worker" and set(
            n.git("log", "--format=%an", fork + ".." + head).splitlines()
        ) != {"qwen4-worker"}:
            continue
        n.git("diff", "--check", fork, head)
        if not apply:
            print(row["number"], "eligible")
            continue
        payload = dict(
            Do="merge",
            head_commit_id=head,
            force_merge=False,
            delete_branch_after_merge=False,
            merge_when_checks_succeed=False,
        )
        subprocess.run(
            [
                "/usr/bin/curl",
                "-q",
                "-fsS",
                "--max-time",
                "20",
                "--header",
                "@-",
                "https://services.example.invalid:" + route + path + "/merge",
                "-H",
                "Content-Type: application/json",
                "--data-binary",
                json.dumps(payload),
            ],
            input=("Authorization: " + auth + "\n").encode(),
            check=True,
            stdout=subprocess.DEVNULL,
        )
        after = get(path)
        tip = get("/branches/main")["commit"]["id"]
        n.git("fetch", "forgejo", "main")
        if (
            not after["merged"]
            or after["head"]["sha"] != head
            or n.stage_for("done", {"accepted": head}, tip) != "Done"
        ):
            raise ValueError("verify merge")
        print("merged", row["number"], head)
        return


if __name__ == "__main__":
    with (pocket.BASE / "pocket.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        run(sys.argv[1:] == ["--apply"])
