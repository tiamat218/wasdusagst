# -*- coding: utf-8 -*-
"""Autocomplete-Erhebung 2026-12-21 (Google DE, Bing DE, Amazon DE).
Rohdaten -> autocomplete_2026-12-21.json ; kompakt -> autocomplete_2026-12-21.txt
"""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

GOOGLE_SEEDS = [
    # A. Schulangst / aengstliches Kind
    "schulangst", "schulangst was tun", "schulangst eltern", "schulangst kind",
    "schulangst grundschule", "schulangst pubertät", "schulangst symptome",
    "schulangst kind 10", "mein kind hat angst vor der schule",
    "mein kind hat angst vor der schule was tun", "kind angst vor schule",
    "kind will nicht in die schule angst", "kind traut sich nicht in die schule",
    "kind getraut sich nicht in die schule", "kind weint vor der schule",
    "kind bauchschmerzen vor der schule", "kind bauchschmerzen schule morgens",
    "kind übelkeit vor der schule", "mein kind klagt über bauchschmerzen vor der schule",
    "schulangst überwinden", "schulangst überwinden kind", "schulangst bewältigen",
    "angststörung kind schule", "kind angst vor lehrerin", "kind angst vor prüfung schule",
    "kind hat angst vor der schule", "mein kind weint morgens vor der schule",
    # B. Schulphobie / Trennungsangst
    "schulphobie", "schulphobie kind", "schulphobie symptome", "trennungsangst schule",
    "trennungsangst grundschule", "trennungsangst kind schule",
    "kind weint wenn ich es in die schule bringe",
    "kind will nicht in die schule grundschule", "kind geht nicht in die schule grundschule",
    "schulverweigerung grundschule", "schulverweigerung 1 klasse",
    "schulverweigerung 2 klasse", "schulangst 1 klasse", "schuleingewöhnung angst",
    # C. Schulschwaenzen / Teenager / Rueckzug
    "schulschwänzen", "mein kind schwänzt die schule", "mein kind schwänzt die schule was tun",
    "mein kind schwänzt", "mein sohn schwänzt die schule", "meine tochter schwänzt die schule",
    "teenager schwänzt schule", "jugendlicher schwänzt schule", "schulverweigerung teenager",
    "mein kind 15 geht nicht zur schule", "mein kind 14 geht nicht zur schule",
    "mein kind 16 geht nicht zur schule", "mein kind 13 geht nicht zur schule",
    "mein kind 12 geht nicht zur schule", "mein kind 17 geht nicht zur schule",
    "mein kind 11 geht nicht zur schule", "mein kind 10 geht nicht zur schule",
    "teenager geht nicht mehr zur schule", "jugendlicher geht nicht mehr zur schule",
    "mein sohn geht nicht mehr zur schule", "meine tochter geht nicht mehr zur schule",
    "sohn geht nicht zur schule", "tochter geht nicht zur schule",
    "mein kind geht nicht mehr aus dem haus", "teenager zieht sich zurück schule",
    "jugendlicher zieht sich zurück", "mein kind verkriecht sich",
    "mein kind bleibt nur im zimmer", "mein kind 14 zieht sich zurück",
    "mein kind ist abgetaucht", "mein kind rutscht ab", "mein kind ist auf der schiefen bahn",
    "mein sohn ist auf der schiefen bahn", "mein kind hängt nur am handy schule",
    # D. Mobbing
    "mein kind wird gemobbt", "mein kind wird gemobbt schule", "mein kind wird gemobbt was tun",
    "mein kind wird in der schule gemobbt", "mobbing schule kind will nicht mehr",
    "mobbing schule kind weigert sich", "mobbing schule kind geht nicht mehr",
    "mein kind wird gemobbt und will nicht in die schule",
    "kind wird gemobbt schulwechsel", "schulangst mobbing",
    # E. Ueberforderung / Leistungsdruck
    "mein kind ist überfordert schule", "kind überfordert mit schule",
    "mein kind ist überfordert mit der schule", "kind überfordert gymnasium",
    "mein kind ist auf dem gymnasium überfordert", "leistungsdruck schule kind",
    "mein kind steht unter druck schule", "mein kind ist faul schule",
    "mein kind ist unmotiviert schule", "mein kind hat keine lust auf schule",
    "mein kind hat keine lust mehr auf schule", "mein kind hasst die schule",
    "mein kind hasst schule", "kind will nicht lernen", "kind bleibt dem unterricht fern",
    "schulunlust", "schulunlust kind", "unterforderung schule kind",
    "hochbegabung schule kind geht nicht",
    # F. ADHS / Autismus
    "adhs schule kind geht nicht", "adhs schulverweigerung", "adhs schulangst",
    "ads schule verweigert", "autismus schule kind geht nicht", "autismus schulverweigerung",
    "autistisches kind schule verweigert", "neurodivers kind schule",
    # G. System / Behoerden / Kernsaetze
    "schulverweigerung", "schulverweigerung eltern", "schulverweigerung hilfe",
    "schulverweigerung was tun", "schulverweigerung ursachen", "schulverweigerung was hilft",
    "schulverweigerung erfahrungen", "schulverweigerung forum",
    "schulverweigerung jugendamt", "schulverweigerung bußgeld", "schulverweigerung attest",
    "schulverweigerung schule wechseln", "schulverweigerung klinik",
    "schulverweigerung stationär", "schulverweigerung therapie",
    "schulverweigerung elterncoaching", "schulverweigerung buch",
    "schulverweigerung buch eltern", "schulabsentismus", "schulabsentismus eltern",
    "schulabsentismus ursachen", "schulabsentismus was tun",
    "schulverweigerung hilfe für eltern", "mein kind verweigert die schule",
    "mein kind verweigert schule was tun", "mein kind geht nicht mehr zur schule was tun",
    "mein kind geht nicht zur schule was tun", "mein kind will nicht mehr zur schule",
    "mein kind will nicht mehr in die schule", "mein kind will nicht zur schule",
    "mein kind will nicht in die schule", "mein kind will plötzlich nicht mehr zur schule",
    "mein kind geht plötzlich nicht mehr zur schule",
    "mein kind geht nach den ferien nicht mehr zur schule",
    "mein kind geht nach den ferien nicht in die schule",
    "mein kind geht morgens nicht aus dem bett", "mein kind kommt morgens nicht aus dem bett",
    "mein kind geht nicht zur schule krankschreiben", "kind krankschreiben schulangst",
    "attest für schule angst", "schulangst attest", "schulverweigerung eltern forum",
    "mein kind bleibt zuhause", "mein kind bleibt zu hause schule",
    "schulpflicht kind will nicht", "schule schwänzen strafe",
    "mein kind geht nicht mehr zur schule", "mein kind geht nicht zur schule",
    # H. Eltern / Zielgruppe / Angebote
    "alleinerziehend schulverweigerung", "alleinerziehend kind will nicht zur schule",
    "vater kind will nicht zur schule", "mutter kind will nicht zur schule",
    "schulverweigerung vater", "schulverweigerung mutter", "schuldgefühle schulverweigerung",
    "elterncoaching schulangst", "schulangst seminar", "schulangst webinar",
    "schulangst kurs", "schulangst coaching", "schulverweigerung coaching kosten",
    "schulangst buch", "schulangst buch eltern", "kind wieder an schule gewöhnen",
    "wieder in die schule nach angst", "zurück in die schule nach angst",
    "stufenplan schulangst", "schulangst wochenplan", "exposition schulangst kind",
    # I. Rand / Kontrast
    "schulmüdigkeit", "schulverdrossenheit", "schulbummelant", "schulverweigerer",
    "kind will nicht in den kindergarten", "mein kind ist schulreif",
    "kontaktabbruch eltern",
]

BING_SEEDS = [
    "mein kind geht nicht mehr zur schule", "mein kind will nicht zur schule",
    "mein kind schwänzt die schule", "schulangst", "schulangst was tun",
    "schulangst eltern", "schulverweigerung", "schulverweigerung eltern",
    "schulabsentismus", "schulphobie", "trennungsangst schule",
    "mein kind wird gemobbt schule", "mein kind ist überfordert schule",
    "mein kind hat keine lust auf schule", "adhs schulverweigerung",
    "autismus schulverweigerung", "mein kind 15 geht nicht zur schule",
    "mein sohn geht nicht mehr zur schule", "meine tochter geht nicht mehr zur schule",
    "mein kind rutscht ab", "mein kind zieht sich zurück", "mein kind ist faul",
    "mein kind ist unmotiviert", "kind wieder an schule gewöhnen",
    "schulverweigerung was tun", "schulverweigerung jugendamt", "schulverweigerung bußgeld",
    "schulangst buch", "schulangst coaching", "schulangst überwinden kind",
    "kind bauchschmerzen vor der schule", "kind weint vor der schule",
    "mein kind hasst die schule", "mein kind verweigert die schule",
    "alleinerziehend schulverweigerung", "schulverweigerung grundschule",
    "schulverweigerung teenager", "mein kind bleibt im zimmer",
    "mein kind geht nicht mehr aus dem haus",
]

AMAZON_SEEDS = [
    "schulangst", "schulangst kinder", "schulangst eltern", "schulangst buch",
    "schulverweigerung", "schulverweigerung eltern", "schulverweigerung buch",
    "schulabsentismus", "schulphobie", "trennungsangst", "trennungsangst kinder",
    "mobbing schule", "mobbing kinder", "mein kind geht nicht zur schule",
    "mein kind will nicht zur schule", "kind will nicht zur schule",
    "schulunlust", "schulmüdigkeit", "überforderung schule", "leistungsdruck kinder",
    "adhs schule", "autismus schule", "hochbegabung kinder", "schul angst",
    "angststörung kinder", "ratgeber schule", "erziehungsratgeber", "pubertät",
    "jugendliche depression", "schulwechsel", "heimschule", "unschooling",
]


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "de-DE,de;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def google(q):
    url = ("https://suggestqueries.google.com/complete/search?client=firefox&hl=de&gl=de&q="
           + urllib.parse.quote(q))
    data = json.loads(get(url))
    return data[1] if len(data) > 1 else []


def bing(q):
    url = "https://api.bing.com/osjson.aspx?query=" + urllib.parse.quote(q) + "&market=de-DE"
    data = json.loads(get(url))
    return data[1] if len(data) > 1 else []


def amazon(q):
    url = ("https://completion.amazon.de/api/2017/suggestions?mid=A1PA6795UKMFR9&alias=stripbooks"
           "&prefix=" + urllib.parse.quote(q) +
           "&site-variant=desktop&client-info=amazon-search-ui&limit=11&fb=1"
           "&suggestion-type=KEYWORD&page-type=Gateway&lop=de_DE")
    data = json.loads(get(url))
    return [s.get("value") for s in data.get("suggestions", [])]


def main():
    out = {"fetched": "2026-12-21", "google": {}, "bing": {}, "amazon": {}}
    for q in GOOGLE_SEEDS:
        try:
            out["google"][q] = google(q)
        except Exception as e:  # noqa
            out["google"][q] = ["ERROR: %s" % e]
        time.sleep(0.15)
    for q in BING_SEEDS:
        try:
            out["bing"][q] = bing(q)
        except Exception as e:  # noqa
            out["bing"][q] = ["ERROR: %s" % e]
        time.sleep(0.15)
    for q in AMAZON_SEEDS:
        try:
            out["amazon"][q] = amazon(q)
        except Exception as e:  # noqa
            out["amazon"][q] = ["ERROR: %s" % e]
        time.sleep(0.15)

    here = __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0]
    with open(here + "/autocomplete_2026-12-21.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(here + "/autocomplete_2026-12-21.txt", "w", encoding="utf-8") as f:
        for engine in ("google", "bing", "amazon"):
            f.write("\n===== %s =====\n" % engine.upper())
            for q, sugg in out[engine].items():
                f.write("[%s] -> %s\n" % (q, " | ".join(sugg)))
    print("done", {k: len(v) for k, v in out.items() if isinstance(v, dict)})


if __name__ == "__main__":
    main()
