"""The headings of a Markdown file and the anchors GitHub gives them, shared by
`check-doc-links.py`, which checks the links to them, and `rules.py`, which writes some.
"""

from __future__ import annotations

import re

# A fence may open on a list item's or a quote's own line.
FENCE = re.compile(r" *(?:(?:[-*+>]|\d+[.)]) +)*(```+(?!.*`)|~~~+)(.*)")
HEADING = re.compile(r"#{1,6} (.*)$")


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: a link's text alone, lower case, punctuation
    dropped, spaces to hyphens."""
    text = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", heading)
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text.strip().lower()))


def outline(text: str) -> list[tuple[int, str]]:
    """Each heading's line, from 0, and its anchor. One in a code fence is no heading."""
    out, fence = [], ""
    for i, line in enumerate(text.split("\n")):
        if m := FENCE.match(line):
            if not fence:
                fence = m[1]
            elif m[1].startswith(fence) and not m[2].strip():
                fence = ""
        elif not fence and (m := HEADING.match(line)):
            out.append((i, slug(m[1])))
    return out
