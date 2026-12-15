# Historical startup prompt for the board-stack campaign

> **Retired on 15 December 2026.** Do not execute this prompt. The [restart guide](../../../../doc/src/content/docs/project/restart.mdx) supersedes the following instructions.

The original prompt designated Moya as the sole top-level manager of the existing `osc-stack-20261114` campaign in [Takazudo/zudo-osc-hole-field](https://github.com/Takazudo/zudo-osc-hole-field). Use Codex Cloud for implementation and the repository's existing GitHub Actions for admitted verification. Continue the accepted campaign through its dependencies and review gates. Creating this document did not launch a session, allocate resources or adopt the proposed stack.

## Read the durable record and acknowledge takeover

Start from [manager epic #362](https://github.com/Takazudo/zudo-osc-hole-field/issues/362) and the [complete continuation brief](moya-codex-resume-20261116.md). Read `AGENTS.md`, `CLAUDE.md`, `circuit/WORKFLOW.md`, `circuit/ORCHESTRATION.md`, `circuit/orchestration/current-plan.md`, this campaign's [plan](plan.md), [decisions](decisions.md), [design rulings](reviews/da-03.md), and `circuit/templates/orchestration-task.md`. Read current project next actions and `circuit/routing/osc-pcb-current-checkpoint.json` before selecting work.

The inspected engineering baseline is `85b2b489d6f47b34991e3d9b0d2e09991a458a97`, the merge of PR #361. Refresh current `main`, including the continuation-documentation merge and any newer work; do not reset to this historical SHA. Confirm actual branches, PRs, CI, live attempts and write ownership. Use full history where retained-study replay requires it.

Acknowledge takeover on [#363](https://github.com/Takazudo/zudo-osc-hole-field/issues/363) with your actual session identity, inspected revisions, dispatcher/integrator, observed capabilities, unresolved access and next operation. Update the campaign checkpoint. Do not mark takeover complete merely because its issue exists.

## Carry the accepted decisions forward

- Continue with 61 stock FFC links and their recorded hand-assembly/rework burden.
- Retain the Bourns PTV09A pots provisionally under DS-108 option A. Their manufacturer's operating maximum remains 50 °C; the paper excess remains a risk. Require approximately 10 mm feet or equivalent rear clearance, opposite-edge ventilation and first-article temperature evidence under #64. These choices do not prove thermal compliance.
- Preserve OSC2/OSC4 SUB controls: PUL, one octave below and two octaves below, clocked by `SAW_LOGIC` as already decided.
- Preserve DS-35's withdrawal of the separate connector coupon and Gate A-physical. Actual-board fit, continuity, temperature and other physical obligations remain open.
- Preserve all 438 fixed panel hardware centres and existing electrical/product constraints. Hard design and Gate A-paper belong to a confirmed Astra design session independent of the implementer.
- The owner confirms Fable automatic restart is stopped and abandons recovery of unpushed post-#361 work. Start a distinctly named fresh attempt. Do not ask again for an export, token reset or restart confirmation. Preserve retained evidence and old branches; ordinary admission still checks observable conflicting jobs.

The stack remains candidate evidence. Canonical drafts retain the cable partition and checkpoint K2226/JL184/JR192. Main's coupling report has five failing links, maximum 1.421. The reported later 0.978, eight-link fix and historical tests are not verified implementation on this baseline; DS-126 preserves predictions. The fresh attempt needs its own results and review.

## Establish actual execution capability

Confirm Codex Cloud launch controls, repository credentials, supported workers, model selection, notification/retention behavior and native tools before claiming or using them. Moya's name or an opaque model route does not prove Astra selection: record actual selection evidence and effort where exposed. If hard-design capability is missing, retain that decision as blocked while independent coordination continues. Never invent a launched session or substitute a private/local API that the host does not expose.

Verify Codex's access to private [circuit-dev-resources](https://github.com/Takazudo/circuit-dev-resources), branch `claude/project-thread-zao1qg`, pinned at `d7cdf9e4dde7906abeafe82c7aa4f66134eee2f9`. Its default `main` does not contain the same stack evidence. Read the retained inventory and verify required bytes/hashes; preserve the branch and do not republish vendor documents.

Measure the actual VM/pool and account headroom, other work, storage and CI reserve. At most three disjoint workers, one admitted heavy/native process per unprofiled VM and one integration PR are conservative ceilings, not allocated capacity. Shared-VM subagents/worktrees do not add CPU or RAM. No heavy/native job starts without complete inputs, authority, finite budgets and sufficient validation/finalization time in its task brief. No speculative routing fan-out is admitted. Use events or bounded scripts for waiting; allow at most one evidenced transient retry after the prior attempt stopped.

## Execute the first ready wave

After #363 admission, use the existing children; do not create duplicates:

| Issue | Deliverable and dependencies |
| --- | --- |
| [#364](https://github.com/Takazudo/zudo-osc-hole-field/issues/364) | Fresh coupling/reorder implementation. Review and freeze the ST-04 kernel first; implement the retained c6 clarification and DS-119–126 contract, recompute all affected links/current evidence, regenerate projections and obtain independent review. Preserve geometry and all 511 signals; require every actual ratio at or below 1.0 without a waiver. |
| [#365](https://github.com/Takazudo/zudo-osc-hole-field/issues/365) | Five-check evidence packet. Independent extraction can overlap #364; the final packet binds its reviewed output. Explicitly retain the 26 unplaced ICs, access gaps and assembly assumptions. |
| [#366](https://github.com/Takazudo/zudo-osc-hole-field/issues/366) | Refresh and deliver ST-07 trimmer/test-point proposals against cumulative candidate placements and current FFC/fixing geometry. Own separate paths; do not edit canonical boards. This is useful parallel work, not an additional paper-gate prerequisite. |
| [#367](https://github.com/Takazudo/zudo-osc-hole-field/issues/367) | Confirmed Astra decides Gate A-paper on the final five-check packet and exact integrated revision. Explicitly decide unresolved placement/access and routing holds, with a bounded next contract. |

Preserve the K-joint interface-routing hold until the ruling and source contract release it. A positive paper gate does not promote PCB bytes automatically. A negative gate or materially different product choice goes to the owner with alternatives; do not revert automatically. After a positive ruling, rewrite outdated ST-10–31 briefs for the accepted FFC design and continue bounded source/board work. Full implementation requirements are in the continuation brief.

## Verify, integrate and remain resumable

Use source/generator edits and the project's pre-edit regeneration requirement. Coordinate aggregate gates through the integrator. Run `pnpm circuit:check` before/after relevant edits and applicable focused checks, `pnpm check`, build/site checks and `regen-all.sh --check`. Native work uses `scripts/kicad/run.sh` and the pinned 10.0.6 oracle. Missing checks are `NOT RUN`, never passes. The inspected ordinary CI has eight checks, including three board DRC checks; re-read the current workflow and require current-head evidence.

Maintain issue milestones, exact commits, checks, findings and blockers. Complete eligible regular merges only after independent review, required approvals and current-head gates; verify main integration separately. Close only fully satisfied children after integration. Keep #315 as the wider instrument objective, #288 as historical coordination, #59 and its existing children as protection owners, and #55/#57/#64/#65 as physical obligations. Preserve #318's readiness hold, protected #278-era work and PRs #286/#287/#289/#290/#293. #349 is a separate current-board preview, not proposed-stack adoption.

Continue beyond the first PR. Reassess dependencies, scope, resources and ownership after every batch. Stop on completion, no ready compatible work, an exhausted finite budget or a concrete unresolved gate/access requirement, with a durable checkpoint naming revisions, issue/branch/PR/session mappings, live attempts, evidence hashes, retained resources and the next safe operation. Protect foreign/uncommitted work during cleanup. No purchase, quote, supplier contact, fabrication export/upload/order, energization, deployment, release or Cloudflare credential action is authorized by this campaign. All hardware remains an unvalidated draft.
