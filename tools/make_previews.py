#!/usr/bin/env python3
"""Generate the curated preview images in review/preview/.

- Ebook pages from dist/Was-du-sagst-ebook.pdf (via bookmarks / text search)
- Bonus PDFs pages
- Desktop & mobile screenshots of the landing page (Chrome DevTools Protocol)
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pymupdf as fitz
import websocket

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "review" / "preview"
OUT.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9334


def render_pdf_pages(pdf: Path, wanted: list[int], prefix: str, dpi: int = 100) -> None:
    doc = fitz.open(str(pdf))
    for n in wanted:
        if 1 <= n <= len(doc):
            doc[n - 1].get_pixmap(dpi=dpi).save(OUT / f"{prefix}-{n:02d}.png")


def render_ebook() -> None:
    pdf = ROOT / "dist" / "Was-du-sagst-ebook.pdf"
    doc = fitz.open(str(pdf))
    toc = {t[1]: t[2] for t in doc.get_toc()}
    pages_text = [" ".join(doc[i].get_text().split()) for i in range(len(doc))]

    def find(needle: str) -> int:
        for i, txt in enumerate(pages_text):
            if needle in txt:
                return i + 1
        return 1

    wanted = {
        1: "ebook-cover",
        2: "ebook-toc",
        toc.get("Titel", 3): "ebook-titel",
        toc.get("Kapitel 1: Der falsche Kampf", find("Kapitel 1: Der falsche Kampf")): "ebook-kapitel-01",
        find("Vorlage 1 — Der Morgen ohne Ultimatum"): "ebook-vorlage-01",
        find("Vorlage 10 — Die E-Mail an die Klassenleitung"): "ebook-vorlage-10",
        toc.get("Kapitel 8: Der Stufenplan", 60): "ebook-stufenplan",
        toc.get("Kapitel 11: Die schwierigen Fragen", 70): "ebook-fragen",
        toc.get("Hilfe & Notfall", 80): "ebook-hilfe",
        toc.get("Woher das kommt", 86): "ebook-woher",
    }
    for page, name in wanted.items():
        if 1 <= page <= len(doc):
            doc[page - 1].get_pixmap(dpi=100).save(OUT / f"{name}.png")


def render_extras() -> None:
    v = ROOT / "dist" / "Was-du-sagst-15-Vorlagen.pdf"
    n = ROOT / "dist" / "Was-du-sagst-Notfallkarte.pdf"
    t = ROOT / "dist" / "Was-du-sagst-7-Tage-Start.pdf"
    for pdf, prefix, pages in (
        (v, "vorlagen", [1, 2, 11, 16]),
        (n, "notfallkarte", [1]),
        (t, "7tage", [1, 2]),
    ):
        doc = fitz.open(str(pdf))
        for p in pages:
            if 1 <= p <= len(doc):
                doc[p - 1].get_pixmap(dpi=100).save(OUT / f"{prefix}-{p:02d}.png")


class CDP:
    def __init__(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="cdp-preview-")
        self.proc = subprocess.Popen(
            [CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={self.tmp}",
             "--disable-gpu", "--hide-scrollbars", "--no-first-run", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=5).read()
                break
            except Exception:
                time.sleep(0.25)
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/json/new?about:blank", method="PUT")
        with urllib.request.urlopen(req, timeout=10) as r:
            target = json.loads(r.read().decode("utf-8"))
        self.ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=120)
        self.counter = 0
        self.send("Page.enable")
        self.send("Runtime.enable")

    def send(self, method: str, params: dict | None = None) -> dict:
        self.counter += 1
        self.ws.send(json.dumps({"id": self.counter, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.counter:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def setup(self, width: int, height: int, mobile: bool, dsf: float) -> None:
        self.send("Emulation.setDeviceMetricsOverride",
                  {"width": width, "height": height, "deviceScaleFactor": dsf, "mobile": mobile})

    def goto(self, url: str, wait: float = 4.0) -> None:
        self.send("Page.navigate", {"url": url})
        time.sleep(wait)

    def js(self, expression: str, await_promise: bool = False):
        result = self.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": await_promise},
        )
        return result.get("result", {}).get("value")

    def rects(self, selectors: list[str]) -> list[dict]:
        raw = self.js(
            "JSON.stringify(" + json.dumps(selectors) + ".map(s=>{const el=document.querySelector(s);"
            "if(!el) return {sel:s,top:0,height:0}; const r=el.getBoundingClientRect();"
            "return {sel:s,top:Math.round(r.top+window.scrollY),height:Math.round(r.height)};}))"
        )
        return json.loads(raw)

    def clip(self, path: Path, x: int, y: int, width: int, height: int, scale: float = 1) -> None:
        shot = self.send("Page.captureScreenshot", {
            "format": "png", "captureBeyondViewport": True,
            "clip": {"x": x, "y": y, "width": width, "height": height, "scale": scale},
        })
        path.write_bytes(base64.b64decode(shot["data"]))
        print("  ", path.name, f"{width}x{height}@{scale}")

    def close(self) -> None:
        try:
            self.ws.close()
        except Exception:
            pass
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


def web_screens() -> None:
    index = (ROOT / "landingpage" / "index.html").as_uri()
    cdp = CDP()
    try:
        # Desktop
        cdp.setup(1440, 900, False, 1)
        cdp.goto(index)
        rects = {r["sel"]: r for r in cdp.rects([".hero", "#spiegel", "#stufenplan", "#vorlagen", "#angebot", "#fragen"])}
        for sel, name in (
            (".hero", "web-desktop-hero"),
            ("#spiegel", "web-desktop-spiegel"),
            ("#stufenplan", "web-desktop-stufenplan"),
            ("#vorlagen", "web-desktop-vorlagen"),
            ("#angebot", "web-desktop-angebot"),
        ):
            r = rects[sel]
            cdp.clip(OUT / f"{name}.png", 0, r["top"], 1440, min(r["height"], 1500))

        # Desktop checkout + widerruf (static pages)
        cdp.goto((ROOT / "landingpage" / "checkout.html").as_uri(), wait=2.0)
        # Ohne Backend zeigt checkout.js die Fehlermeldung und scrollt dorthin;
        # für den Screenshot ausblenden, Header fixieren und oben bleiben.
        cdp.js(
            "(()=>{const e=document.getElementById('checkout-error');"
            "if(e){e.hidden=true;e.textContent='';}"
            "const h=document.querySelector('.checkout-header');"
            "if(h){h.style.position='static';}"
            "window.scrollTo(0,0);})()"
        )
        # PayPal-Button fürs Vorschaubild mit dem PayPal-Testschlüssel rendern
        # (gleiche Optionen wie checkout.js); ohne Netz bleibt der Platz leer.
        cdp.js(
            "new Promise((resolve)=>{const s=document.createElement('script');"
            "s.src='https://www.paypal.com/sdk/js?client-id=test&currency=EUR&intent=capture&locale=de_DE&components=buttons&disable-funding=card,credit,paylater';"
            "s.onload=()=>{try{window.paypal.Buttons({fundingSource:window.paypal.FUNDING.PAYPAL,"
            "style:{shape:'pill',color:'gold',layout:'vertical',label:'paypal',height:48,tagline:false}}).render('#paypal-container');resolve('ok');}"
            "catch(e){resolve('err');}};"
            "s.onerror=()=>resolve('offline');"
            "setTimeout(()=>resolve('timeout'),6000);"
            "document.head.appendChild(s);})",
            await_promise=True,
        )
        for _ in range(30):
            if cdp.js("!!document.querySelector('#paypal-container iframe')"):
                break
            time.sleep(0.3)
        time.sleep(1.5)
        cdp.clip(OUT / "web-checkout.png", 0, 0, 1200, 1180)
        cdp.setup(1200, 900, False, 1)
        cdp.goto((ROOT / "landingpage" / "widerruf.html").as_uri(), wait=2.0)
        cdp.clip(OUT / "web-widerruf.png", 0, 0, 1200, 1300)

        # Mobile (true 390 CSS px, DSF 2 -> 780 px wide images)
        cdp.setup(390, 844, True, 2)
        cdp.goto(index, wait=4.5)
        rects = {r["sel"]: r for r in cdp.rects([".hero", "#stufenplan", "#angebot"])}
        for sel, name in ((".hero", "web-mobil-hero"), ("#stufenplan", "web-mobil-stufenplan"), ("#angebot", "web-mobil-angebot")):
            r = rects[sel]
            cdp.clip(OUT / f"{name}.png", 0, r["top"], 390, min(r["height"], 1500), scale=1)
    finally:
        cdp.close()


def main() -> int:
    print("Ebook-Seiten …")
    render_ebook()
    print("Extras …")
    render_extras()
    print("Website-Screenshots …")
    web_screens()
    print("Fertig:", len(list(OUT.glob('*.png'))), "Bilder")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
