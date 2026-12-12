"""Refresh citation counts and re-render the publications list in index.html.

publications.json is the source of truth and is edited by hand (titles, authors,
quartile labels, DOIs, first-author flag,
  one-line summary, code link). This script only:
  1. looks up each paper by its DOI on Semantic Scholar and updates "citations"
     (a count is never lowered, and papers that can't be found keep their count);
  2. renders the list into index.html between the PUBLICATIONS markers, so the
     papers are in the page itself and visible to search engines.

If the Semantic Scholar request fails, nothing is fetched and the existing
counts are kept, so a failed run can never empty the list.

Usage:
  python fetch_publications.py            # fetch counts, then render
  python fetch_publications.py --offline  # render only (after editing the JSON)
"""

import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
PUBS_FILE = ROOT / "publications.json"
INDEX_FILE = ROOT / "index.html"
MY_NAME = "R. Ahmed"
BATCH_URL = "https://api.semanticscholar.org/graph/v1/paper/batch"


def fetch_citation_counts(dois):
    """Return {doi: citationCount} for the DOIs Semantic Scholar knows, or None on failure."""
    try:
        res = requests.post(
            BATCH_URL,
            params={"fields": "citationCount"},
            json={"ids": [f"DOI:{d}" for d in dois]},
            headers={"User-Agent": "academic-portfolio-citation-updater/1.0"},
            timeout=30,
        )
    except requests.RequestException as exc:
        print(f"Request failed: {exc}")
        return None
    if res.status_code != 200:
        print(f"Semantic Scholar returned HTTP {res.status_code}; keeping existing counts.")
        return None
    counts = {}
    for doi, paper in zip(dois, res.json()):
        if paper and paper.get("citationCount") is not None:
            counts[doi] = paper["citationCount"]
    return counts


def badge_class(label):
    label = label.lower()
    if label == "q1":
        return "badge-q1"
    if "scopus" in label or "web of science" in label:
        return "badge-scopus"
    return "badge-index"


def bib_author(name):
    """"R. J. Sadib" -> "Sadib, R. J." (initials end with a dot, the rest is the surname)."""
    parts = name.split()
    initials = [p for p in parts if p.endswith(".")]
    surname = " ".join(p for p in parts if not p.endswith("."))
    return f"{surname}, {' '.join(initials)}" if initials else surname


def esc(text):
    return text.replace("&", r"\&")


def bibtex(pub):
    venue = pub.get("venue", "")
    is_conf = bool(re.search(r"Proceedings|Conference", venue, re.I))
    first = pub["authors"][0].split()[-1].lower()
    word = re.sub(r"[^a-z]", "", pub["title"].split()[0].lower()) or "paper"
    if word in {"a", "an", "the"}:
        word = re.sub(r"[^a-z]", "", pub["title"].split()[1].lower())
    fields = [
        ("title", "{" + esc(pub["title"]) + "}"),
        ("author", " and ".join(bib_author(a) for a in pub["authors"])),
        ("booktitle" if is_conf else "journal", esc(re.sub(r",\s*[\d(].*$", "", venue))),
        ("year", str(pub["year"])),
    ]
    if pub.get("doi"):
        fields.append(("doi", pub["doi"]))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
    return f"@{'inproceedings' if is_conf else 'article'}{{{first}{pub['year']}{word},\n{body}\n}}"


def render_pub(pub):
    authors = ", ".join(
        f"<strong>{html.escape(a)}</strong>" if a == MY_NAME else html.escape(a)
        for a in pub["authors"]
    )
    title = html.escape(pub["title"])
    links = []
    if pub.get("doi"):
        url = f"https://doi.org/{pub['doi']}"
        title = f'<a href="{url}" target="_blank" rel="noopener">{title}</a>'
        links.append(f'<a class="pub-link" href="{url}" target="_blank" rel="noopener">Paper</a>')
    if pub.get("code"):
        links.append(f'<a class="pub-link" href="{html.escape(pub["code"])}" target="_blank" rel="noopener">Code</a>')
    badges = []
    if pub.get("first_author"):
        badges.append('<span class="badge badge-first">First author</span>')
    if pub.get("quartile"):
        q = html.escape(pub["quartile"])
        label = f"{q} Journal" if re.fullmatch(r"Q[1-4]", q) else q
        badges.append(f'<span class="badge {badge_class(q)}">{label}</span>')
    badges.append(f'<span class="badge badge-cite">{pub["citations"]} citations</span>')
    summary = (
        f'                    <p class="pub-summary-line">{html.escape(pub["summary"])}</p>\n'
        if pub.get("summary") else ""
    )
    return (
        '                <article class="pub-card">\n'
        f'                    <h3 class="pub-title">{title}</h3>\n'
        + summary
        + f'                    <p class="pub-authors">{authors} ({pub["year"]})</p>\n'
        f'                    <p class="pub-venue">{html.escape(pub.get("venue", ""))}</p>\n'
        f'                    <div class="pub-badges">{"".join(badges)}</div>\n'
        '                    <div class="pub-actions">\n'
        f'                        {"".join(links)}\n'
        '                        <details class="pub-cite"><summary>Cite</summary>'
        f'<pre>{html.escape(bibtex(pub))}</pre>'
        '<button type="button" class="copy-bib">Copy BibTeX</button></details>\n'
        "                    </div>\n"
        "                </article>\n"
    )


def render_index(pubs, updated):
    total = sum(p["citations"] for p in pubs)
    pubs = sorted(pubs, key=lambda p: (-p["year"], -p["citations"]))
    block = (
        "<!-- PUBLICATIONS:START (generated by fetch_publications.py, do not edit by hand) -->\n"
        f'            <p class="pub-summary">{len(pubs)} publications · {total} citations '
        f"(counts as of {updated})</p>\n"
        '            <div id="publications-list">\n'
        + "".join(render_pub(p) for p in pubs)
        + "            </div>\n"
        "            <!-- PUBLICATIONS:END -->"
    )
    text = INDEX_FILE.read_text(encoding="utf-8")
    pattern = re.compile(r"<!-- PUBLICATIONS:START.*?<!-- PUBLICATIONS:END -->", re.S)
    if not pattern.search(text):
        sys.exit("PUBLICATIONS markers not found in index.html")
    text = pattern.sub(lambda _: block, text)
    text = re.sub(r'(<span data-total-citations>)\d+(</span>)', rf"\g<1>{total}\g<2>", text)
    INDEX_FILE.write_text(text, encoding="utf-8")
    return total


def main():
    pubs = json.loads(PUBS_FILE.read_text(encoding="utf-8"))
    if "--offline" not in sys.argv:
        dois = [p["doi"] for p in pubs if p.get("doi")]
        counts = fetch_citation_counts(dois)
        if counts:
            for p in pubs:
                new = counts.get(p.get("doi"))
                if new is not None and new > p["citations"]:
                    print(f"{p['citations']:>4} -> {new:>4}  {p['title'][:60]}")
                    p["citations"] = new
            PUBS_FILE.write_text(json.dumps(pubs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total = render_index(pubs, date.today().strftime("%b %Y"))
    print(f"Rendered {len(pubs)} publications ({total} citations) into index.html")


if __name__ == "__main__":
    main()
