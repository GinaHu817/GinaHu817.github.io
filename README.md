# Gina’s Paper Notes & Interview Checklist

I use this site to keep track of the AI papers I read and to practice explaining what I’ve learned.

## Explore the site

- [Paper Notes](https://ginahu817.github.io/) collects my reflections on research papers, with links to the originals. I take the reading notes. Codex or Claude Code drafts the posts from those notes.
- [Interview Checklist](https://ginahu817.github.io/#checklist) has 100 self-test questions in Chinese, split equally between AI agents and large language models. Each track starts with 20 core questions. The LLM track also lets you practice 10 of its questions as calculations.
- [LeetCode Review](https://ginahu817.github.io/#leetcode) sorts LeetCode problems by topic, in Chinese, with Python solutions and a short practice checklist. The first topic is Tree, with 42 problems.

## Study and save your progress

Choose **Agent** or **LLM**. Try to answer a question before expanding it, then check it off or star it for another pass. You can write a note under each question and search your notes alongside the answers.

Your browser saves notes, checkmarks, and stars locally. They stay on that browser and device. The site does not send them to GitHub or sync them across devices.

- **Back up both tracks** with the download button in the checklist toolbar. It saves a self-contained HTML file that you can open offline.
- **Restore or move your notes** with the import button. You can import a combined backup or the earlier single-track backups. If a question already has a different note, the import keeps both versions.

Keep personal backups private. The public [checklist.html](checklist.html) starts with empty notes and progress.

## Run locally

This is a static GitHub Pages site. From the repository root, run the following command and open [localhost:8000](http://localhost:8000/).

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

## Publish a paper note

Use a short slug and link to the original paper. Replace the example path, slug, and URL with the ones for your post.

```sh
python3 scripts/publish.py ~/Desktop/paper/my_post.html \
  --slug my-post --paper-url https://arxiv.org/abs/1706.03762 --no-push
```

Start with a clean working tree. The script writes the article under `posts/`, updates `posts.json`, rebuilds the homepage, and commits all working-tree changes. With `--no-push`, you can review the result locally before running `git push`. Without that flag, the script pushes automatically.

To change the homepage or its tabs, edit `INDEX_TEMPLATE` in [scripts/publish.py](scripts/publish.py) and run `python3 scripts/publish.py --rebuild`. This regenerates `index.html` without committing or publishing. The interview checklist lives in its own file and survives a rebuild.

## Edit the interview checklist

`checklist.html` is generated from the files in [checklist/](checklist/), with one JSON file per tab. Edit those, then run:

```sh
python3 scripts/build_checklist.py
```

To add a tab, run `python3 scripts/build_checklist.py new <id> <label>` and fill in the file it creates. See [checklist/README.md](checklist/README.md) for the fields, and why question ids must never change.

## Edit the LeetCode review

Edit [leetcode.html](leetcode.html) directly. Each topic is one tab in `.topics` plus a matching `<div role="tabpanel">`. Checkmarks are saved in the browser by LeetCode number, and each section has a note box saved the same way. Use **备份** and **导入** on that page to download and restore both as a JSON file. Importing merges, and keeps both versions when a note differs. The checklist backup does not include them.
