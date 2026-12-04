import os
import queue
import re
import threading
import tkinter as tk
from pathlib import Path, PurePosixPath
from tkinter import filedialog, messagebox, ttk
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

DOC_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt"}


def is_document(url):
    return PurePosixPath(unquote(urlsplit(url).path)).suffix.lower() in DOC_EXTENSIONS


# Trailing version marker in a file stem: _v2, -rev3, version 1.2, " (2)"
VERSION_RE = re.compile(r"(?:[\s_.-]*(?<![a-z])(?:v|ver|version|rev)[\s_.-]*(\d+(?:\.\d+)*)|\s*\((\d+)\))$", re.I)


def version_key(url):
    """Return (name without version marker, version tuple). Unversioned files get ()."""
    path = PurePosixPath(unquote(urlsplit(url).path))
    m = VERSION_RE.search(path.stem)
    if not m:
        return path.name.lower(), ()
    return (path.stem[: m.start()] + path.suffix).lower(), tuple(int(n) for n in (m[1] or m[2]).split("."))


def latest_versions(urls):
    latest = {}
    for url in urls:
        key, version = version_key(url)
        if key not in latest or version > latest[key][0]:
            latest[key] = (version, url)
    return [url for _, url in latest.values()]


def crawl(cfg, q, stop, ask):
    """Crawl from cfg['url'], then download the latest version of each document found.
    Messages go to q; ask(name) returns the user's choice."""
    start_host = urlsplit(cfg["url"]).hostname
    counts = {"downloaded": 0, "skipped": 0, "errors": 0}
    skip_all = False
    docs = {}

    def auth_for(url):
        # Send credentials to the start host only
        if cfg["user"] and urlsplit(url).hostname == start_host:
            return httpx.BasicAuth(cfg["user"], cfg["password"])
        return None

    def fetch_html(url):
        with client.stream("GET", url, auth=auth_for(url)) as r:
            r.raise_for_status()
            if "html" not in r.headers.get("content-type", "").lower():
                return None
            r.read()
            return r.text

    def download(url):
        nonlocal skip_all
        name = re.sub(r'[<>:"/\\|?*]', "_", PurePosixPath(unquote(urlsplit(url).path)).name)
        target = cfg["folder"] / name
        with client.stream("GET", url, auth=auth_for(url)) as r:
            r.raise_for_status()
            length = int(r.headers.get("content-length", 0))
            if length and length < cfg["min_bytes"]:
                counts["skipped"] += 1
                return
            data = r.read()
        if len(data) < cfg["min_bytes"]:
            counts["skipped"] += 1
            return
        if target.exists():
            if skip_all or (choice := ask(name)) == "skip":
                counts["skipped"] += 1
                return
            if choice == "skip_all":
                skip_all = True
                counts["skipped"] += 1
                return
        target.write_bytes(data)
        counts["downloaded"] += 1
        q.put(("saved", name))

    def link_allowed(link):
        parts = urlsplit(link)
        return parts.scheme in ("http", "https") and (cfg["cross_domain"] or parts.hostname == start_host)

    with httpx.Client(follow_redirects=True, timeout=30) as client:
        q.put(("busy",))
        seen_pages = {cfg["url"]}
        level = [cfg["url"]]
        for depth in range(1, cfg["depth"] + 1):
            next_level = []
            for page in level:
                if stop.is_set():
                    break
                q.put(("status", f"Depth {depth}: {page}"))
                try:
                    html = fetch_html(page)
                    if html is None:
                        continue
                    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
                        if stop.is_set():
                            break
                        link = urldefrag(urljoin(page, a["href"])).url
                        if not link_allowed(link):
                            continue
                        if is_document(link):
                            docs[link] = None
                        elif link not in seen_pages and cfg["link_filter"] in link:
                            seen_pages.add(link)
                            next_level.append(link)
                except httpx.HTTPError as e:
                    counts["errors"] += 1
                    q.put(("error", f"{page}: {e}"))
            if stop.is_set():
                break
            level = next_level

        to_download = latest_versions(docs)
        older = len(docs) - len(to_download)
        for i, url in enumerate(to_download):
            if stop.is_set():
                break
            q.put(("progress", i, len(to_download)))
            q.put(("status", f"Downloading {i + 1} of {len(to_download)}: {url}"))
            try:
                download(url)
            except httpx.HTTPError as e:
                counts["errors"] += 1
                q.put(("error", f"{url}: {e}"))
        else:
            q.put(("progress", len(to_download), len(to_download)))

    prefix = "Stopped. " if stop.is_set() else "Finished. "
    q.put(("done", f"{prefix}Downloaded {counts['downloaded']}, skipped {counts['skipped']}, "
                   f"older versions ignored {older}, errors {counts['errors']}."))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Document Downloader")
        self.geometry("760x560")
        self.q = queue.Queue()
        self.stop_event = threading.Event()

        self.url = tk.StringVar()
        self.folder = tk.StringVar()
        self.min_kb = tk.IntVar(value=0)
        self.depth = tk.IntVar(value=3)
        self.cross_domain = tk.BooleanVar(value=True)
        self.link_filter = tk.StringVar()
        self.user = tk.StringVar()
        self.password = tk.StringVar()
        self.status = tk.StringVar(value="Ready")

        form = ttk.Frame(self, padding=10)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="URL").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.url).grid(row=0, column=1, columnspan=2, sticky="ew", pady=2)

        ttk.Label(form, text="Folder").grid(row=1, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.folder).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Button(form, text="Browse...", command=self.browse).grid(row=1, column=2, padx=(5, 0))

        ttk.Label(form, text="Only follow links containing").grid(row=2, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.link_filter).grid(row=2, column=1, columnspan=2, sticky="ew", pady=2)

        options = ttk.Frame(form)
        options.grid(row=3, column=0, columnspan=3, sticky="w", pady=2)
        ttk.Label(options, text="Min size (KB)").pack(side="left")
        ttk.Spinbox(options, from_=0, to=10**7, width=8, textvariable=self.min_kb).pack(side="left", padx=(5, 15))
        ttk.Label(options, text="Depth").pack(side="left")
        ttk.Spinbox(options, from_=1, to=20, width=4, textvariable=self.depth).pack(side="left", padx=(5, 15))
        ttk.Checkbutton(options, text="Allow cross-domain", variable=self.cross_domain).pack(side="left")

        login = ttk.Frame(form)
        login.grid(row=4, column=0, columnspan=3, sticky="w", pady=2)
        ttk.Label(login, text="Login (optional)  User").pack(side="left")
        ttk.Entry(login, textvariable=self.user, width=18).pack(side="left", padx=(5, 15))
        ttk.Label(login, text="Password").pack(side="left")
        ttk.Entry(login, textvariable=self.password, show="*", width=18).pack(side="left", padx=5)

        buttons = ttk.Frame(form)
        buttons.grid(row=5, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.download_btn = ttk.Button(buttons, text="Download", command=self.start)
        self.download_btn.pack(side="left")
        self.stop_btn = ttk.Button(buttons, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=5)
        ttk.Button(buttons, text="Open folder", command=self.open_folder).pack(side="left")

        bottom = ttk.Frame(self, padding=(10, 5))
        bottom.pack(side="bottom", fill="x")
        ttk.Label(bottom, textvariable=self.status, anchor="w").pack(fill="x")
        self.progress = ttk.Progressbar(bottom)
        self.progress.pack(fill="x", pady=(3, 0))

        files = ttk.Frame(self, padding=(10, 0))
        files.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(files, columns=("size",), selectmode="browse")
        self.tree.heading("#0", text="Name")
        self.tree.heading("size", text="Size (KB)")
        self.tree.column("size", width=100, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(files, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)

        self.after(100, self.poll)

    def browse(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder.set(os.path.normpath(folder))
            self.refresh_files()

    def open_folder(self):
        if self.folder.get():
            os.startfile(self.folder.get())

    def refresh_files(self):
        self.tree.delete(*self.tree.get_children())
        folder = Path(self.folder.get())
        if folder.is_dir():
            for f in sorted(p for p in folder.iterdir() if p.is_file()):
                self.tree.insert("", "end", text=f.name, values=(f"{f.stat().st_size / 1024:,.0f}",))

    def start(self):
        try:
            depth, min_kb = self.depth.get(), self.min_kb.get()
        except tk.TclError:
            messagebox.showerror("Invalid input", "Depth and minimum size must be whole numbers.")
            return
        url = self.url.get().strip()
        if not url or not self.folder.get():
            messagebox.showerror("Missing input", "Enter a URL and choose a folder.")
            return
        if "://" not in url:
            url = "https://" + url
        folder = Path(self.folder.get())
        folder.mkdir(parents=True, exist_ok=True)
        cfg = {
            "url": url,
            "folder": folder,
            "depth": max(depth, 1),
            "min_bytes": min_kb * 1024,
            "cross_domain": self.cross_domain.get(),
            "link_filter": self.link_filter.get().strip(),
            "user": self.user.get(),
            "password": self.password.get(),
        }
        self.stop_event.clear()
        self.download_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status.set("Starting...")
        threading.Thread(target=self.worker, args=(cfg,), daemon=True).start()

    def worker(self, cfg):
        try:
            crawl(cfg, self.q, self.stop_event, self.ask_from_worker)
        except Exception as e:
            self.q.put(("done", f"Failed: {e}"))

    def ask_from_worker(self, name):
        reply = queue.Queue()
        self.q.put(("ask", name, reply))
        return reply.get()

    def stop(self):
        self.stop_event.set()
        self.status.set("Stopping after the current download...")

    def poll(self):
        while True:
            try:
                msg = self.q.get_nowait()
            except queue.Empty:
                break
            kind = msg[0]
            if kind == "status":
                self.status.set(msg[1])
            elif kind == "busy":
                self.progress.config(mode="indeterminate")
                self.progress.start(15)
            elif kind == "progress":
                self.progress.stop()
                self.progress.config(mode="determinate", maximum=max(msg[2], 1), value=msg[1])
            elif kind == "error":
                self.status.set(f"Error: {msg[1]}")
            elif kind == "saved":
                self.refresh_files()
            elif kind == "ask":
                msg[2].put(self.ask_replace(msg[1]))
            elif kind == "done":
                self.progress.stop()
                self.progress.config(mode="determinate")
                self.status.set(msg[1])
                self.download_btn.config(state="normal")
                self.stop_btn.config(state="disabled")
                self.refresh_files()
        self.after(100, self.poll)

    def ask_replace(self, name):
        choice = tk.StringVar(value="skip")
        dialog = tk.Toplevel(self)
        dialog.title("File exists")
        dialog.transient(self)
        dialog.resizable(False, False)
        ttk.Label(dialog, text=f"{name} already exists in the folder.", padding=15).pack()
        row = ttk.Frame(dialog, padding=(15, 0, 15, 15))
        row.pack()
        for text, value in (("Replace", "replace"), ("Skip", "skip"), ("Skip all", "skip_all")):
            ttk.Button(row, text=text, command=lambda v=value: (choice.set(v), dialog.destroy())).pack(side="left", padx=3)
        dialog.grab_set()
        self.wait_window(dialog)
        return choice.get()


if __name__ == "__main__":
    App().mainloop()
