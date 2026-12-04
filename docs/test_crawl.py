import functools
import http.server
import queue
import shutil
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, r"C:\Users\bkwok\PdfDownloader")
import app

root = Path(tempfile.mkdtemp())
a, b = root / "a", root / "b"
a.mkdir(); b.mkdir()
(a / "index.html").write_text('<a href="one.pdf">1</a><a href="small.txt">s</a><a href="pic.jpg">p</a><a href="p2/index.html">next</a><a href="http://127.0.0.1:8002/other.docx">x</a><a href="big.zip">z</a><a href="http://127.0.0.1:8002/index.html">cross</a>')
(a / "p2").mkdir()
(a / "p2" / "index.html").write_text('<a href="two.doc">2</a><a href="p3/index.html">next</a><a href="http://127.0.0.1:8002/index.html">cross</a>')
(a / "p2" / "p3").mkdir()
(a / "p2" / "p3" / "index.html").write_text('<a href="three.txt">3</a><a href="p4/index.html">next</a>')
(a / "p2" / "p3" / "p4").mkdir()
(a / "p2" / "p3" / "p4" / "index.html").write_text('<a href="four.pdf">4</a>')
for n, size in [("one.pdf", 5000), ("small.txt", 10), ("pic.jpg", 5000), ("big.zip", 5000), ("two.doc", 5000), ("three.txt", 5000), ("four.pdf", 5000)]:
    p = a / n if n not in ("two.doc",) else a / "p2" / n
    if n == "three.txt": p = a / "p2" / "p3" / n
    if n == "four.pdf": p = a / "p2" / "p3" / "p4" / n
    p.write_bytes(b"x" * size)
(b / "index.html").write_text('<a href="b2.pdf">b2</a><a href="gal7/index.html">g</a>')
(b / "gal7").mkdir()
(b / "gal7" / "index.html").write_text('<a href="g7.pdf">g</a>')
(b / "other.docx").write_bytes(b"y" * 5000)
(b / "b2.pdf").write_bytes(b"y" * 5000)
(b / "gal7" / "g7.pdf").write_bytes(b"y" * 5000)


def serve(d, port):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d))
    h.log_message = lambda *a, **k: None
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()

# "localhost" vs "127.0.0.1" are different hosts
serve(a, 8001); serve(b, 8002)
c = root / "c"
c.mkdir()
names = ["report.pdf", "report_v2.pdf", "report-V10.pdf", "notes.txt", "notes (2).txt", "notes (3).txt", "dev3.txt", "dev.txt", "plan_rev1.docx", "plan_rev2.docx", "spec_v1.2.pdf", "spec_v1.10.pdf", "solo.pdf"]
(c / "index.html").write_text("".join(f'<a href="{n}">x</a>' for n in names))
for n in names:
    (c / n).write_bytes(b"z" * 100)
serve(c, 8003)


def run(name, expect, answers=(), **over):
    out = root / ("out_" + name)
    out.mkdir()
    for pre in over.pop("pre", []):
        (out / pre).write_bytes(b"old")
    cfg = dict(url="http://localhost:8001/index.html", folder=out, depth=3, min_bytes=0, cross_domain=True, link_filter="", user="", password="")
    cfg.update(over)
    q = queue.Queue()
    ans = iter(answers)
    app.crawl(cfg, q, threading.Event(), lambda n: next(ans))
    msgs = []
    while not q.empty():
        msgs.append(q.get())
    got = sorted(p.name for p in out.iterdir())
    progress = [m for m in msgs if m[0] == "progress"]
    assert progress and progress[-1][1] == progress[-1][2], (name, progress)
    assert got == sorted(expect), (name, got, expect)
    print("ok", name, msgs[-1][1])
    return out


run("default", ["one.pdf", "small.txt", "two.doc", "three.txt", "other.docx", "b2.pdf", "g7.pdf"])
run("depth1", ["one.pdf", "small.txt", "other.docx"], depth=1)
run("nocross", ["one.pdf", "small.txt", "two.doc", "three.txt"], cross_domain=False)
run("minsize", ["one.pdf", "two.doc", "three.txt", "other.docx", "b2.pdf", "g7.pdf"], min_bytes=1024)
run("depth4", ["one.pdf", "small.txt", "two.doc", "three.txt", "four.pdf", "other.docx", "b2.pdf", "g7.pdf"], depth=4)
run("filter", ["one.pdf", "small.txt", "other.docx"], link_filter="gal7", depth=3)  # only gal7 pages followed; none linked from a
run("replace", ["one.pdf", "small.txt", "two.doc", "three.txt", "other.docx", "b2.pdf", "g7.pdf"], answers=["replace"], pre=["one.pdf"])
o = run("skip", ["one.pdf", "small.txt", "two.doc", "three.txt", "other.docx", "b2.pdf", "g7.pdf"], answers=["skip", "skip_all"], pre=["one.pdf", "small.txt", "two.doc"])
assert (o / "one.pdf").read_bytes() == b"old" and (o / "two.doc").read_bytes() == b"old"
o = run("replaced", ["one.pdf", "small.txt", "two.doc", "three.txt", "other.docx", "b2.pdf", "g7.pdf"], answers=["replace"], pre=["one.pdf"])
assert (o / "one.pdf").stat().st_size == 5000
# start at b with gal filter: gal7 followed, b2.pdf downloaded
run("filter_b", ["b2.pdf", "g7.pdf"], url="http://127.0.0.1:8002/index.html", link_filter="gal7")
run("filter_b_none", ["b2.pdf"], url="http://127.0.0.1:8002/index.html", link_filter="zzz")
# latest version only
out = run("versions", ["report-V10.pdf", "notes (3).txt", "dev3.txt", "dev.txt", "plan_rev2.docx", "spec_v1.10.pdf", "solo.pdf"], url="http://127.0.0.1:8003/index.html")
# stop
ev = threading.Event(); ev.set()
q = queue.Queue(); out = root / "out_stop"; out.mkdir()
app.crawl(dict(url="http://localhost:8001/index.html", folder=out, depth=3, min_bytes=0, cross_domain=True, link_filter="", user="", password=""), q, ev, None)
assert not list(out.iterdir()); print("ok stop")
shutil.rmtree(root, ignore_errors=True)

