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

A GitHub Action (`.github/workflows/update-publications.yml`) runs the script every Monday. It looks up each paper by DOI on Semantic Scholar and only raises citation counts. If the lookup fails, nothing changes.

## Run locally

```bash
python -m http.server 8000
```

Then open http://localhost:8000.

## Analytics

The page loads Vercel Web Analytics. Turn it on in the Vercel dashboard: Project > Analytics > Enable.
