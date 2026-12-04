# The Document Downloader app

## Business Requirements

This project is building a Document Downloader Windows 11 App. It downloads only PDF (.pdf), Word (.doc, .docx) and text (.txt) files, not images. Key features:

* Has a text field to enter a URL to crawl for documents
* Has the ability for the user to browse and select a folder storing documents downloaded
* Has the ability for the user to select the minimum size of the files to download, no minimum by default. Files below the minimum size will not be downloaded
* When downloading documents the app will crawl 3 levels deep by default, but the user can specify how many levels deep to crawl. Depth 1 is the start page only
* The app will allow user to specify whether to download from cross-domain URLs. This applies to both followed links and documents. Enabled by default
* Has an optional "Only follow links containing" text field. When set, only links containing that text are followed (e.g. a section id, to keep the crawl inside one multi-page section whose documents are on another domain)
* If a file with the same name already exists in the target folder, prompts the user to Replace, Skip or Skip all
* Has Download and Stop buttons. Stop ends the crawl after the current download
* Has an "Open folder" button that opens the target folder in Explorer
* When a folder is selected, lists the files already in it (name and size). Newly downloaded files are added as they are saved, and the list refreshes when a crawl finishes
* Shows a status line with the current page, errors and a final summary
* Shows a progress bar under the status line: busy while crawling, then files downloaded out of total
* Where several versions of a file are found (version marker in the name, e.g. report_v1.pdf, report-v2.pdf, report_rev3.pdf, report (2).pdf), only the latest is downloaded

## Limitations

* Includes optional login support: documents only available to logged-in users
* The link filter is plain text matching, not a pattern or regular expression

## Technical Decisions

* It will be a Windows 11 application that can be launched locally without having to install
* Python with Tkinter UI; httpx and beautifulsoup4. Single file `app.py`
* Conda (Miniconda) manages the app's own Python environment in `env\\`, defined by `environment.yml` (conda-forge)
* `launch.bat` starts the app and prompts the user before installing Miniconda or creating the environment
* Crawl run in a background thread and talk to the UI through a queue; prompts (Replace/Skip) are shown by the UI thread while the worker waits for the answer
* Pages are fetched by streaming and only read if they are HTML, so links to large non-HTML files are not downloaded
* The crawl finds all documents first, then downloads them, so the total is known for the progress bar and the latest version can be chosen



## Coding standards

1. Use latest versions of libraries and idiomatic approaches as of today
2. Keep it simple - NEVER over-engineer, ALWAYS simplify, NO unnecessary defensive programming. No extra features - focus on simplicity.
3. Be concise. Keep README minimal. IMPORTANT: no emojis ever
4. When hitting issues, always identify root cause before trying a fix. Do not guess. Prove with evidence, then fix the root cause.

## Working documentation

All documents for planning and executing this project will be in the docs/ directory.

