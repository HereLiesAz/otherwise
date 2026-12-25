"""Concept row parser/validator (port of ConceptRows.kt)."""
from __future__ import annotations

from typing import List, Set, Tuple

from ._fmt import is_blank, kotlin_lines

#: Roles allowed in row files (RHETORICAL_DEVICE and CONCEPT exist only in code).
ROW_ROLES = frozenset({"DOMAIN_VEHICLE", "MECHANISM_BRIDGE", "PROBLEM_TENSION"})


def parse_concept_rows(text: str) -> List[str]:
    """Return the rows of ``text`` (``id<TAB>ROLE<TAB>domain<TAB>bridge1|bridge2``).

    Blank lines and ``#`` comments are skipped. Raises ValueError naming the line for a wrong field
    count, unknown role, duplicate id, or a bridge not declared as its own MECHANISM_BRIDGE row.
    """
    rows: List[str] = []
    ids: Set[str] = set()
    bridges: Set[str] = set()
    references: List[Tuple[int, str, str]] = []
    for index, line in enumerate(kotlin_lines(text)):
        if is_blank(line) or line.startswith("#"):
            continue
        fields = line.split("\t")
        where = f"line {index + 1}"
        if len(fields) != 4:
            raise ValueError(f"{where}: need 4 tab-separated fields id, ROLE, domain, bridges; got {len(fields)}")
        if is_blank(fields[0]):
            raise ValueError(f"{where}: blank id")
        if fields[1] not in ROW_ROLES:
            raise ValueError(f"{where} ({fields[0]}): role must be one of {', '.join(sorted(ROW_ROLES))}; got \"{fields[1]}\"")
        if fields[0] in ids:
            raise ValueError(f"{where}: duplicate id \"{fields[0]}\"")
        ids.add(fields[0])
        if fields[1] == "MECHANISM_BRIDGE":
            bridges.add(fields[0])
        for bridge in (b for b in fields[3].split("|") if b):
            if bridge == fields[0]:
                raise ValueError(f"{where} ({fields[0]}): bridge \"{bridge}\" references itself")
            references.append((index + 1, fields[0], bridge))
        rows.append(line)
    for line_number, ident, bridge in references:
        if bridge not in bridges:
            raise ValueError(f"line {line_number} ({ident}): bridge \"{bridge}\" has no MECHANISM_BRIDGE row")
    return rows
