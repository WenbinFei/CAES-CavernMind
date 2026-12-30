# Tracing knowledge to evidence

[Knowledge construction](knowledge_construction.md) describes how methods were derived. The [knowledge map](../knowledge/knowledge_map.md) connects engineering questions to methods, skills and cases. A topic name does not imply a reusable input exists.

For thermomechanical work, read [temperature transfer](../knowledge/methods/thermal_transfer.md) and [job dependencies](../knowledge/methods/multi_stage_dependencies.md). With permission, look up `thermal_cycle` using the [library guide](model_library.md) to identify questions. The summary contains no originals and cannot establish successful stress or temperature transfer.

**Levels of evidence.** A summary raises questions. Input definitions show intended settings. Execution logs show what completed. Field comparisons and independent checks support conclusions about particular quantities. Even with originals, verify geometry, job versions, transfer and the engineer's opinion separately. Profile reliability labels are independent of experience `trust`. See [warnings and validation](../knowledge/methods/validation_and_warnings.md).

Knowledge is not all injected into the prompt. The agent selects relevant methods. `abq library` searches profiles only after scope is specified. `abq cases` searches cases. `abq learn search` searches active experience. For snapshots see [isolation rules](../knowledge/experiences/README.md).
