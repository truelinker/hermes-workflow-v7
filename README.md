# Hermes Workflow V7 · Supervised Autonomy

**What should an agent do when its code is merged but the feature still doesn't work?**

We built a development workflow around [Hermes Agent](https://github.com/NousResearch/hermes-agent) and used it to build an iOS SSH terminal. One local model implements a small change. A separate agent runs Apple-platform tests and reviews that exact revision. A third agent watches for work that looks busy but isn't finishing.

**4 milestones completed · 31/31 features · 119 worker subtasks · 32 PM checks**

[Read the evidence](MILESTONE.md) · [Run the example](#try-the-handoff) · [Release notes](https://github.com/truelinker/hermes-workflow-v7/releases/tag/v7.0.0)

This is an independent case study, not an official Hermes Agent release. The public edition contains the design, a decision example and measured results. The application, deployment scripts, credentials and operational history remain private.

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

## Try the handoff

Paste this illustrative Python 3 example into a terminal. It has no dependencies and makes no network calls. The booleans stand in for evidence that the deployed system checks against external services.

```sh
python3 - <<'PY'
def next_step(*, tested, approved, merged, accepted, minutes):
    if not tested:
        action = 'verify revision'
    elif not approved:
        action = 'independent review'
    elif not merged:
        action = 'merge approved revision'
    elif not accepted:
        action = 'resolve remaining requirement'
    else:
        return 'advance'
    return action + ('; ask PM for diagnosis' if minutes >= 60 else '')

state = dict(tested=True, approved=True, merged=True, accepted=False, minutes=65)
assert next_step(**state) == 'resolve remaining requirement; ask PM for diagnosis'
print(next_step(**state))
state['accepted'] = True
assert next_step(**state) == 'advance'
print(next_step(**state))
PY
```

The hour threshold requests a diagnosis. It never waives a test, approves a PR or skips a feature.
