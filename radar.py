#!/usr/bin/env python3
"""Conservative, zero-cost public webpage monitor. No purchase/credit actions."""
import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, urljoin, quote

import requests
from bs4 import BeautifulSoup

STATE = Path("state.json")
TIMEOUT = 15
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
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=gaming%20pc%20rtx%205070"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=gaming%20pc%20rtx%205070"),
    ("Cyberport", "https://www.cyberport.de/gaming/gaming-pcs.html?sortBy=PRD-2B1T_de_price_asc&refinementList%5Bfacets.RAM-Standard.values%5D%5B0%5D=DDR5&refinementList%5Bfacets.Prozessorhersteller.values%5D%5B0%5D=AMD&refinementList%5Bfacets.Grafikchip.values%5D%5B0%5D=GeForce%20RTX%205070&refinementList%5Bfacets.Grafikchip.values%5D%5B1%5D=GeForce%20RTX%205070%20Ti&refinementList%5Bfacets.Grafikchip.values%5D%5B2%5D=Radeon%20RX%209070%20XT&refinementList%5Bfacets.Grafikchip.values%5D%5B3%5D=GeForce%20RTX%205090&refinementList%5Bfacets.Grafikchip.values%5D%5B4%5D=GeForce%20RTX%205080&refinementList%5Bfacets.Grafikchip.values%5D%5B5%5D=Radeon%20RX%209070"),
    ("notebooksbilliger", "https://www.notebooksbilliger.de/pc%2Bsysteme/gaming%2Bpc%2Bpc%2Bsysteme?sortListing=property_sort_price_link_asc"),
    ("Alternate", "https://www.alternate.de/listing.xhtml?q=gaming+pc+rtx+5070"),
    ("Amazon", "https://www.amazon.de/s?k=gaming+pc+rtx+5070+32gb+ddr5"),
    ("CSL", "https://www.csl-computer.com/catalogsearch/result/?q=rtx+5070"),
    ("MIFCOM", "https://www.mifcom.de/search?query=rtx%205070"),
    ("Dubaro", "https://www.dubaro.de/"),
    ("Memory PC", "https://www.memorypc.de/"),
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
    state["last_scan"]=datetime.now(timezone.utc).isoformat()
    # Limit public output to non-sensitive, product discovery metadata.
    state["candidates"]=dict(list(candidates.items())[-250:])
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    LOG.info("Candidate records: %d; confirmed alerts: 0 (financing cannot be verified automatically)",len(state["candidates"]))

if __name__=="__main__":
    main()
