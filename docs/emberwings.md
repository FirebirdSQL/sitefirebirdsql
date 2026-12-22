# EmberWings conversion and publication

The English PDF is the editorial reference. [The converter](../tools/pdf_magazine.py)
uses PyMuPDF to infer headings, paragraphs, lists, tables and code from PDF text,
fonts and geometry. It renders illustrations and selected whole pages as images,
preserves clickable regions on page images and builds a contents menu with
fragment links. Hugo publishes the resulting HTML with the normal site layout.
Fix recurring extraction problems in the converter and regenerate the edition.

## Convert a public issue

Run from the repository root with [uv](https://docs.astral.sh/uv/). The script
requires Python 3.14 or newer and pins PyMuPDF 2.3. The reference environment
is Python 3.14.0 with PyMuPDF 2.3 and MuPDF 1.28.7. Use the script's uv
environment for regeneration. Check both versions before comparing exports
with `uv run --python 3.14 --with pymupdf==2.3 python -c "import pymupdf; print(pymupdf.version)"`.
For local preview, follow the [site setup](../README.md#run-the-site-locally)
with Hugo Extended and the external theme assets.

Use the final, cleared PDF named `EmberWings-YYYY-NN.pdf`, where NN is the
two-digit quarterly issue number (01–04). Preserve case. For example, issue
2026/2 uses these files.

| File | Ownership |
| --- | --- |
| `assets/file/emberwings/EmberWings-2026-02.pdf` | External PDF |
| `assets/img/emberwings/ew-thumb-2026-02.jpg` | External cover thumbnail |
| `site/content/extra/emberwings-2026-02.html` | Generated, tracked HTML |
| `site/static/file/emberwings/EmberWings-2026-02/` | Generated, tracked images |

The public HTML URL is `/file/emberwings/EmberWings-2026-02.html`. The
download link replaces its `.html` suffix with `.pdf`. Keep external assets
out of Git. Commit the generated HTML and its images together.

**The converter overwrites the HTML and removes every file in the selected
image directory before writing images.** Never point it at a shared directory.
Check for uncommitted and untracked work first. Compare an existing edition in
a fresh directory before adopting any changes.

```sh
pdf=assets/file/emberwings/EmberWings-2026-02.pdf
review=$(mktemp -d)
uv run tools/pdf_magazine.py --out "$review/issue.html" --img-dir "$review/images" "$pdf"
diff -u site/content/extra/emberwings-2026-02.html "$review/issue.html"
diff -qr site/static/file/emberwings/EmberWings-2026-02 "$review/images"
```

Once both default destinations are safe to replace, run
`uv run tools/pdf_magazine.py "$pdf"`. Multiple PDF arguments are supported.
Use one PDF per invocation with explicit output paths to avoid overwriting
one issue with another.

### Font compatibility

Some Beacon exports use Type 3 glyphs for article titles and italic credits.
The extractor must identify the font object of each span on the page. PyMuPDF
1.26.6 reports `Unnamed-T3` even in text traces. A page can mix several such
fonts, so their order cannot identify the correct title or byline. An unresolved
article resource stops conversion before the image directory is cleared.
Use the pinned environment and inspect the indicated page and descriptor.
Image-only covers need no font resolution.

`--diagnostics` lists recovered Type 3 font names by page and object number.
Compare italic credits visually because a descriptor can omit synthetic bold.
Courier and fixed-pitch DejaVu Sans Mono are used for code and terminal frames.
Check printed bullets next to isolated monospaced labels, which can become
standalone code blocks. Rebuilt PDFs can also group wrapped identifiers or
paragraphs differently. Compare the wording, whitespace and links.

### Overrides

- `--out` and `--img-dir` select local outputs. Create the HTML parent directory first.
- `--url` sets the public HTML path. Keep the `.html` suffix. `--img-url` sets
  the public image prefix and also determines the default image directory under
  `site/static`.
- `--title` and `--description` override the generated issue metadata.
- `--toc N` selects a one-based contents page. Automatic detection chooses the
  page with the most internal links if it has at least five.
- `--full auto` selects the cover, contents, last page and pages dominated by
  images or light text. A comma-separated list such as `--full 1,3,74` replaces
  the entire automatic selection. Use this for exceptional layouts after
  checking the PDF. Text rendered as an image loses native text selection.

### Check page endings

Use one PDF and fresh, separate output directories. With the variables above,
run the following command and open `$review/endings/report.md` alongside its
PNG crops and `findings.json`. Keep diagnostic files out of Git.

```sh
uv run tools/pdf_magazine.py --diagnostics "$review/endings" --out "$review/issue.html" --img-dir "$review/images" "$pdf"
```

Beacon can place justification padding or real text under the footer. Compare
the exact extraction with the crop, the next page and the editor's original.
A clipped descender can still have the correct character identity. Check mixed
prose and periods, guarded admissions, excluded text and possible repeated
phrases. The report checks text near the footer after table extraction. It
skips image-only pages, terminal images and ordinary centered page numbers.
Repetition detection looks for at least three matching words at a page break.
Diagnostics alone leave conversion unchanged.

### Apply an editor-approved correction

For exceptional issues commit `tools/emberwings/corrections/<PDF stem>.toml`
with the regenerated edition. Keep the original PDF filename. If that file
exists, every conversion, including diagnostics, requires the matching
`--corrections FILE`. Ordinary editions need no file. For example, add
`--corrections tools/emberwings/corrections/EmberWings-2026-02.toml` only if
that issue has registered corrections.

Copy the report header once and one entry per selected line. This example
uses illustrative values. Use the actual report's SHA-256, one-based page,
line fingerprint and exact extracted text, including invisible characters.

```toml
pdf_sha256 = "<64 hexadecimal digits>"

[[correction]]
page = 1
id = "<24 hexadecimal digits>"
expected = "Mapping the query plan ......"
action = "replace"
text = "Mapping the query plan"
```

Use `keep` to admit the extracted line or `drop` to exclude it. Omit `text`
for both. Use `replace` with one line of plain text, even for an excluded
line. Replacement retains the original span's formatting and link geometry.
Mixed-span replacements, code, superscript references and unsupported layouts
are rejected. Overrides run before paragraph and page joins. Check the logged
actions, regenerated diff and paragraph boundaries. Changes to PDF bytes or
extraction geometry can invalidate a target. Recheck the source with the editor
before updating a fingerprint or checksum.

### Internal links

For inline links and image overlays, the converter turns recognized page URLs
on `firebirdsql.org` and `www.firebirdsql.org` into root-relative paths with a
trailing slash. For example, `https://www.firebirdsql.org/donate` becomes
`/en/donate/`. Keep the same attributes in translations. Hugo selects the
translated page when available and otherwise keeps the English destination.

The route rules in `magazine_url()` need no site build or translation inventory.
They preserve query strings and fragments and leave existing root-relative
links, shared files and unrecognized routes alone. Check explicit language
choices in the rendered magazine. An absolute article URL can intentionally
select one language. Extend the recognized routes only after checking the
destination and adding a regression test.

## Shared presentation

Generated editions link to `/emberwings/magazine-v1.css` and load
`/emberwings/magazine-v1.js` with `defer`. Both files live in
[site/static/emberwings](../site/static/emberwings/). The stylesheet controls
layout and typography. JavaScript highlights the current section and opens
its navigation group. Ordinary fragment links work without JavaScript.
The HTML retains the Bitter and Lato font request and issue-specific styles.

The version identifies the HTML structure these files support. Compatible
fixes can update v1 in place. For incompatible markup, introduce a new version,
update the converter and retain old resources while published pages use them.

## Review a regeneration

PDFs encode visual placement. Line breaks, split identifiers, bullets, reading
order, captions and table boundaries can be ambiguous. Different PDF revisions
or PyMuPDF versions can also change text and image output. Record the input
checksum and tool versions when investigating differences.

1. Compare text with the PDF, especially column and page transitions, list
   continuations, meaningful hyphens, code indentation, tables and quotations.
   For converter changes run
   `uv run --python 3.14 --with pymupdf==2.3 tools/test_pdf_magazine.py`
   and regenerate affected historical issues in temporary storage.
2. Compare image names and bytes, dimensions, references, page overlays, heading
   IDs and menu destinations. Check existing inbound fragments as well as new
   ones. Review the Git diff for unexpected files.
3. Build and preview the site. Check the PDF download, shared resources,
   navigation with and without JavaScript, direct fragments and highlighting.
   Compare desktop and phone layouts, including widths around 860 px. Paired
   samples stack left first on narrow screens. Check both boxes and scroll
   each long code block or table to its end.

## Quarterly publication

Confirm dates, page counts, covers and release clearance with the editors.
Update the [English landing page](../site/content/pages/en-emberwings-magazine.html)
and [news](adding-content.md) together.

- **Previous issue.** After the three-month early-access period and clearance,
  publish the PDF and thumbnail as external assets and add the generated edition.
  Put it first in All issues, move the latest-free badge and open contents
  list to it, and copy actual article fragments from its menu.
- **New issue.** Announce supporter access for Firebird Associates and Partners,
  the expected public month and the newly free issue. Show only approved cover
  art and descriptive material publicly. Keep restricted PDFs, HTML and page
  images out of the public tree, including unlinked paths.
- **Following issue.** Update the second Coming next card with the approved
  preview and expected supporter and public availability.

The converter generates English originals. Translation contributors maintain
their own editions and synchronization metadata. English publication can
proceed independently. Preserve existing translations, including editions with
embedded styles and scripts. Check the multilingual build for broken links,
changed English fragments and shared image regressions.
