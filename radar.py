#!/usr/bin/env python3
"""Conservative, zero-cost public webpage monitor. No purchase/credit actions."""
import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse, urljoin, quote

import requests
from bs4 import BeautifulSoup

STATE = Path("state.json")
TIMEOUT = 15
CYBERPORT_URL = "https://www.cyberport.de/gaming/gaming-pcs.html?sortBy=PRD-2B1T_de_price_asc&range%5Bfacets.Arbeitsspeicher.valuesDisplayOrder%5D=22%3A&range%5Bfacets.Gesamtkapazit%25c3%25a4tMassenspeicher.valuesDisplayOrder%5D=43%3A&refinementList%5Bfacets.Grafikchip.values%5D%5B0%5D=Radeon%20RX%209070%20XT&refinementList%5Bfacets.Grafikchip.values%5D%5B1%5D=GeForce%20RTX%205090&refinementList%5Bfacets.Grafikchip.values%5D%5B2%5D=GeForce%20RTX%205070%20Ti&refinementList%5Bfacets.Grafikchip.values%5D%5B3%5D=GeForce%20RTX%205080&refinementList%5Bfacets.Grafikchip.values%5D%5B4%5D=GeForce%20RTX%205070"
CYBERPORT_INTERVAL = 15 * 60
CYBERPORT_BLOCK_COOLDOWN = 6 * 60 * 60
NBB_URL = "https://www.notebooksbilliger.de/produkte/gaming?zsorting=niedrigster_preis_zuerst&grafikkarte=grafikkarte__%23__geforce_rtx_5070,grafikkarte__%23__geforce_rtx_5070ti,grafikkarte__%23__geforce_rtx_5080,grafikkarte__%23__geforce_rtx_5090,grafikkarte__%23__geforce_rtx_5060&produkttyp=propertygroupname__%23__pc,propertygroupname__%23__notebooks&arbeitsspeicher=28-128"
NBB_INTERVAL = 15 * 60
NBB_BLOCK_COOLDOWN = 6 * 60 * 60
CASEKING_URL = "https://www.caseking.de/pc-systeme?prefn1=pim_graphics_card_in_system&prefv1=NVIDIA+GeForce+RTX+5070%7CNVIDIA+GeForce+RTX+5070+Ti%7CNVIDIA+GeForce+RTX+5080%7CNVIDIA+GeForce+RTX+5090%7CAMD+Radeon+RX+9070+XT&prefn2=pim_memory_type&prefv2=DDR5&srule=Price+Ascending&page=1"
CASEKING_INTERVAL = 15 * 60
CASEKING_BLOCK_COOLDOWN = 6 * 60 * 60
SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (compatible; GamingPCDealRadar/1.0; price-monitor; no-login)",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.6",
})
LOG = logging.getLogger("radar")
EURO = re.compile(r"(?:€\s*)?(\d{1,2}(?:[.\s]\d{3})+|\d{3,4})(?:,\d{2})?\s*(?:€|EUR)?", re.I)
GPU = re.compile(r"(?<!\d)(?:RTX\s*50(?:70(?:\s*Ti)?|80|90)|RX\s*9070(?:\s*XT)?)(?!\d)", re.I)
RAM = re.compile(r"\b(?:32|48|64|96|128)\s*GB\b.{0,30}\bDDR\s*5\b|\bDDR\s*5\b.{0,30}\b(?:32|48|64|96|128)\s*GB\b", re.I)
CPU = re.compile(r"\b(?:Ryzen\s*(?:5|7|9)\s*\d{4,5}[A-Z0-9]*|Core\s*(?:i[579][-\s]?\d{4,5}[A-Z]*|Ultra\s*[579]\s*\d{3}[A-Z]*))\b", re.I)
SSD = re.compile(r"\b(?:[1248]\s*TB|(?:500|512|960|1000|2000)\s*GB)\b.{0,25}\b(?:SSD|NVMe)\b", re.I)
ZERO = re.compile(r"(?:0(?:[,.]0+)?\s*%\s*(?:effektiver\s*Jahreszins|eff\.\s*Jahreszins|Finanzierung)|zinsfrei(?:e|en|er|es)?\s*Finanzierung)", re.I)
MONTHS = re.compile(r"\b(24|30|36|40|48|60)\s*(?:Monate|Monaten|Monatsraten|Raten)\b", re.I)
PRODUCT_PATH = re.compile(r"/(?:product|produkt|p|de/product|gaming-pc|artikel|pc-systeme|gaming-pcs)/", re.I)

# Public discovery pages: not all vendors permit automated access.
# Do not assume missing results = no deals. No login, captchas, or bypass.
SOURCES = [
    # These accessible public pages belong to the separate cloud scanner.
    # MediaMarkt and Saturn are monitored by local_browser.py on Windows.
    ("Alternate", "https://www.alternate.de/listing.xhtml?q=gaming+pc+rtx+5070"),
    ("Amazon", "https://www.amazon.de/s?k=gaming+pc+rtx+5070+32gb+ddr5"),
    ("CSL", "https://www.csl-computer.com/catalogsearch/result/?q=rtx+5070"),
    ("MIFCOM", "https://www.mifcom.de/search?query=rtx%205070"),
    ("Dubaro", "https://www.dubaro.de/"),
    ("Memory PC", "https://www.memorypc.de/"),
    # Cyberport uses scan_cyberport with low request rate.
    # notebooksbilliger uses the user-supplied URL and scan_nbb.
]

def fetch(url):
    try:
        res = SESSION.get(url, timeout=TIMEOUT, allow_redirects=True)
        res.raise_for_status()
        if "text/html" not in res.headers.get("content-type", ""):
            return None
        return BeautifulSoup(res.text[:2_500_000], "html.parser")
    except requests.RequestException as exc:
        LOG.warning("Page inaccessible %s: %s", url, exc)
        return None

def structured_products(soup):
    found=[]
    for node in soup.select('script[type="application/ld+json"]'):
        try:
            data=json.loads(node.string or node.get_text())
        except (ValueError,TypeError):
            continue
        def walk(v):
            if isinstance(v,list):
                for it in v: yield from walk(it)
            elif isinstance(v,dict):
                if str(v.get("@type","")).lower() in ("product","https://schema.org/product"):
                    yield v
                for it in v.values(): yield from walk(it)
        found.extend(walk(data))
    return found

def product_from_listing(soup, page_url):
    result=[]
    for item in structured_products(soup):
        url = item.get("url") or page_url
        if not isinstance(url,str): continue
        if "://" not in url: url=urljoin(page_url,url)
        name=str(item.get("name") or "")
        if GPU.search(name):
            result.append(url)
    # Product cards are candidates only; every alert must pass product-page checks.
    for a in soup.select("a[href]"):
        text=a.get_text(" ",strip=True)
        if GPU.search(text) and (len(text)<400):
            target=urljoin(page_url,a.get("href",""))
            if urlparse(target).netloc == urlparse(page_url).netloc and PRODUCT_PATH.search(urlparse(target).path):
                result.append(target)
    return list(dict.fromkeys(result))[:12]

def parse_price(txt):
    if not txt: return None
    s=str(txt).strip().replace("\xa0","").replace(" ","")
    m=re.search(r"(\d{1,2}(?:\.\d{3})+|\d{3,4})(?:,(\d{2}))?", s)
    if not m: return None
    value=float(m.group(1).replace(".","") + "." + (m.group(2) or "00"))
    return round(value,2) if 100 <= value <= 2500 else None

def find_product(soup):
    for p in structured_products(soup):
        name=str(p.get("name") or "")
        details=str(p.get("description") or "")
        offers=p.get("offers") or {}
        if isinstance(offers,list): offers=next((x for x in offers if isinstance(x,dict)),{})
        price=parse_price(offers.get("price")) if isinstance(offers,dict) else None
        availability=str(offers.get("availability") or "") if isinstance(offers,dict) else ""
        return {"name":name,"description":details,"price":price,"availability":availability}
    return {}

def check_offer(url, vendor):
    soup=fetch(url)
    if soup is None: return None
    raw=soup.get_text(" ",strip=True)
    metadata=find_product(soup)
    name=metadata.get("name") or (soup.title.get_text(" ",strip=True) if soup.title else "")
    full=(name+" "+metadata.get("description","")+" "+raw[:50000])
    if vendor == "notebooksbilliger" and re.search(r"\b(?:notebook|laptop|mobile)\b", name, re.I): return None
    # Exact hardware must appear and must be corroborated by product details.
    gpu=GPU.search(full)
    ram=RAM.search(full)
    cpu=CPU.search(full)
    if not all((gpu,ram,cpu)):
        return None
    price=metadata.get("price")
    if price is None:
        # Without a reliable product-linked price no alert.
        return None
    if price > 2100: return None
    availability=metadata.get("availability","")
    if availability and re.search(r"OutOfStock|SoldOut|Discontinued|PreOrder",availability,re.I): return None
    # A true 0% offer is often customer-specific (Amazon) or not valid for this exact item.
    # Require explicit 0% annual interest AND >=24 months on the product detail text;
    # broad financing banners alone do not prove eligibility.
    finance_text=raw[:50000]
    zero=bool(ZERO.search(finance_text))
    terms=[int(x) for x in MONTHS.findall(finance_text)]
    months=max(terms) if terms else None
    # "Exceptional" >2000 cannot be ranked automatically: suppress it.
    if price > 2000: return None
    # Deliberately never sends automatic "verified financing" alerts: even a
    # banner plus term may not prove item or customer eligibility.
    # Instead records candidates for later inspection.
    return {
        "vendor":vendor,"url":url,"name":name[:180],
        "price":price,"gpu":gpu.group(0),"cpu":cpu.group(0),
        "ram":ram.group(0),"ssd":(SSD.search(full).group(0) if SSD.search(full) else "unbestätigt"),
        "page_zero_percent":zero,"page_months":months,
        "availability":availability or "nicht unabhängig bestätigt",
        "verified_financing":False,
        "seen_at":datetime.now(timezone.utc).isoformat()
    }


def cyberport_products(soup):
    """Fingerprint PDP cards from listing, not whole page HTML."""
    found = {}
    for a in soup.select('a[href*="/pdp/"]'):
        href = urljoin("https://www.cyberport.de", a.get("href", "")).split("?")[0]
        if urlparse(href).netloc != "www.cyberport.de":
            continue
        card = a.find_parent(["article", "li"]) or a.parent
        label = " ".join((a.get_text(" ", strip=True), card.get_text(" ", strip=True)[:350] if card else ""))
        if not GPU.search(label + " " + href.replace("-", " ")):
            continue
        found[href] = hashlib.sha256(label[:550].encode()).hexdigest()[:20]
    return dict(list(found.items())[:80])


def scan_cyberport(state, candidates):
    """Fetch listing every 15m; detail pages only for changes; respect 403 cooldown."""
    now = datetime.now(timezone.utc)
    watch = state.setdefault("cyberport_watch", {})
    last = watch.get("checked_at")
    if last:
        try:
            if (now - datetime.fromisoformat(last)).total_seconds() < CYBERPORT_INTERVAL:
                return
        except ValueError:
            pass
    retry_at = watch.get("retry_after")
    if retry_at:
        try:
            if now < datetime.fromisoformat(retry_at):
                return
        except ValueError:
            pass
    watch["checked_at"] = now.isoformat()
    try:
        res = SESSION.get(CYBERPORT_URL, timeout=TIMEOUT, allow_redirects=True)
    except requests.RequestException as exc:
        watch["status"] = "network_error"
        LOG.warning("Cyberport unavailable: %s", str(exc)[:120])
        return
    if res.status_code in (403, 429):
        watch["status"] = "blocked"
        watch["retry_after"] = (now + timedelta(seconds=CYBERPORT_BLOCK_COOLDOWN)).isoformat()
        LOG.warning("Cyberport HTTP %s, pause 6h; no bypass.", res.status_code)
        return
    if res.status_code != 200 or "text/html" not in res.headers.get("content-type", ""):
        watch["status"] = f"http_{res.status_code}"
        return
    soup = BeautifulSoup(res.text[:2_500_000], "html.parser")
    if any(v in soup.get_text(" ", strip=True)[:1800].lower() for v in
           ("sorry, you have been blocked", "attention required", "access denied")):
        watch["status"] = "blocked"
        watch["retry_after"] = (now + timedelta(seconds=CYBERPORT_BLOCK_COOLDOWN)).isoformat()
        return
    cards = cyberport_products(soup)
    if not cards:
        watch["status"] = "no_visible_products"
        LOG.warning("Cyberport: no parsable PDP cards; previous baseline unchanged.")
        return
    previous = watch.get("cards", {})
    changed = [url for url, fingerprint in cards.items() if previous.get(url) != fingerprint]
    pending = list(dict.fromkeys([u for u in watch.get("pending", []) if u in cards] + changed))
    watch["cards"] = cards
    watch["status"] = "ok"
    watch["visible_products"] = len(cards)
    watch["changed_products"] = len(changed)
    watch["pending"] = pending[3:]
    LOG.info("Cyberport: %d visible, %d changed, %d queued; max 3 PDP checks", len(cards), len(changed), len(pending))
    for url in pending[:3]:
        data = check_offer(url, "Cyberport")
        if data:
            key = hashlib.sha256(url.encode()).hexdigest()[:20]
            candidates[key] = data
    # No alert without independently confirmed zero-percent 24m financing.



def nbb_listing_products(soup):
    """Only candidate desktop-PC cards with RTX 5070+; exclude laptops and 5060."""
    found = {}
    for a in soup.select("a[href]"):
        target = urljoin("https://www.notebooksbilliger.de", a.get("href", "")).split("#")[0]
        parsed = urlparse(target)
        if parsed.netloc not in ("www.notebooksbilliger.de", "notebooksbilliger.de"):
            continue
        if not (re.search(r"/(?:product|produkte|pc|gaming|\d{6,})", parsed.path, re.I)):
            continue
        ancestor = a.find_parent(["article", "li"]) or a.parent
        label = " ".join((a.get_text(" ", strip=True), ancestor.get_text(" ", strip=True)[:350] if ancestor else ""))
        if not GPU.search(label):
            continue
        # Avoid standalone graphics cards, gaming notebooks, and RTX 5060.
        if re.search(r"\b(?:notebook|laptop|grafikkarte\s*(?:oc|mit|8|12|16)|mobile|geforce\s*rtx\s*5060)\b", label, re.I):
            continue
        if not re.search(r"\b(?:gaming[\s-]*pc|desktop|tower|komplett[\s-]*pc|pc[\s-]*system|rechner)\b", label, re.I):
            continue
        if target.rstrip("/") == NBB_URL.split("?")[0]:
            continue
        found[target] = hashlib.sha256(label[:550].encode()).hexdigest()[:20]
    return dict(list(found.items())[:80])


def scan_nbb(state, candidates):
    """Poll filtered NBB URL every 15m; inspect up to 3 changed cards per scan."""
    now = datetime.now(timezone.utc)
    watch = state.setdefault("nbb_watch", {})
    last = watch.get("checked_at")
    if last:
        try:
            if (now - datetime.fromisoformat(last)).total_seconds() < NBB_INTERVAL:
                return
        except ValueError:
            pass
    retry_at = watch.get("retry_after")
    if retry_at:
        try:
            if now < datetime.fromisoformat(retry_at):
                return
        except ValueError:
            pass
    watch["checked_at"] = now.isoformat()
    try:
        res = SESSION.get(NBB_URL, timeout=TIMEOUT, allow_redirects=True)
    except requests.RequestException as exc:
        watch["status"] = "network_error"
        LOG.warning("NBB listing unavailable: %s", str(exc)[:120])
        return
    if res.status_code in (403, 429):
        watch["status"] = "blocked"
        watch["retry_after"] = (now + timedelta(seconds=NBB_BLOCK_COOLDOWN)).isoformat()
        LOG.warning("NBB HTTP %s, pause 6h; no bypass.", res.status_code)
        return
    if res.status_code != 200 or "text/html" not in res.headers.get("content-type", ""):
        watch["status"] = f"http_{res.status_code}"
        return
    soup = BeautifulSoup(res.text[:2_500_000], "html.parser")
    if any(v in soup.get_text(" ", strip=True)[:1800].lower() for v in
           ("sorry, you have been blocked", "attention required", "access denied")):
        watch["status"] = "blocked"
        watch["retry_after"] = (now + timedelta(seconds=NBB_BLOCK_COOLDOWN)).isoformat()
        return
    cards = nbb_listing_products(soup)
    if not cards:
        watch["status"] = "no_visible_desktop_cards"
        LOG.warning("NBB listing: no desktop product cards found; baseline unchanged.")
        return
    previous = watch.get("cards", {})
    changed = [url for url, fingerprint in cards.items() if previous.get(url) != fingerprint]
    pending = list(dict.fromkeys([u for u in watch.get("pending", []) if u in cards] + changed))
    watch["cards"] = cards
    watch["status"] = "ok"
    watch["visible_desktop_products"] = len(cards)
    watch["changed_products"] = len(changed)
    watch["pending"] = pending[3:]
    LOG.info("NBB: %d desktop candidates, %d changed, %d queued", len(cards), len(changed), len(pending))
    for url in pending[:3]:
        data = check_offer(url, "notebooksbilliger")
        if data:
            key = hashlib.sha256(url.encode()).hexdigest()[:20]
            candidates[key] = data
    # The listing is not a financing guarantee; automatic alerts remain off.



def caseking_listing_products(soup):
    """Extract plausible gaming-PC product cards, excluding category/navigation links."""
    found = {}
    for a in soup.select("a[href]"):
        target = urljoin("https://www.caseking.de", a.get("href", "")).split("#")[0]
        parsed = urlparse(target)
        if parsed.netloc not in ("www.caseking.de", "caseking.de"):
            continue
        if not parsed.path.startswith("/pc-systeme/"):
            continue
        if parsed.path.rstrip("/") == "/pc-systeme":
            continue
        card = a.find_parent(["article", "li"]) or a.parent
        label = " ".join((a.get_text(" ", strip=True), card.get_text(" ", strip=True)[:350] if card else ""))
        if not GPU.search(label):
            continue
        if re.search(r"\b(?:notebook|laptop|grafikkarte einzeln|grafikkarten)\b", label, re.I):
            continue
        # Product detail links typically have a distinct path/extension; avoid facets.
        if len(parsed.path.strip("/").split("/")) < 2:
            continue
        found[target] = hashlib.sha256(label[:550].encode()).hexdigest()[:20]
    return dict(list(found.items())[:80])


def scan_caseking(state, candidates):
    """Check first Caseking listing page every 15m; detail views only on change."""
    now = datetime.now(timezone.utc)
    watch = state.setdefault("caseking_watch", {})
    last = watch.get("checked_at")
    if last:
        try:
            if (now - datetime.fromisoformat(last)).total_seconds() < CASEKING_INTERVAL:
                return
        except ValueError:
            pass
    retry_at = watch.get("retry_after")
    if retry_at:
        try:
            if now < datetime.fromisoformat(retry_at):
                return
        except ValueError:
            pass
    watch["checked_at"] = now.isoformat()
    try:
        res = SESSION.get(CASEKING_URL, timeout=TIMEOUT, allow_redirects=True)
    except requests.RequestException as exc:
        watch["status"] = "network_error"
        LOG.warning("Caseking unavailable: %s", str(exc)[:140])
        return
    if res.status_code in (403, 429):
        watch["status"] = "blocked"
        watch["retry_after"] = (now + timedelta(seconds=CASEKING_BLOCK_COOLDOWN)).isoformat()
        LOG.warning("Caseking HTTP %s, pause 6h; no bypass.", res.status_code)
        return
    if res.status_code != 200 or "text/html" not in res.headers.get("content-type", ""):
        watch["status"] = f"http_{res.status_code}"
        return
    soup = BeautifulSoup(res.text[:2_500_000], "html.parser")
    if any(v in soup.get_text(" ", strip=True)[:1800].lower() for v in
           ("sorry, you have been blocked", "attention required", "access denied")):
        watch["status"] = "blocked"
        watch["retry_after"] = (now + timedelta(seconds=CASEKING_BLOCK_COOLDOWN)).isoformat()
        return
    cards = caseking_listing_products(soup)
    if not cards:
        watch["status"] = "no_visible_product_cards"
        LOG.warning("Caseking listing: no parsable PC cards, baseline unchanged.")
        return
    previous = watch.get("cards", {})
    changed = [u for u, fingerprint in cards.items() if previous.get(u) != fingerprint]
    pending = list(dict.fromkeys([u for u in watch.get("pending", []) if u in cards] + changed))
    watch["cards"] = cards
    watch["status"] = "ok"
    watch["visible_products"] = len(cards)
    watch["changed_products"] = len(changed)
    watch["pending"] = pending[3:]
    LOG.info("Caseking: %d possible PCs, %d changed, %d queued", len(cards), len(changed), len(pending))
    for url in pending[:3]:
        data = check_offer(url, "Caseking")
        if data:
            key = hashlib.sha256(url.encode()).hexdigest()[:20]
            candidates[key] = data
    # 0%-financing and >=24 months cannot be assumed from listing filters.


def telegram(text):
    token=os.environ.get("TELEGRAM_BOT_TOKEN","").strip()
    chat=os.environ.get("TELEGRAM_CHAT_ID","").strip()
    if not token or not chat:
        LOG.info("Telegram credentials not configured; no notification")
        return False
    try:
        r=requests.post("https://api.telegram.org/bot"+token+"/sendMessage",
                        json={"chat_id":chat,"text":text,"disable_web_page_preview":True},timeout=12)
        r.raise_for_status()
        return True
    except requests.RequestException as exc:
        LOG.warning("Telegram delivery failed: %s",exc)
        return False

def main():
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    state={"candidates":{},"notified":{},"last_scan":None}
    if STATE.exists():
        try: state.update(json.loads(STATE.read_text(encoding="utf-8")))
        except (ValueError,OSError): LOG.warning("Resetting invalid state file")
    candidates=state.setdefault("candidates",{})
    seen=set()
    for vendor,search_url in SOURCES:
        soup=fetch(search_url)
        if soup is None: continue
        product_urls=product_from_listing(soup,search_url)
        # Some store URLs are product detail pages with JSON-LD.
        if structured_products(soup) and not product_urls:
            product_urls=[search_url]
        LOG.info("%s: %d possible products",vendor,len(product_urls))
        for url in product_urls:
            if url in seen: continue
            seen.add(url)
            data=check_offer(url,vendor)
            if data is None: continue
            key=hashlib.sha256(url.encode()).hexdigest()[:20]
            prev=candidates.get(key,{})
            candidates[key]=data
            if data["verified_financing"] and (not prev or data["price"] < prev.get("price",10**9)-50):
                msg=f"Gaming-PC-Deal bestätigt\n{data['vendor']} · {data['price']:.2f} EUR\n{data['name']}\n{data['url']}"
                if telegram(msg): state.setdefault("notified",{})[key]=data["price"]
    scan_cyberport(state, candidates)
    scan_nbb(state, candidates)
    scan_caseking(state, candidates)
    state["last_scan"]=datetime.now(timezone.utc).isoformat()
    # Limit public output to non-sensitive, product discovery metadata.
    state["candidates"]=dict(list(candidates.items())[-250:])
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    LOG.info("Candidate records: %d; confirmed alerts: 0 (financing cannot be verified automatically)",len(state["candidates"]))

if __name__=="__main__":
    main()
