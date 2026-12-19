# Interview checklist source

`checklist.html` in the repo root is generated. Don't edit it by hand. Edit the files here, then rebuild it:

```sh
python3 scripts/build_checklist.py
```

The script validates every track first. If something is wrong, it lists each problem with its file and question, and writes nothing. Run `python3 scripts/build_checklist.py --check` to validate without building.

| Path | What it holds |
| --- | --- |
| `tracks/<id>.json` | One file per tab: its questions, cover text and theme |
| `covers/<id>.svg` | Optional artwork on the right of the cover |
| `themes.json` | Colour presets: `green`, `blue`, `purple`, `rose`, `amber` |
| `template/` | `page.html`, `style.css` and `app.js`, shared by every tab |

## Add a tab

1. Run `python3 scripts/build_checklist.py new rag RAG`, replacing `rag` with a short lowercase id and `RAG` with the tab label. This creates `tracks/rag.json` with one sample question and a theme no other tab uses.
2. Fill in the sections and questions.
3. Rebuild, then preview with `python3 -m http.server 8000 --bind 127.0.0.1` and open <http://localhost:8000/checklist.html>.

Tabs appear in `order`. A file whose name starts with `_`, such as `_draft.json`, is skipped, so you can keep a work in progress here without publishing it. The page title, tab bar, backup file and import messages all follow the track list automatically.

## Add a question to a tab

Add an entry to a section's `questions` and give it a new `id`. Ids only need to be unique within their tab, such as `q51`.

> [!IMPORTANT]
> Saved checkmarks, stars and notes are keyed by tab id and question id. Never change or reuse an existing id, even when you move or delete a question. A changed id loses that question's saved progress in every browser. The same goes for a tab's `id`.

## Track fields

| Field | Required | Notes |
| --- | --- | --- |
| `id` | yes | Lowercase letters and digits, matching the file name |
| `label` | yes | Tab text, such as `LLM` |
| `order` | no | Tab position, lowest first |
| `theme` | yes | A key from `themes.json` |
| `title`, `intro` | yes | Cover heading and one-line intro. `intro` can hold inline HTML |
| `eyebrow` | no | Small caps line above the title. Defaults to the label in capitals |
| `icon` | no | Inner SVG paths for the tab icon on a 24×24 grid. Defaults to a book |
| `cover` | no | Path under `checklist/`, such as `covers/rag.svg`. Give the root element `class="loop"`. Keep its ids unique on the page |
| `footer` | no | Tab-specific last line of the footer, inline HTML |
| `css` | no | Extra CSS applied only while this tab is open |
| `sections` | yes | List of `{title, subtitle?, note?, questions}` |

## Question fields

| Field | Required | Notes |
| --- | --- | --- |
| `id` | yes | Permanent key, such as `q51` |
| `q` | yes | Question, plain text |
| `terms` | no | English terms shown under the question |
| `core` | no | `true` puts it in the 核心 filter |
| `open` | no | `true` shows the answer expanded on first load |
| `answer` | yes | Short answer, inline HTML allowed |
| `example` | no | `{label, text}` for the highlighted line under the answer. `label` defaults to 举例 |
| `exercise` | no | `{prompt, solution}`. Any tab with at least one exercise gets the 手算 filter |
| `sources` | no | List of `{title, url}` |

Fields marked as allowing inline HTML are inserted as written. Write `&lt;` and `&amp;` when you mean a literal `<` or `&`. All other fields are escaped for you.

## Themes

A theme is a set of CSS variables. Copy an entry in `themes.json` under a new name and change the colours to make your own. `brand` colours the tab and buttons, `cover` is the header background, and `meta` sets the browser bar colour on phones.
