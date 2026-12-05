# Johnwick Trades: news relay

Every 30 minutes this repo's GitHub Actions job downloads Forex Factory's weekly economic calendar and hands it to the
Johnwick Trades journal, which shows the news in the app (News strip, News sheet, "News at entry", news alerts).

The journal runs on Cloudflare, and Forex Factory refuses downloads from Cloudflare's shared addresses, so someone else
has to fetch the file. Until December 2026 the JohnWick bot on Render did it; this job replaces that.

- `relay.py`: the download and hand-over (Python standard library only).
- `.github/workflows/news.yml`: the schedule (minutes 7 and 37 of every hour), and a daily keep-alive so GitHub doesn't
  switch the schedule off after 60 days without changes.

## Settings

Repo → Settings → Secrets and variables → Actions → **Secrets** → New repository secret:

| Name | Value |
| --- | --- |
| `JOURNAL_URL` | the journal's address, starting with `https://`, no `/` at the end |
| `JOURNAL_SECRET` | the same value as `JOURNAL_SECRET` in the journal's Cloudflare settings |

Secrets are never shown, not even to people who can see this public repo.

## Checking it

Actions → **News to the journal**: each run says "news handed to the journal (… events kept)". A yellow note ("Forex
Factory answered HTTP 429", "unreachable") is fine now and then: the next run tries again, and the app shows how old its
news is. A red run means the journal refused the copy: check the two secrets. Run it by hand with **Run workflow**.

The master copy of these files and their tests live in the journal's repo (`app/news-relay/`, `app/tests/e2e/news-relay.mjs`).
