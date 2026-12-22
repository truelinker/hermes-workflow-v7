# Hermes Workflow V7 · Supervised Autonomy

**What should an agent do when its code is merged but the feature still doesn't work?**

We built a development workflow around [Hermes Agent](https://github.com/NousResearch/hermes-agent) and used it to build an iOS SSH terminal. One local model implements a small change. A separate agent runs Apple-platform tests and reviews that exact revision. A third agent watches for work that looks busy but isn't finishing.

**4 milestones completed · 31/31 features · 119 worker subtasks · 32 PM checks**

[Milestone evidence](MILESTONE.md) · [Workflow source](v7/) · [Agent setup](AGENTS-V7.md) · [Tests](tests/)

## Run it locally

On macOS or Linux with Python 3.10+, Git 2.28+ and Make:

```sh
git clone https://github.com/truelinker/hermes-workflow-v7.git
cd hermes-workflow-v7
make build test run
git -C run log --oneline --graph --all
python3 -m json.tool run/.git/board.json
```

No Make? Run `PYTHONPATH=v7 python3 -B -m unittest discover -s tests` and `python3 -B v7/local.py`. No API keys or Python packages are needed. The runner creates a **new** local Git repository. For another run use `python3 v7/local.py --plan examples/plan.json --output run2`.

Watch the first assignment: the worker learns to lowercase `Ada`, but a held-out check includes whitespace. The PM rejects that revision, returns the failing example and tests the correction. Inspect `run/label.py`, the rejected branch, and `run/.git/events.jsonl`. Success ends with `Monitor complete 3` and three merges. Change the [plan](examples/plan.json) to try your own input/output pairs, ordered by milestone. Impossible examples stop the run instead of skipping ahead.

**What runs:** [local.py](v7/local.py) is a new single-process lab using the original sequencing, retry, approval and board policies. The offline worker searches combinations of up to three string methods. It does not impersonate an LLM or call a remote forge. The Git commits, tests and merges are real; the local approval records are not a security boundary. The figures above describe the separate iOS project, not the lab.

## Run with models

With three configured, isolated [Hermes Agent](https://hermes-agent.nousresearch.com/docs) profiles, replace the example names below. Alternatively use an installed Ollama model as the worker only:

```sh
python3 v7/local.py --hermes lab-pm lab-worker lab-monitor --output run-hermes
python3 v7/local.py --ollama YOUR_MODEL --output run-ollama
```

Hermes mode asks Worker for operations, PM for a verdict on the tested revision, and Monitor for a final report. Python enforces the gates. A veto stops integration. Use trusted plans and profiles with tools disabled, no secrets and no production access. Model prompts can leave your machine and incur charges. The full scheduled Monitor and network integrations are separate; see [deployment notes](AGENTS-V7.md).

This independent project includes sanitized V7 deployment source, not the private app, credentials, live state or an official Hermes distribution.

## One feature at a time

```mermaid
flowchart TD
    P[Mac PM: choose first unfinished feature] --> W[Linux worker: implement one objective]
    W --> R[PM: inspect diff and test exact revision]
    R -->|Correction needed| W
    R -->|Passed| G[Forgejo: independent approval and protected merge]
    G --> K{Feature requirements met?}
    K -->|No| P
    K -->|Yes| D[Kanboard: mark feature Done]
    D --> N[Advance in roadmap order or finish]
    M[Monitor: compare snapshots every 20 minutes] -. investigate delay .-> P
    M -. request diagnosis .-> W
    M -. unresolved decision .-> H[Human owner]
```

- **Hermes Kanban** owns execution. One active worker assignment prevents two agents from editing the same checkout. The worker changed from Qwen to Glimmer 1.5 without discarding task history.
- **Forgejo** owns integration. A worker saying “done” starts review. If the revision changes, the previous approval no longer counts.
- **Kanboard** shows delivery. Each milestone has a row; each feature has a card. Corrections belong under the original objective, not in the feature count.
- **Monitor** compares checkpoints, builds, worker activity and PRs. At the first check after an hour on one unfinished feature, even a stream of merges triggers a question: *what is still missing?* It reuses open inquiries instead of launching another PM.

## The failure that changed the design

The lock screen passed simulator tests. A separate check of the built app found it lacked the usage description required to offer Face ID enrollment. The worker could edit Swift but not project configuration. More simulator tests alone could not resolve that restriction.

The owner authorized one specific change. The workflow checked the original and resulting file contents, allowed only the intended insertion, and retained independent review. That is the boundary we mean by **supervised autonomy**: agents handle routine corrections; people decide when authority should expand.
