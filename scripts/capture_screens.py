"""Screenshots of the live front ends for the Area 5 document (run on the Mac; prints no secrets).

    pip install playwright && python -m playwright install chromium     # once
    python scripts/capture_screens.py                                    # -> docs/area5/screens/*.png

Per tenant: the console signed in as that tenant's approver (dispute list, the waiting-for-approval filter, and
each showcase dispute's detail: amounts and decision, internal note, timeline), then the tenant's demo host page
for each widget customer (their invoices, and the answer to their earlier question). Real data, real service.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = sys.argv[1] if len(sys.argv) > 1 else "https://bda-api-2qhub6z6ea-el.a.run.app"
OUT = ROOT / "docs" / "area5" / "screens"
SLUG = {"tenant-a": "seatwise", "tenant-b": "callgrid", "tenant-c": "annualis"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):        # one consistent set per run; nothing stale left behind
        old.unlink()
    creds = json.loads((ROOT / ".frontends_credentials.json").read_text())
    cases = json.loads((ROOT / "data/synthetic/disputes/showcase_set.json").read_text())
    maps = {t: json.loads((ROOT / f"data/stripe/{t}_map.json").read_text()) for t in SLUG}
    shots = []

    def shot(page, name, full=False):
        p = OUT / f"{name}.png"
        page.screenshot(path=str(p), full_page=full)
        shots.append(p.name)
        print("  ", p.name)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for t, slug in SLUG.items():
            print(t)
            ctx = browser.new_context(viewport={"width": 1440, "height": 960}, device_scale_factor=2)
            page = ctx.new_page()
            page.goto(f"{BASE}/console/")
            email = f"ops@{slug}.demo"
            page.get_by_label("Email").fill(email)
            page.get_by_label("Password").fill(creds["desk_accounts"][email]["password"])
            page.get_by_role("button", name="Sign in").click()
            items = page.get_by_role("list", name="Disputes").get_by_role("button")
            items.first.wait_for(timeout=20000)
            page.get_by_role("heading", name="Timeline").wait_for(timeout=15000)   # first dispute's detail loaded
            page.wait_for_timeout(300)
            shot(page, f"{t}_console_list")
            page.get_by_role("button", name="Waiting for approval").click()
            page.wait_for_timeout(1000)
            if items.count():                    # only worth a picture when something is waiting
                page.get_by_role("heading", name="Timeline").wait_for(timeout=15000)
                shot(page, f"{t}_console_waiting")
            else:
                print("   (approval queue empty: no screenshot)")
            page.get_by_role("button", name="All", exact=True).click()
            items.first.wait_for(timeout=20000)
            for c in (c for c in cases if c["tenant"] == t):
                # the newest dispute with this subject (earlier failed attempts stay in the history)
                item = items.filter(has_text=c["subject"]).first
                if not item.count():
                    print("   (not found)", c["dispute_id"]); continue
                item.click()
                page.get_by_role("heading", name="Timeline").wait_for(timeout=15000)
                page.wait_for_timeout(500)
                sid = c["dispute_id"].lower()
                shot(page, f"{sid}_console_detail")
                note = page.get_by_text("Internal note from the agents")
                try:
                    note.wait_for(timeout=5000)
                except Exception:
                    note = None
                if note:
                    note.click()
                    note.scroll_into_view_if_needed()
                    shot(page, f"{sid}_console_note")
                # long pages (approval cases) leave the timeline below the fold unless it is put at the top
                page.get_by_role("heading", name="Timeline").evaluate("e => e.scrollIntoView({block: 'start'})")
                page.wait_for_timeout(300)
                shot(page, f"{sid}_console_timeline")
            ctx.close()
            for c in (c for c in cases if c["tenant"] == t and c["front_end"] == "widget"):
                ctx = browser.new_context(viewport={"width": 1280, "height": 1100}, device_scale_factor=2)
                page = ctx.new_page()
                page.goto(f"{BASE}/demo/{t}?customer={maps[t][c['customer']]}")
                frame = page.frame_locator("iframe")
                frame.get_by_text("Question about a charge?").wait_for(timeout=20000)
                page.wait_for_timeout(500)
                sid = c["dispute_id"].lower()
                shot(page, f"{sid}_widget_home")
                earlier = frame.get_by_role("button").filter(has_text=c["subject"]).first
                if earlier.count():
                    earlier.click()
                    frame.get_by_text("Back to invoices").wait_for(timeout=15000)
                    page.wait_for_timeout(500)
                    shot(page, f"{sid}_widget_answer")
                ctx.close()
        browser.close()
    print(f"\n{len(shots)} screenshots in docs/area5/screens/")


if __name__ == "__main__":
    main()
