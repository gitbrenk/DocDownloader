# Plan

Windows 11 app that crawls a URL and downloads documents: PDF (.pdf), Word (.doc, .docx) and text (.txt) only. See [AGENTS.md](../AGENTS.md). Single file `app.py`, Python + Tkinter, httpx, beautifulsoup4.

## Files

* `environment.yml` - conda-forge: python, httpx, beautifulsoup4
* `launch.bat` - starts the app; prompts before installing Miniconda or creating `env\`
* `app.py` - the whole app
* `README.md` - minimal: how to launch

## Steps

### 1. Environment and launcher
* Write `environment.yml`.
* Write `launch.bat`: if `env\python.exe` exists, run `app.py`; otherwise ask the user, install Miniconda if missing, create `env\` from `environment.yml`, then run.
* Done when: launching on a clean machine prompts, builds the env, and opens an empty window.

### 2. UI skeleton (Tkinter)
* Fields: URL, folder (with Browse), minimum size, depth (default 3), cross-domain checkbox (default on), "Only follow links containing", optional login (username/password).
* Buttons: Download, Stop, Open folder.
* File list (name, size) for the folder, status line.
* Done when: all controls render and the values are readable.

### 3. Crawler (worker thread)
* Breadth-first crawl, depth 1 = start page only, tracking visited URLs.
* Stream each page and read it only if `Content-Type` is HTML, so large non-HTML files are never downloaded as pages.
* Parse with beautifulsoup4: collect `a` links.
* A link whose path ends in `.pdf`, `.doc`, `.docx` or `.txt` is a document to download; any other link is a page to follow.
* Follow page links only if within depth, allowed by the cross-domain setting, and containing the filter text (plain substring match).
* Apply the cross-domain setting to documents as well.
* Optional login via httpx client (session cookies).
* Stop flag checked between downloads; the current download finishes first.
* Done when: a test page tree is crawled to the right depth with filters respected.

### 4. Downloading
* Skip documents below the minimum size (check `Content-Length`, else size after download).
* Save into the target folder using the URL file name.
* On name collision, ask the UI thread for Replace, Skip or Skip all and wait for the answer; "Skip all" persists for the rest of the crawl.
* Done when: collisions prompt correctly and small files are skipped.

### 5. UI and worker communication
* Worker posts messages to a `queue.Queue`; the UI polls it with `after()`.
* Message types: status (current page), error, saved file, prompt, finished (summary).
* Prompts are shown by the UI thread while the worker blocks on the reply.
* Done when: UI stays responsive during a crawl and Stop works.

### 6. File list
* On folder selection, list existing files (name, size) in a scrollable Treeview.
* Add each newly saved file as it is saved; refresh the list when the crawl finishes.

### 7. Status line and summary
* Show the current page, errors, and a final summary (downloaded, skipped, errors).

### 8. Verification
* Run against a local test site (served with `python -m http.server`) containing .pdf, .docx, .txt and other files (e.g. images, .zip), covering: only the allowed types downloaded, depth, cross-domain on/off, link filter, minimum size, name collisions, Stop, non-HTML link not read.
* Manual run of `launch.bat` on a clean environment.

## Out of scope
* Images and any other file types.
* Regex link filters.
* Installer or packaging.
* Anything not listed in AGENTS.md.
