#!/usr/bin/env python3
"""One-time assisted setup for already-filtered public MediaMarkt/Saturn listing URLs.

Browser clicks are done by the user, not simulated. Only URLs that retain a
recognizable 0%-financing filter AND ascending price sort are saved.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlparse, parse_qsl, unquote_plus
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "local-data"
CONFIG = DATA / "shop-urls.json"
BASES = {
    "MediaMarkt": "https://www.mediamarkt.de/de/search.html?query=ddr5",
    "Saturn": "https://www.saturn.de/de/search.html?query=ddr5",
}

def valid(url, name):
    """Fail closed: only same-shop query + DDR5 + specific financing + cheapest-first."""
    p = urlparse(url)
    allowed = urlparse(BASES[name])
    if p.scheme != "https" or p.netloc != allowed.netloc or p.path != "/de/search.html":
        return False, "Nicht die erwartete Suchseite"
    parts = dict(parse_qsl(p.query, keep_blank_values=True))
    if parts.get("query", "").strip().lower() != "ddr5":
        return False, "Suchbegriff DDR5 fehlt"
    if not re.search(r"currentprice\s*\+?\s*asc|price_asc", (parts.get("sort","") + " " + p.query), re.I):
        return False, "Sortierung Preis aufsteigend fehlt in der Adresse"
    campaign = " ".join(v for k, v in parts.items() if re.search(r"campaign|finanz|interest|filter", k, re.I))
    campaign = unquote_plus(campaign)
    if not re.search(r"0\s*%\s*finanzierung|0[_\s]*prozent.*finanzierung|zinsfrei", campaign, re.I):
        return False, "0%-Finanzierungsfilter ist in der Adresse nicht eindeutig erkennbar"
    return True, "OK"

def main():
    DATA.mkdir(exist_ok=True)
    try:
        existing=json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        existing={}
    print("\nEINMALIGE EINRICHTUNG")
    print("Pro Shop: Cookie-Dialog schliessen, '0% Finanzierung' anklicken,")
    print("danach 'Preis aufsteigend' waehlen. Danach im schwarzen Fenster ENTER.")
    print("Es wird kein Kauf oder Kreditantrag gestartet.\n")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, channel="chrome")
        page = browser.new_page(locale="de-DE", viewport={"width": 1400, "height": 900})
        try:
            for retailer, base in BASES.items():
                print("\n### " + retailer)
                try:
                    page.goto(base, wait_until="domcontentloaded", timeout=35000)
                except Exception as e:
                    print("Shop konnte nicht vollstaendig geladen werden:",str(e)[:150])
                while True:
                    print("Bitte im sichtbaren Browser erst 0%-Filter und Preis aufsteigend setzen.")
                    choice=input("Dann HIER ENTER druecken (oder 's' + ENTER zum Ueberspringen): ").strip().lower()
                    if choice == "s":
                        break
                    url = page.url
                    ok, reason=valid(url, retailer)
                    if ok:
                        existing[retailer]=url
                        CONFIG.write_text(json.dumps(existing,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
                        print(retailer + ": Gefilterte Suchadresse gespeichert.")
                        break
                    print(retailer + ": NICHT gespeichert: " + reason)
                    print("Der Browser muss die aktiven Filter in der URL tragen.")
                    print("Tipp: Die Reihenfolge '0% Finanzierung' und DANACH 'Preis aufsteigend'.")
                    answer=input("Nochmal probieren [ENTER] oder Shop ueberspringen [s]?: ").strip().lower()
                    if answer == "s":
                        break
        except KeyboardInterrupt:
            print("Einrichtung abgebrochen.")
        finally:
            browser.close()
    print("\nEinrichtung abgeschlossen. Nun windows-starten.bat starten.")
    print("Nur gespeicherte Filteradressen werden automatisch durchsucht.")

if __name__=="__main__":
    main()
