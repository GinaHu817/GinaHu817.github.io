# Gina’s Paper Notes

I use this site to keep track of the AI papers I read.

## Explore the site

- [Paper Notes](https://ginahu817.github.io/) collects my reflections on research papers, with links to the originals. I take the reading notes. Codex or Claude Code drafts the posts from those notes.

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

To change the homepage, edit `INDEX_TEMPLATE` in [scripts/publish.py](scripts/publish.py) and run `python3 scripts/publish.py --rebuild`. This regenerates `index.html` without committing or publishing.
