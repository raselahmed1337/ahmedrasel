# Rasel Ahmed — Academic Portfolio

Source for my academic portfolio site: **https://raselahmed1337.vercel.app**

It's a static site (HTML, CSS and plain JavaScript, no build step), deployed on Vercel.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The page. The publications list inside it is generated (see below). |
| `style.css` | Styles, including light and dark themes. |
| `script.js` | Background animation, dark mode toggle, mobile menu. |
| `publications.json` | Publication data, edited by hand. |
| `og-image.png` | Link preview image. Regenerate with `python tools/make_og_image.py profile.jpeg og-image.png` after changing the photo. |
| `fetch_publications.py` | Updates citation counts and renders the publications into `index.html`. |

## Updating publications

1. Edit `publications.json`. Each paper has `title`, `year`, `venue`, `authors`, `citations`, `quartile` (for example `Q1` or `Scopus`), `doi` (without `https://doi.org/`), `first_author`, a one-line plain-English `summary`, and an optional `code` link (GitHub repo). The Cite (BibTeX) entry is generated from these fields.
2. Render the list into the page:

   ```bash
   pip install requests
   python fetch_publications.py --offline   # render only
   python fetch_publications.py             # also refresh citation counts
   ```

### Automatic citation updates (Google Scholar)

A GitHub Action (`.github/workflows/update-publications.yml`) runs every Monday, or on demand from the Actions tab. It:

- reads your Google Scholar profile through [SerpAPI](https://serpapi.com) and updates each paper's citation count, plus your total citations, h-index, i10-index and citations per year (saved in `scholar_stats.json`);
- never lowers a count or touches hand-edited fields;
- opens a pull request when Scholar lists a paper that isn't on the site yet, so you can add its quartile, DOI and summary first (to skip a paper for good, add its title to `ignored_papers.json`);
- keeps the last numbers and fails the run if the fetch fails, so GitHub emails you.

**Setup (once):**
1. Sign up at serpapi.com (the free plan has 100 searches a month; this uses about 4–5).
2. Copy your API key from the SerpAPI dashboard.
3. In this repo on GitHub: Settings > Secrets and variables > Actions > New repository secret. Name: `SERPAPI_KEY`, value: your key.
4. Settings > Actions > General > Workflow permissions: tick "Allow GitHub Actions to create and approve pull requests" (needed for new-paper PRs).
5. Actions tab > Update Publications > Run workflow, to fill in the numbers straight away.

Until `SERPAPI_KEY` is set, the job uses Semantic Scholar (by DOI) instead.

## Run locally

```bash
python -m http.server 8000
```

Then open http://localhost:8000.

## Analytics

The page loads Vercel Web Analytics. Turn it on in the Vercel dashboard: Project > Analytics > Enable.
