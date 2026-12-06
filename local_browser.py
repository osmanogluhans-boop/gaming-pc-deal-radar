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
from urllib.parse import urljoin, urlsplit, parse_qs, unquote_plus

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "local-data"
STATE_PATH = DATA / "candidates.json"
PROFILE = DATA / "browser-profile"
URL_CONFIG = DATA / "shop-urls.json"
INTERVAL_SEC = 300
SOURCES = [
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=ddr5&graphicsCard=NVIDIA%20GeForce%20RTX%205090%20OR%20NVIDIA%20GeForce%20RTX%205070%20TI%20OR%20NVIDIA%20GeForce%20RTX%205080%20OR%20NVIDIA%20GeForce%20RTX%205070&wsvCampaign=5__0%%20Finanzierung&sort=currentprice+asc"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=ddr5&graphicsCard=NVIDIA%20GeForce%20RTX%205080%20OR%20NVIDIA%20GeForce%20RTX%205070%20TI%20OR%20NVIDIA%20GeForce%20RTX%205070%20OR%20NVIDIA%20GeForce%20RTX%205090&wsvCampaign=5__0%%20Finanzierung&sort=currentprice+asc"),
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


def valid_saved_search(url, retailer):
    """Validate the shop's real URL parameters, including literal double %%."""
    parsed = urlsplit(url)
    expected = "www.mediamarkt.de" if retailer == "MediaMarkt" else "www.saturn.de"
    if parsed.scheme != "https" or parsed.netloc != expected or parsed.path != "/de/search.html":
        return False, "Unerwartete Suchseite"
    params = parse_qs(parsed.query, keep_blank_values=True)
    if params.get("query", [""])[0].strip().lower() != "ddr5":
        return False, "DDR5 fehlt"
    if params.get("sort", [""])[0].lower().replace(" ", "").replace("+", "") != "currentpriceasc":
        return False, "Preissortierung fehlt"
    campaign = unquote_plus(params.get("wsvCampaign", [""])[0])
    if not re.search(r"0\s*%+\s*Finanzierung", campaign, re.I):
        return False, "0%-Finanzierungsfilter fehlt"
    graphics = params.get("graphicsCard", [""])[0]
    if not all(label in graphics for label in ("RTX 5070", "RTX 5070 TI", "RTX 5080", "RTX 5090")):
        return False, "Grafikkartenfilter fehlt"
    return True, "OK"


def blocked(page):
    try:
        text = (page.title() + " " + page.locator("body").inner_text(timeout=3000)[:1500]).lower()
        return any(marker in text for marker in BLOCK_MARKERS)
    except Exception:
        return False


def dismiss_cookie_dialog(page):
    """Use the site's optional decline button without accepting marketing cookies."""
    try:
        # The screenshot shows MediaMarkt's consent modal with 'Alle ablehnen'.
        decline = page.get_by_role("button", name=re.compile(r"Alle ablehnen|Nur notwendige|Nur erforderliche", re.I))
        for i in range(min(decline.count(), 8)):
            btn = decline.nth(i)
            if btn.is_visible():
                btn.click(timeout=5500)
                page.wait_for_timeout(1200)
                logging.info("Cookie-Dialog geschlossen (nicht erforderliche Cookies abgelehnt)")
                return True
    except Exception as exc:
        logging.warning("Cookie-Dialog nicht geschlossen: %s", str(exc)[:150])
    return False


def result_count(page):
    try:
        text = page.locator("body").inner_text(timeout=3000)[:12000]
        m = re.search(r"(\d[\d.]*)\s+Suchergebnisse", text, re.I)
        return int(m.group(1).replace(".", "")) if m else None
    except Exception:
        return None


def finance_filter_confirmed(page):
    """Confirm real checkbox state, applied filter URL, or clear result-count change."""
    try:
        pattern = re.compile(r"0\s*%\s*Finanzierung", re.I)
        # Native checkbox, including visually customised checkboxes.
        inputs = page.locator('input[type="checkbox"]')
        for i in range(min(inputs.count(), 80)):
            el = inputs.nth(i)
            info = el.evaluate("""e => ({
               label: (e.closest('label')?.innerText || e.getAttribute('aria-label') ||
                       (e.id ? document.querySelector('label[for="'+e.id+'"]')?.innerText : '') || ''),
               checked:e.checked
            })""")
            if pattern.search(info.get("label") or "") and info.get("checked"):
                return True
        aria = page.get_by_role("checkbox", name=pattern)
        for i in range(min(aria.count(), 15)):
            if aria.nth(i).is_checked():
                return True
        # The known MediaMarkt/Saturn 0%-campaign query may appear after filter selection.
        if re.search(r"wsvCampaign=", page.url, re.I) and re.search(
            r"0(?:%25|%|%2525).{0,6}finanzierung", page.url, re.I):
            return True
        # Applied facets can use checked icon/button without input.
        selected = page.locator('[aria-checked="true"],[aria-pressed="true"],[data-state="checked"]')
        for i in range(min(selected.count(), 40)):
            el = selected.nth(i)
            if pattern.search(el.inner_text(timeout=1000)[:120]):
                return True
    except Exception as exc:
        logging.warning("Filterzustand nicht eindeutig lesbar: %s", str(exc)[:170])
    return False


def enable_zero_percent(page):
    """Click only the single 0%-Finanzierung filter seen on the screenshots."""
    dismiss_cookie_dialog(page)
    if finance_filter_confirmed(page):
        return True
    pattern = re.compile(r"^\s*0\s*%\s*Finanzierung(?:\s*\(\d+\))?\s*$", re.I)
    before = result_count(page)
    old_url = page.url

    # Click the visible label (including a custom checkbox) once, never a banner.
    try:
        labels = page.get_by_text(pattern)
        for i in range(min(labels.count(), 20)):
            label = labels.nth(i)
            if not label.is_visible():
                continue
            # There is only one matching facet visible in the screenshot's left sidebar.
            label.scroll_into_view_if_needed(timeout=3500)
            label.click(timeout=5000)
            page.wait_for_timeout(2000)
            if finance_filter_confirmed(page):
                return True
            after = result_count(page)
            if before is not None and after is not None and before >= 100 and after < before / 3:
                logging.info("0%%-Filter anhand Ergebniszahl plausibilisiert: %s -> %s", before, after)
                return True
            logging.warning("Filter geklickt, Status nicht bestätigt. URL geändert: %s", page.url != old_url)
            return False
    except Exception as exc:
        logging.warning("0%%-Filter-Klick fehlgeschlagen: %s", str(exc)[:180])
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

    try:
        saved_urls = json.loads(URL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved_urls = {}
    # Der vom Nutzer selbst erstellte MediaMarkt-Link ist fest konfiguriert.
    # Saturn wird spaeter durch einen eigenen fertigen Link ergaenzt.
    saved_urls["MediaMarkt"] = SOURCES[0][1]
    saved_urls["Saturn"] = SOURCES[1][1]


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
                    configured_url = saved_urls.get(retailer)
                    if not configured_url:
                        logging.info("%s: uebersprungen, noch keine bestaetigte Filteradresse", retailer)
                        continue
                    status = "unknown"
                    count = 0
                    try:
                        response = page.goto(configured_url, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(1500)
                        if (response and response.status in (403, 429, 404)) or blocked(page):
                            status = "blocked_or_missing"
                            logging.warning("%s: page blocked or missing", retailer)
                            continue
                        status = str(response.status) if response else "no-response"
                        # Use the exact manually prepared and saved search URL.
                        # Do not try to click custom shop filters on every scan.
                        confirmed, reason = valid_saved_search(page.url, retailer)
                        if not confirmed:
                            logging.warning("%s: Gefilterte Suchadresse nicht mehr gueltig: %s", retailer, reason)
                            save_filter_diagnostic(page, retailer)
                            continue
                        if blocked(page):
                            status = "blocked"
                            continue
                        page.wait_for_timeout(1300)
                        domain = urlsplit(configured_url).netloc.lower()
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
