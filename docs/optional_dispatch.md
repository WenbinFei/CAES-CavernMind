# Optional manual allocation across models

`extensions/multi-model-dispatch/` is outside `.dsh/skills/`. One primary agent handles the default workflow. The 19 core skills do not depend on this extension. It is for separate trials, not an experimental configuration, performance result or proven optimal allocation policy. Skip this page if the directory is absent. Core modeling and parameter studies are unaffected.

## Trial in an independent copy

1. Confirm DSH supports the required tools. Check the sample aliases in `models.yaml` against local providers, model identifiers and reasoning settings. Examples do not establish service availability. Set mappings only in an authorized copy. Never put credentials in skills or shared directories.
2. In a fresh working copy, copy the entire `extensions/multi-model-dispatch/` directory to `.dsh/skills/multi-model-dispatch/`. If the destination exists, stop and inspect it rather than overwriting it. Reopen the workspace and check discovery. Copying alone does not establish loading or permission to invoke models.
3. First follow `使用指南.md` in the extension to preview assignments without sending project data. For actual use the engineer specifies tasks, models and information allowed for sharing. Never transmit unauthorized profiles, inputs or results to external services.
4. The primary agent reviews advice and remains responsible for tool calls. The engineer still confirms key assumptions and approves each production input. External advice cannot replace physical judgment. Stop new delegations when disabled. Switch to a clean, unextended copy to restore the original layout.

[Core skills](skills.md) · [Workflow](workflow.md)
