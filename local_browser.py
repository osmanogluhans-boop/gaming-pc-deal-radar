#!/usr/bin/env python3
"""Simple local monitor: DDR5 -> one 0% checkbox -> inspect PC product pages.

Designed for public shop pages. No anti-bot circumvention, login, credit or
purchase action. Does not alert without product-level financing evidence.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "local-data"
STATE_PATH = DATA / "candidates.json"
PROFILE = DATA / "browser-profile"
INTERVAL_SEC = 300
SOURCES = [
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=ddr5"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=ddr5"),
    # Cyberport paused after an explicit Cloudflare block.
    # notebooksbilliger paused after repeated page-not-found responses.
]
GPU = re.compile(r"\b(?:RTX\s*5070(?:\s*Ti)?|RTX\s*5080|RTX\s*5090|RX\s*9070(?:\s*XT)?)\b", re.I)
RAM = re.compile(r"(?:\b(?:32|48|64|96|128)\s*GB\b.{0,45}\bDDR\s*5\b|\bDDR\s*5\b.{0,45}\b(?:32|48|64|96|128)\s*GB\b)", re.I | re.S)
CPU = re.compile(r"\b(?:Ryzen\s*[579]\s*[- ]?\s*\d{4,5}[A-Z0-9]*|Core\s*i[579][-\s]?\d{4,5}[A-Z]*|Core\s*Ultra\s*[579]\s*\d{3}[A-Z]*)\b", re.I)
PRICE = re.compile(r"(?:€\s*)?(\d{1,2}(?:\.\d{3})+|\d{3,4})(?:,(\d{2}))?\s*(?:€|EUR)?", re.I)
ZERO = re.compile(r"(?:0(?:[,.]0+)?\s*%\s*(?:effektiver\s*Jahreszins|eff\.\s*Jahreszins)|(?:effektiver\s*Jahreszins|eff\.\s*Jahreszins)\s*:?\s*0(?:[,.]0+)?\s*%)", re.I)
TERM = re.compile(r"\b(24|30|36|40|48|60)\s*(?:Monate|Monaten|Monatsraten|Raten)\b", re.I)
BAD_STATUS = re.compile(r"nicht\s*lieferbar|nicht\s*verfügbar|ausverkauft|derzeit\s*nicht\s*verfügbar", re.I)
BLOCK_MARKERS = ("sorry, you have been blocked", "attention required", "you are unable to access", "access denied")


def blocked(page):
    try:
        text = (page.title() + " " + page.locator("body").inner_text(timeout=3000)[:1500]).lower()
        return any(marker in text for marker in BLOCK_MARKERS)
    except Exception:
        return False


def finance_filter_confirmed(page):
    """Check selected state, not just presence of marketing text."""
    try:
        # Preferred: native/ARIA checkbox control has a checked state.
        boxes = page.get_by_role("checkbox", name=re.compile(r"0\s*%\s*Finanzierung", re.I))
        for i in range(min(boxes.count(), 12)):
            c = boxes.nth(i)
            if c.is_visible() and c.is_checked():
                return True
        # Some custom facets use buttons with aria-pressed, aria-selected.
        for role in ("button", "option"):
            for c in page.get_by_role(role, name=re.compile(r"0\s*%\s*Finanzierung", re.I)).all()[:12]:
                if c.is_visible() and (c.get_attribute("aria-pressed") == "true" or c.get_attribute("aria-selected") == "true"):
                    return True
        # Real selected-filter chips expose a remove action.
        for sel in ('[aria-label*="Filter entfernen"]', '[aria-label*="remove filter"]'):
            for chip in page.locator(sel).all()[:30]:
                if re.search(r"0\s*%\s*Finanzierung", chip.get_attribute("aria-label") or "", re.I):
                    return True
        # Shop campaign parameter is relevant only when present *after* applying a
        # filter; it still does not prove a specific PC's financing eligibility.
        if re.search(r"(?:wsvCampaign|financing|finanzierung)=", page.url, re.I) and re.search(
            r"(?:0(?:%25|%)|0[%+]Finanzierung)", page.url, re.I):
            return True
    except Exception as exc:
        logging.warning("Finanzfilter-Status nicht lesbar: %s", str(exc)[:150])
    return False


def enable_zero_percent(page):
    """Click ONE visible 0%-Finanzierung sidebar facet, including custom controls."""
    pattern = re.compile(r"^\s*0\s*%\s*Finanzierung(?:\s*\(\d+\))?\s*$", re.I)
    if finance_filter_confirmed(page):
        return True

    try:
        # Native checkboxes, including those with a hidden input inside a label.
        labels = page.locator("label").filter(has_text=pattern)
        for i in range(min(labels.count(), 15)):
            candidate = labels.nth(i)
            if candidate.is_visible():
                candidate.click(timeout=4500)
                page.wait_for_timeout(1800)
                if finance_filter_confirmed(page):
                    return True
        boxes = page.get_by_role("checkbox", name=re.compile(r"0\s*%\s*Finanzierung", re.I))
        for i in range(min(boxes.count(), 15)):
            c = boxes.nth(i)
            if c.is_visible():
                c.check(timeout=4500)
                page.wait_for_timeout(1800)
                if finance_filter_confirmed(page):
                    return True

        # Many shop sidebar facets are custom buttons/links rather than checkboxes.
        # Limit clicks to filter-sidebars, never banners or checkout links.
        scopes = page.locator("aside, [role='complementary'], [data-testid*='filter'], [class*='filter'], [class*='Filter']")
        for i in range(min(scopes.count(), 40)):
            scope = scopes.nth(i)
            if not scope.is_visible():
                continue
            texts = scope.get_by_text(pattern)
            for j in range(min(texts.count(), 8)):
                target = texts.nth(j)
                if not target.is_visible():
                    continue
                target.click(timeout=4000)
                page.wait_for_timeout(1800)
                if finance_filter_confirmed(page):
                    return True
                # Avoid repeated blind clicks if URL/filter state can't be confirmed.
                logging.warning("0%%-Filter angeklickt, Aktivierung aber nicht nachweisbar")
                return False
    except Exception as exc:
        logging.warning("0%%-Filter-Interaktion fehlgeschlagen: %s", str(exc)[:200])
    return False


def save_filter_diagnostic(page, retailer):
    """A screenshot for troubleshooting when UI differs; stored only on laptop."""
    try:
        slug = re.sub(r"[^a-z0-9]+", "-", retailer.lower())
        filename = DATA / ("filter-debug-" + slug + ".png")
        page.screenshot(path=str(filename), full_page=False)
        logging.warning("%s: Filter nicht bestaetigt. Screenshot lokal: %s", retailer, filename)
    except Exception as exc:
        logging.warning("%s: Filter-Screenshot fehlgeschlagen: %s", retailer, str(exc)[:130])


def sort_price_ascending(page):
    """Select shop UI's cheapest-first option after the 0% checkbox.
    Only count success if the UI or URL reflects the chosen sort.
    """
    target = re.compile(r"preis\s*:\s*aufsteigend|preis\s*aufsteigend|preis\s*\(aufsteigend\)", re.I)
    try:
        # Some shop versions use a native select with price options.
        selects = page.locator("select")
        for idx in range(min(selects.count(), 12)):
            sel = selects.nth(idx)
            if not sel.is_visible():
                continue
            opts = sel.locator("option").all_text_contents()
            for text in opts:
                if target.search(text):
                    sel.select_option(label=text.strip(), timeout=5000)
                    page.wait_for_timeout(1600)
                    return True
        # Other versions expose a custom sorting dropdown.
        for pattern in (r"^sortieren", r"beste\s*ergebnisse|beste\s*angebote|relevanz"):
            triggers = page.get_by_role("button", name=re.compile(pattern, re.I))
            for idx in range(min(triggers.count(), 8)):
                control = triggers.nth(idx)
                if control.is_visible():
                    control.click(timeout=3000)
                    page.wait_for_timeout(500)
                    for role in ("option", "menuitem", "button"):
                        options = page.get_by_role(role, name=target)
                        for j in range(min(options.count(), 8)):
                            opt = options.nth(j)
                            if opt.is_visible():
                                opt.click(timeout=3000)
                                page.wait_for_timeout(1600)
                                return True
                    break
        # If sorting is already set from a saved session, leave it unchanged.
        if target.search(page.locator("body").inner_text(timeout=3000)[:1200]) and (
            "sort=currentprice" in page.url or "price_asc" in page.url):
            return True
    except Exception as exc:
        logging.warning("Preissortierung nicht sicher eingestellt: %s", str(exc)[:180])
    return False

def listing_links(page, domain):
    """Read the displayed PC cards; hardware validation happens on product pages."""
    rows = page.locator('a[href]').evaluate_all("""elements => elements.slice(0,2500).map(a => {
       const card = a.closest('article,li,[data-testid*="product"],[class*="product"],[class*="Product"]') || a;
       return {href:a.href, title:(a.innerText||a.getAttribute('aria-label')||'').trim(),
               card:(card.innerText||'').trim().slice(0,1200)};
    })""")
    found = {}
    for item in rows:
        href = item.get("href", "")
        p = urlsplit(href)
        if p.netloc.lower() != domain:
            continue
        if not re.search(r"/(?:product|produkt|p|de/product|gaming-pc|artikel|gaming-pcs|gaming)/", p.path, re.I):
            continue
        desc = (item.get("title", "") + " " + item.get("card", ""))
        if not (GPU.search(desc) or ("gaming" in desc.lower() and "pc" in desc.lower())):
            continue
        found[href.split("#")[0]] = desc[:300]
    return list(found.items())[:50]


def numeric_price(value):
    if not value:
        return None
    match = PRICE.search(str(value))
    if not match:
        return None
    number = float(match.group(1).replace(".", "") + "." + (match.group(2) or "00"))
    return number if 300 <= number <= 2100 else None


def product_schema(page):
    """Use product-linked structured prices, not random financing figures on the page."""
    try:
        scripts = page.locator('script[type="application/ld+json"]').all_text_contents()
        def walk(data):
            if isinstance(data, list):
                for part in data:
                    yield from walk(part)
            elif isinstance(data, dict):
                typ = data.get("@type", [])
                if typ == "Product" or (isinstance(typ, list) and "Product" in typ):
                    yield data
                for part in data.values():
                    yield from walk(part)
        for script in scripts[:15]:
            try:
                for product in walk(json.loads(script)):
                    offers = product.get("offers", {})
                    if isinstance(offers, list):
                        offers = next((o for o in offers if isinstance(o, dict)), {})
                    if isinstance(offers, dict):
                        return product, offers
            except (ValueError, TypeError):
                continue
    except Exception:
        pass
    return {}, {}


def verify_product(page, url, retailer):
    response = page.goto(url, wait_until="domcontentloaded", timeout=25000)
    page.wait_for_timeout(1100)
    if (response and response.status in (403, 429, 404)) or blocked(page):
        return None
    text = page.locator("body").inner_text(timeout=6000)[:80000]
    product, offer = product_schema(page)
    title = str(product.get("name") or page.title())
    description = str(product.get("description") or "")
    combined = title + " " + description + " " + text
    gpu, ram, cpu = GPU.search(combined), RAM.search(combined), CPU.search(combined)
    price = numeric_price(offer.get("price"))
    if not all((gpu, ram, cpu)) or price is None or price > 2000:
        return None

    available = str(offer.get("availability") or "")
    if any(w in available.lower() for w in ("outofstock", "soldout", "discontinued", "preorder")):
        return None
    # Without a positive stock signal, do not claim delivery availability.
    in_stock = "InStock" in available or bool(re.search(r"\bsofort\s*lieferbar\b|\bauf\s*Lager\b", text[:12000], re.I))

    # Financing proof is especially tricky: a global banner is not product eligibility.
    # Require nearby evidence for 0% effective APR and >=24 months on product page,
    # and seller/availability still cannot be guaranteed from arbitrary descriptions.
    zero_positions = [m.start() for m in ZERO.finditer(text)]
    finance_terms = []
    for pos in zero_positions:
        snippet = text[max(0, pos - 400):pos + 400]
        finance_terms += [int(n) for n in TERM.findall(snippet)]
    months = max(finance_terms) if finance_terms else None
    zero_financing_evidence = bool(months and months >= 24 and zero_positions)

    result = {
        "retailer": retailer, "url": url, "title": title[:180],
        "price": price, "gpu": gpu.group(0), "ram": ram.group(0),
        "cpu": cpu.group(0), "months_seen": months,
        "zero_financing_evidence": zero_financing_evidence,
        "in_stock_evidence": in_stock,
        "seen_at": datetime.now(timezone.utc).isoformat(),
        "status": "needs_finance_and_seller_confirmation",
    }
    # Even matching 0% text can be global promotional copy and may not apply to
    # this product, marketplace seller, or personal account. Do not claim verified.
    return result


def main():
    DATA.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(DATA / "browser-monitor.log", encoding="utf-8"),
                                  logging.StreamHandler()])
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    state.setdefault("candidates", {})
    state.setdefault("checks", {})
    state.setdefault("notified", {})

    with sync_playwright() as driver:
        try:
            context = driver.chromium.launch_persistent_context(
                str(PROFILE), channel="chrome", headless=False,
                locale="de-DE", viewport={"width": 1280, "height": 850})
        except Exception as exc:
            logging.warning("Chrome start failure: %s. Trying Chromium.", str(exc)[:150])
            context = driver.chromium.launch_persistent_context(
                str(PROFILE), headless=False, locale="de-DE",
                viewport={"width": 1280, "height": 850})
        page = context.pages[0] if context.pages else context.new_page()
        try:
            while True:
                started = time.monotonic()
                for retailer, search_url in SOURCES:
                    status = "unknown"
                    count = 0
                    try:
                        response = page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(1500)
                        if (response and response.status in (403, 429, 404)) or blocked(page):
                            status = "blocked_or_missing"
                            logging.warning("%s: page blocked or missing", retailer)
                            continue
                        status = str(response.status) if response else "no-response"
                        filter_selected = enable_zero_percent(page)
                        if not filter_selected:
                            logging.warning("%s: 0%% filter not confirmed; skipping results", retailer)
                            save_filter_diagnostic(page, retailer)
                            continue
                        if blocked(page):
                            status = "blocked"
                            continue
                        sorted_ok = sort_price_ascending(page)
                        if not sorted_ok:
                            logging.warning("%s: Preis aufsteigend nicht bestätigt", retailer)
                        # Sorting may cause filters to reset. Do not scan without 0%.
                        filter_still_selected = enable_zero_percent(page)
                        if not filter_still_selected:
                            logging.warning("%s: 0%% Filter nach Sortierung nicht bestätigt; überspringe Ergebnisse", retailer)
                            save_filter_diagnostic(page, retailer)
                            continue
                        page.wait_for_timeout(1300)
                        domain = urlsplit(search_url).netloc.lower()
                        items = listing_links(page, domain)
                        logging.info("%s: %d possible PC links after 0%% filter", retailer, len(items))
                        for product_url, listing in items[:15]:
                            try:
                                result = verify_product(page, product_url, retailer)
                                if result:
                                    state["candidates"][product_url] = result
                                    count += 1
                                    logging.info("Candidate (not yet verified): %s | EUR %.2f | %s",
                                                 result["gpu"], result["price"], product_url)
                                # Absolutely no alerts based on financing banners alone.
                            except Exception as exc:
                                logging.warning("Product check failed %s: %s", product_url, str(exc)[:130])
                            time.sleep(1)
                    except Exception as exc:
                        status = "error"
                        logging.warning("%s: %s", retailer, str(exc)[:200])
                    finally:
                        state["checks"][retailer] = {"status": status, "candidates": count,
                                                     "checked_at": datetime.now(timezone.utc).isoformat()}
                        state["candidates"] = dict(list(state["candidates"].items())[-300:])
                        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    time.sleep(2)
                delay = max(5, INTERVAL_SEC - (time.monotonic() - started))
                logging.info("Scan complete; next in %.0fs. Confirmed financing alerts not enabled.", delay)
                time.sleep(delay)
        except KeyboardInterrupt:
            logging.info("Stopped")
        finally:
            context.close()


if __name__ == "__main__":
    main()
