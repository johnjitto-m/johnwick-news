#!/usr/bin/env python3
"""Johnwick Trades news relay (5 Dec 2026): downloads Forex Factory's weekly calendar export and hands it to the
journal (POST <JOURNAL_URL>/api/calendar/feed, the journal's secret), which checks and stores it exactly as before.

Why it exists: Forex Factory answers Cloudflare's shared network addresses with "429 Too Many Requests", so the journal
can't download the calendar itself. Until December 2026 the JohnWick bot on Render did this every 30 minutes; this job
does it from GitHub Actions instead (.github/workflows/news.yml), so Render can be shut down.

Settings (GitHub repo → Settings → Secrets and variables → Actions → Secrets): JOURNAL_URL (the journal's address, no
slash at the end), JOURNAL_SECRET (the same value as the journal Worker's). Optional: FF_URL (another export address).

Exit code: 0 when the journal stored a good copy, or when Forex Factory couldn't be read this time (that happens; the
next run in 30 minutes tries again and the app shows how old its news is); 1 when the journal refused the copy or the
settings are missing (a problem someone must fix: GitHub marks the run red and emails the repo owner). Standard library
only, nothing to install. Nothing is stored here, and no secret is ever printed.
"""
import json, os, sys, time, urllib.error, urllib.request

FF_URL = os.environ.get("FF_URL", "").strip() or "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
NEWS_MAX = 2_000_000          # bytes; a week is about 20 kB
RETRY_AFTER = float(os.environ.get("RETRY_AFTER", "90"))  # seconds before the one retry within a run
UA = "JohnwickTradesNews/1 (+journal news, every 30 min)"


def log(kind, msg):
    """kind: notice / warning / error (shown on the run's page by GitHub)."""
    print(f"::{kind}::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"{kind}: {msg}", flush=True)


def download():
    """-> (body bytes, None) or (None, reason)."""
    req = urllib.request.Request(FF_URL, headers={"accept": "application/json", "user-agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read(NEWS_MAX + 1)
    except urllib.error.HTTPError as e:
        return None, f"Forex Factory answered HTTP {e.code}"
    except Exception as e:  # noqa: BLE001 - any network problem is "try again later"
        return None, f"Forex Factory unreachable ({type(e).__name__})"
    if len(body) > NEWS_MAX: return None, "Forex Factory's answer is too large"
    if body.lstrip()[:1] != b"[": return None, "Forex Factory's answer isn't the calendar (rate limited?)"
    return body, None


def hand_over(url, secret, body):
    """-> (True, events) or (False, reason, refused). refused: the journal said no (not a network problem)."""
    req = urllib.request.Request(url.rstrip("/") + "/api/calendar/feed", data=body, method="POST",
                                 headers={"authorization": "Bearer " + secret, "content-type": "application/json", "user-agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            j = json.loads(r.read() or b"{}")
            return True, j.get("events"), False
    except urllib.error.HTTPError as e:
        try: why = str(json.loads(e.read() or b"{}").get("error") or "")[:80]
        except Exception: why = ""  # noqa: BLE001
        return False, f"the journal answered HTTP {e.code}" + (f" ({why})" if why else ""), e.code < 500
    except Exception as e:  # noqa: BLE001
        return False, f"the journal unreachable ({type(e).__name__})", False


def main():
    url, secret = os.environ.get("JOURNAL_URL", "").strip(), os.environ.get("JOURNAL_SECRET", "").strip()
    if not url or not secret:
        log("error", "JOURNAL_URL and JOURNAL_SECRET must be set (repo Settings → Secrets and variables → Actions)")
        return 1
    if not url.startswith("https://") and not url.startswith("http://127.0.0.1"):
        log("error", "JOURNAL_URL must start with https://")
        return 1
    for attempt in (1, 2):
        body, why = download()
        if body is None:
            if attempt == 1:
                log("notice", why + f"; trying again in {RETRY_AFTER:.0f} s")
                time.sleep(RETRY_AFTER)
                continue
            log("warning", why + "; the next run tries again")
            return 0
        ok, info, refused = hand_over(url, secret, body)
        if ok:
            log("notice", f"news handed to the journal ({len(body)} bytes" + (f", {info} events kept" if info is not None else "") + ")")
            return 0
        if refused:
            log("error", info + ". Check JOURNAL_SECRET and JOURNAL_URL.")
            return 1
        if attempt == 1:
            log("notice", info + f"; trying again in {RETRY_AFTER:.0f} s")
            time.sleep(RETRY_AFTER)
            continue
        log("warning", info + "; the next run tries again")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
