# Repository automation

<!-- central-workflow-outcomes:begin -->
## Workflow outcomes

Latest completed execution across refs. Append `&view=json` to a badge URL for the exact executor, run/attempt and links; `&view=run` opens the archive when available, otherwise native Actions.
Central outcomes and logs live on this repository's `workflow-outcomes` branch: `runs/<run-id>/<attempt>/` (primary) or `runs/1504479950/<run-id>/<attempt>/` (secondary). Local CI logs stay in native Actions.
After cloning a starter, verify the badge URL uses the new repository ID and confirm it in JSON when an outcome exists; sync refreshes inherited badge IDs. [Live progress and log delivery](https://github.com/HereLiesAz/workflows/blob/main/docs/WORKFLOW_OUTCOMES.md#live-progress-subscriptions) are relayed by the Worker without a reporting Actions run.
Central hand-off tracker runs do not count as execution. Reusable workflows are reported by their callers.
A grey unknown badge means no recorded outcome. No logs are stored in this README.

| Workflow | Execution | Outcome |
| --- | --- | --- |
| Build dist | Central | [![Latest outcome](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fbuild-dist.yml)](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fbuild-dist.yml&view=run) |
| Hand off to GitLab | Local | [![Latest outcome](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fgitlab-handoff.yml)](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fgitlab-handoff.yml&view=run) |
| Publish Kotlin | Central | [![Latest outcome](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fpublish-kotlin.yml)](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fpublish-kotlin.yml&view=run) |
| Publish npm | Central | [![Latest outcome](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fpublish-npm.yml)](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fpublish-npm.yml&view=run) |
| Publish PyPI | Central | [![Latest outcome](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fpublish-pypi.yml)](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fpublish-pypi.yml&view=run) |
| Save GitLab graphs | Local | [![Latest outcome](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fsave-graphs.yml)](https://workflows.hereliesaz.workers.dev/outcome/1484472913?workflow=.github%2Fworkflows%2Fsave-graphs.yml&view=run) |

<!-- central-workflow-outcomes:end -->
