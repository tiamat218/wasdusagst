# -*- coding: utf-8 -*-
"""Amazon.de Buchsuche (i=stripbooks) 2026-12-21: Ergebniszahl + Top-16-Titel.
Rohdaten -> amazon_search_2026-12-21.json / .txt
"""
import html as H
import json
import re
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

QUERIES = [
    "schulverweigerung",
    "schulangst",
    "schulangst kinder",
    "schulangst buch",
    "schulangst eltern",
    "schulabsentismus",
    "mein kind geht nicht zur schule",
    "mein kind will nicht zur schule",
    "kind will nicht zur schule",
    "trennungsangst kinder",
    "mobbing schule",
    "mein kind ist faul",
    "hochbegabung schule",
    "adhs schule",
    "wenn schule nicht mehr geht",
    "schulverweigerung eltern",
]


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "de-DE,de;q=0.9",
        "Accept": "text/html,application/xhtml+xml",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def clean(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def parse(html):
    total = None
    m = re.search(r"von\s*([\d.,]+)\s*Ergebnissen", html)
    if m:
        total = m.group(1)
    starts = [m.start() for m in re.finditer(r'data-component-type="s-search-result"', html)]
    items = []
    for i, st in enumerate(starts[:16]):
        b = html[max(0, st - 500): (starts[i + 1] if i + 1 < len(starts) else st + 60000)]
        t = re.search(r'<h2 aria-label="([^"]+)"', b)
        pr = re.search(r'data-cy="price-recipe".*?a-offscreen">([^<]+)</span>', b, re.S)
        rt = re.search(r"([\d,]+) von 5 Sternen", b)
        rv = re.search(r'aria-label="([\d.]+) Bewertung', b)
        au = re.search(r"a-row a-size-base a-color-secondary[^>]*>(.*?)</div>", b, re.S)
        fmt = re.search(r'class="a-size-base a-color-secondary a-text-normal">([^<]+)<', b)
        items.append({
            "title": H.unescape(t.group(1)) if t else "",
            "price": pr.group(1).strip() if pr else "",
            "rating": rt.group(1) if rt else "",
            "reviews": rv.group(1) if rv else "",
            "byline": clean(au.group(1)) if au else "",
            "format": fmt.group(1).strip() if fmt else "",
        })
    return {"totalResults": total, "items": items}


def main():
    out = {"fetched": "2026-12-21", "source": "amazon.de/s?k=<q>&i=stripbooks", "queries": {}}
    for q in QUERIES:
        url = "https://www.amazon.de/s?k=" + urllib.parse.quote(q) + "&i=stripbooks&language=de_DE"
        try:
            res = parse(get(url))
        except Exception as e:  # noqa
            res = {"error": str(e), "items": []}
        out["queries"][q] = res
        print(q, res.get("totalResults"), len(res.get("items", [])), res.get("error", ""))
        time.sleep(2.5)
    here = __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0]
    with open(here + "/amazon_search_2026-12-21.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(here + "/amazon_search_2026-12-21.txt", "w", encoding="utf-8") as f:
        for q, r in out["queries"].items():
            f.write("\n### %s  [Treffer gesamt: %s]\n" % (q, r.get("totalResults", "-")))
            if r.get("error"):
                f.write("  ERROR: %s\n" % r["error"])
            for i, it in enumerate(r.get("items", []), 1):
                f.write("  %2d. %s | %s | %s Sterne / %s Bew. | %s\n" % (
                    i, it["title"][:120], it["price"], it["rating"] or "-", it["reviews"] or "-", it["byline"][:60]))
    print("done", len(out["queries"]))


if __name__ == "__main__":
    main()
