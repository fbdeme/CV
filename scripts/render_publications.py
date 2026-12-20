#!/usr/bin/env python3
"""
Render publications HTML from JSON-LD ontology.

Reads data/publications.jsonld → generates the Publications section
and replaces it between markers in index.html.
"""

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent.parent
JSONLD_FILE = ROOT / "data" / "publications.jsonld"
HTML_FILE = ROOT / "index.html"

SELECTED_START = "<!-- SELECTED:START -->"
SELECTED_END = "<!-- SELECTED:END -->"
MARKER_START = "<!-- PUBLICATIONS:START -->"
MARKER_END = "<!-- PUBLICATIONS:END -->"


def load_ontology():
    with open(JSONLD_FILE, encoding="utf-8") as f:
        return json.load(f)


def resolve_agents(agent_ids, agents_map, self_id="agent:mingyu-jeon"):
    """Render author list with self bolded."""
    parts = []
    for aid in agent_ids:
        agent = agents_map.get(aid, {})
        name = escape(agent.get("name", aid))
        if aid == self_id:
            parts.append(f"<strong>{name}</strong>")
        else:
            parts.append(name)
    return ", ".join(parts)


TIER_ORDER = {"conference": 0, "journal": 1, "journal-domestic": 1, "workshop": 2, "preprint": 3}
ARCHIVE_LABELS = {"arxiv": "arXiv", "openreview": "paper", "engrxiv": "paper", "paper": "paper",
                  "doi": "DOI", "abstract": "abstract"}


def _maps(ontology):
    agents = {a["@id"]: a for a in ontology.get("agents", [])}
    venues = {v["@id"]: v for v in ontology.get("venues", [])}
    return agents, venues


def _manifestations(work, venues):
    """Sorted by venue tier, then year desc; first = primary."""
    def key(m):
        tier = venues.get(m.get("presentedAt", ""), {}).get("tier", "preprint")
        return (TIER_ORDER.get(tier, 9), -m.get("year", 0))
    return sorted(work.get("manifestations", []), key=key)


def _code_url(work):
    code = work.get("code")
    return (code.get("url", "") if isinstance(code, dict) else code) or ""


def _venue_line(m, venues, links=""):
    v = venues.get(m.get("presentedAt", ""), {})
    name = v.get("displayName") or v.get("name") or m.get("presentedAt", "")
    note = f" {escape(m['note'])}." if m.get("note") else ""
    return f"<em>{escape(name)}</em>, {escape(str(m.get('year', '')))}.{note}" + (f" {links}" if links else "")


def _link(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def _detail(work, agents, venues, ms):
    """Shared authors / venue / finding / related lines for one work."""
    p = ms[0]
    links = [_link(a["url"], f"[{ARCHIVE_LABELS.get(a['type'], a['type'])}]") for a in p.get("archives", [])]
    if _code_url(work):
        links.append(_link(_code_url(work), "[code]"))
    out = [f'<p class="authors">{resolve_agents(p.get("authors") or work.get("contributors", []), agents)}</p>',
           f'<p class="venue">{_venue_line(p, venues, " ".join(links))}</p>']
    if work.get("finding"):
        out.append(f'<p class="finding">{escape(work["finding"])}</p>')
    for m in ms[1:]:
        arch = m.get("archives", [])
        title = _link(arch[0]["url"], m.get("title", "")) if arch else escape(m.get("title", ""))
        out.append(f'<p class="related">Related: {title}. {_venue_line(m, venues)}</p>')
    return out


def _title_html(m, work, fallback_code=False):
    arch = m.get("archives", [])
    url = arch[0]["url"] if arch else (_code_url(work) if fallback_code else "")
    return _link(url, m.get("title", "")) if url else escape(m.get("title", ""))


def render_selected(ontology):
    agents, venues = _maps(ontology)
    works = sorted((w for w in ontology.get("works", []) if isinstance(w.get("selected"), int)),
                   key=lambda w: w["selected"])
    blocks = []
    for w in works:
        ms = _manifestations(w, venues)
        if not ms:
            continue
        alt = escape(w.get("thumbnailAlt") or w.get("label", ""))
        body = [f'<h3>{_title_html(ms[0], w, True)}</h3>'] + _detail(w, agents, venues, ms)
        inner = "\n".join("    " + x for x in body)
        blocks.append(f'<article class="paper">\n  <img src="{escape(w.get("thumbnail", ""))}" alt="{alt}" loading="lazy">\n'
                      f'  <div>\n{inner}\n  </div>\n</article>')
    return "\n".join(blocks)


def render_others(ontology):
    agents, venues = _maps(ontology)
    by_year = {}
    for w in ontology.get("works", []):
        ms = _manifestations(w, venues)
        if ms and not isinstance(w.get("selected"), int):
            title = _title_html(ms[0], w)
            if ms[0].get("originalTitle"):
                title += f' <span lang="ko">{escape(ms[0]["originalTitle"])}</span>'
            body = [f'<p class="title">{title}</p>'] + _detail(w, agents, venues, ms)
            by_year.setdefault(ms[0].get("year", 0), []).append(
                '<li class="entry">\n' + "\n".join("  " + x for x in body) + "\n</li>")
    return "\n".join(f'<h3 class="year">{y}</h3>\n<ul class="entries">\n' + "\n".join(by_year[y]) + "\n</ul>"
                      for y in sorted(by_year, reverse=True))


def update_html(selected_html, others_html):
    """Replace the text between both marker pairs; write nothing if any marker is missing."""
    content = HTML_FILE.read_text(encoding="utf-8")
    for start, end, html in ((SELECTED_START, SELECTED_END, selected_html), (MARKER_START, MARKER_END, others_html)):
        i, j = content.find(start), content.find(end)
        if i == -1 or j == -1 or j < i:
            print(f"ERROR: markers {start} / {end} not found in {HTML_FILE}")
            return False
        content = content[: i + len(start)] + "\n" + html + "\n    " + content[j:]
    HTML_FILE.write_text(content, encoding="utf-8")
    return True


def main():
    print("Loading ontology...")
    ontology = load_ontology()

    works = ontology.get("works", [])
    total_manifestations = sum(len(w.get("manifestations", [])) for w in works)
    print(f"  {len(works)} works, {total_manifestations} manifestations")

    print("Rendering HTML...")
    selected, others = render_selected(ontology), render_others(ontology)

    print("Updating index.html...")
    if update_html(selected, others):
        print("Done!")
    else:
        print("Failed to update HTML.")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
