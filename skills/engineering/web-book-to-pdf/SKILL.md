---
name: web-book-to-pdf
description: "Fetch a web-based book or documentation site from a starting URL, recursively explore its full content tree in exact reading order, and export the verbatim content into a local PDF book."
---

# Web Book to PDF

Fetch a web-based book or documentation site starting from an input URL, recursively discover every page in its content tree without altering order or text, verify completeness, and export the verbatim pages into a local PDF book.

## Output Layout (`web-book-export/<book-slug>/`)

Write generated artifacts to `./web-book-export/<book-slug>/` (or the user-specified output path):

```text
web-book-export/<book-slug>/
├── <book-slug>.pdf    # Final local PDF book in exact reading order
├── toc-tree.json      # Verified ordered tree & fetch audit (depth, title, url, status, content_length, image_count)
└── pages/             # Cached per-page HTML/PDF/asset artifacts for resumability & verification
```

## Export Workflow

1. **Scope, Framework & Tooling Detection**:
   - Parse the starting URL to lock the crawl scope (`origin` + base path prefix, e.g., `https://example.com/docs/v2/`).
   - Inspect the starting page to identify the documentation framework (mdBook, GitBook, Docusaurus, MkDocs, VitePress, Sphinx, Hugo, Read the Docs, or static HTML) and whether JavaScript rendering is required.
   - Check available local tools (`playwright`, `puppeteer`, headless Chrome/Chromium, `pypdf`/`pdf-lib`/`qpdf`, `pdfinfo`/`pdftotext`).
   - If a native complete print view exists (e.g., mdBook `print.html`), verify that it contains every node of the navigation tree before relying on it; otherwise crawl page by page.
   - **Done when**: Scope boundary, rendering strategy (HTTP vs. headless browser), and local PDF tooling are confirmed.
2. **Recursive Tree Exploration (Fixed-Point Discovery)**:
   - Starting from the input URL, expand all collapsible sidebar/navigation sections and recursively discover all in-scope pages via the navigation tree, `Next`/`Previous` pagination links, and in-scope child links until the frontier is exhausted (zero unvisited in-scope URLs).
   - Canonicalize URLs (resolve relative paths, strip `#fragment` identifiers, normalize trailing slashes) and exclude external domains, out-of-prefix paths, edit/source/search links, and binary downloads.
   - Preserve exact depth-first pre-order reading order with no duplicates or cycles, and write the full ordered tree to `toc-tree.json`.
   - **Done when**: Every reachable in-scope node is recorded in `toc-tree.json` in exact reading order and the unvisited frontier is empty.
3. **Verbatim Content & Asset Capture**:
   - Fetch every page in `toc-tree.json` in exact order. Wait for network idle, web fonts (`document.fonts.ready`), math/diagram renderers (MathJax, KaTeX, Mermaid), and eager-load lazy images (`loading="lazy"`).
   - Extract the main article/book content DOM verbatim—keep all headings, prose, lists, tables, code blocks, callouts, math, footnotes, and figures unchanged without editing, summarizing, or rewording. Strip only site chrome (top navbars, sidebars, footers, cookie banners, edit/copy UI buttons).
   - Inline or cache relative assets (images, SVGs, stylesheets) locally under `pages/` and rewrite internal cross-page links to internal PDF anchor IDs.
   - **Done when**: Every entry in `toc-tree.json` has a cached verbatim capture and resolved local/inlined assets.
4. **Pre-Export Completeness Gate**:
   - Audit `toc-tree.json` before assembling the PDF. Retry transient HTTP or timeout failures with bounded backoff.
   - Verify 100% of discovered in-scope pages are captured with non-empty content (no JS-skeleton or loading placeholders), verify images loaded (`naturalWidth > 0`), and cross-check page sequence against the sidebar tree and `Next`/`Prev` chain.
   - Do not export until all gaps are resolved or any remaining failed URLs are explicitly reported to the user.
   - **Done when**: All in-scope pages pass non-empty content, asset, and order checks.
5. **Render & Assemble Local PDF**:
   - Render `<output-dir>/<book-slug>.pdf` with a headless browser engine (Playwright, Puppeteer, or headless Chrome `--print-to-pdf` with `printBackground: true` so code blocks, callouts, and diagrams render faithfully).
   - Choose the assembly mode that fits the book:
     - **Stitched single HTML → single PDF** (default for small/medium books): concatenate verbatim page containers in exact `toc-tree.json` order with explicit page breaks between pages, clickable internal anchors, and clean `@page` margins and page numbers.
     - **Per-page PDFs → merged PDF with bookmarks** (for large books or conflicting per-page CSS): render each page in order, merge with `pypdf`/`pdf-lib`/`qpdf`, and write PDF outline bookmarks matching the `toc-tree.json` hierarchy.
   - **Done when**: `<output-dir>/<book-slug>.pdf` is written to disk.
6. **Post-Export Verification**:
   - Confirm `<book-slug>.pdf` exists, is non-empty, and parses cleanly (`pdfinfo`, `pypdf`, or `pdftotext`).
   - Verify that the first, middle, and final chapters from `toc-tree.json` appear verbatim and in exact order in the extracted PDF text, and spot-check rendered pages for blank pages, overlapping chrome, broken images, or clipped code blocks.
   - Report the output path, crawled vs. exported page counts, PDF page count, file size, and any failed URLs.
   - **Done when**: PDF structure, ordering, and text/visual checks pass and the final summary is reported.

## Verbatim Fidelity & Operational Rules

- **Strict Verbatim Content & Order**: Preserve the exact original order and content of every web document—never summarize, rewrite, paraphrase, translate, or omit book content.
- **Polite Crawling**: Use bounded concurrency or a small delay between requests, and apply exponential backoff on HTTP `429`/`5xx` responses.
- **Access Boundaries**: Stop and report to the user if the target site requires authentication, hits a paywall, or presents a CAPTCHA or anti-bot challenge—never attempt to bypass access controls or challenges.
