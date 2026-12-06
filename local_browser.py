#!/usr/bin/env python3
"""Public Windows 10 browser listing collector. No bypasses, no unverified deal alerts."""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
DATA = BASE / "local-data"
STATE = DATA / "candidates.json"
PROFILE = DATA / "browser-profile"
INTERVAL = 300
PAGES_PER_SOURCE = 2

# Shopper search: DDR5 -> filter financing -> filter GPU -> ascending price.
SOURCES = [
    ("MediaMarkt", "https://www.mediamarkt.de/de/search.html?query=ddr5&sort=currentprice+asc"),
    ("Saturn", "https://www.saturn.de/de/search.html?query=ddr5&sort=currentprice+asc"),
    # Cyberport disabled after Cloudflare block; notebooksbilliger URLs unverified.
]
GPU = re.compile(r"(?:RTX\s*50(?:70(?:\s*Ti)?|80|90)|RX\s*9070(?:\s*XT)?)", re.I)
RAM = re.compile(r"\b(?:32|48|64|96|128)\s*GB\b.{0,30}\bDDR\s*5\b|\bDDR\s*5\b.{0,30}\b(?:32|48|64|96|128)\s*GB\b", re.I)
ALLOWED_GPU_LABELS = ("RTX 5070", "RTX 5070 Ti", "RTX 5080", "RTX 5090",
                      "RX 9070", "RX 9070 XT")


def clean_url(value):
    p = urlsplit(value)
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith(("utm_", "tracking", "ref_"))]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(query), ""))


def is_blocked(page):
    try:
        text = (page.title() + " " + page.locator("body").inner_text(timeout=3000)[:1200]).lower()
        return any(marker in text for marker in (
            "sorry, you have been blocked", "attention required",
            "you are unable to access", "access denied", "zugriff verweigert"))
    except Exception:
        return False


def set_checkbox(page, search_pattern):
    """Only engage visible, genuine checkbox controls; never click general marketing links."""
    pattern = re.compile(search_pattern, re.I)
    try:
        labels = page.locator("label").filter(has_text=pattern)
        for index in range(min(labels.count(), 20)):
            label = labels.nth(index)
            if not label.is_visible():
                continue
            box = label.locator('input[type="checkbox"]')
            if box.count() == 1:
                if not box.is_checked():
                    label.click(timeout=3000)
                    page.wait_for_timeout(1200)
                return box.is_checked()
        boxes = page.get_by_role("checkbox", name=pattern)
        for index in range(min(boxes.count(), 20)):
            box = boxes.nth(index)
            if not box.is_visible():
                continue
            if not box.is_checked():
                box.check(timeout=3000)
                page.wait_for_timeout(1200)
            return box.is_checked()
    except Exception as exc:
        logging.warning("Checkbox '%s' unavailable: %s", search_pattern, str(exc)[:160])
    return False


def apply_store_filters(page, retailer):
    result = {"zero_percent_selected": False, "gpu_facets_selected": [],
              "price_ascending_requested": True}
    result["zero_percent_selected"] = set_checkbox(page, r"^\s*0\s*%\s*Finanzierung")
    if not result["zero_percent_selected"]:
        logging.warning("%s: 0%% filter not verified, results may include interest-bearing financing", retailer)

    # Some shops have radio-button facets or only one GPU checkbox at a time.
    # Attempt only genuine checkboxes; do not assume all GPU models are selected.
    for model in ALLOWED_GPU_LABELS:
        pattern = r"(?<![A-Z0-9])" + re.escape(model).replace(r"\ ", r"\s*") + r"(?![\w])"
        if set_checkbox(page, pattern):
            result["gpu_facets_selected"].append(model)
            if is_blocked(page):
                break
    logging.info("%s sidebar filtering: %s", retailer, result)
    return result


def scroll_listing(page):
    for fraction in (0.5, 1.0):
        page.evaluate("(f) => window.scrollTo(0, document.body.scrollHeight * f)", fraction)
        page.wait_for_timeout(600)
    page.evaluate("window.scrollTo(0, 0)")


def products_on_page(page, retailer):
    entries = page.locator("a[href]").evaluate_all("""els => els.slice(0,2500).map(el => {
      const area = el.closest('article,li,[data-testid*="product"],[class*="product"],[class*="Product"]') || el;
      return {url:el.href,title:(el.innerText||el.getAttribute('aria-label')||'').trim(),
              context:(area.innerText||'').trim().slice(0,1300)};
    })""")
    domain = urlsplit(page.url).netloc.lower()
    result = {}
    for entry in entries:
        url = entry.get("url") or ""
        if urlsplit(url).netloc.lower() != domain:
            continue
        description = " ".join((entry.get("title", ""), entry.get("context", "")))
        gpu = GPU.search(description)
        if not gpu:
            continue
        if not re.search(r"/(?:product|produkt|p|de/product|gaming-pc|artikel|pc-systeme|gaming-pcs|gaming-pc-systeme|gaming)/",
                         urlsplit(url).path, re.I):
            continue
        key = clean_url(url)
        result[key] = {"retailer": retailer, "url": key,
                       "title": entry.get("title", "")[:180],
                       "gpu_mentioned": gpu.group(0),
                       "ram_ddr5_32_mentioned": bool(RAM.search(description)),
                       "visible_text_excerpt": description[:400],
                       "price_verified": False, "finance_verified": False,
                       "last_seen": datetime.now(timezone.utc).isoformat()}
    return list(result.values())


def next_page(page, seen):
    """Follow a visible pagination link only within the current search path."""
    current = urlsplit(page.url)
    selectors = ('a[rel="next"], a[aria-label*="Weiter"], '
                 'a[aria-label*="weiter"], a[aria-label*="Next"], a[title*="Weiter"]')
    try:
        links = page.locator(selectors)
        for index in range(min(links.count(), 12)):
            link = links.nth(index)
            if not link.is_visible():
                continue
            target = urljoin(page.url, link.get_attribute("href") or "")
            p = urlsplit(target)
            if p.netloc.lower() == current.netloc.lower() and p.path == current.path and target not in seen:
                return target
    except Exception as exc:
        logging.warning("No usable pagination: %s", str(exc)[:120])
    return None


def save(state):
    DATA.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    DATA.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(DATA / "browser-monitor.log", encoding="utf-8"),
                                  logging.StreamHandler()])
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {"candidates": {}, "checks": {}}
    state.setdefault("candidates", {})
    state.setdefault("checks", {})

    with sync_playwright() as driver:
        try:
            context = driver.chromium.launch_persistent_context(
                str(PROFILE), channel="chrome", headless=False,
                locale="de-DE", viewport={"width": 1280, "height": 850})
        except Exception as exc:
            logging.warning("Chrome startup failed: %s; trying bundled Chromium", str(exc)[:150])
            context = driver.chromium.launch_persistent_context(
                str(PROFILE), headless=False, locale="de-DE", viewport={"width": 1280, "height": 850})
        page = context.pages[0] if context.pages else context.new_page()
        try:
            logging.info("Browser monitor started; keep laptop awake. Ctrl+C to stop.")
            while True:
                started = time.monotonic()
                for retailer, search_url in SOURCES:
                    status = "unknown"
                    count = 0
                    pages = 0
                    filters = {"zero_percent_selected": False, "gpu_facets_selected": []}
                    target = search_url
                    seen = set()
                    try:
                        for index in range(PAGES_PER_SOURCE):
                            if target in seen:
                                break
                            seen.add(target)
                            response = page.goto(target, wait_until="domcontentloaded", timeout=30000)
                            page.wait_for_timeout(1600)
                            status = str(response.status) if response else "no-response"
                            if (response and response.status in (403, 429)) or is_blocked(page):
                                status = "blocked"
                                logging.warning("%s blocked. Stopping requests.", retailer)
                                break
                            if response and response.status == 404:
                                logging.warning("%s: page not found", retailer)
                                break
                            if index == 0:
                                filters = apply_store_filters(page, retailer)
                                if is_blocked(page):
                                    status = "blocked"
                                    break
                            scroll_listing(page)
                            items = products_on_page(page, retailer)
                            for item in items:
                                state["candidates"][item["url"]] = item
                            count += len(items)
                            pages += 1
                            target = next_page(page, seen)
                            if not target:
                                break
                            time.sleep(2)
                    except Exception as exc:
                        status = "error"
                        logging.warning("%s error: %s", retailer, str(exc)[:200])
                    state["checks"][retailer] = {"status": status, "candidate_links": count,
                                                  "pages": pages, "filters": filters,
                                                  "checked_at": datetime.now(timezone.utc).isoformat()}
                    state["candidates"] = dict(list(state["candidates"].items())[-500:])
                    save(state)
                    logging.info("%s: %d possible links, status %s; no confirmed alerts.", retailer, count, status)
                    time.sleep(2)
                delay = max(5, INTERVAL - (time.monotonic() - started))
                logging.info("Next scan in %.0fs. No finance-verified alerts enabled.", delay)
                time.sleep(delay)
        except KeyboardInterrupt:
            logging.info("Monitor stopped by user")
        finally:
            context.close()


if __name__ == "__main__":
    main()
