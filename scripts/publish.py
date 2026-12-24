#!/usr/bin/env python3
"""Publish a paper-notes blog post to GinaHu817.github.io.

Usage:
    python3 scripts/publish.py PATH/TO/post.html [--slug SLUG] [--date YYYY-MM-DD]
                                                 [--paper-url URL] [--no-push]

What it does:
  1. Pulls the post content out of the HTML (works with Claude artifact exports,
     which wrap the post in a big <div id="vis-container"> with app CSS).
  2. Wraps it in the site template -> posts/<slug>.html
  3. Records it in posts.json and rebuilds index.html
  4. git commit + push (GitHub Pages redeploys automatically)

Re-publishing the same slug replaces the old version.
"""
import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "posts"
INDEX_JSON = ROOT / "posts.json"
SITE_TITLE = "Gina's Paper Notes"
SITE_TAGLINE = "Notes and reflections on the papers I read."


def text_of(fragment):
    """Strip tags and collapse whitespace."""
    t = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def find_class(src, cls):
    m = re.search(rf'<div class="{cls}">(.*?)</div>', src, re.S)
    return text_of(m.group(1)) if m else ""


def extract_content(src):
    """Return the inner post HTML (its own <style> blocks + markup)."""
    m = re.search(r'<div id="vis-container">(.*)</div>\s*</body>', src, re.S)
    if m:  # Claude artifact export
        inner = m.group(1)
    else:
        m = re.search(r"<body[^>]*>(.*)</body>", src, re.S)
        inner = m.group(1) if m else src
    # drop stray <meta> tags that sit inside the body
    inner = re.sub(r"<meta[^>]*>", "", inner)
    return inner.strip()


def slugify(s):
    s = re.sub(r"[^\w\s-]", "", s.lower())
    return re.sub(r"[\s_-]+", "-", s).strip("-")[:60]


POST_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {site}</title>
<meta name="description" content="{description}">
<style>
  .site-nav {{ max-width: 680px; margin: 0 auto 28px; font-family: system-ui, sans-serif; font-size: 13px; }}
  .site-nav a {{ color: #4361ee; text-decoration: none; }}
  .site-nav a:hover {{ text-decoration: underline; }}
  .paper-link {{ max-width: 680px; margin: 0 auto 0; font-family: system-ui, sans-serif; font-size: 13px; }}
</style>
</head>
<body>
<nav class="site-nav"><a href="../index.html">&larr; All paper notes</a></nav>
{content}
{paper_link}
</body>
</html>
"""

INDEX_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{site}</title>
<meta name="description" content="{tagline} Practice 100 interview questions about AI agents and language models, and review LeetCode problems by topic.">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  :root {{ --bar-height: 60px; --blue: #3452cc; --ink: #1c2431; }}
  body {{ background: #fafaf8; font-family: Georgia, serif; color: #1a1a1a; }}
  [hidden] {{ display: none !important; }}
  a:focus-visible, [tabindex]:focus-visible {{
    outline: 3px solid #d69638; outline-offset: 3px; border-radius: 5px;
  }}
  .site-bar {{
    position: sticky; top: 0; z-index: 2; height: var(--bar-height);
    background: #fff; border-bottom: 1px solid #e4e7eb;
    font: 550 14px/1.3 system-ui, sans-serif; color: var(--ink);
  }}
  .bar-content {{
    height: 100%; width: min(1160px, calc(100% - 80px)); margin: auto;
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .site-bar a {{ color: inherit; text-decoration: none; white-space: nowrap; }}
  .sections {{ display: flex; align-items: center; gap: 5px; }}
  .sections a {{ padding: 10px 16px; color: #505a68; border-radius: 9px; }}
  .sections a:hover {{ background: #f2f4f7; color: var(--ink); }}
  .sections a[aria-selected="true"] {{ background: var(--ink); color: #fff; }}
  .profile {{ display: flex; align-items: center; gap: 5px; font-size: 13px; }}
  .profile .mark {{ display: none; }}
  .profile:hover {{ color: var(--blue); }}
  .wrap {{ max-width: 728px; margin: 0 auto; padding: 52px 24px 64px; }}
  .intro {{ margin-bottom: 10px; padding-bottom: 24px; border-bottom: 1px solid #dededb; }}
  h1 {{ font-size: clamp(31px, 4vw, 39px); margin-bottom: 10px; color: #111; letter-spacing: -.7px; }}
  .tagline {{ font-size: 17px; line-height: 1.5; color: #555; font-style: italic; }}
  .post {{ display: block; text-decoration: none; color: inherit; padding: 24px 0; border-bottom: 1px solid #e5e5e2; scroll-margin-top: var(--bar-height); }}
  .post:hover h2, .post:focus-visible h2 {{ color: var(--blue); }}
  .tag {{ font-family: system-ui, sans-serif; font-size: 11px; font-weight: 700; letter-spacing: 1.5px;
          text-transform: uppercase; color: var(--blue); margin-bottom: 8px; }}
  h2 {{ font-size: 22px; line-height: 1.3; margin-bottom: 8px; color: #111; transition: color .15s; }}
  .sub {{ font-size: 16px; color: #555; line-height: 1.55; margin-bottom: 9px; }}
  .meta {{ font-family: system-ui, sans-serif; font-size: 12px; color: #6b7078; }}
  .empty {{ color: #666; font-style: italic; }}
  #checklist-panel, #leetcode-panel {{ height: calc(100vh - var(--bar-height)); height: calc(100dvh - var(--bar-height)); }}
  #checklist-panel iframe, #leetcode-panel iframe {{ width: 100%; height: 100%; display: block; border: 0; background: #f6f7f3; }}
  @media (max-width: 1100px) {{ .bar-content {{ width: calc(100% - 48px); }} }}
  @media (max-width: 860px) {{ .bar-content {{ width: calc(100% - 40px); max-width: 760px; }} }}
  @media (max-width: 640px) {{
    :root {{ --bar-height: 52px; }}
    .bar-content {{ width: calc(100% - 28px); }}
    .sections {{ gap: 2px; font-size: 13px; }}
    .sections a {{ padding: 9px 11px; }}
    .profile {{ font-size: 12px; gap: 3px; }}
    .wrap {{ padding: 34px 20px 40px; }}
    .intro {{ margin-bottom: 4px; padding-bottom: 20px; }}
    .post {{ padding: 21px 0; }}
    h2 {{ font-size: 21px; }}
  }}
  @media (max-width: 480px) {{
    .bar-content {{ width: calc(100% - 20px); gap: 4px; }}
    .sections {{ gap: 0; min-width: 0; overflow-x: auto; scrollbar-width: none; }}
    .sections a {{ font-size: 12px; padding-inline: 7px; }}
    .profile span, .profile .arrow {{ display: none; }}
    .profile .mark {{ display: block; }}
  }}
  @media print {{ .site-bar {{ display: none; }} .wrap {{ padding: 0; }} .post {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<header class="site-bar">
  <div class="bar-content">
    <div class="sections" role="tablist" aria-label="Site sections">
      <a id="papers-tab" role="tab" href="./" aria-selected="true" aria-controls="papers-panel">Paper Notes</a>
      <a id="checklist-tab" role="tab" href="checklist.html" aria-selected="false" aria-controls="checklist-panel">Interview Checklist</a>
      <a id="leetcode-tab" role="tab" href="leetcode.html" aria-selected="false" aria-controls="leetcode-panel">LeetCode Review</a>
    </div>
    <a class="profile" href="https://github.com/GinaHu817" aria-label="GitHub"><span>GitHub</span>
      <svg class="mark" aria-hidden="true" width="20" height="20" viewBox="0 0 16 16" fill="currentColor"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>
      <svg class="arrow" aria-hidden="true" width="15" height="15" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 15 15 5M6 5h9v9"/></svg>
    </a>
  </div>
</header>
<main>
  <section class="wrap" role="tabpanel" id="papers-panel" aria-labelledby="papers-tab">
    <header class="intro">
      <h1>{site}</h1>
      <p class="tagline">{tagline}</p>
    </header>
{items}
  </section>
  <section id="checklist-panel" role="tabpanel" aria-labelledby="checklist-tab" hidden>
    <iframe title="Interview checklists in Chinese" lang="zh-CN"></iframe>
  </section>
  <section id="leetcode-panel" role="tabpanel" aria-labelledby="leetcode-tab" hidden>
    <iframe title="LeetCode review in Chinese" lang="zh-CN"></iframe>
  </section>
</main>
<script>
  // Use plain links until JavaScript runs. Framed sections keep their own scroll and input state.
  const tabs = Array.from(document.querySelectorAll('.sections [role="tab"]'));
  const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
  const frames = panels.map(panel => panel.querySelector('iframe'));
  const frameURLs = tabs.map(tab => tab.href);
  const hashes = ['#papers', '#checklist', '#leetcode'];
  const titles = [document.title, "Interview Checklist · Gina's Notes", "LeetCode Review · Gina's Notes"];
  let paperScroll = 0;
  let active = -1;

  function showSection() {{
    const next = Math.max(0, hashes.indexOf(location.hash));
    if (next === active) return;
    const previous = active;
    if (previous === 0) paperScroll = window.scrollY;
    active = next;
    if (frames[next] && !frames[next].hasAttribute('src')) frames[next].src = frameURLs[next];
    tabs.forEach((tab, index) => {{
      tab.tabIndex = index === next ? 0 : -1;
      tab.setAttribute('aria-selected', String(index === next));
      panels[index].hidden = index !== next;
    }});
    document.title = titles[next];
    if (previous !== -1) window.scrollTo(0, next === 0 ? paperScroll : 0);
  }}

  tabs.forEach((tab, index) => {{ tab.href = hashes[index]; }});
  tabs.forEach((tab, index) => {{
    tab.addEventListener('keydown', event => {{
      if (event.altKey || event.metaKey || event.ctrlKey) return;
      const keys = ['ArrowLeft', 'ArrowRight', 'Home', 'End', ' '];
      if (!keys.includes(event.key)) return;
      event.preventDefault();
      let target = index;
      if (event.key === 'Home') target = 0;
      if (event.key === 'End') target = tabs.length - 1;
      if (event.key === 'ArrowLeft') target = (index + tabs.length - 1) % tabs.length;
      if (event.key === 'ArrowRight') target = (index + 1) % tabs.length;
      tabs[target].focus({{ preventScroll: true }});
      tabs[target].click();
    }});
  }});
  window.addEventListener('hashchange', showSection);
  window.addEventListener('pageshow', showSection);
  showSection();
</script>
</body>
</html>
"""

ITEM_TEMPLATE = """    <a class="post" href="posts/{slug}.html">
      <div class="tag">{tag}</div>
      <h2>{title}</h2>
      <p class="sub">{subtitle}</p>
      <div class="meta">{date_display}</div>
    </a>"""


def build_index(posts):
    posts = sorted(posts, key=lambda p: p["date"], reverse=True)
    items = "\n".join(
        ITEM_TEMPLATE.format(**{k: html.escape(str(v)) for k, v in p.items()})
        for p in posts
    ) or '    <p class="empty">No posts yet.</p>'
    (ROOT / "index.html").write_text(
        INDEX_TEMPLATE.format(site=SITE_TITLE, tagline=SITE_TAGLINE, items=items)
    )


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="?", help="post HTML file (omit with --rebuild)")
    ap.add_argument("--slug", help="URL name, default: from the title")
    ap.add_argument("--date", help="YYYY-MM-DD, default: today")
    ap.add_argument("--paper-url", help="link to the original paper (e.g. arXiv)")
    ap.add_argument("--no-push", action="store_true", help="build + commit locally only")
    ap.add_argument("--rebuild", action="store_true", help="just rebuild index.html from posts.json")
    a = ap.parse_args()

    posts = json.loads(INDEX_JSON.read_text()) if INDEX_JSON.exists() else []

    if a.rebuild:
        build_index(posts)
        print("Rebuilt index.html")
        return
    if not a.html:
        ap.error("html file is required")

    src = Path(a.html).expanduser().read_text(encoding="utf-8")
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", src, re.S)
    title = text_of(h1.group(1)) if h1 else Path(a.html).stem.replace("_", " ").title()
    subtitle = find_class(src, "subtitle")
    tag = find_class(src, "tag") or "Paper Notes"
    meta = find_class(src, "meta")
    date = a.date or dt.date.today().isoformat()
    slug = a.slug or slugify(title)

    paper_link = (
        f'<p class="paper-link">Original paper: <a href="{html.escape(a.paper_url)}">{html.escape(a.paper_url)}</a></p>'
        if a.paper_url else ""
    )
    POSTS_DIR.mkdir(exist_ok=True)
    (POSTS_DIR / f"{slug}.html").write_text(POST_TEMPLATE.format(
        title=html.escape(title), site=SITE_TITLE,
        description=html.escape(subtitle or title),
        content=extract_content(src), paper_link=paper_link,
    ))

    entry = {
        "slug": slug, "title": title, "subtitle": subtitle, "tag": tag, "date": date,
        "date_display": meta or dt.date.fromisoformat(date).strftime("%B %Y"),
    }
    posts = [p for p in posts if p["slug"] != slug] + [entry]
    INDEX_JSON.write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n")
    build_index(posts)
    print(f"Built posts/{slug}.html  ({title})")

    git("add", "-A")
    if subprocess.run(["git", "-C", str(ROOT), "diff", "--cached", "--quiet"]).returncode == 0:
        print("Nothing changed; skipping commit.")
        return
    git("commit", "-m", f"Post: {title}")
    if not a.no_push:
        git("push")
        print(f"Live in ~1 min at https://ginahu817.github.io/posts/{slug}.html")


if __name__ == "__main__":
    sys.exit(main())
