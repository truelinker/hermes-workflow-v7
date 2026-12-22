# From a local run to the distributed team

The local runner needs no services. The files below are the project-specific deployment code, not a one-command installer for a private network. The original application, model weights, host provisioning, scheduler records and live task database are not included. Do not point a first run at production.

## Agent contracts

Use these instructions for separate profiles. Hermes supplies scheduling and execution; do not run a second scheduler against the same queue.

**PM (Mac, five-minute recovery check).** Read the inquiry inbox, progress checkpoint and first unfinished feature. Specify one bounded objective, paths and acceptance checks. Delegate implementation and repairs, never write application code yourself. Review the diff and independently test the exact worker commit. Reuse matching evidence, never an incomplete build. Run one focused build at a time. If relevant, use one available device or a simulator; label simulator-only evidence. Approve and merge passing work through protected main. Confirm the merge and all required checks before advancing. Continue immediately when possible. Replan oversized failures into smaller units; preserve rejected history.

**Worker (Linux, dispatched on demand).** Implement the assigned objective and tests on an isolated branch. Stay within allowed files. Return the task reference, full revision, checks and any blocker. Never approve your own change or push main. Respond to an inquiry with evidence, corrective action or the specific permission needed. The historical `qwen4-worker` login is an identity, not a model requirement.

**Monitor (every 20 minutes).** Compare snapshots, queue, builds, commits, PRs and feature age. If progress stalls, ask the responsible agent for a diagnosis. Check an hour-old feature even if commits continue. Escalate unanswered inquiries on the next cycle. Report PM, Worker and Blocking separately. Never dispatch a competing PM or merge code. The default profile only relays reports.

## Deployment map

1. Install [Hermes](https://hermes-agent.nousresearch.com/docs) and configure profiles and model providers. Use a dedicated execution board and separate PM and worker checkouts. In [flow.py](v7/flow.py) set the SSH alias after verifying host keys. In [pocket.py](v7/pocket.py) adapt Linux paths, board and profile. Keep the last SSH list element as a placeholder. Use Python without `-O` because the adapters use assertions.
2. Configure a private Forgejo repository with protected main, no direct pushes, independent approval and stale approval dismissal. Set the `forgejo` remote in both clones. Adapt the project name, origin, ports, SSH identities, known hosts and paths in [services](v7/services.py), [NAS](v7/pocket_nas.py), [submission](v7/pocket_submit.py) and [merge](v7/pocket_merge.py). Supply owner-only files under `~/.config/`: `v7-forgejo/pm` and `kanboard-pm/token` on Mac, `v7-forgejo/qwen4-worker` on Linux. Keep SSH keys separate. Configuration edits are denied by default; no private exceptions ship.
3. Create a separate Kanboard project with Backlog, Waiting, In Progress, Review and Done. Map project, user and swimlane IDs to your instance throughout the adapters. Review [roadmap](v7/roadmap.py) and [lane rules](v7/pocket_lanes.py); use one `Roadmap:` card per feature and native subtasks. Replace PocketShell-specific references, paths and checks for other projects. The sample roadmap starts in Backlog, not at the published milestone.
4. From `v7/` check `python3 pocket.py status`, preview `python3 pocket_nas.py` and `python3 pocket_merge.py` on disposable infrastructure first. Inspect proposed targets. `--apply` enables external writes; `roadmap.py` also writes when run directly. Only enable scheduled writes after a sandbox PR, independent tests and board readback succeed. Keep runtime JSON and locks private and back them up separately.
5. Bind the PM job to `python3 pocket.py tick` and the Monitor job to `python3 watchdesk.py check`. Replace job ID placeholders and output paths in [watchdesk](v7/watchdesk.py). Read `python3 watchdesk.py inbox`; respond using `python3 watchdesk.py reply ID working "diagnosis and next action"` (or `fixed` / `help`). Use `python3 watchdesk.py relay` for forwarding to a configured destination. Test a stalled assignment and an unanswered inquiry before enabling unattended operation.

## Trace a correction without external services

Run `make run`, then `git -C run diff work/label-1 work/label-2`. Compare the approved SHA in the event log with `git -C run log --graph --all --oneline`. Run `PYTHONPATH=v7:tests python3 -m unittest test_watchdesk test_sequence test_pm_merge` to exercise independent monitor and gate logic without waiting for a scheduler.
