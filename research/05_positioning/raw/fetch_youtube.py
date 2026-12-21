# -*- coding: utf-8 -*-
"""YouTube-Suchtreffer 2026-12-21: Titel, Kanal, Views, Alter, Laenge (DE).
Rohdaten -> youtube_search_2026-12-21.json / .txt
"""
import json
import re
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

QUERIES = [
    "mein kind geht nicht mehr zur schule",
    "mein kind will nicht zur schule",
    "mein kind geht nicht zur schule",
    "kind will nicht zur schule",
    "schulangst kind",
    "schulangst eltern",
    "schulangst was tun",
    "schulangst überwinden",
    "kind angst vor schule",
    "angst vor der schule",
    "schulangst grundschule",
    "schulverweigerung",
    "schulverweigerung eltern",
    "schulverweigerung was tun",
    "schulabsentismus",
    "schulphobie",
    "trennungsangst schule",
    "mein kind schwänzt die schule",
    "schule schwänzen",
    "schulverweigerung teenager",
    "mein kind wird gemobbt",
    "mobbing schule",
    "mein kind ist überfordert schule",
    "mein kind hasst die schule",
    "kind will nicht lernen",
    "adhs schulverweigerung",
    "autismus schulverweigerung",
    "mein kind 15 geht nicht zur schule",
    "teenager geht nicht zur schule",
    "kind zieht sich zurück",
    "schulangst buch",
    "schulangst coaching",
    "schulangst seminar",
    "schulangst webinar",
    "schulverweigerung hilfe für eltern",
    "eltern schulverweigerung",
    "mein kind ist faul",
    "schulangst besprechen",
    "wieder in die schule gehen angst",
    "schulangst stufenplan",
]


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "de-DE,de;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def extract_initial_data(html):
    idx = html.find("ytInitialData = ")
    if idx < 0:
        return None
    start = idx + len("ytInitialData = ")
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(html[start:])
    return obj


def walk(obj, key, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            walk(v, key, out)
    elif isinstance(obj, list):
        for v in obj:
            walk(v, key, out)


def txt(x):
    if not isinstance(x, dict):
        return x or ""
    if "simpleText" in x:
        return x["simpleText"]
    if "runs" in x:
        return "".join(r.get("text", "") for r in x["runs"])
    return ""


def parse_views(s):
    # "98.971 Aufrufe" / "1,2 Mio. Aufrufe" / "keine"
    s = (s or "").replace("Aufrufe", "").replace("Aufruf", "").strip()
    if not s or s.lower() in ("keine", "kein"):
        return 0
    m = re.match(r"([\d.,]+)\s*(Mio\.?|Tsd\.?|K|M)?", s)
    if not m:
        return 0
    num = m.group(1)
    unit = m.group(2) or ""
    if unit:
        num = num.replace(".", "").replace(",", ".")
        try:
            v = float(num)
        except ValueError:
            return 0
        if unit.startswith("Mio"):
            v *= 1_000_000
        elif unit.startswith("Tsd"):
            v *= 1_000
        elif unit in ("K",):
            v *= 1_000
        elif unit in ("M",):
            v *= 1_000_000
        return int(v)
    digits = re.sub(r"[^\d]", "", num)
    return int(digits) if digits else 0


def search(q):
    url = ("https://www.youtube.com/results?search_query=" + urllib.parse.quote(q)
           + "&hl=de&gl=DE")
    html = get(url)
    data = extract_initial_data(html)
    if data is None:
        return {"error": "no ytInitialData", "videos": [], "shorts": []}
    vids = []
    walk(data, "videoRenderer", vids)
    shorts = []
    walk(data, "shortsLockupViewModel", shorts)
    out = []
    for v in vids:
        vid = v.get("videoId")
        title = txt(v.get("title", {}))
        views_raw = txt(v.get("viewCountText", {}))
        if not views_raw and v.get("viewCountText", {}).get("runs"):
            views_raw = txt(v.get("viewCountText", {}))
        owner = txt(v.get("ownerText", {})) or txt(v.get("longBylineText", {}))
        pub = txt(v.get("publishedTimeText", {}))
        length = txt(v.get("lengthText", {}))
        out.append({
            "videoId": vid,
            "title": title,
            "channel": owner,
            "viewsRaw": views_raw,
            "views": parse_views(views_raw),
            "published": pub,
            "length": length,
            "url": "https://www.youtube.com/watch?v=%s" % vid if vid else "",
        })
    return {"videos": out, "shortsCount": len(shorts)}


def main():
    res = {"fetched": "2026-12-21", "queries": {}}
    for q in QUERIES:
        try:
            res["queries"][q] = search(q)
        except Exception as e:  # noqa
            res["queries"][q] = {"error": str(e), "videos": []}
        time.sleep(0.4)
    here = __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0]
    with open(here + "/youtube_search_2026-12-21.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    with open(here + "/youtube_search_2026-12-21.txt", "w", encoding="utf-8") as f:
        for q, r in res["queries"].items():
            f.write("\n### %s  (shorts im Ergebnis: %s)\n" % (q, r.get("shortsCount", "-")))
            if r.get("error"):
                f.write("  ERROR: %s\n" % r["error"])
            for v in r.get("videos", [])[:20]:
                f.write("  %9d | %-28s | %-14s | %s | %s\n" % (
                    v["views"], (v["channel"] or "")[:28], (v["published"] or "")[:14],
                    (v["title"] or "")[:95], v["videoId"] or ""))
    print("done", len(res["queries"]))


if __name__ == "__main__":
    main()
