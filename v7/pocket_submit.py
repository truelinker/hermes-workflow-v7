"""Publish checked worker commits via the Linux worker identity, never via PM."""

import pocket, pocket_nas as n, json, re, subprocess, sys
from pathlib import Path

ROUTE = "9443/api/v1/repos/" + n.NAME


def api(path, payload=None):
    return n.s.request(ROUTE + path, "token " + n.s.token("v7-forgejo/pm"), payload)


def validate(base, head):
    if not all(re.fullmatch("[a-f0-9]{40}", x) for x in (base, head)) or base == head:
        raise ValueError("SHA")
    if (
        not n.valid(api(""))
        or not api("/branches/main")["protected"]
        or n.git("remote", "get-url", "forgejo") != n.URL
    ):
        raise ValueError("repository")
    n.git("merge-base", "--is-ancestor", base, head)
    if n.git("rev-list", "--merges", base + ".." + head):
        raise ValueError("merge commit")
    n.git("diff", "--check", base, head)


def face_config(ref, raw):
    # No private configuration exceptions are exported.
    return False


def check_config(base, head, ref):
    if (
        n.git("rev-parse", head + "^") != base
        or n.git("rev-list", "--count", base + ".." + head) != "1"
        or not face_config(
            ref,
            n.git(
                "diff-tree", "--no-commit-id", "--raw", "--no-abbrev", "-r", base, head
            ),
        )
    ):
        raise ValueError("only isolated PS-206 Face ID purpose change allowed")


def submit(base, head, branch, title, body, worker=True, ref=""):
    validate(base, head)
    if not re.fullmatch("v7-[a-z0-9-]+", branch):
        raise ValueError("branch")
    actor = "qwen4-worker" if worker else "pm"
    if set(n.git("log", "--format=%an", base + ".." + head).splitlines()) != (
        {actor} if worker else {"pmserver"}
    ):
        raise ValueError("mixed authors")
    if worker:
        for name in n.git(
            "log", "--format=", "--name-only", base + ".." + head
        ).splitlines():
            if name == "project.yml":
                check_config(base, head, ref)
                continue
            if name and not re.fullmatch(
                r"(?:(?:App|Tests|UITests)/[A-Za-z0-9_]+\.swift|Tools/fixture\.py)",
                name,
            ):
                raise ValueError("review scope: " + name)

    def verify(pr):
        if (
            pr["user"]["login"] != actor
            or pr["head"]["sha"] != head
            or pr["base"]["ref"] != "main"
            or pr["state"] != "open"
        ):
            raise ValueError("PR mismatch")
        print(pr["number"], actor, head, pr["html_url"])
        return pr["number"]

    for pr in api("/pulls?state=all&limit=50"):
        if pr["head"]["ref"] == branch or pr["head"]["sha"] == head:
            return verify(pr)
    data = dict(base="main", head=branch, title=title, body=body)
    if worker:
        code = (
            Path(n.s.__file__).read_text().split("if __name__")[0]
            + r"""
import os
repo,route,url,head,branch,data=json.loads(sys.argv[1]);auth='token '+token('v7-forgejo/qwen4-worker')
if request('9443/api/v1/user',auth)['login']!='qwen4-worker' or not request(route,auth)['permissions']['push']:raise ValueError('worker access')
os.environ['GIT_SSH_COMMAND']='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes -o UserKnownHostsFile=~/.ssh/forgejo_hosts -i ~/.ssh/forgejo_qwen4_worker'
def git(*args):return subprocess.check_output(['git','-C',repo,*args],text=True).strip()
ref='refs/heads/'+branch
if git('remote','get-url','forgejo')!=url or git('rev-parse',head+'^{commit}')!=head:raise ValueError('worker mismatch')
if not git('ls-remote','forgejo',ref):git('push','forgejo',head+':'+ref)
if git('ls-remote','forgejo',ref).split()[0]!=head:raise ValueError('branch drift')
print(request(route+'/pulls',auth,data)['number'])
"""
        )
        number = int(
            pocket.remote(
                [
                    "python3",
                    "-c",
                    code,
                    json.dumps([pocket.ROOT, ROUTE, n.URL, head, branch, data]),
                ]
            )
        )
    else:
        ref = "refs/heads/" + branch
        if not n.git("ls-remote", "forgejo", ref):
            n.git("push", "forgejo", head + ":" + ref)
        if n.git("ls-remote", "forgejo", ref).split()[0] != head:
            raise ValueError("branch drift")
        number = api("/pulls", data)["number"]
    return verify(api("/pulls/" + str(number)))


def require_pr(ref, sha):
    replay = n.replays()
    head = replay.get(sha, sha)
    for pr in api("/pulls?state=all&limit=50"):
        if (
            pr["head"]["sha"] == head
            and pr["user"]["login"] == "qwen4-worker"
            and pr["base"]["ref"] == "main"
            and pr["head"]["repo"]["full_name"] == n.NAME
            and (pr["state"] == "open" or pr["merged"])
        ):
            return pr["number"]
    if sha in replay:
        raise RuntimeError("integration: reconcile replay PR")
    base = api("/branches/main")["commit"]["id"]
    if n.git("rev-parse", "forgejo/main") != base:
        raise RuntimeError("integration: refresh protected main")
    if not re.fullmatch("PS-[0-9]{3}[a-z0-9.-]*", ref) or not re.fullmatch(
        "[a-f0-9]{40}", sha
    ):
        raise ValueError("scope")
    if pocket.remote(["git", "-C", pocket.ROOT, "rev-parse", "HEAD"]).strip() != sha:
        raise RuntimeError(
            "integration: review exact Linux head; no cherry-picked substitute"
        )
    title = n.git("show", "-s", "--format=%s", sha)
    if ref not in title:
        raise RuntimeError("integration: verify task identity")
    return submit(
        base,
        sha,
        "v7-" + ref.lower().replace(".", "-") + "-" + sha[:12],
        title[:150],
        ref
        + " worker submission at "
        + sha
        + ". Requires independent PM verification and approval of this exact head.",
        ref=ref,
    )
