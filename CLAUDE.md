# Gina's Paper Notes blog (GinaHu817.github.io)

Static GitHub Pages site. Live at https://ginahu817.github.io

## Posting a new paper blog
When the user says "post my blog" / gives a new HTML file (usually in ~/Desktop/paper/):
1. Run: `python3 scripts/publish.py <path/to/post.html> --paper-url <arXiv or paper link>`
   - Always pass a short `--slug` (e.g. `bert`, `attention-is-all-you-need`); add `--date YYYY-MM-DD` if not today.
   - Use `--no-push` to preview first, then open `posts/<slug>.html` / `index.html` in a browser.
2. The script extracts the post from Claude artifact exports, wraps it in the site template,
   updates `posts.json` + `index.html`, commits, and pushes. Pages redeploys in ~1 min.
3. Report the live URL to the user.

## Interview checklist
- `checklist.html` is generated. Never edit it directly: edit `checklist/tracks/<id>.json` (content),
  `checklist/themes.json` (colours) or `checklist/template/` (shared page, CSS, JS), then run
  `python3 scripts/build_checklist.py`.
- New tab: `python3 scripts/build_checklist.py new <id> <label>`, then fill in the generated JSON.
- New question: append to a section with a new unique `id` (e.g. `q51`). Never renumber, reuse or
  change existing question or track ids — saved progress and notes in users' browsers are keyed by them.
- Keep the storage/backup prefix `agent-llm-checklist-v1` in `app.js` and the build script; changing it orphans saved notes.
- Field reference: `checklist/README.md`.

## LeetCode review
- `leetcode.html` is hand-edited (no build step). One topic = one tab in `.topics` + one `<div role="tabpanel">`
  containing a `.cnt`, a `<progress>` and a `.list` of checkboxes. Prefix ids with the topic (`tree-...`).
- Keep the storage key `leetcode-review-v1`; checkmarks are keyed by LeetCode number.
- Section notes are saved under `leetcode-review-v1:note:<data-note>`. Never rename an existing `data-note`; it orphans the saved note.
- Backup files are JSON (`app: leetcode-review`, `version: 1`). Keep old versions importable if the format changes.

## Notes
- Do not commit paper PDFs (copyright) — link to the paper instead.
- Post HTML is expected to use: `.tag`, `<h1>`, `.subtitle`, `.meta` (these feed the index card).
- To edit the home page layout, change `INDEX_TEMPLATE` in `scripts/publish.py` then run
  `python3 scripts/publish.py --rebuild`.
