# Lessons

- The engine has no image-generator-specific prompts and no app-specific catalog; those belong to Infinite Prompts. It does carry the `IMAGE_PREMISE` mode (mechanism meanings only), added at Az's request 2026-12-05 after the original three-mode export scope.
- Names are plain "otherwise": `@hereliesaz/otherwise`, `com.hereliesaz:otherwise`, PyPI `otherwise-engine` (import `otherwise`). No "creativity" suffix. No Maven Central.
- This repository is the source of the engine; Infinite Prompts consumes it later, only under a separate Az-approved plan.
- Infinite Prompts has no pure-JS graph engine in its history. "The original JS" is the PWA's selection and feedback layer over compiled Kotlin.
- Data licenses are kept intact, SWOW and IdiomKB included, at Az's decision (docs/DATASETS.md).
- Crawls on GitLab are never cancelled for newer commits or pipelines (`workflow:auto_cancel: none`). When a job fails, find the root cause, fix it through a GitHub PR, and rerun the job. Do not leave a failed crawl for a person to restart.
