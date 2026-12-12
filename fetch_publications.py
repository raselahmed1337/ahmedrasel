"""Refresh citation data and re-render the publications section in index.html.

publications.json is the source of truth and is edited by hand (titles, authors,
quartile labels, DOIs, first-author flag, one-line summary, code link). This
script never overwrites those fields. It:

  1. Fetches your Google Scholar profile through SerpAPI (needs the SERPAPI_KEY
     environment variable / GitHub secret). It updates each paper's citation
     count (matched by title) and saves your total citations, h-index, i10-index
     and citations per year to scholar_stats.json.
  2. If SerpAPI fails, keeps the last Google Scholar numbers (and the GitHub
     Action emails you). Only while SERPAPI_KEY isn't set yet does it use
     Semantic Scholar instead, matching papers by DOI.
  3. Lists Scholar papers that aren't in publications.json in pending_papers.json.
     The GitHub Action turns those into a pull request for you to review; they
     are never added to the live site on their own.
  4. Renders everything into index.html between the PUBLICATIONS markers.

A citation count is never lowered, and a failed fetch changes nothing.

Usage:
  python fetch_publications.py                # fetch, then render
  python fetch_publications.py --offline      # render only (after editing the JSON)
  python fetch_publications.py --add-pending  # add pending_papers.json to publications.json
"""

import html
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
PUBS_FILE = ROOT / "publications.json"
STATS_FILE = ROOT / "scholar_stats.json"
PENDING_FILE = ROOT / "pending_papers.json"
IGNORE_FILE = ROOT / "ignored_papers.json"
INDEX_FILE = ROOT / "index.html"
MY_NAME = "R. Ahmed"
SCHOLAR_ID = "1qLYFGYAAAAJ"
SCHOLAR_URL = f"https://scholar.google.com/citations?user={SCHOLAR_ID}"
SERPAPI_URL = "https://serpapi.com/search.json"
S2_BATCH_URL = "https://api.semanticscholar.org/graph/v1/paper/batch"


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def norm_title(title):
    """Lowercase letters and digits only, so small punctuation differences still match."""
    return re.sub(r"[^a-z0-9]", "", (title or "").lower())


# ---------------------------------------------------------------- fetching

def fetch_scholar(api_key):
    """Return {"articles": [...], "stats": {...}} from Google Scholar via SerpAPI, or None on failure."""
    articles, stats = [], None
    try:
        for start in range(0, 500, 100):
            res = requests.get(SERPAPI_URL, params={
                "engine": "google_scholar_author", "author_id": SCHOLAR_ID,
                "hl": "en", "num": 100, "start": start, "api_key": api_key,
            }, timeout=60)
            if res.status_code != 200:
                print(f"SerpAPI returned HTTP {res.status_code}")
                return None
            data = res.json()
            if data.get("error"):
                print(f"SerpAPI error: {data['error']}")
                return None
            if stats is None:
                stats = parse_scholar_stats(data.get("cited_by") or {})
            page = data.get("articles") or []
            articles += page
            if len(page) < 100:
                break
    except (requests.RequestException, ValueError) as exc:
        print(f"SerpAPI request failed: {exc}")
        return None
    if not articles or not stats:
        print("SerpAPI returned no articles or profile totals")
        return None
    return {"articles": articles, "stats": stats}


def parse_scholar_stats(cited_by):
    """Turn SerpAPI's cited_by block into {"citations", "h_index", "i10_index", "per_year"}."""
    out = {}
    for row in cited_by.get("table") or []:
        for key, val in row.items():
            if isinstance(val, dict) and "all" in val:
                out[key] = int(val["all"])
    if "citations" not in out:
        return None
    out["per_year"] = [
        {"year": int(g["year"]), "citations": int(g.get("citations", 0))}
        for g in cited_by.get("graph") or [] if g.get("year")
    ]
    return out


def fetch_semantic_scholar(dois):
    """Return {doi: citationCount} from Semantic Scholar, or None on failure."""
    try:
        res = requests.post(
            S2_BATCH_URL,
            params={"fields": "citationCount"},
            json={"ids": [f"DOI:{d}" for d in dois]},
            headers={"User-Agent": "academic-portfolio-citation-updater/1.0"},
            timeout=30,
        )
    except requests.RequestException as exc:
        print(f"Semantic Scholar request failed: {exc}")
        return None
    if res.status_code != 200:
        print(f"Semantic Scholar returned HTTP {res.status_code}")
        return None
    counts = {}
    for doi, paper in zip(dois, res.json()):
        if paper and paper.get("citationCount") is not None:
            counts[doi] = paper["citationCount"]
    return counts


def raise_count(pub, new):
    if new is not None and new > pub["citations"]:
        print(f"{pub['citations']:>4} -> {new:>4}  {pub['title'][:60]}")
        pub["citations"] = new


def scholar_author(name):
    """Scholar writes "RJ Sadib"; the site uses "R. J. Sadib"."""
    parts = name.strip().split()
    if len(parts) > 1 and re.fullmatch(r"[A-Z]{1,3}", parts[0]):
        return " ".join(f"{c}." for c in parts[0]) + " " + " ".join(parts[1:])
    return name.strip()


def pending_from_scholar(articles, pubs):
    known = {norm_title(p["title"]) for p in pubs}
    ignored = {norm_title(t) for t in load_json(IGNORE_FILE, [])}
    pending = []
    for a in articles:
        key = norm_title(a.get("title"))
        if not key or key in known or key in ignored:
            continue
        authors = [scholar_author(x) for x in (a.get("authors") or "").split(",") if x.strip() and x.strip() != "..."]
        pending.append({
            "title": a.get("title", ""),
            "year": int(a["year"]) if str(a.get("year", "")).isdigit() else date.today().year,
            "venue": a.get("publication", ""),
            "authors": authors,
            "citations": int((a.get("cited_by") or {}).get("value") or 0),
            "quartile": "",
            "doi": "",
            "first_author": bool(authors) and authors[0] == MY_NAME,
            "summary": "",
            "code": "",
            "scholar_link": a.get("link", ""),
        })
    return pending


def set_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


# ---------------------------------------------------------------- rendering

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
        f'                <article class="pub-card" data-year="{pub["year"]}" data-citations="{pub["citations"]}">\n'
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


def render_stats(pubs, stats_file):
    sch = stats_file.get("scholar") or {}
    total = max(sch.get("citations", 0), sum(p["citations"] for p in pubs))
    badges = [("Citations", total)]
    if "h_index" in sch:
        badges.append(("h-index", sch["h_index"]))
    if "i10_index" in sch:
        badges.append(("i10-index", sch["i10_index"]))
    badges.append(("Publications", len(pubs)))
    tiles = "".join(
        f'<div class="stat"><span class="stat-value">{v}</span><span class="stat-label">{k}</span></div>'
        for k, v in badges
    )
    updated = stats_file.get("updated") or date.today().isoformat()
    pretty = datetime.strptime(updated, "%Y-%m-%d").strftime("%-d %b %Y")
    source = (
        f' · Source: <a href="{SCHOLAR_URL}" target="_blank" rel="noopener">Google Scholar</a>'
        if sch else ""
    )
    return total, (
        f'            <div class="pub-stats">{tiles}</div>\n'
        f'            <p class="pub-updated">Last updated {pretty}{source}</p>\n'
        + render_chart(sch.get("per_year") or [])
    )


def render_chart(per_year):
    if not per_year:
        return ""
    per_year = sorted(per_year, key=lambda g: g["year"])[-8:]
    top = max(g["citations"] for g in per_year) or 1
    bar_w, gap, height = 32, 14, 130
    width = len(per_year) * (bar_w + gap)
    bars = []
    for i, g in enumerate(per_year):
        h = max(2, round(g["citations"] / top * (height - 42)))
        x = i * (bar_w + gap) + gap / 2
        y = height - 20 - h
        bars.append(
            f'<rect x="{x}" y="{y}" width="{bar_w}" height="{h}" rx="4"/>'
            f'<text class="v" x="{x + bar_w / 2}" y="{y - 4}">{g["citations"]}</text>'
            f'<text class="y" x="{x + bar_w / 2}" y="{height - 4}">{g["year"]}</text>'
        )
    label = "Citations per year: " + ", ".join(f'{g["year"]}: {g["citations"]}' for g in per_year)
    return (
        '            <figure class="cite-chart">\n'
        f'                <svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{label}">{"".join(bars)}</svg>\n'
        '                <figcaption>Citations per year (Google Scholar)</figcaption>\n'
        '            </figure>\n'
    )


def render_index(pubs, stats_file):
    total, stats_html = render_stats(pubs, stats_file)
    pubs = sorted(pubs, key=lambda p: (-p["year"], -p["citations"]))
    block = (
        "<!-- PUBLICATIONS:START (generated by fetch_publications.py, do not edit by hand) -->\n"
        + stats_html
        + '            <div class="pub-sort" role="group" aria-label="Sort publications">\n'
        '                <span>Sort by</span>\n'
        '                <button type="button" data-sort="year" aria-pressed="true">Newest</button>\n'
        '                <button type="button" data-sort="citations" aria-pressed="false">Most cited</button>\n'
        "            </div>\n"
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
    text = re.sub(r"(<span data-total-citations>)\d+(</span>)", rf"\g<1>{total}\g<2>", text)
    INDEX_FILE.write_text(text, encoding="utf-8")
    return total


# ---------------------------------------------------------------- main

def update(pubs, stats_file):
    """Fetch new numbers. Returns False only if every source failed."""
    key = os.environ.get("SERPAPI_KEY", "").strip()
    scholar = fetch_scholar(key) if key else None
    if key and scholar is None:
        set_output("serpapi_failed", "true")
    if not key:
        print("SERPAPI_KEY not set; using Semantic Scholar only.")

    if scholar:
        by_title = {norm_title(a.get("title")): a for a in scholar["articles"]}
        for p in pubs:
            art = by_title.get(norm_title(p["title"]))
            if art:
                raise_count(p, int((art.get("cited_by") or {}).get("value") or 0))
        pending = pending_from_scholar(scholar["articles"], pubs)
        save_json(PENDING_FILE, pending)
        set_output("new_papers", len(pending))
        if pending:
            print(f"{len(pending)} new paper(s) on Scholar: " + "; ".join(p["title"][:50] for p in pending))
        stats_file["scholar"] = scholar["stats"]
        stats_file["updated"] = date.today().isoformat()
        return True
    if key:
        # Scholar is the preferred source: keep the last Scholar numbers rather
        # than mixing in Semantic Scholar counts. The workflow emails an alert.
        print("Keeping the last Google Scholar numbers.")
        return False

    counts = fetch_semantic_scholar([p["doi"] for p in pubs if p.get("doi")])
    if counts is None:
        return False
    for p in pubs:
        raise_count(p, counts.get(p.get("doi")))
    if not stats_file.get("scholar"):
        stats_file["updated"] = date.today().isoformat()
    return True


def add_pending(pubs):
    pending = load_json(PENDING_FILE, [])
    known = {norm_title(p["title"]) for p in pubs}
    for p in pending:
        if norm_title(p["title"]) not in known:
            p.pop("scholar_link", None)
            pubs.append(p)
    print(f"Added {len(pending)} pending paper(s) to publications.json")


def main():
    pubs = load_json(PUBS_FILE, [])
    stats_file = load_json(STATS_FILE, {})
    ok = True
    if "--add-pending" in sys.argv:
        add_pending(pubs)
    elif "--offline" not in sys.argv:
        ok = update(pubs, stats_file)
    save_json(PUBS_FILE, pubs)
    if stats_file:
        save_json(STATS_FILE, stats_file)
    total = render_index(pubs, stats_file)
    print(f"Rendered {len(pubs)} publications ({total} citations) into index.html")
    if not ok:
        sys.exit("Citation update failed; the existing numbers were kept.")


if __name__ == "__main__":
    main()
