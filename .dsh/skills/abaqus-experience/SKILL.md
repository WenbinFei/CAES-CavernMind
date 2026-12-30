---
name: abaqus-experience
description: Review accessible project conversations and local job records only on explicit 总结经验 instruction. Propose candidates and wait for individual approval. Routine execution records observations only.
---

# Review and approve engineering experience

## Trigger and evidence

Review only on explicit `总结经验` (summarize experience). Discussion of this phrase, a failure or completion is not an instruction. Never prompt automatically or treat review as approval for storage. Use only currently accessible conversations and authorized local evidence. Separate tasks and never claim to have reviewed inaccessible records.

```cmd
abq learn review-bundle --since-days 30 --job JOB_NAME
abq learn pending
```

Repeat `--job` to filter or use `--all` for older tasks. `.abq/experience/reviews/` holds execution summaries, not full chats or ODBs. Consult logs, INP changes and verification only as needed for cause analysis. Explain conflicting evidence. Success after failure alone does not establish causality.

## Report and candidates

Show the engineer the task, constraints, decisions, user corrections, errors, attempts, basis for fixes, transferable practices, exclusions and open issues. Give each candidate an ID, type, content, evidence, scope and proposed grade. Distinguish error fixes, modeling methods, workflows, parameter rules and postprocessing. Exclude credentials, licensing information, private data and irrelevant paths.

Use `annotate` for existing E/M candidates. Use `propose` to create K candidates for conversational experience without automatic records. Associate `--job` when relevant. IDs below are placeholders:

```cmd
abq learn propose --kind workflow_pattern --topic "Multistage dependency checks" --source-note "Evidence from this task review"
abq learn annotate K-ID --cause "Context and evidence" --fix "Method" --scope "Scope and limits" --evidence "Job and verification evidence"
```

Set `--match` only for E candidates with a distinctive literal error. Never run `approve` without explicit approval of that item. After approval use the designated reviewer ID. Use `reject` with reasons for explicit rejection.

```cmd
abq learn approve K-ID --reviewer "Reviewer ID" --evidence "Review evidence"
```

Use `--physical-check` only with independent physical evidence, eligible associated jobs and engineering confirmation. A successful solve alone does not qualify. Create a new candidate for changed conclusions and preserve original evidence.

## Later use

`abq learn search <keyword>` defaults to approved active knowledge. Recheck material, element, boundary, step and version. Only A/B error solutions with explicit matches can produce automatic hints. Grade C is not injected. Keep snapshots and active knowledge [separate](../../../knowledge/experiences/README.md). Do not cross-write between experiments. This updates external knowledge, not foundation model weights.
