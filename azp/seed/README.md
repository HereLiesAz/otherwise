# Otherwise seed pack

Plain TSV in the formats the engine already reads. Authored by this project and released under the MIT License (see `LICENSE` in this package). No file here comes from a third-party dataset; the names of the system archetypes follow Senge, *The Fifth Discipline* (1990), and Meadows, *Thinking in Systems* (2008), and the rhetorical devices are classical terms. All definitions are original text.

| File | Format | Use |
| --- | --- | --- |
| `system-archetypes.rows.tsv` | `id<TAB>MECHANISM_BRIDGE<TAB><TAB>` | `ConceptRows.parse`, then `addNode` and `linkMechanism` |
| `system-archetypes.definitions.tsv` | `id<TAB>definition` | `PromptContext(definitions = ...)`, so a prompt carries the mechanism's meaning |
| `rhetorical-devices.tsv` | `id<TAB>name<TAB>definition` | an id is a valid `rhetoricalDevice` for `synthesisInstruction` and `PromptOptions` |

Archetype ids do not collide with the library's mechanism ids (`escalation_spiral`, not `escalation`; `tragedy_of_the_commons`, not `commons`). Lines starting with `#` are comments.
