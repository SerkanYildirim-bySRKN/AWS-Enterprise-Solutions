# Portfolio documentation

The committed pages under `docs/` run directly on GitHub Pages. They share the existing `solutions/` screenshots, videos and interactive views. The enterprise map opens a case study in another tab so readers can return to their current workflow.

## Updating the pages

After editing a solution README or its documentation, run the generator from the repository root using Python 3.10+, Pillow, lxml and Pandoc on PATH.

```sh
python tools/portfolio-docs/build.py
```

Append a folder name such as `docflow` to rebuild just one page. The template contains layout and styling. The script template handles navigation and search. Each generated page inlines the logo and uses relative paths for project media. If renaming a chapter, review its heading links. The DocFlow introduction uses specific wording to locate the opening and architecture sections.

## Local review

Open `architecture/enterprise/index.html`, choose a solution and follow **View case study**. Check the keyboard shortcut `/`, theme, sidebar and chapter links. To preview over HTTP, run `python -m http.server 8000 --bind 127.0.0.1` at the repository root and open [the local map](http://127.0.0.1:8000/architecture/enterprise/).
