#!/usr/bin/env python3
"""Windows laptop: visibly browse public listings every 5 minutes.

This collector does not bypass access restrictions, authenticate, buy, apply for
credit, or send unverified deal alerts. It records candidates for inspection.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "local-data"
STATE_FILE = DATA_DIR / "candidates.json"
LOG_FILE = DATA_DIR / "browser-monitor.log"
PROFILE_DIR = DATA_DIR / "browser-profile"
INTERVAL_SECONDS = 300
MAX_LISTING_PAGES = 2  # Gentle page limit, no access restriction bypass
FINANCE_LABEL = re.compile(r'^0\s*%\s*Finanzierung(?:\s*\(\d+\))?

# Open a visible browser; never try to circumvent login, CAPTCHA or 403.
SOURCES = [
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=ddr5&sort=currentprice+asc"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=gaming%20pc%20rtx%205070&sort=currentprice+asc"),
    # Cyberport voruebergehend deaktiviert: Cloudflare blockiert automatisierten Browserzugriff.
    # notebooksbilliger vorlaeufig deaktiviert: beide getesteten URLs zeigten Fehlerseiten.
    # Erst nach einem vom Nutzer manuell im normalen Chrome geprueften Produktlisten-Link aktivieren.
]
GPU = re.compile(r"(?:RTX\s*50(?:70(?:\s*Ti)?|80|90)|RX\s*9070(?:\s*XT)?)", re.I)
RAM = re.compile(r"\b(?:32|48|64|96|128)\s*GB\b.{0,30}\bDDR\s*5\b|\bDDR\s*5\b.{0,30}\b(?:32|48|64|96|128)\s*GB\b",re.I)
PRICE = re.compile(r"(?:€\s*)?(\d{1,2}(?:\.\d{3})+|\d{3,4})(?:,\d{2})?\s*(?:€|EUR)?", re.I)

def normalize_url(url):
    p = urlsplit(url)
    clean_q = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith(("utm_", "tracking", "ref_"))]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(clean_q), ""))

def extract_candidates(page, retailer):
    # Extract actual visible anchors and nearby card text without fabricating prices/specs.
    entries = page.locator("a[href]").evaluate_all("""els => els.slice(0,2000).map(el => {
      const area = el.closest('article,li,[data-testid*="product"],[class*="product"],[class*="Product"]') || el;
      return {url: el.href, title: (el.innerText||el.getAttribute('aria-label')||'').trim(),
        context: (area.innerText||'').trim().slice(0,1200)};
    })""")
    products = []
    domain = urlsplit(page.url).netloc.lower()
    for entry in entries:
        url = entry.get("url") or ""
        if urlsplit(url).netloc.lower() != domain:
            continue
        ctx = " ".join((entry.get("title",""), entry.get("context","")))
        hit = GPU.search(ctx)
        if not hit:
            continue
        if not re.search(r"/(?:product|produkt|p|de/product|gaming-pc|artikel|pc-systeme|gaming-pcs|gaming-pc-systeme|gaming)/", urlsplit(url).path, re.I):
            continue
        products.append({
            "retailer": retailer,
            "url": normalize_url(url),
            "title": entry.get("title","")[:160],
            "gpu_mentioned": hit.group(0),
            "ram_ddr5_32_mentioned": bool(RAM.search(ctx)),
            "visible_text_excerpt": ctx[:400],
            "finance_verified": False,
            "price_verified": False,
            "last_seen": datetime.now(timezone.utc).isoformat()
        })
    # Deduplicate candidates by concrete URL.
    return list({p["url"]: p for p in products}.values())[:70]

def next_listing_page(page, starting_url, visited):
    """Follow a visible pagination link only if it stays on the same search route."""
    try:
        candidates = page.locator('a[href][rel="next"], a[href][aria-label*="Weiter"], a[href][aria-label*="weiter"], a[href][aria-label*="Next"], a[href][title*="Weiter"]')
        for i in range(min(candidates.count(), 12)):
            anchor = candidates.nth(i)
            link = anchor.get_attribute("href") or ""
            target = urljoin(page.url, link)
            start, check = urlsplit(starting_url), urlsplit(target)
            if (start.netloc.lower() == check.netloc.lower()
                    and start.path == check.path
                    and target not in visited):
                return target
    except Exception as exc:
        logging.warning("Seitennavigation nicht auslesbar: %s", str(exc)[:150])
    return None

def blocked_page(page):
    """An anti-bot interstitial may return HTTP 200: do not treat as inventory."""
    try:
        title = page.title().lower()
        body = page.locator("body").inner_text(timeout=3000)[:1200].lower()
        return any(marker in title or marker in body for marker in (
            "sorry, you have been blocked", "attention required", 
            "you are unable to access", "access denied", "zugriff verweigert"
        ))
    except Exception:
        return False

def gently_load_page(page):
    """Allow lazily loaded listing cards to appear without interacting with sales flows."""
    try:
        for fraction in (0.55, 1.0):
            page.evaluate("(f) => window.scrollTo(0, document.body.scrollHeight * f)", fraction)
            page.wait_for_timeout(700)
        page.evaluate("window.scrollTo(0, 0)")
    except Exception as exc:
        logging.debug("Scroll skipped: %s", str(exc)[:100])


def check_filter(page, text):
    """Select a genuinely visible sidebar checkbox and report verification.

    No assumption that an advertising banner or financing promise is an
    account- or product-specific 0%-APR offer.
    """
    try:
        # Prefer real checkbox labels, rather than similarly named promo content.
        label = page.locator("label").filter(has_text=re.compile(text, re.I))
        for i in range(min(label.count(), 12)):
            candidate = label.nth(i)
            if not candidate.is_visible():
                continue
            checkbox = candidate.locator('input[type="checkbox"]')
            if checkbox.count() == 1:
                if not checkbox.first.is_checked():
                    candidate.click(timeout=4500)
                    page.wait_for_timeout(1600)
                return checkbox.first.is_checked()
        # Support native accessibility checkbox controls where labels are not HTML <label>.
        selector = page.get_by_role("checkbox", name=re.compile(text, re.I))
        for i in range(min(selector.count(), 12)):
            cb = selector.nth(i)
            if cb.is_visible():
                if not cb.is_checked():
                    cb.check(timeout=4500)
                    page.wait_for_timeout(1600)
                return cb.is_checked()
    except Exception as exc:
        logging.warning("Filter '%s' konnte nicht sicher aktiviert werden: %s", text, str(exc)[:160])
    return False

def choose_listing_filters(page, retailer):
    """Prefer 0%-financing and actual GPU facets; never mistake them for verification."""
    selected = {"zero_percent_selected": False, "gpu_facets_selected": [], "sort_requested": True}
    # The sidebar shown by Saturn has the exact filter '0% Finanzierung'.
    # The filter may be absent from other search variants; report that openly.
    selected["zero_percent_selected"] = check_filter(page, r"^\s*0\s*%\s*Finanzierung")
    if not selected["zero_percent_selected"]:
        logging.warning("%s: Der 0%%-Filter wurde NICHT bestätigt – Treffer bleiben ungefiltert.", retailer)
    # GPU facet names differ by shop; only click checkbox controls with matching labels.
    for model in GPU_FILTER_LABELS:
        pattern = r"(?<!\d)" + re.escape(model).replace(r"\ ", r"\s*") + r"(?![\w])"
        if check_filter(page, pattern):
            selected["gpu_facets_selected"].append(model)
    logging.info("%s: Filterstatus %s", retailer, selected)
    return selected

def save_state(state):
    DATA_DIR.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n", encoding="utf-8")

def main():
    DATA_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(LOG_FILE,encoding="utf-8"),logging.StreamHandler()]
    )
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        state = {"candidates": {}, "checks": {}}
    with sync_playwright() as p:
        # Keep a separate profile; no need to import the user's personal browser cookies.
        try:
            context = p.chromium.launch_persistent_context(
                str(PROFILE_DIR), channel="chrome", headless=False,
                locale="de-DE", viewport={"width":1280,"height":850}
            )
        except Exception as exc:
            logging.warning("Chrome konnte nicht gestartet werden (%s). Versuche Playwright-Chromium.",str(exc)[:160])
            context = p.chromium.launch_persistent_context(
                str(PROFILE_DIR), headless=False, locale="de-DE",
                viewport={"width":1280,"height":850}
            )
        page = context.pages[0] if context.pages else context.new_page()
        logging.info("Browser-Monitor aktiv. Fenster offen lassen, Laptop wach halten. Strg+C beendet.")
        try:
            while True:
                started = time.monotonic()
                for retailer, url in SOURCES:
                    status = "unknown"
                    count = 0
                    try:
                        next_url = url
                        visited = set()
                        pages_read = 0
                        filter_info = {"zero_percent_selected": False, "gpu_facets_selected": []}
                        for page_number in range(MAX_LISTING_PAGES):
                            if next_url in visited:
                                break
                            current_url = next_url
                            visited.add(current_url)
                            response = page.goto(current_url, wait_until="domcontentloaded", timeout=30000)
                            page.wait_for_timeout(1800)
                            status = str(response.status) if response else "no-response"
                            if (response and response.status in (403, 429)) or blocked_page(page):
                                status = "blocked"
                                logging.warning("%s: Zugriff verweigert; keine weiteren Abrufe.", retailer)
                                break
                            if response and response.status == 404:
                                logging.warning("%s: Seite nicht gefunden", retailer)
                                break
                            if page_number == 0:
                                filter_info = choose_listing_filters(page, retailer)
                                if blocked_page(page):
                                    status = "blocked"
                                    logging.warning("%s: Nach Filteraktion Zugriff blockiert.", retailer)
                                    break
                            gently_load_page(page)
                            products = extract_candidates(page, retailer)
                            for product in products:
                                state["candidates"][product["url"]] = product
                            count += len(products)
                            pages_read += 1
                            next_url = next_listing_page(page, page.url, visited)
                            if not next_url:
                                break
                            time.sleep(2)
                        logging.info("%s: Status %s, %d Produktlink-Treffer auf %d Seite(n). Preis aufsteigend per URL angefragt, Shop-Sortierung nicht bestaetigt.", retailer, status, count, pages_read)
                    except (BrowserTimeout,Exception) as exc:
                        status = "error"
                        logging.warning("%s: %s",retailer,str(exc)[:180])
                    state["checks"][retailer] = {"status":status, "filters": filter_info, "candidate_links":count,
                                                  "checked_at":datetime.now(timezone.utc).isoformat()}
                    # Keep inspection log manageable.
                    if len(state["candidates"]) > 500:
                        items=sorted(state["candidates"].items(),key=lambda x:x[1]["last_seen"])
                        state["candidates"]=dict(items[-500:])
                    save_state(state)
                    time.sleep(2)
                elapsed=time.monotonic()-started
                delay=max(5,INTERVAL_SECONDS-elapsed)
                logging.info("Runde beendet; %d Kandidaten protokolliert. Nächste Runde in %.0fs. Keine unbestätigten Telegram-Alarme.",
                             len(state["candidates"]),delay)
                time.sleep(delay)
        except KeyboardInterrupt:
            logging.info("Durch Benutzer beendet")
        finally:
            context.close()

if __name__=="__main__":
    main()
, re.I)
# Only GPUs meeting the RTX 5070-class target. RTX 4070/4070 Ti excluded.
GPU_FILTER_LABELS = ('RTX 5070', 'RTX 5070 Ti', 'RTX 5080', 'RTX 5090', 'RX 9070', 'RX 9070 XT')

# Open a visible browser; never try to circumvent login, CAPTCHA or 403.
SOURCES = [
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=ddr5&sort=currentprice+asc"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=gaming%20pc%20rtx%205070&sort=currentprice+asc"),
    # Cyberport voruebergehend deaktiviert: Cloudflare blockiert automatisierten Browserzugriff.
    # notebooksbilliger vorlaeufig deaktiviert: beide getesteten URLs zeigten Fehlerseiten.
    # Erst nach einem vom Nutzer manuell im normalen Chrome geprueften Produktlisten-Link aktivieren.
]
GPU = re.compile(r"(?:RTX\s*50(?:70(?:\s*Ti)?|80|90)|RX\s*9070(?:\s*XT)?)", re.I)
RAM = re.compile(r"\b(?:32|48|64|96|128)\s*GB\b.{0,30}\bDDR\s*5\b|\bDDR\s*5\b.{0,30}\b(?:32|48|64|96|128)\s*GB\b",re.I)
PRICE = re.compile(r"(?:€\s*)?(\d{1,2}(?:\.\d{3})+|\d{3,4})(?:,\d{2})?\s*(?:€|EUR)?", re.I)

def normalize_url(url):
    p = urlsplit(url)
    clean_q = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith(("utm_", "tracking", "ref_"))]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(clean_q), ""))

def extract_candidates(page, retailer):
    # Extract actual visible anchors and nearby card text without fabricating prices/specs.
    entries = page.locator("a[href]").evaluate_all("""els => els.slice(0,2000).map(el => {
      const area = el.closest('article,li,[data-testid*="product"],[class*="product"],[class*="Product"]') || el;
      return {url: el.href, title: (el.innerText||el.getAttribute('aria-label')||'').trim(),
        context: (area.innerText||'').trim().slice(0,1200)};
    })""")
    products = []
    domain = urlsplit(page.url).netloc.lower()
    for entry in entries:
        url = entry.get("url") or ""
        if urlsplit(url).netloc.lower() != domain:
            continue
        ctx = " ".join((entry.get("title",""), entry.get("context","")))
        hit = GPU.search(ctx)
        if not hit:
            continue
        if not re.search(r"/(?:product|produkt|p|de/product|gaming-pc|artikel|pc-systeme|gaming-pcs|gaming-pc-systeme|gaming)/", urlsplit(url).path, re.I):
            continue
        products.append({
            "retailer": retailer,
            "url": normalize_url(url),
            "title": entry.get("title","")[:160],
            "gpu_mentioned": hit.group(0),
            "ram_ddr5_32_mentioned": bool(RAM.search(ctx)),
            "visible_text_excerpt": ctx[:400],
            "finance_verified": False,
            "price_verified": False,
            "last_seen": datetime.now(timezone.utc).isoformat()
        })
    # Deduplicate candidates by concrete URL.
    return list({p["url"]: p for p in products}.values())[:70]

def next_listing_page(page, starting_url, visited):
    """Follow a visible pagination link only if it stays on the same search route."""
    try:
        candidates = page.locator('a[href][rel="next"], a[href][aria-label*="Weiter"], a[href][aria-label*="weiter"], a[href][aria-label*="Next"], a[href][title*="Weiter"]')
        for i in range(min(candidates.count(), 12)):
            anchor = candidates.nth(i)
            link = anchor.get_attribute("href") or ""
            target = urljoin(page.url, link)
            start, check = urlsplit(starting_url), urlsplit(target)
            if (start.netloc.lower() == check.netloc.lower()
                    and start.path == check.path
                    and target not in visited):
                return target
    except Exception as exc:
        logging.warning("Seitennavigation nicht auslesbar: %s", str(exc)[:150])
    return None

def blocked_page(page):
    """An anti-bot interstitial may return HTTP 200: do not treat as inventory."""
    try:
        title = page.title().lower()
        body = page.locator("body").inner_text(timeout=3000)[:1200].lower()
        return any(marker in title or marker in body for marker in (
            "sorry, you have been blocked", "attention required", 
            "you are unable to access", "access denied", "zugriff verweigert"
        ))
    except Exception:
        return False

def gently_load_page(page):
    """Allow lazily loaded listing cards to appear without interacting with sales flows."""
    try:
        for fraction in (0.55, 1.0):
            page.evaluate("(f) => window.scrollTo(0, document.body.scrollHeight * f)", fraction)
            page.wait_for_timeout(700)
        page.evaluate("window.scrollTo(0, 0)")
    except Exception as exc:
        logging.debug("Scroll skipped: %s", str(exc)[:100])

def save_state(state):
    DATA_DIR.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n", encoding="utf-8")

def main():
    DATA_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(LOG_FILE,encoding="utf-8"),logging.StreamHandler()]
    )
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        state = {"candidates": {}, "checks": {}}
    with sync_playwright() as p:
        # Keep a separate profile; no need to import the user's personal browser cookies.
        try:
            context = p.chromium.launch_persistent_context(
                str(PROFILE_DIR), channel="chrome", headless=False,
                locale="de-DE", viewport={"width":1280,"height":850}
            )
        except Exception as exc:
            logging.warning("Chrome konnte nicht gestartet werden (%s). Versuche Playwright-Chromium.",str(exc)[:160])
            context = p.chromium.launch_persistent_context(
                str(PROFILE_DIR), headless=False, locale="de-DE",
                viewport={"width":1280,"height":850}
            )
        page = context.pages[0] if context.pages else context.new_page()
        logging.info("Browser-Monitor aktiv. Fenster offen lassen, Laptop wach halten. Strg+C beendet.")
        try:
            while True:
                started = time.monotonic()
                for retailer, url in SOURCES:
                    status = "unknown"
                    count = 0
                    try:
                        next_url = url
                        visited = set()
                        pages_read = 0
                        for page_number in range(MAX_LISTING_PAGES):
                            if next_url in visited:
                                break
                            current_url = next_url
                            visited.add(current_url)
                            response = page.goto(current_url, wait_until="domcontentloaded", timeout=30000)
                            page.wait_for_timeout(1800)
                            status = str(response.status) if response else "no-response"
                            if (response and response.status in (403, 429)) or blocked_page(page):
                                status = "blocked"
                                logging.warning("%s: Zugriff verweigert; keine weiteren Abrufe.", retailer)
                                break
                            if response and response.status == 404:
                                logging.warning("%s: Seite nicht gefunden", retailer)
                                break
                            gently_load_page(page)
                            products = extract_candidates(page, retailer)
                            for product in products:
                                state["candidates"][product["url"]] = product
                            count += len(products)
                            pages_read += 1
                            next_url = next_listing_page(page, url, visited)
                            if not next_url:
                                break
                            time.sleep(2)
                        logging.info("%s: Status %s, %d Produktlink-Treffer auf %d Seite(n). Preis aufsteigend per URL angefragt, Shop-Sortierung nicht bestaetigt.", retailer, status, count, pages_read)
                    except (BrowserTimeout,Exception) as exc:
                        status = "error"
                        logging.warning("%s: %s",retailer,str(exc)[:180])
                    state["checks"][retailer] = {"status":status, "candidate_links":count,
                                                  "checked_at":datetime.now(timezone.utc).isoformat()}
                    # Keep inspection log manageable.
                    if len(state["candidates"]) > 500:
                        items=sorted(state["candidates"].items(),key=lambda x:x[1]["last_seen"])
                        state["candidates"]=dict(items[-500:])
                    save_state(state)
                    time.sleep(2)
                elapsed=time.monotonic()-started
                delay=max(5,INTERVAL_SECONDS-elapsed)
                logging.info("Runde beendet; %d Kandidaten protokolliert. Nächste Runde in %.0fs. Keine unbestätigten Telegram-Alarme.",
                             len(state["candidates"]),delay)
                time.sleep(delay)
        except KeyboardInterrupt:
            logging.info("Durch Benutzer beendet")
        finally:
            context.close()

if __name__=="__main__":
    main()
