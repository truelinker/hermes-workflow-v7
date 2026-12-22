# v7.0.0 · Supervised Autonomy

**Checkpoint: 22 December 2026 · PocketShell development workflow**

The supervisor reached `complete` with no active worker. The roadmap and native subtasks agreed. The final reviewed change was merged into protected main. This milestone records completion of the planned workflow demonstration, not an App Store release.

| Roadmap stage | Features marked Done | What the team built |
| --- | ---: | --- |
| M1 · Terminal | 13 / 13 | Host management, pinned SSH, interactive terminal and reconnect |
| M2 · Advanced terminal | 7 / 7 | Tabs, tmux recovery, history, appearance, app lock and SFTP |
| M3 · Operations | 6 / 6 | Agent health, metrics, logs, review dashboards and confirmed restart controls |
| M4 · Mobile management | 5 / 5 | Requests, decisions, notifications, evidence and a connected acceptance flow |

## What we checked

- **Board readback:** 31 feature cards marked Done. Native subtasks: 119 worker objectives and 32 PM checks marked complete. These are not 151 independent features or a count of model calls.
- **Integration:** the final PR was merged and its merge revision matched the protected branch tip. One older PR remained open. A finished roadmap does not mean an empty PR list.
- **Workflow tests:** 53 of 53 passed in the private regression suite at the checkpoint. These are separate from app tests.
- **Final simulator evidence:** one transport test passed against a controlled fixture, exercising request identity, cancellation, explicit rejection and replay denial. Six terminal smoke tests passed separately. Neither result bundle contained failures or skips.

## Three operational lessons

1. **Preserve rejections without blocking replacements.** A rejected tabs implementation kept its parent waiting after replacement PRs merged. Record which verified changes covered the rejection instead of accepting rejected code.
2. **Limit outstanding work, not historical work.** A lifetime queue limit halted dispatch even with an idle worker. Count unresolved assignments and retain the audit trail.
3. **Retry reads, not decisions.** A PR history download took longer than its 12-second timeout. We extended that read to 30 seconds and allowed one timeout retry. Two live board reconciliations then agreed. Merge and approval writes did not inherit that retry.

## What this does not prove

The live system needed human decisions and workflow repairs during the run. We did not measure unattended hours, cost savings or speed versus a human team. The final mobile flow ran on a simulator, not a physical device; real biometric use remains unverified. An older tracking dependency outside the feature roadmap was unresolved at final handoff. The aggregate results are reported from private systems, not independently reproducible from this repository.

**Next benchmark:** record elapsed time per feature, time waiting for review and human interventions per milestone. Compare runs on the same workload rather than treating more commits as faster delivery.
