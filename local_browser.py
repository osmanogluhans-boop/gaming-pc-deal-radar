#!/usr/bin/env python3
"""Local monitor using user-configured MediaMarkt and Saturn search links.

Designed for public shop pages. No anti-bot circumvention, login, credit or
purchase action. Does not alert without product-level financing evidence.
"""
from __future__ import annotations

import json
import hashlib
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote_plus

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "local-data"
STATE_PATH = DATA / "candidates.json"
PROFILE = DATA / "browser-profile"
INTERVAL_SEC = 300
SOURCES = [
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=ddr5&graphicsCard=NVIDIA%20GeForce%20RTX%205090%20OR%20NVIDIA%20GeForce%20RTX%205070%20TI%20OR%20NVIDIA%20GeForce%20RTX%205080%20OR%20NVIDIA%20GeForce%20RTX%205070&wsvCampaign=5__0%25%20Finanzierung&sort=currentprice+asc"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=ddr5&graphicsCard=NVIDIA%20GeForce%20RTX%205080%20OR%20NVIDIA%20GeForce%20RTX%205070%20TI%20OR%20NVIDIA%20GeForce%20RTX%205070%20OR%20NVIDIA%20GeForce%20RTX%205090&wsvCampaign=5__0%25%20Finanzierung&sort=currentprice+asc"),
]
GPU = re.compile(r"\b(?:RTX\s*5070(?:\s*Ti)?|RTX\s*5080|RTX\s*5090|RX\s*9070(?:\s*XT)?)\b", re.I)
RAM = re.compile(r"(?:\b(?:32|48|64|96|128)\s*GB\b.{0,45}\bDDR\s*5\b|\bDDR\s*5\b.{0,45}\b(?:32|48|64|96|128)\s*GB\b)", re.I | re.S)
CPU = re.compile(r"\b(?:Ryzen\s*[579]\s*[- ]?\s*\d{4,5}[A-Z0-9]*|Core\s*i[579][-\s]?\d{4,5}[A-Z]*|Core\s*Ultra\s*[579]\s*\d{3}[A-Z]*)\b", re.I)
PRICE = re.compile(r"(?:€\s*)?(\d{1,2}(?:\.\d{3})+|\d{3,4})(?:,(\d{2}))?\s*(?:€|EUR)?", re.I)
ZERO = re.compile(r"(?:0(?:[,.]0+)?\s*%\s*(?:effektiver\s*Jahreszins|eff\.\s*Jahreszins)|(?:effektiver\s*Jahreszins|eff\.\s*Jahreszins)\s*:?\s*0(?:[,.]0+)?\s*%)", re.I)
TERM = re.compile(r"\b(24|30|36|40|48|60)\s*(?:Monate|Monaten|Monatsraten|Raten)\b", re.I)
BAD_STATUS = re.compile(r"nicht\s*lieferbar|nicht\s*verfügbar|ausverkauft|derzeit\s*nicht\s*verfügbar", re.I)
BLOCK_MARKERS = ("sorry, you have been blocked", "attention required", "you are unable to access", "access denied", "invalid url string", "partial workflow threw")


def valid_saved_search(url, retailer):
    """Validate selected retailer, DDR5, financing campaign and ascending price."""
    parsed = urlsplit(url)
    expected = "www.mediamarkt.de" if retailer == "MediaMarkt" else "www.saturn.de"
    if parsed.scheme != "https" or parsed.netloc != expected or parsed.path != "/de/search.html":
        return False, "Unerwartete Suchseite"
    params = parse_qs(parsed.query, keep_blank_values=True)
    if params.get("query", [""])[0].strip().lower() != "ddr5":
        return False, "DDR5 fehlt"
    if params.get("sort", [""])[0].lower().replace(" ", "").replace("+", "") != "currentpriceasc":
        return False, "Preissortierung fehlt"
    campaign = params.get("wsvCampaign", [""])[0]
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


def save_filter_diagnostic(page, retailer):
    """Screenshot of a search page if the shop stopped honoring its saved filters."""
    try:
        slug = re.sub(r"[^a-z0-9]+", "-", retailer.lower())
        filename = DATA / ("filter-debug-" + slug + ".png")
        page.screenshot(path=str(filename), full_page=False)
        logging.warning("%s: Screenshot unter %s", retailer, filename)
    except Exception as exc:
        logging.warning("%s: Screenshot fehlgeschlagen: %s", retailer, str(exc)[:130])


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
    state.setdefault("listing_history", {})


    with sync_playwright() as driver:
        try:
            # Explicitly keep Chromium's OS sandbox enabled.
            # Do NOT silently fall back to --no-sandbox on launch errors.
            context = driver.chromium.launch_persistent_context(
                str(PROFILE), channel="chrome", headless=False,
                chromium_sandbox=True, locale="de-DE",
                viewport={"width": 1280, "height": 850})
        except Exception as exc:
            logging.error("Sicherer Chrome-Start fehlgeschlagen: %s", str(exc)[:400])
            logging.error("Radar gestoppt. Sicherheits-Sandbox NICHT deaktivieren.")
            return
        page = context.pages[0] if context.pages else context.new_page()
        try:
            while True:
                started = time.monotonic()
                for retailer, configured_url in SOURCES:
                    status = "unknown"
                    count = 0
                    try:
                        response = page.goto(configured_url, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(1500)
                        if (response and response.status in (403, 429, 404)) or blocked(page):
                            status = "blocked_or_missing"
                            logging.warning("%s: Seite gesperrt, ungueltig oder nicht erreichbar", retailer)
                            continue
                        status = str(response.status) if response else "no-response"
                        dismiss_cookie_dialog(page)
                        # Use the exact user-configured search URL.
                        # Do not try to click custom shop filters on every scan.
                        confirmed, reason = valid_saved_search(page.url, retailer)
                        if not confirmed:
                            logging.warning("%s: Gefilterte Suchadresse nicht mehr gueltig: %s", retailer, reason)
                            save_filter_diagnostic(page, retailer)
                            continue
                        if blocked(page):
                            status = "error_or_blocked"
                            logging.warning("%s: Fehlerseite statt PC-Ergebnisliste", retailer)
                            save_filter_diagnostic(page, retailer)
                            continue
                        page.wait_for_timeout(1300)
                        domain = urlsplit(configured_url).netloc.lower()
                        items = listing_links(page, domain)
                        listing = state["listing_history"].setdefault(retailer, {})
                        previous_cards = listing.get("cards", {})
                        current_cards = {
                            url: hashlib.sha256(description.encode("utf-8")).hexdigest()[:16]
                            for url, description in items
                        }
                        changed = [url for url, fingerprint in current_cards.items()
                                   if previous_cards.get(url) != fingerprint]
                        pending = list(dict.fromkeys(
                            [url for url in listing.get("pending", []) if url in current_cards] + changed))
                        listing["cards"] = current_cards
                        listing["pending"] = pending[5:]
                        listing["checked_at"] = datetime.now(timezone.utc).isoformat()
                        logging.info("%s: %d PC-Links, %d neu/geaendert, %d auf Warteliste",
                                     retailer, len(items), len(changed), len(pending))
                        for product_url in pending[:5]:
                            try:
                                result = verify_product(page, product_url, retailer)
                                if result:
                                    state["candidates"][product_url] = result
                                    count += 1
                                    logging.info("Moeglicher PC: %s | EUR %.2f | %s",
                                                 result["gpu"], result["price"], product_url)
                                # No buying/financing alerts before product-level proof.
                            except Exception as exc:
                                logging.warning("Produktpruefung fehlgeschlagen %s: %s",
                                                product_url, str(exc)[:130])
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
