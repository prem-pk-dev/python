#!/usr/bin/env python3
"""RAM-only Playwright crawler that streams live events to the Cloudflare Worker."""
import argparse
import asyncio
import base64
import ipaddress
import json
import os
import re
import socket
import sys
import time
import gzip
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser
from site_discovery import parse_sitemap_document, same_origin_http_url, is_safe_interactive_label
from audit_helpers import audit_ui_status
from collections import deque
from urllib.parse import urldefrag, urlparse, urlunparse

import httpx
from PIL import Image
from io import BytesIO
from playwright.async_api import async_playwright

MAX_IMAGE_BYTES = 650 * 1024
DEVICES = {
    "Desktop": {"width": 1440, "height": 1000},
    "Tablet": {"width": 820, "height": 1180},
    "Mobile": {"width": 390, "height": 844},
}
DNS_CACHE = {}


MAX_SITEMAP_FILES = 20
MAX_SITEMAP_BYTES = 2 * 1024 * 1024



async def fetch_bounded_text(client, url, limit=MAX_SITEMAP_BYTES):
    """Fetch a small public discovery document without unbounded response buffering."""
    chunks = []
    size = 0
    async with client.stream("GET", url, timeout=20.0, follow_redirects=True,
                             headers={"User-Agent": "PythonScraperDashboard/1.0 (+public-site-crawler)"} ) as response:
        final_url = str(response.url)
        await validate_public_url(final_url)
        if response.status_code < 200 or response.status_code >= 300:
            return response.status_code, final_url, ""
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > limit:
                raise ValueError(f"Discovery document exceeds {limit // 1024} KB safety limit.")
            chunks.append(chunk)
        raw = b"".join(chunks)
        if final_url.lower().endswith(".gz") and raw.startswith(bytes((31, 139))):
            with gzip.GzipFile(fileobj=BytesIO(raw)) as compressed:
                raw = compressed.read(limit + 1)
            if len(raw) > limit:
                raise ValueError(f"Decompressed sitemap exceeds {limit // 1024} KB safety limit.")
        return response.status_code, final_url, raw.decode("utf-8", errors="replace")


async def discover_sitemap_urls(client, start_url, limit):
    """Discover same-host sitemap URLs; bounded by file count, bytes and requested page cap."""
    root = urlparse(start_url)
    origin = f"{root.scheme}://{root.netloc}"
    robots_url = urljoin(origin, "/robots.txt")
    robots_status = None
    robots_parser = RobotFileParser()
    sitemap_queue = deque()
    try:
        robots_status, robots_final, robots_text = await fetch_bounded_text(client, robots_url, 256 * 1024)
        if 200 <= robots_status < 300:
            robots_parser.set_url(robots_final)
            robots_parser.parse(robots_text.splitlines())
            for line in robots_text.splitlines():
                if line.strip().lower().startswith("sitemap:"):
                    sitemap_queue.append(line.split(":", 1)[1].strip())
    except Exception as exc:
        print(f"[discovery-warning] robots.txt unavailable: {str(exc)[:180]}", flush=True)
    if not sitemap_queue:
        sitemap_queue.append(urljoin(origin, "/sitemap.xml"))

    found = []
    found_set = set()
    visited_sitemaps = set()
    sitemap_count = 0
    while sitemap_queue and sitemap_count < MAX_SITEMAP_FILES and len(found) < limit:
        sitemap_url = sitemap_queue.popleft()
        if sitemap_url in visited_sitemaps:
            continue
        visited_sitemaps.add(sitemap_url)
        if not same_origin_http_url(sitemap_url, start_url):
            continue
        try:
            await validate_public_url(sitemap_url)
            status, final_url, xml_text = await fetch_bounded_text(client, sitemap_url)
            sitemap_count += 1
            if status < 200 or status >= 300:
                continue
            kind, locations = parse_sitemap_document(xml_text)
            if not same_origin_http_url(final_url, start_url):
                raise ValueError("Sitemap redirected outside the entry origin.")
            if kind == "index":
                for location in locations:
                    child = urljoin(final_url, location)
                    if same_origin_http_url(child, start_url) and child not in visited_sitemaps and len(sitemap_queue) < MAX_SITEMAP_FILES:
                        sitemap_queue.append(child)
            elif kind == "urlset":
                for location in locations:
                    candidate = normalize_url(urljoin(final_url, location))
                    if not same_origin_http_url(candidate, start_url) or candidate in found_set:
                        continue
                    if not robots_parser.can_fetch("*", candidate) and robots_status and 200 <= robots_status < 300:
                        continue
                    found_set.add(candidate)
                    found.append(candidate)
                    if len(found) >= limit:
                        break
        except Exception as exc:
            print(f"[discovery-warning] sitemap skipped {sitemap_url}: {str(exc)[:180]}", flush=True)
    return found, {"robots_status": robots_status, "sitemaps_read": sitemap_count,
                   "sitemap_limit": MAX_SITEMAP_FILES, "url_limit": limit,
                   "sitemaps_truncated": bool(sitemap_queue), "url_limit_reached": bool(limit and len(found) >= limit),
                   "robots_url": robots_url}, robots_parser


def normalize_url(value):
    parsed = urlparse(urldefrag(value)[0])
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", parsed.params, parsed.query, ""))


def is_public_ip(value):
    try:
        address = ipaddress.ip_address(value.split("%", 1)[0])
        return address.is_global and not (
            address.is_private or address.is_loopback or address.is_link_local
            or address.is_reserved or address.is_multicast or address.is_unspecified
        )
    except ValueError:
        return False


async def validate_public_url(value):
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only public HTTP/HTTPS URLs without credentials are accepted.")
    host = parsed.hostname.rstrip(".").lower()
    if host in ("localhost", "metadata.google.internal") or host.endswith((".localhost", ".local", ".internal", ".lan", ".home", ".test")):
        raise ValueError("Local and internal hostnames are blocked.")
    try:
        ipaddress.ip_address(host)
        raise ValueError("IP-literal URLs are blocked; use a public hostname.")
    except ValueError as exc:
        if "IP-literal" in str(exc):
            raise
    if "." not in host:
        raise ValueError("A fully qualified public hostname is required.")
    if host not in DNS_CACHE or DNS_CACHE[host] < time.monotonic():
        loop = asyncio.get_running_loop()
        try:
            records = await loop.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ValueError(f"DNS lookup failed for {host}: {exc}") from exc
        addresses = {record[4][0] for record in records}
        if not addresses or any(not is_public_ip(address) for address in addresses):
            raise ValueError(f"Hostname {host} resolves to a non-public IP address.")
        DNS_CACHE[host] = time.monotonic() + 10
    return value


async def emit(client, crawl_id, event_type, **payload):
    message = {"crawl_id": crawl_id, "type": event_type, "timestamp": int(time.time() * 1000), "workflow_run_id": os.environ.get("GITHUB_RUN_ID"), **payload}
    try:
        response = await client.post(
            f"{os.environ['WORKER_BASE_URL'].rstrip('/')}/api/crawl/{crawl_id}/ingest",
            json=message,
            headers={"Authorization": f"Bearer {os.environ['INGEST_SECRET']}"},
            timeout=20.0,
        )
        response.raise_for_status()
    except Exception as exc:
        print(f"[stream-warning] {event_type} delivery failed: {exc}", flush=True)


def compact_image(raw, max_bytes=MAX_IMAGE_BYTES, max_height=5000):
    image = Image.open(BytesIO(raw)).convert("RGB")
    if image.height > max_height:
        width = max(1, round(image.width * max_height / image.height))
        image = image.resize((width, max_height), Image.Resampling.LANCZOS)
    for quality in (62, 55, 48, 42, 36, 30):
        out = BytesIO()
        image.save(out, format="JPEG", quality=quality, optimize=True, progressive=True)
        data = out.getvalue()
        if len(data) <= max_bytes:
            return data
    scale = 0.8
    while scale > 0.25:
        image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))), Image.Resampling.LANCZOS)
        out = BytesIO()
        image.save(out, format="JPEG", quality=30, optimize=True, progressive=True)
        data = out.getvalue()
        if len(data) <= max_bytes:
            return data
        scale *= 0.8
    raise ValueError("Screenshot could not be reduced below the live-frame size limit.")


async def send_image(client, crawl_id, browser_page, event_type, **metadata):
    try:
        raw = await browser_page.screenshot(type="jpeg", quality=55, full_page=False, animations="disabled", timeout=5000)
        data = compact_image(raw)
        await emit(client, crawl_id, event_type, image=base64.b64encode(data).decode("ascii"), mime="image/jpeg", **metadata)
    except Exception as exc:
        await emit(client, crawl_id, "log", level="warning", message=f"Frame skipped: {str(exc)[:220]}")


async def live_preview(client, crawl_id, page, details):
    while True:
        await asyncio.sleep(1.5)
        if page.is_closed():
            return
        await send_image(client, crawl_id, page, "frame", **details)


async def request_guard(route):
    try:
        await validate_public_url(route.request.url)
        await route.continue_()
    except Exception:
        await route.abort("blockedbyclient")


async def scroll_page_for_full_capture(page, max_steps=120):
    """Visit the full document in bounded increments so lazy-loaded content renders."""
    try:
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(150)
        stable_height = 0
        stable_rounds = 0
        for _ in range(max_steps):
            metrics = await page.evaluate("""() => {
                const step = Math.max(300, Math.floor(window.innerHeight * 0.8));
                window.scrollBy(0, step);
                return {y: window.scrollY, height: document.documentElement.scrollHeight,
                        viewport: window.innerHeight};
            }""")
            await page.wait_for_timeout(220)
            if metrics["y"] + metrics["viewport"] >= metrics["height"] - 4:
                current_height = await page.evaluate("document.documentElement.scrollHeight")
                if current_height == stable_height:
                    stable_rounds += 1
                else:
                    stable_height = current_height
                    stable_rounds = 0
                if stable_rounds >= 3:
                    break
        await page.evaluate("""async () => {
            const images = [...document.images];
            await Promise.race([
                Promise.all(images.map(img => img.decode().catch(() => {}))),
                new Promise(resolve => setTimeout(resolve, 3000))
            ]);
        }""")
    finally:
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(350)


async def interaction_ui_state(page):
    """Bounded structural observation, not proof of business success."""
    return await page.evaluate("""() => {
        const visible = el => !!(el.getClientRects().length) &&
            getComputedStyle(el).visibility !== 'hidden';
        return {
            dialogs: [...document.querySelectorAll('dialog,[role="dialog"]')].filter(visible).length,
            expanded: document.querySelectorAll('[aria-expanded="true"]').length,
            selected: document.querySelectorAll('[aria-selected="true"]').length,
            checked: document.querySelectorAll(':checked,[aria-checked="true"]').length,
            alerts: [...document.querySelectorAll('[role="alert"]')].filter(visible).length,
            controls: document.querySelectorAll('button,[role="button"],input,select').length
        };
    }""")


async def auto_click_safe_controls(page, client, crawl_id, url, page_number, root_url, max_clicks=24, error_counters=None):
    """Click a bounded set of visible, non-form UI controls; never submit or leave origin."""
    selector = "button,[role='tab'],input[type='checkbox'],input[type='radio'],[role='switch'],[aria-pressed]"
    controls = page.locator(selector)
    try:
        count = min(await controls.count(), 60)
    except Exception:
        return 0, [], []
    clicked = 0
    navigated_urls = []
    clicked_actions = []
    attempted = set()
    reported = set()
    for attempt in range(120):
        if clicked >= max_clicks or page.is_closed():
            break
        count = min(await controls.count(), 60)
        if not count:
            break
        index = attempt % count
        control = controls.nth(index)
        details = {}
        evidence_id = f"page{page_number}-interaction{attempt + 1}"
        try:
            details = await control.evaluate("""el => {
                const style = getComputedStyle(el), rect = el.getBoundingClientRect();
                const visible = !!(rect.width && rect.height) && style.display !== 'none' &&
                    style.visibility !== 'hidden' && Number(style.opacity || 1) > 0 &&
                    rect.bottom > rect.top && rect.right > rect.left;
                return {
                    visible, disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true',
                    type: (el.getAttribute('type') || '').toLowerCase(),
                    tag: el.tagName.toLowerCase(), role: el.getAttribute('role') || '',
                    inForm: !!el.closest('form'),
                    label: [el.getAttribute('aria-label'), el.getAttribute('title'),
                        el.labels ? [...el.labels].map(label => label.innerText).join(' ') : '',
                        (el.getAttribute('aria-labelledby') || '').trim().split(' ').map(id => document.getElementById(id)?.innerText || '').join(' '),
                        el.innerText, el.value, el.getAttribute('name')].filter(Boolean).join(' ').trim()
                };
            }""")
            observation = (normalize_url(page.url), index, details["label"],
                           details["visible"], details["disabled"])
            if observation in reported:
                continue
            reported.add(observation)
            if not details["visible"] or details["disabled"]:
                await emit(client, crawl_id, "interaction_result", url=url, page=page_number,
                           result={"index": index, "label": details["label"][:120],
                                   "interaction_status": "BLOCKED" if details["disabled"] else "NOT_TESTED",
                                   "functional_status": "NOT_TESTED",
                                   "reason": "Disabled control" if details["disabled"] else "Control hidden or has no rendered area"})
                continue
            if not is_safe_interactive_label(
                details["label"], details["tag"], details["type"], details["inForm"]
            ):
                await emit(client, crawl_id, "interaction_result", url=url, page=page_number,
                           result={"index": index, "label": details["label"][:120],
                                   "interaction_status": "BLOCKED", "functional_status": "NOT_TESTED",
                                   "reason": "Excluded by safe interaction policy"})
                continue
            before_url = normalize_url(page.url)
            identity = (before_url, index, details["label"], details["tag"], details["role"])
            if identity in attempted:
                continue
            attempted.add(identity)
            await emit(
                client, crawl_id, "log", level="info",
                message=f"Safe auto-click {clicked + 1}: {details['label'][:90]}",
                url=url, page=page_number,
            )
            # Retry only preflight checks, never an actual click with uncertain outcome.
            recovery_used = False
            try:
                await control.scroll_into_view_if_needed(timeout=2500)
                await control.click(trial=True, timeout=2500)
            except Exception:
                recovery_used = True
                await page.wait_for_timeout(350)
                await control.scroll_into_view_if_needed(timeout=2500)
                await control.click(trial=True, timeout=2500)
            current = await control.evaluate("""el => ({
                label: [el.getAttribute('aria-label'), el.getAttribute('title'),
                    el.labels ? [...el.labels].map(label => label.innerText).join(' ') : '',
                    (el.getAttribute('aria-labelledby') || '').trim().split(' ').map(id => document.getElementById(id)?.innerText || '').join(' '),
                    el.innerText, el.value, el.getAttribute('name')].filter(Boolean).join(' ').trim(),
                tag: el.tagName.toLowerCase(), type: (el.getAttribute('type') || '').toLowerCase(),
                inForm: !!el.closest('form')
            })""")
            if any(current[key] != details[key] for key in ("label", "tag", "type", "inForm")):
                raise RuntimeError("Control changed during preflight; click cancelled.")
            if normalize_url(page.url) != before_url:
                raise RuntimeError("Page changed during preflight; click cancelled.")
            # Infer only an explicit accessibility contract, not business success.
            contract = await control.evaluate("""el => ({
                expanded: el.getAttribute('aria-expanded'),
                target: el.getAttribute('aria-controls')
            })""")
            try:
                before_state = await interaction_ui_state(page)
            except Exception:
                before_state = None
            await capture_screenshot(client, crawl_id, page, url, page_number,
                                     "Desktop", evidence_id + "-before", "interaction_before")
            error_before = {key: counter[0] for key, counter in (error_counters or {}).items()}
            await control.click(timeout=2500, no_wait_after=True)
            clicked += 1
            clicked_actions.append({"label": details["label"][:120], "role": details["role"] or details["tag"], "url_before": before_url, "recovery_used": recovery_used, "interaction_status": "PASS", "functional_status": "NOT_TESTED", "reason": "Click completed; expected business outcome not verified."})
            await page.wait_for_timeout(180)
            if page.is_closed():
                break
            after_url = normalize_url(page.url)
            clicked_actions[-1]["url_after"] = after_url
            target = contract.get("target") or ""
            if (after_url == before_url and contract.get("expanded") in ("true", "false")
                    and target and len(target) <= 120
                    and all(ch.isascii() and (ch.isalnum() or ch in "_-") for ch in target)):
                from functional_checks import verify
                expectation = {"kind": "visible" if contract["expanded"] == "false" else "hidden",
                               "selector": '[id="' + target + '"]', "value": target}
                outcome = await verify(page, expectation)
                clicked_actions[-1]["ui_assertion"] = outcome
                # A verified UI contract is narrower than end-to-end functionality.
                clicked_actions[-1]["reason"] = "Accessibility target visibility checked; business outcome not verified."

            clicked_actions[-1]["evidence_id"] = evidence_id
            clicked_actions[-1]["error_window"] = {
                "counts": {key: max(0, counter[0] - error_before[key])
                           for key, counter in (error_counters or {}).items()},
                "status": "OBSERVED" if error_counters else "NOT_TESTED",
                "attribution": "Temporal correlation only; delayed errors may be missed."
            }
            try:
                after_state = await interaction_ui_state(page)
                clicked_actions[-1]["ui_state"] = {
                    "before": before_state, "after": after_state,
                    "changed": [key for key in after_state if before_state is not None
                                and before_state.get(key) != after_state[key]],
                    "status": "OBSERVED" if before_state is not None else "NOT_TESTED"
                }
            except Exception:
                clicked_actions[-1]["ui_state"] = {"status": "NOT_TESTED"}

            await capture_screenshot(client, crawl_id, page, url, page_number,
                                     "Desktop", evidence_id + "-after", "interaction_after")
            await emit(client, crawl_id, "interaction_result", url=url, page=page_number, result=clicked_actions[-1])
            if after_url != before_url:
                if same_origin_http_url(after_url, root_url):
                    navigated_urls.append(after_url)
                # Return to the page under inspection; the navigated URL remains queued for its own pass.
                await page.goto(before_url, wait_until="domcontentloaded", timeout=12000)
        except Exception as exc:
            if not page.is_closed():
                await capture_screenshot(client, crawl_id, page, url, page_number,
                                         "Desktop", evidence_id + "-failure", "interaction_failure")
            await emit(client, crawl_id, "interaction_result", url=url, page=page_number,
                       result={"index": index, "label": details.get("label", "")[:120],
                               "evidence_id": evidence_id,
                               "interaction_status": "BLOCKED", "functional_status": "NOT_TESTED",
                               "reason": str(exc)[:150]})
            await emit(
                client, crawl_id, "log", level="warning",
                message=f"Safe auto-click skipped control {index + 1}: {str(exc)[:150]}",
                url=url, page=page_number,
            )
    if not page.is_closed():
        try:
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(120)
        except Exception:
            pass
    if clicked:
        await emit(
            client, crawl_id, "log", level="success",
            message=f"Safe auto-clicker completed: {clicked} control(s) clicked on this page.",
            url=url, page=page_number,
        )
    return clicked, navigated_urls, clicked_actions


async def dismiss_native_dialog(dialog):
    """Dismiss JavaScript alert/confirm/prompt dialogs so they cannot stall the runner."""
    try:
        await dialog.dismiss()
    except Exception:
        pass


async def capture_annotated_viewport(client, crawl_id, page, url, page_number, device):
    """Capture fresh geometry and a separate annotated viewport image."""
    try:
        from visual_annotations import annotate_viewport
        geometry = await page.evaluate("""() => {
            const candidates = [];
            for (const el of document.querySelectorAll('button,a[href],input,[role="button"],h1,h2,h3')) {
                const r = el.getBoundingClientRect(), s = getComputedStyle(el);
                if (!r.width || !r.height || r.bottom <= 0 || r.top >= innerHeight ||
                    r.right <= 0 || r.left >= innerWidth || s.visibility === 'hidden') continue;
                const bounds = {x:r.left,y:r.top,width:r.width,height:r.height};
                if (r.left < -2 || r.right > innerWidth+2)
                    candidates.push({kind:'viewport_overflow_elements',bounds});
                if (innerWidth <= 768 && el.matches('button,a[href],input,[role="button"]') &&
                    (r.width < 24 || r.height < 24))
                    candidates.push({kind:'small_touch_targets',bounds});
                if (['hidden','clip'].includes(s.overflowX) && el.scrollWidth > el.clientWidth+2)
                    candidates.push({kind:'text_clipping',bounds});
                if (candidates.length >= 30) break;
            }
            return {width:innerWidth,height:innerHeight,candidates:candidates.slice(0,30)};
        }""")
        if not geometry["candidates"]:
            return
        raw = await page.screenshot(type="png", full_page=False, timeout=15000)
        annotated, markers = annotate_viewport(raw, geometry["candidates"], geometry["width"], geometry["height"])
        if not markers:
            return
        image = compact_image(annotated, max_height=2400)
        await emit(client, crawl_id, "screenshot", url=url, page=page_number,
                   device=device, mode="annotated_viewport", mime="image/jpeg",
                   filename=f"page{page_number}-{device.lower()}-annotated.jpg",
                   image=base64.b64encode(image).decode("ascii"),
                   ui_status="NEEDS_REVIEW", annotation_markers=markers,
                   annotation_coordinate_space="original viewport screenshot before compression")
    except Exception as exc:
        await emit(client, crawl_id, "log", level="warning",
                   message=f"Annotation capture skipped: {str(exc)[:150]}", url=url, page=page_number)


async def capture_screenshot(client, crawl_id, page, url, page_number, device, mode, ui_status):
    try:
        raw = await page.screenshot(
            type="jpeg", quality=58, full_page=(mode == "full_page"),
            animations="disabled", timeout=30000,
        )
        image = compact_image(raw, max_height=5000 if mode == "full_page" else 2400)
        await emit(
            client, crawl_id, "screenshot",
            url=url, page=page_number, device=device, mode=mode,
            mime="image/jpeg", filename=f"page{page_number}-{device.lower()}-{mode}.jpg",
            image=base64.b64encode(image).decode("ascii"), ui_status=ui_status,
        )
    except Exception as exc:
        await emit(client, crawl_id, "log", level="error", message=f"{device} {mode} screenshot skipped: {str(exc)[:240]}")


async def collect_full_page_audit(
    page, url, phase, selected_devices, response, started,
    console_errors, page_errors, failed_network_responses,
    console_error_total, page_error_total, failed_network_total,
    total_page_bytes, heavy_images, auto_clicked_actions=None,
):
    """Collect a full in-memory audit snapshot for one page state and its viewports."""
    await scroll_page_for_full_capture(page, max_steps=40)
    viewport_names = list(dict.fromkeys(["Desktop", "Mobile", *selected_devices]))
    viewport_checks = {}
    for device in viewport_names:
        await page.set_viewport_size(DEVICES[device])
        await page.wait_for_timeout(180)
        viewport_checks[device] = await page.evaluate("""() => {
            const visible = el => {
                const style = getComputedStyle(el), r = el.getBoundingClientRect();
                return r.width > 1 && r.height > 1 && style.display !== 'none' &&
                    style.visibility !== 'hidden' && Number(style.opacity || 1) > 0 &&
                    r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
            };
            const rectOf = el => {
                const r = el.getBoundingClientRect();
                return {left:r.left, top:r.top, right:r.right, bottom:r.bottom,
                        width:r.width, height:r.height};
            };
            const images = [...document.images];
            const brokenImages = images.filter(img => !img.complete || img.naturalWidth === 0);
            const clippingWarnings = [];
            const overlapWarnings = [];
            const candidates = [...document.querySelectorAll(
                'button,a[href],input,select,textarea,[role="button"],[role="tab"],h1,h2,h3,img,[role="dialog"]'
            )].filter(visible).slice(0, 100);
            for (const el of candidates) {
                const r = rectOf(el);
                let parent = el.parentElement;
                while (parent && parent !== document.body && parent !== document.documentElement) {
                    const style = getComputedStyle(parent);
                    const pr = parent.getBoundingClientRect();
                    const clipsX = ['hidden','clip','auto','scroll'].includes(style.overflowX);
                    const clipsY = ['hidden','clip','auto','scroll'].includes(style.overflowY);
                    const clippedX = clipsX && (r.left < pr.left - 2 || r.right > pr.right + 2);
                    const clippedY = clipsY && (r.top < pr.top - 2 || r.bottom > pr.bottom + 2);
                    if (clippedX || clippedY) {
                        clippingWarnings.push({
                            element: el.tagName.toLowerCase(),
                            label: (el.innerText || el.getAttribute('aria-label') || el.getAttribute('alt') || '').trim().slice(0, 100),
                            clipped_by: parent.tagName.toLowerCase() + (parent.id ? '#'+parent.id : ''),
                            axes: [clippedX ? 'horizontal' : '', clippedY ? 'vertical' : ''].filter(Boolean)
                        });
                        break;
                    }
                    parent = parent.parentElement;
                }
                if (clippingWarnings.length >= 25) break;
            }
            for (let i=0; i<candidates.length && overlapWarnings.length<25; i++) {
                const a=candidates[i], ar=rectOf(a), aa=ar.width*ar.height;
                if (aa < 900) continue;
                for (let j=i+1; j<candidates.length && overlapWarnings.length<25; j++) {
                    const b=candidates[j];
                    if (a.contains(b) || b.contains(a)) continue;
                    const br=rectOf(b), ba=br.width*br.height;
                    if (ba < 900) continue;
                    const iw=Math.max(0,Math.min(ar.right,br.right)-Math.max(ar.left,br.left));
                    const ih=Math.max(0,Math.min(ar.bottom,br.bottom)-Math.max(ar.top,br.top));
                    const intersection=iw*ih;
                    if (intersection/Math.min(aa,ba) < 0.30) continue;
                    overlapWarnings.push({
                        first: a.tagName.toLowerCase() + (a.id ? '#'+a.id : ''),
                        second: b.tagName.toLowerCase() + (b.id ? '#'+b.id : ''),
                        overlap_percent: Math.round(intersection/Math.min(aa,ba)*100)
                    });
                }
            }
            const textClipping = [];
            const smallTargets = [];
            const overflowElements = [];
            for (const el of candidates) {
                const r = rectOf(el), style = getComputedStyle(el);
                const label = (el.getAttribute('aria-label') || el.innerText || '').trim().slice(0,100);
                const item = {element: el.tagName.toLowerCase(), label,
                    bounds: {x: Math.round(r.left), y: Math.round(r.top),
                             width: Math.round(r.width), height: Math.round(r.height)}};
                if (textClipping.length < 25 && label &&
                    ((['hidden','clip'].includes(style.overflowX) && el.scrollWidth > el.clientWidth + 2) ||
                     (['hidden','clip'].includes(style.overflowY) && el.scrollHeight > el.clientHeight + 2))) {
                    textClipping.push({...item, intentional_ellipsis: style.textOverflow === 'ellipsis',
                        status: 'NEEDS_REVIEW'});
                }
                if (smallTargets.length < 25 && innerWidth <= 768 &&
                    el.matches('button,a[href],[role="button"],[role="tab"],input') &&
                    (r.width < 24 || r.height < 24)) {
                    smallTargets.push({...item, status: 'NEEDS_REVIEW'});
                }
                if (overflowElements.length < 25 && (r.left < -2 || r.right > innerWidth + 2)) {
                    overflowElements.push({...item, status: 'NEEDS_REVIEW'});
                }
            }
            const spacingWarnings = [];
            const fixedRegionWarnings = [];
            const regions = [...document.querySelectorAll('header,nav,aside,[role="banner"],[role="navigation"],[role="complementary"]')].filter(visible).slice(0,30);
            for (const el of regions) {
                const r = rectOf(el), style = getComputedStyle(el);
                if (!['sticky','fixed'].includes(style.position)) continue;
                const reasons = [];
                if (r.top < -2) reasons.push('region_above_viewport');
                if (r.height > innerHeight && !['auto','scroll'].includes(style.overflowY))
                    reasons.push('oversized_region_without_own_scroll');
                if (r.left < -2 || r.right > innerWidth + 2) reasons.push('horizontal_region_overflow');
                if (reasons.length) fixedRegionWarnings.push({element: el.tagName.toLowerCase(),
                    position: style.position, reasons, status: 'NEEDS_REVIEW'});
            }
            for (const parent of [...document.querySelectorAll('main,section,nav,aside,ul')].slice(0,100)) {
                if (spacingWarnings.length >= 25) break;
                const style = getComputedStyle(parent);
                if (style.display !== 'flex' || style.flexWrap !== 'nowrap' ||
                    !['row','column'].includes(style.flexDirection)) continue;
                const children = [...parent.children].filter(visible).slice(0,20);
                if (children.length < 4) continue;
                const axis = style.flexDirection === 'row' ? 'horizontal' : 'vertical';
                const rects = children.map(rectOf).sort((a,b) => axis === 'horizontal' ? a.left-b.left : a.top-b.top);
                const gaps = rects.slice(1).map((r,i) => Math.round(axis === 'horizontal' ? r.left-rects[i].right : r.top-rects[i].bottom));
                if (gaps.some(g => g < 0)) continue;
                const min = Math.min(...gaps), max = Math.max(...gaps);
                if (max-min >= 16 && max >= 2*Math.max(min,1)) spacingWarnings.push({
                    element: parent.tagName.toLowerCase(), axis, gaps_px: gaps, status: 'NEEDS_REVIEW'});
            }
            const title=document.querySelector('title')?.textContent?.trim() || '';
            const description=document.querySelector('meta[name="description"]')?.content?.trim() || '';
            const headings=[...document.querySelectorAll('h1')].map(h=>h.innerText.trim()).filter(Boolean);
            const missingAlt=images.filter(img=>!img.hasAttribute('alt') || !img.getAttribute('alt').trim());
            return {
                viewport_width: innerWidth,
                document_width: document.documentElement.scrollWidth,
                horizontal_overflow: document.documentElement.scrollWidth > innerWidth,
                broken_images: brokenImages.length,
                broken_image_urls: brokenImages.slice(0,50).map(img=>img.currentSrc || img.src || ''),
                layout_warnings: {
                    clipped: clippingWarnings,
                    text_clipping: textClipping,
                    inconsistent_spacing: spacingWarnings,
                    fixed_region_warnings: fixedRegionWarnings,
                    small_touch_targets: smallTargets,
                    viewport_overflow_elements: overflowElements,
                    sample_limit: 100,
                    sampled_elements: candidates.length,
                    overlapping: overlapWarnings,
                    clipped_count: clippingWarnings.length,
                    overlapping_count: overlapWarnings.length
                },
                seo: {
                    title_present: !!title,
                    title,
                    meta_description_present: !!description,
                    meta_description: description,
                    h1_present: headings.length > 0,
                    h1_count: headings.length,
                    h1_text: headings.slice(0,10),
                    images_missing_alt: missingAlt.length,
                    missing_alt_images: missingAlt.slice(0,50).map(img=>img.currentSrc || img.src || '')
                }
            };
        }""")
        # Observe actual scroll movement without assuming every header must stay fixed.
        try:
            viewport_checks[device]["scroll_behavior"] = await page.evaluate("""async () => {
                const root = document.scrollingElement;
                const original = root.scrollTop;
                const regions = [...document.querySelectorAll('header,aside,nav,[role="banner"],[role="complementary"]')]
                    .filter(el => ['fixed','sticky'].includes(getComputedStyle(el).position)).slice(0,20);
                const snapshot = () => regions.map(el => {
                    const r = el.getBoundingClientRect();
                    return {tag: el.tagName.toLowerCase(), position: getComputedStyle(el).position,
                        top: Math.round(r.top), bottom: Math.round(r.bottom), height: Math.round(r.height)};
                });
                const wait = () => new Promise(resolve => setTimeout(resolve, 200));
                try {
                    root.scrollTop = 0;
                    await wait();
                    const before = snapshot(), start = root.scrollTop;
                    root.scrollTop = Math.min(600, Math.max(0, root.scrollHeight-root.clientHeight));
                    await wait();
                    const after = snapshot(), end = root.scrollTop;
                    return {status: end-start >= 50 ? 'OBSERVED' : 'NOT_TESTED',
                        scroll_delta: end-start, before, after,
                        warnings: end-start >= 50 ? after.flatMap((r,i) =>
                            r.position === 'fixed' && Math.abs(r.top-before[i].top)>4
                            ? [{region:i, reason:'fixed_region_moved', status:'NEEDS_REVIEW'}] : []) : []};
                } finally { root.scrollTop = original; }
            }""")
        except Exception as exc:
            viewport_checks[device]["scroll_behavior"] = {"status": "NOT_TESTED", "reason": str(exc)[:150]}
        # Keep annotations separate from the live DOM and original evidence.
        try:
            warnings = viewport_checks[device]["layout_warnings"]
            boxes = [(kind, item["bounds"]) for kind in
                     ("text_clipping", "small_touch_targets", "viewport_overflow_elements")
                     for item in warnings.get(kind, [])][:30]
            if boxes:
                # Geometry was sampled before the scroll probe; refresh only when
                # the original scroll position has settled in a future capture.
                viewport_checks[device]["annotation_candidates"] = [
                    {"kind": kind, "bounds": bounds} for kind, bounds in boxes
                ]
        except Exception:
            viewport_checks[device]["annotation_candidates"] = []
    await page.set_viewport_size(DEVICES["Desktop"])
    nav_timing = await page.evaluate("""() => {
        const n=performance.getEntriesByType('navigation')[0];
        return n ? Math.round(n.loadEventEnd || n.domContentLoadedEventEnd || performance.now())
                 : Math.round(performance.now());
    }""")
    primary = viewport_checks["Desktop"]
    all_layout = {
        "clipped": [dict(device=name, **item) for name, metrics in viewport_checks.items()
                    for item in metrics["layout_warnings"]["clipped"]],
        "overlapping": [dict(device=name, **item) for name, metrics in viewport_checks.items()
                        for item in metrics["layout_warnings"]["overlapping"]],
    }
    all_layout["clipped_count"] = len(all_layout["clipped"])
    all_layout["overlapping_count"] = len(all_layout["overlapping"])
    return {
        "url": url,
        "audit_phase": phase,
        "http_status": response.status if response else None,
        "http_ok": bool(response and 200 <= response.status < 400),
        "load_time_ms": nav_timing,
        "elapsed_since_navigation_ms": round((time.perf_counter() - started) * 1000),
        "total_page_bytes": total_page_bytes,
        "total_page_size_kb": round(total_page_bytes / 1024, 1),
        "heavy_images": heavy_images[:30],
        "heavy_image_count": len(heavy_images),
        "console_errors": console_errors[:40],
        "console_error_count": console_error_total[0],
        "page_errors": page_errors[:40],
        "page_error_count": page_error_total[0],
        "failed_network_responses": failed_network_responses[:100],
        "failed_network_response_count": failed_network_total[0],
        "broken_assets": failed_network_responses[:50],
        "broken_asset_count": failed_network_total[0],
        "auto_clicked_controls": len(auto_clicked_actions or []),
        "auto_clicked_actions": auto_clicked_actions or [],
        "viewport_checks": viewport_checks,
        "devices": viewport_checks,
        "horizontal_overflow": any(item["horizontal_overflow"] for item in viewport_checks.values()),
        "broken_images": max((item["broken_images"] for item in viewport_checks.values()), default=0),
        "layout_warnings": all_layout,
        "seo": primary["seo"],
    }



async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--crawl-id", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--max-pages", type=int, default=50)
    parser.add_argument("--devices", default="Desktop,Tablet,Mobile")
    parser.add_argument("--screenshot-mode", choices=("viewport", "full_page", "both"), default="both")
    parser.add_argument("--file-contracts", help="Local JSON file with explicitly approved per-URL contracts")
    parser.add_argument("--authorize-file-tests", action="store_true")
    args = parser.parse_args()
    file_contracts = {}
    if args.file_contracts:
        if not args.authorize_file_tests:
            parser.error("File workflows require explicit authorization")
        from pathlib import Path
        with Path(args.file_contracts).open("rb") as stream:
            raw = stream.read(262145)
        if len(raw) > 262144:
            parser.error("File contracts exceed size limit")
        file_contracts = json.loads(raw)
        if not isinstance(file_contracts, dict) or len(file_contracts) > 100:
            parser.error("Expected at most 100 per-URL contracts")

    crawl_id = args.crawl_id
    start_url = normalize_url(args.url)
    limit = max(1, min(args.max_pages, 100))
    selected = [name for name in args.devices.split(",") if name in DEVICES]
    if not selected:
        raise SystemExit("At least one valid device is required.")
    await validate_public_url(start_url)

    async with httpx.AsyncClient() as client:
        await emit(client, crawl_id, "booting", message="Launching Chromium runner", max_pages=limit, devices=selected)
        records = []
        sitemap_urls, discovery_meta, robots_parser = await discover_sitemap_urls(client, start_url, max(0, limit - 1))
        if discovery_meta["robots_status"] and 200 <= discovery_meta["robots_status"] < 300 and not robots_parser.can_fetch("*", start_url):
            raise ValueError("The requested start URL is disallowed by the site's robots.txt rules.")
        # Crawl the entry point first. Sitemap candidates are interleaved with links found
        # on visited pages so one large sitemap cannot crowd out same-origin navigation.
        queue = deque([start_url])
        sitemap_queue = deque(url for url in sitemap_urls if url != start_url)
        discovered_urls = [start_url]
        discovered_set = {start_url}
        root_origin = start_url
        await emit(client, crawl_id, "url_inventory", urls=discovered_urls, total=len(discovered_urls),
                   truncated=bool(sitemap_queue), sources=["robots.txt", "sitemap.xml", "same-origin links"],
                   discovery=discovery_meta, message="URL discovery started from the entered website")
        seen = set()

        async def enqueue_discovered(candidate, source):
            try:
                candidate = normalize_url(urljoin(start_url, candidate))
                if not same_origin_http_url(candidate, root_origin):
                    return False
                if candidate in discovered_set or len(discovered_urls) >= limit:
                    return False
                if not robots_parser.can_fetch("*", candidate):
                    return False
                await validate_public_url(candidate)
                discovered_set.add(candidate)
                discovered_urls.append(candidate)
                queue.append(candidate)
                await emit(client, crawl_id, "url_inventory", urls=discovered_urls,
                           total=len(discovered_urls), truncated=bool(sitemap_queue) or len(discovered_urls) >= limit,
                           sources=["robots.txt", "sitemap.xml", "same-origin links"],
                           discovery=discovery_meta,
                           message=f"Discovered {len(discovered_urls)}/{limit} URLs ({source})")
                return True
            except Exception as exc:
                await emit(client, crawl_id, "log", level="warning",
                           message=f"Skipped discovered URL: {str(exc)[:150]}")
                return False
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            try:
                while queue and len(seen) < limit:
                    url = queue.popleft()
                    if url in seen:
                        continue
                    await validate_public_url(url)
                    seen.add(url)
                    page_number = len(records) + 1
                    page = await browser.new_page(viewport=DEVICES["Desktop"])
                    async def same_origin_request_guard(route):
                        request = route.request
                        if request.is_navigation_request() and not same_origin_http_url(request.url, root_origin):
                            await route.abort("blockedbyclient")
                            return
                        await request_guard(route)
                    await page.route("**/*", same_origin_request_guard)
                    console_errors = []
                    page_errors = []
                    failed_network_responses = []
                    console_error_total = [0]
                    page_error_total = [0]
                    failed_network_total = [0]
                    heavy_images = []
                    total_page_bytes = 0
                    response_tasks = set()
                    def record_console_error(message):
                        if message.type == "error":
                            console_error_total[0] += 1
                            if len(console_errors) < 40:
                                console_errors.append(message.text[:500])

                    def record_page_error(error):
                        page_error_total[0] += 1
                        if len(page_errors) < 40:
                            page_errors.append(str(error)[:500])

                    page.on("console", record_console_error)
                    page.on("pageerror", record_page_error)

                    async def inspect_response(asset_response):
                        nonlocal total_page_bytes
                        try:
                            headers = await asset_response.all_headers()
                            size = int(headers.get("content-length", "0") or 0)
                            total_page_bytes += size
                            resource_type = asset_response.request.resource_type
                            if resource_type == "image" and size > 500 * 1024 and len(heavy_images) < 30:
                                heavy_images.append({"url": asset_response.url, "bytes": size})
                            if asset_response.status >= 400:
                                failed_network_total[0] += 1
                            if asset_response.status >= 400 and len(failed_network_responses) < 100:
                                failed_network_responses.append({
                                    "url": asset_response.url, "status": asset_response.status,
                                    "resource_type": resource_type,
                                })
                        except Exception:
                            pass

                    def schedule_response_inspection(asset_response):
                        task = asyncio.create_task(inspect_response(asset_response))
                        response_tasks.add(task)
                        task.add_done_callback(response_tasks.discard)

                    async def flush_response_inspections():
                        pending = tuple(response_tasks)
                        if pending:
                            try:
                                await asyncio.wait_for(
                                    asyncio.gather(*pending, return_exceptions=True), timeout=3.0
                                )
                            except asyncio.TimeoutError:
                                await emit(client, crawl_id, "log", level="warning",
                                           message="Some network response details timed out; continuing audit.",
                                           url=url, page=page_number)

                    page.on("response", schedule_response_inspection)
                    page.on("dialog", lambda dialog: asyncio.create_task(dismiss_native_dialog(dialog)))
                    started = time.perf_counter()
                    response = None
                    preview_task = None
                    await emit(client, crawl_id, "opening_url", url=url, page=page_number, total=limit, device=selected[0], message=f"Navigating to {url}")
                    try:
                        preview_task = asyncio.create_task(live_preview(client, crawl_id, page, {"url": url, "page": page_number, "device": selected[0]}))
                        response = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                        status = response.status if response else None
                        await validate_public_url(page.url)
                        if not same_origin_http_url(page.url, root_origin):
                            raise ValueError("Cross-origin navigation was blocked during the crawl.")
                        try:
                            await page.wait_for_load_state("networkidle", timeout=7000)
                        except Exception as exc:
                            await emit(client, crawl_id, "log", level="warning",
                                       message=f"Network-idle wait timed out; continuing: {str(exc)[:120]}",
                                       url=url, page=page_number)
                        await flush_response_inspections()
                        baseline_audit = await collect_full_page_audit(
                            page, url, "page_load", selected, response, started,
                            console_errors, page_errors, failed_network_responses,
                            console_error_total, page_error_total, failed_network_total,
                            total_page_bytes, heavy_images,
                        )
                        await emit(
                            client, crawl_id, "ui_checks", url=url, page=page_number,
                            checks=baseline_audit,
                            message=f"Full audit · page load state · {url}",
                        )
                        clicked_count, clicked_navigation_urls, clicked_actions = await auto_click_safe_controls(
                            page, client, crawl_id, url, page_number, root_origin,
                            error_counters={"console": console_error_total, "javascript": page_error_total,
                                            "http_errors": failed_network_total}
                        )
                        for clicked_url in clicked_navigation_urls:
                            await enqueue_discovered(clicked_url, "safe interaction navigation")
                        try:
                            await page.wait_for_load_state("networkidle", timeout=5000)
                        except Exception as exc:
                            await emit(client, crawl_id, "log", level="warning",
                                       message=f"Post-click stability wait timed out; continuing: {str(exc)[:120]}",
                                       url=url, page=page_number)
                        await flush_response_inspections()
                        post_click_audit = await collect_full_page_audit(
                            page, url, "post_click", selected, response, started,
                            console_errors, page_errors, failed_network_responses,
                            console_error_total, page_error_total, failed_network_total,
                            total_page_bytes, heavy_images, clicked_actions,
                        )
                        await emit(
                            client, crawl_id, "ui_checks", url=url, page=page_number,
                            checks=post_click_audit,
                            message=f"Full audit · post-click state ({clicked_count} safe clicks) · {url}",
                        )
                        title = await page.title()
                        discovered = await page.evaluate("""() => ({
                          links: [...document.querySelectorAll('a[href]')].map(a => a.href)
                        })""")
                        checks = {
                            **post_click_audit,
                            "audit_states": [baseline_audit, post_click_audit],
                            "auto_clicked_controls": clicked_count,
                        }
                        await emit(client, crawl_id, "capturing", url=url, page=page_number, total=limit, device=selected[0], message=f"Capturing {url}")
                        for device in selected:
                            await page.set_viewport_size(DEVICES[device])
                            await page.wait_for_timeout(250)
                            if args.screenshot_mode in ("full_page", "both"):
                                await scroll_page_for_full_capture(page)
                            device_metrics = checks["viewport_checks"][device]
                            for mode in (("viewport", "full_page") if args.screenshot_mode == "both" else (args.screenshot_mode,)):
                                await emit(client, crawl_id, "capturing", url=url, page=page_number, total=limit, device=device, mode=mode, message=f"Capturing {device} {mode}")
                                ui_status = audit_ui_status(checks, device)
                                await capture_screenshot(client, crawl_id, page, url, page_number, device, mode, ui_status)
                            await capture_annotated_viewport(client, crawl_id, page, url, page_number, device)
                        try:
                            from file_audit import discover_file_inputs, discover_processing_controls
                            file_inputs = await discover_file_inputs(page)
                            file_controls = await discover_processing_controls(page)
                            checks["file_audit"] = {
                                "status": "NOT_TESTED",
                                "reason": "Discovery only; approved workflow contract required",
                                "inputs": file_inputs, "controls": file_controls,
                                "observed_url": page.url,
                            }
                        except Exception as exc:
                            checks["file_audit"] = {"status": "BLOCKED", "reason": str(exc)[:200]}
                        if url in file_contracts:
                            try:
                                from file_audit import run_file_workflow
                                if page.url != url:
                                    result = {"status": "BLOCKED", "reason": "Current page differs from approved URL"}
                                else:
                                    async def file_evidence(stage):
                                        try:
                                            raw = await page.screenshot(type="jpeg", quality=60, timeout=10000)
                                            image = compact_image(raw)
                                            await emit(client, crawl_id, "screenshot", url=url, page=page_number,
                                                       device=selected[-1], mode="file_" + stage,
                                                       filename=f"page{page_number}-file-{stage}.jpg",
                                                       mime="image/jpeg", image=base64.b64encode(image).decode("ascii"),
                                                       ui_status="NEEDS_REVIEW")
                                            return True
                                        except Exception:
                                            return False
                                    before = await file_evidence("before")
                                    result = await run_file_workflow(page, file_contracts[url],
                                                                     authorized=args.authorize_file_tests)
                                    after = await file_evidence("after")
                                    result["evidence_capture"] = {"before": before, "after": after}

                                checks["file_audit"]["workflow"] = result
                            except Exception as exc:
                                checks["file_audit"]["workflow"] = {"status": "BLOCKED", "reason": str(exc)[:200]}
                        # The full per-URL, per-state payload is retained only in this live browser session.
                        # Interleave one sitemap candidate before this page's links so a
                        # large navigation list cannot starve sitemap discovery.
                        if sitemap_queue and len(discovered_urls) < limit:
                            await enqueue_discovered(sitemap_queue.popleft(), "sitemap")
                        for candidate in discovered["links"]:
                            if re.search(r"\.(pdf|zip|png|jpe?g|gif|svg|webp|mp4|mp3|css|js|xml|json)(\?|$)", candidate, re.I):
                                continue
                            await enqueue_discovered(candidate, "same-origin link")
                        records.append({"url": url, "title": title, "status": status, "checks": checks})
                        await emit(client, crawl_id, "page_done", url=url, page=page_number, total=limit, device=selected[-1], status=status, checks=checks, message=f"Completed page {page_number}")
                    except Exception as exc:
                        await emit(client, crawl_id, "log", level="error", message=f"Page failed {url}: {str(exc)[:350]}")
                        await emit(client, crawl_id, "page_done", url=url, page=page_number, total=limit, status=None, error=str(exc)[:350])
                        records.append({"url": url, "error": str(exc)[:350]})
                    finally:
                        if preview_task:
                            preview_task.cancel()
                            try:
                                await preview_task
                            except asyncio.CancelledError:
                                pass
                        await page.close()
                await emit(client, crawl_id, "completed", pages_completed=len(records), pages_discovered=len(seen), message=f"Completed · {len(records)} pages")
            finally:
                await browser.close()


async def report_failure(exc):
    crawl_id = os.environ.get("CRAWL_ID", "unknown")
    try:
        async with httpx.AsyncClient() as client:
            await emit(client, crawl_id, "failed", message=str(exc)[:500])
    except Exception:
        pass


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        asyncio.run(report_failure(exc))
        print(f"Crawl failed: {exc}", file=sys.stderr)
        raise
