#!/usr/bin/env python3
"""Build checklist.html from the files in checklist/.

    python3 scripts/build_checklist.py               # rebuild checklist.html
    python3 scripts/build_checklist.py --check       # validate only, write nothing
    python3 scripts/build_checklist.py new rag RAG   # start checklist/tracks/rag.json

Layout:
    checklist/tracks/<id>.json   one file per tab (questions, cover text, theme name)
    checklist/covers/<id>.svg    optional artwork on the right of the cover
    checklist/themes.json        colour presets that a track picks with "theme"
    checklist/template/          page.html, style.css and app.js shared by every tab

Files in checklist/tracks/ whose names start with "_" are skipped, so you can keep drafts there.
Question ids are the keys for saved progress and notes. Never renumber or reuse them.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'checklist'
OUT = ROOT / 'checklist.html'
FORMAT = 'agent-llm-checklist-v1'  # backup format and storage prefix; changing it orphans saved notes

DEFAULT_ICON = '<path d="M12 6C9 3.5 6 3.2 2.5 4v15C6 18.2 9 18.5 12 21c3-2.5 6-2.8 9.5-2V4C18 3.2 15 3.5 12 6Zm0 0v15"/>'
FOOTER_LEAD = ('笔记自动保存在当前浏览器。移动文件或换设备前，请先点“备份全部”。<br>'
               '要接着用旧笔记，请从原清单导出 HTML 备份，再点顶部的“导入备份”。<br>')


class BuildError(Exception):
    pass


def esc(text):
    """Escape plain text for an element body or a double-quoted attribute."""
    return html.escape(str(text), quote=True).replace('&#x27;', "'")


def ico(name, cls='ico'):
    return f'<svg class="{cls}" aria-hidden="true" viewBox="0 0 24 24"><use href="#i-{name}"/></svg>'


# --------------------------------------------------------------------------- loading + checks

def load_tracks():
    tracks = []
    for path in sorted((SRC / 'tracks').glob('*.json')):
        if path.name.startswith('_'):
            continue
        try:
            track = json.loads(path.read_text(encoding='utf-8'))
        except json.JSONDecodeError as err:
            raise BuildError(f'{path.relative_to(ROOT)}: invalid JSON at line {err.lineno}: {err.msg}')
        track['_path'] = path.relative_to(ROOT)
        tracks.append(track)
    tracks.sort(key=lambda t: (t.get('order', 99), t.get('id', '')))
    return tracks


def validate(tracks, themes):
    problems = []
    seen_tracks = set()
    if not tracks:
        problems.append('checklist/tracks/ has no track files')
    for t in tracks:
        where = str(t['_path'])
        tid = t.get('id')
        if not isinstance(tid, str) or not re.fullmatch(r'[a-z][a-z0-9]{0,19}', tid):
            problems.append(f'{where}: "id" must be lowercase letters/digits, starting with a letter (got {tid!r})')
            continue
        if t['_path'].stem != tid:
            problems.append(f'{where}: file name should be {tid}.json to match "id"')
        if tid in seen_tracks:
            problems.append(f'{where}: duplicate track id {tid!r}')
        seen_tracks.add(tid)
        for field in ('label', 'title', 'intro', 'sections'):
            if not t.get(field):
                problems.append(f'{where}: missing "{field}"')
        if t.get('theme') not in themes:
            problems.append(f'{where}: "theme" must be one of {", ".join(themes)} (got {t.get("theme")!r})')
        cover = t.get('cover')
        if cover and not (SRC / cover).is_file():
            problems.append(f'{where}: cover file checklist/{cover} not found')
        ids = set()
        for si, sec in enumerate(t.get('sections') or [], 1):
            if not sec.get('title'):
                problems.append(f'{where}: section {si} has no "title"')
            if not sec.get('questions'):
                problems.append(f'{where}: section {si} ({sec.get("title")}) has no questions')
            for q in sec.get('questions') or []:
                qid = q.get('id')
                label = f'{where}: section {si} question {qid or "?"}'
                if not isinstance(qid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', qid):
                    problems.append(f'{label}: "id" must be letters, digits, "-" or "_" (e.g. q51)')
                elif qid in ids:
                    problems.append(f'{label}: duplicate question id; ids must be unique within a track')
                ids.add(qid)
                for field in ('q', 'answer'):
                    if not q.get(field):
                        problems.append(f'{label}: missing "{field}"')
                ex = q.get('exercise')
                if ex is not None and not (isinstance(ex, dict) and ex.get('prompt') and ex.get('solution')):
                    problems.append(f'{label}: "exercise" needs both "prompt" and "solution"')
                for s in q.get('sources') or []:
                    if not (isinstance(s, dict) and s.get('title') and s.get('url')):
                        problems.append(f'{label}: each source needs "title" and "url"')
    if problems:
        raise BuildError('\n'.join(problems))


# --------------------------------------------------------------------------- rendering

def render_question(t, q):
    tid, qid, title = t['id'], q['id'], q['q']
    core = bool(q.get('core'))
    ex = q.get('exercise')
    terms = ' · '.join(esc(x) for x in q.get('terms') or [])
    if core:
        terms += '<span class="keytag">核心</span>'
    if ex:
        terms += '<span class="mathtag">手算</span>'
    prompt = f'<span class="mathprompt">{ex["prompt"]}</span>' if ex else ''

    # answer, example and exercise text may hold inline HTML such as <code> or <b>
    body = f'<p>{q["answer"]}</p>'
    example = q.get('example')
    if example and example.get('text'):
        body += f'<p class="case"><b>{esc(example.get("label") or "举例")}</b>{example["text"]}</p>'
    ans = f'<div class="explain">{body}</div>'
    if ex:
        sid = f'{tid}-solution-{qid}'
        ans += ('<div class="exercise">'
                f'<p class="try"><strong>试一试</strong>{ex["prompt"]}</p>'
                f'<button class="verify activeui" type="button" aria-expanded="false" aria-controls="{sid}">核对步骤</button>'
                f'<p class="solution" id="{sid}"><b>解法</b>{ex["solution"]}</p></div>')
    sources = q.get('sources') or []
    if sources:
        ans += '<div class="sources">' + ''.join(
            f'<a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["title"])} {ico("link")}</a>'
            for s in sources) + '</div>'

    t_attr = esc(title)
    return (
        f'<article class="question" data-key="{esc(qid)}" data-core="{1 if core else 0}">\n'
        f'<label class="mark" title="标为已掌握"><input type="checkbox" class="done" aria-label="掌握此题 · {t_attr}"><span>{ico("check")}</span></label>\n'
        f'<details{" open" if q.get("open") else " "}>\n'
        f'<summary><span class="qt">{esc(title)}</span>{prompt}<span class="terms">{terms}</span><span class="arrow">{ico("down")}</span></summary>\n'
        f'<div class="ans">{ans}</div>\n'
        '</details>\n'
        f'<button class="star activeui" type="button" aria-pressed="false" title="加入待复习" aria-label="标星待复习 · {t_attr}">{ico("star")}</button>\n'
        f'<label class="memo-strip" for="{tid}-note-{qid}">\n'
        f'<span class="memo-icon" aria-hidden="true"><svg class="ico" viewBox="0 0 24 24"><use href="#i-memo"/></svg></span>\n'
        f'<textarea class="memo" id="{tid}-note-{qid}" rows="1" aria-label="我的笔记 · {t_attr}" placeholder="写下我的笔记…" autocomplete="off" readonly></textarea>\n'
        '<span class="memo-flag" role="status" aria-live="polite"></span>\n'
        '</label>\n'
        '<div class="print-memo"><b>我的笔记</b><div class="print-text"></div></div>\n'
        '</article>'
    )


def stats(t):
    qs = [q for sec in t['sections'] for q in sec['questions']]
    return len(qs), sum(1 for q in qs if q.get('core')), sum(1 for q in qs if q.get('exercise'))


def render_pane(t):
    tid, label = t['id'], t['label']
    total, core, math = stats(t)
    secs = t['sections']
    num = lambda i: f'{i:02d}'

    cover = ''
    if t.get('cover'):
        svg = (SRC / t['cover']).read_text(encoding='utf-8').strip()
        cover = '\n  ' + svg.replace('\n', '\n  ')
    jumps = ''.join(
        f'<a class="jump" href="#{tid}-s{num(i)}"><span class="navno">{num(i)}</span><span>{esc(s["title"])}</span>'
        f'<span class="chcount" aria-hidden="true">0/{len(s["questions"])}</span></a>'
        for i, s in enumerate(secs, 1))
    options = ''.join(f'<option value="{tid}-s{num(i)}">{num(i)}　{esc(s["title"])}</option>' for i, s in enumerate(secs, 1))
    math_button = f'\n        <button type="button" data-mode="math" aria-pressed="false">手算<span>{math}</span></button>' if math else ''
    mathnote = (f'\n  <p class="mathnote activeui" hidden>先自己算一遍，再点题目核对步骤。这里的 {math} 题和主清单共用勾选与星标。</p>'
                if math else '')
    topics = ''.join(
        f'<section class="topic" id="{tid}-s{num(i)}" aria-labelledby="{tid}-title{num(i)}">\n'
        f'    <h2 id="{tid}-title{num(i)}"><span class="seq">{num(i)}</span>{esc(s["title"])}'
        + (f'<span class="sub">{esc(s["subtitle"])}</span>' if s.get('subtitle') else '')
        + '</h2>'
        + (f'<div class="versionnote">{s["note"]}</div>' if s.get('note') else '')
        + '<div class="box">'
        + ''.join(render_question(t, q) for q in s['questions'])
        + '</div></section>'
        for i, s in enumerate(secs, 1))
    print_button = f'<button type="button" class="print" aria-label="打印当前题目、答案和笔记" title="打印当前题目、答案和笔记">{ico("print")} 打印当前题目</button>'

    return f'''<div class="sheet{' has-math' if math else ''}" id="pane-{tid}" role="tabpanel" aria-labelledby="tab-{tid}" tabindex="0" data-book="{tid}">
<header class="cover">
  <div class="intro">
    <div class="eyebrow">{ico("book")} {esc(t.get("eyebrow") or label.upper())} <i></i> 面试自测</div>
    <h1>{esc(t["title"])}</h1>
    <p>{t["intro"]}</p>
  </div>{cover}
</header>
<div class="workspace">
<aside class="activeui rail" aria-label="进度和目录">
  <div class="sidecard">
    <div class="progressblock">
      <div class="progresshead"><span>掌握进度</span><span class="percent" id="{tid}-percent">0%</span></div>
      <div class="pnums"><strong id="{tid}-ndone">0</strong><span> / {total} 题</span><span class="corestat" id="{tid}-corestat">核心 0 / {core}</span></div>
      <div class="track" role="progressbar" aria-label="总掌握进度" aria-valuemin="0" aria-valuemax="{total}" aria-valuenow="0"><span></span></div>
      <div class="savenote" id="{tid}-savenote">{ico("save")} <span>笔记与进度自动存于本机</span></div>
    </div>
    <nav aria-label="跳到对应主题">
      <div class="navtitle">主题目录<span>已会 / 全部</span></div>
      {jumps}
    </nav>
    <div class="sideact">
      {print_button}
    </div>
  </div>
</aside>
<main id="{tid}-questions">
  <div class="activeui bar">
    <div class="tbar">
      <div class="modes" role="group" aria-label="题目范围">
        <button type="button" data-mode="core" aria-pressed="true">核心<span>{core}</span></button>
        <button type="button" data-mode="all" aria-pressed="false">全部<span>{total}</span></button>{math_button}
        <button type="button" data-mode="star" aria-pressed="false">{ico("star")}待复习<span id="{tid}-nstar">0</span></button>
      </div>
      <div class="searchfield">
        {ico("search")}<input class="search" id="{tid}-search" type="search" autocomplete="off" spellcheck="false" placeholder="搜索题目、术语或笔记" aria-label="搜索{esc(label)} 清单的题目、英文术语、答案和笔记"><button class="clear" id="{tid}-clear" type="button" aria-label="清除搜索" hidden>{ico("clear")}</button>
      </div>
    </div>
    <div class="mobilejump"><span>{ico("list")}</span><select class="jumpmenus" id="{tid}-jumpmenus" aria-label="跳转主题"><option value="">跳转主题</option>{options}</select>{ico("down")}</div>
    <div class="subbar">
      <span class="result" id="{tid}-result" role="status">显示 {core} 题</span>
      <label class="onlynew"><input type="checkbox" class="hide" id="{tid}-hide">隐藏已掌握</label>
      <button class="expand" id="{tid}-expand" type="button" aria-label="展开当前全部答案">{ico("expand")}<span>展开全部</span></button>
    </div>
  </div>{mathnote}
  <div class="questions">{topics}</div>
  <section id="{tid}-empty" class="empty" hidden>
    {ico("book")}<h2>当前没有题目</h2><p></p>
    <button type="button" class="back" id="{tid}-back">查看全部题目 {ico("go")}</button>
  </section>
  <footer><p>{FOOTER_LEAD}{t.get("footer", "")}</p><a href="#top" aria-label="回到顶部">{ico("up")} 顶部</a></footer>
  <div class="mobilesave activeui"><p>打印仅包含当前筛选的题目、答案和笔记。</p><button class="print" type="button">{ico("print")} 打印当前题目</button></div>
</main>
</div>
</div>
'''


def theme_style(t, themes, first):
    palette = themes[t['theme']]
    lines = ';'.join(f'--{k}:{v}' for k, v in palette.items() if k != 'meta')
    extra = ('\n' + t['css'].strip()) if t.get('css') else ''
    media = 'all' if first else 'not all'
    return f'<style id="theme-{t["id"]}" media="{media}">\n:root{{{lines}}}{extra}\n</style>'


def tab_button(t, themes, first):
    total = stats(t)[0]
    color = themes[t['theme']]['brand']
    return (f'      <button type="button" role="tab" id="tab-{t["id"]}" aria-controls="pane-{t["id"]}" '
            f'aria-selected="{"true" if first else "false"}" tabindex="{0 if first else -1}" style="--book-color:{color}">\n'
            f'        <svg aria-hidden="true" class="ico" viewBox="0 0 24 24">{t.get("icon") or DEFAULT_ICON}</svg>\n'
            f'        {esc(t["label"])} <span class="tab-progress" id="count-{t["id"]}">0 / {total}</span>\n'
            '      </button>')


def json_for_script(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def build():
    themes = json.loads((SRC / 'themes.json').read_text(encoding='utf-8'))
    tracks = load_tracks()
    validate(tracks, themes)

    labels = [t['label'] for t in tracks]
    joined = ' 与 '.join(labels) if len(labels) <= 2 else '、'.join(labels)
    total = sum(stats(t)[0] for t in tracks)
    count_word = '两' if len(tracks) == 2 else str(len(tracks))
    first = tracks[0]

    panes = [render_pane(t) for t in tracks]
    page = (SRC / 'template' / 'page.html').read_text(encoding='utf-8')
    values = {
        'THEME_COLOR': themes[first['theme']]['meta'],
        'TITLE': esc(f'{joined} 八股清单 · {total} 道面试自测题'),
        'DESCRIPTION': esc(f'切换 {joined} {count_word}份清单，分开记录笔记、掌握进度和待复习的题目，支持离线复习与合并备份。'),
        'STYLE': (SRC / 'template' / 'style.css').read_text(encoding='utf-8'),
        'THEME_STYLES': '\n'.join(theme_style(t, themes, i == 0) for i, t in enumerate(tracks)),
        'FIRST': first['id'],
        'TABS': '\n'.join(tab_button(t, themes, i == 0) for i, t in enumerate(tracks)),
        'NOSCRIPT_LINKS': ' · '.join(f'<a href="#pane-{t["id"]}">{esc(t["label"])}</a>' for t in tracks),
        'PANES': '\n'.join(panes),
        'TRACKS_JSON': json_for_script([
            {'id': t['id'], 'label': t['label'], 'meta': themes[t['theme']]['meta'], 'size': stats(t)[0]}
            for t in tracks]),
        'STARTDATA': json_for_script(dict(
            format=FORMAT, id='main', active=first['id'],
            **{t['id']: {'id': 'main', 'done': [], 'star': [], 'mode': 'core'} for t in tracks})),
        'SCRIPT': (SRC / 'template' / 'app.js').read_text(encoding='utf-8'),
    }
    out = re.sub(r'\{\{([A-Z_]+)\}\}', lambda m: values[m.group(1)], page)
    return out, tracks


# --------------------------------------------------------------------------- scaffolding

def new_track(tid, label):
    path = SRC / 'tracks' / f'{tid}.json'
    if path.exists():
        raise BuildError(f'{path.relative_to(ROOT)} already exists')
    themes = json.loads((SRC / 'themes.json').read_text(encoding='utf-8'))
    used = {t.get('theme') for t in load_tracks()}
    theme = next((name for name in themes if name not in used), next(iter(themes)))
    order = max([t.get('order', 0) for t in load_tracks()] + [0]) + 1
    track = {
        'id': tid, 'label': label, 'order': order, 'theme': theme,
        'eyebrow': label.upper(), 'title': f'{label} 八股清单',
        'intro': '先过核心题。点题目看速答，能复述就勾选，拿不准就标星。',
        'footer': '<span>资料核对于 YYYY 年 M 月 D 日。</span>',
        'sections': [{
            'title': '第一个主题', 'subtitle': 'First topic',
            'questions': [{
                'id': 'q01', 'core': True, 'q': '这里写问题？', 'terms': ['English term'],
                'answer': '这里写速答。', 'example': {'label': '举例', 'text': '这里写一个具体例子。'},
                'sources': [{'title': '来源标题', 'url': 'https://example.com'}],
            }],
        }],
    }
    path.write_text(json.dumps(track, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Created {path.relative_to(ROOT)} with theme "{theme}". Fill it in, then run: python3 scripts/build_checklist.py')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', nargs='?', choices=['build', 'new'], default='build')
    ap.add_argument('args', nargs='*', help='for "new": <id> <label>')
    ap.add_argument('--check', action='store_true', help='validate and report; do not write checklist.html')
    opts = ap.parse_args()
    try:
        if opts.command == 'new':
            if len(opts.args) != 2:
                ap.error('usage: build_checklist.py new <id> <label>   e.g. new rag RAG')
            new_track(*opts.args)
            return
        out, tracks = build()
    except BuildError as err:
        sys.exit(f'Checklist not built:\n{err}')
    summary = ', '.join(f'{t["label"]} {stats(t)[0]}' for t in tracks)
    if opts.check:
        print(f'OK: {summary}')
        return
    OUT.write_text(out, encoding='utf-8')
    print(f'Wrote {OUT.relative_to(ROOT)}: {summary}')


if __name__ == '__main__':
    main()
