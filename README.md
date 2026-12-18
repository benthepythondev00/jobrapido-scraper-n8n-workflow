# Jobrapido Job Watch: n8n Workflow and GitHub Action

An importable **n8n workflow** and matching **GitHub Action** that run the [Jobrapido Scraper](https://apify.com/benthepythondev/jobrapido-scraper) Apify Actor on a schedule, keep unseen Jobrapido job cards for 30 days, send a digest to Slack and append normalized rows to Google Sheets. It is built for recruiters, staffing agencies, job-market researchers, job-board operators and automation builders watching Jobrapido listings across country sites.

The workflow calls the listed Apify Actor with one API token. It needs no Jobrapido login, no cookie, no database and no LLM provider key. If no job is new, the Code node returns no items and the Slack and Sheets nodes are skipped. Every row keeps the original Jobrapido source URL, and the digest carries the attribution line "Jobs from Jobrapido". This project is not affiliated with or endorsed by Jobrapido.

## What is in this repository

- `workflows/jobrapido-job-watch.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, an HTTP Request to the Actor run-sync endpoint, a Code node with 30-day job-key dedupe, normalization and digest builder, a Slack digest node and a Google Sheets append node.
- `action.yml` and `scripts/run_jobrapido_jobs.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, apply the same dedupe, and write a JSON array, a flat CSV and a plain-text digest.
- `examples/raw-run.json`: ten raw rows returned by a live Actor run on 18 December 2026 (run `GU2R5nqrPGYhJvY7q`, dataset `L3K5Uxzc2Us9eGgIb`).
- `examples/real-run.json`: the ten normalized job rows written from that live run, starting with Senior DevSecOps Engineer (Python) at Pinnacle Technical Resources.
- `examples/input-real-run.json`: the input used for that live run.
- `data/actor.json`: snapshot of the public Apify Store metadata and current pay-per-event pricing, checked by `scripts/generate_snapshot.py --check`.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, a mock Apify endpoint, the real-run fixtures and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never paste a token into the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/jobrapido-job-watch.json`.
3. Open **Set watch settings** and edit the values. The defaults search `python` in `New York, NY` on the `us` site, request up to 25 jobs, dedupe for 30 days and leave a Slack webhook placeholder.
4. Select your Header Auth credential on **Run Jobrapido Scraper Actor**.
5. Replace the Slack webhook URL in **Set watch settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to confirm rows. The first run treats every returned job as new, so use it to seed the snapshot, then activate **Daily schedule**.

The schedule runs once a day at 08:00. The Actor reads one search results page per search URL and does not paginate, so keep searches focused and `maxResults` small while testing.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `searchUrls` | empty | Optional Jobrapido search URLs, one per line or comma separated, up to 20. When set, the Actor uses these URLs instead of `keyword`, `location` and `country`. |
| `keyword` | `python` | Job title, skill or search term used when `searchUrls` is empty. |
| `location` | `New York, NY` | Location used when `searchUrls` is empty. |
| `country` | `us` | Jobrapido country site used when `searchUrls` is empty: `us`, `uk`, `de`, `fr`, `it`, `es`, `ca` or `au`. For another country site, paste a search URL from that site in `searchUrls`. |
| `maxResults` | `25` | Maximum jobs returned per search URL, 1 to 1000. The Actor input schema default is 5. |
| `dedupeDays` | `30` | Days a seen job key stays suppressed in n8n workflow static data or the CLI state file. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The HTTP Request sends `searchUrls` as an array plus `keyword`, `location`, `country` and `maxResults` to the Actor input schema. When `searchUrls` is non-empty the Actor uses those URLs; otherwise it builds one search from keyword, location and country. `dedupeDays` runs in the Code node after the Actor saves rows.

## Output fields

The workflow and CLI turn each Actor job row into one flat record for Google Sheets, JSON and CSV:

| Field | Example |
|---|---|
| `job_key` | `jobrapido:7565688350149967872` |
| `job_id` | `7565688350149967872` |
| `title` | `Senior DevSecOps Engineer (Python)` |
| `company` | `Pinnacle Technical Resources` |
| `location` | `New York City, NY` |
| `posted` | `01 Dec` |
| `description` | empty on this card; the Actor returns `null`, normalized to an empty string |
| `source_website` | `www.monster-je.com` |
| `url` | `https://open.app.jobrapido.com/us/7565688350149967872/...` |
| `source` | `Jobrapido` |
| `search` | `https://us.jobrapido.com/?w=python&l=New+York%2C+NY` |

`posted` is the date label shown on the Jobrapido result card, for example `01 Dec`, not a full ISO date. `description` is the card snippet when Jobrapido shows one; every row in the live run on 18 December 2026 had an empty description. The Actor does not open job detail pages, so it returns no salary, employment type or full description. The digest lists the jobs in the Actor's order with title, company, location, posted label, source website and URL, and clips descriptions to 240 characters.

## Duplicate prevention

The n8n Code node stores seen job keys (`jobrapido:<job_id>`, or `jobrapido:url:<normalized url>` when a card has no ID) in workflow static data for 30 days. A daily schedule therefore alerts on each job once and prunes older keys automatically. The GitHub Action and CLI store the same keys in `state_path` when `only_new` or `--only-new` is enabled, so commit, cache or upload that file between scheduled runs to keep dedupe working.

The first run marks every returned job as new. Dedupe runs after the Actor returns rows, and a scheduled run still pays the Actor's per-row price for rows the workflow drops as already seen. Keep `maxResults` small and searches narrow for daily watches.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Jobrapido job watch

on:
  schedule:
    - cron: "0 8 * * *"
  workflow_dispatch:

jobs:
  jobrapido-jobs:
    runs-on: ubuntu-latest
    steps:
      - uses: benthepythondev00/jobrapido-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          keyword: "python"
          location: "New York, NY"
          country: "us"
          max_results: "25"
          only_new: "true"
          output_path: "jobrapido-jobs.json"
          csv_path: "jobrapido-jobs.csv"
```

The Action writes the JSON array to `output_path`, the flat CSV to `csv_path` and exposes four outputs: `count`, `digest`, `output_path` and `csv_path`. Use the digest in a Slack or email step. Persist `state_path` with upload-artifact or a cache key when you enable `only_new`.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_jobrapido_jobs.py \
  --keyword "python" \
  --location "New York, NY" \
  --country "us" \
  --max-results 25 \
  --only-new \
  --state-path jobrapido-jobs-seen.json \
  --output jobrapido-jobs.json \
  --csv-output jobrapido-jobs.csv
```

Use `--search-urls "https://us.jobrapido.com/?w=python, https://uk.jobrapido.com/?w=developer"` to target one or more exact searches, up to 20 Jobrapido URLs. Add `--probe` to mark live QA requests with `X-IE-Probe: 1`, and `--dry-run` to print the Actor input and filters without making a request. Other flags map directly to the settings table: `--dedupe-days`, `--timeout`, `--endpoint` and `--github-output`.

## Cost and data source

The workflow, Action and runner code are MIT licensed and free. Jobrapido Scraper pricing checked on 18 December 2026 from the Actor API and [Store page](https://apify.com/benthepythondev/jobrapido-scraper):

- Pay-per-event on the Free plan: `$0.003` per saved job row (`$3.00` per 1,000 rows; the Store page shows from `$2.40` per 1,000 results) and `$0.00005` per run start event.
- Paid Apify plan tiers per saved row: Bronze `$0.0027`, Silver `$0.00255`, Gold `$0.0024`, Platinum `$0.0024` and Diamond `$0.0024`. Start events are `$0.000045` on Bronze, `$0.0000425` on Silver and `$0.00004` on Gold and above.
- At Free-plan prices, 10 rows cost about `$0.03` plus the start event, and 25 rows about `$0.075` plus the start event.
- The live run on 18 December 2026 with input `{"keyword": "python", "location": "New York, NY", "country": "us", "maxResults": 10}` returned 10 jobs across 7 companies in about 5 seconds (run `GU2R5nqrPGYhJvY7q`, dataset `L3K5Uxzc2Us9eGgIb`, build `lnqY4OiS5Wib7Uh7h`). The top rows were Senior DevSecOps Engineer (Python) at Pinnacle Technical Resources, Quantitative Researchers at DRW Holdings, LLC and Core Java - Advanced at Pinnacle Technical Resources. The raw rows are in `examples/raw-run.json`.
- The current Actor build reads one search results page per URL and never fetches job detail pages. It returns card fields only: no salary, no full description and no employment type. `posted` is the card label, not an ISO date. When no result card is parsed after retries, the Actor raises a run error instead of returning an empty marker row; check the Actor run log when a run fails.

The Actor reads public Jobrapido search-result pages. [Jobrapido robots.txt](https://www.jobrapido.com/robots.txt) returned `User-agent: *` and `Allow: /` on 18 December 2026. The [Jobrapido Terms and Conditions](https://us.jobrapido.com/info/general-terms) (read 18 December 2026) describe Jobrapido as an index of vacancies obtained from other websites, published as an extract with a link to the website of origin, and reserve the Jobrapido trademark, images and logos for Jobrapido and its licensees. They do not grant a scraping license. The [Privacy Policy](https://us.jobrapido.com/info/privacy-policy) was last updated 9 September 2025. Review the current terms for your use case, keep request volume modest, and do not use the rows for unsolicited marketing or unlawful personal-data processing. Job listing text remains the property of Jobrapido and the original sources. Check the [Actor page](https://apify.com/benthepythondev/jobrapido-scraper) and the [Apify pay-per-event docs](https://docs.apify.com/platform/actors/monetize/pay-per-event) before your first paid run.

## How it compares

Prices, users and facts were read from each linked page on 18 December 2026.

| Option | Price | What it is | Workflow fit |
|---|---|---|---|
| This workflow and Action | MIT code; Actor pay-per-event at `$0.003` per saved row and `$0.00005` per start event on Free (Store page from `$2.40` per 1,000 results) | Importable n8n workflow and GitHub Action around the Jobrapido Scraper Actor with search URLs or keyword/location/country input, 30-day job-key dedupe, Slack digest, Google Sheets, JSON and CSV output | Import one file or use one Action; no LLM, extra scraping vendor or Jobrapido key |
| [blackfalcondata/jobrapido-scraper](https://apify.com/blackfalcondata/jobrapido-scraper) | From `$2.00` per 1,000 results on Free plus platform usage; 24 total users, 8 monthly; no ratings | Jobrapido scraper across 58 country markets with salary data, original source board URL, incremental mode, notifications, paste-mode URLs and email/phone extraction | No importable n8n workflow or GitHub Action; the separate `BlackFalconData-org/jobrapido-scraper` GitHub repo is a README for that Actor with 0 stars |
| [santamaria-automations/jobrapido-scraper](https://apify.com/santamaria-automations/jobrapido-scraper) | From `$2.10` per 1,000 job listings scraped on Free; 29 total users, 3 monthly; no ratings | Multi-country Jobrapido scraper with salary parsing, original source URL resolved, ISO-8601 post dates and multi-keyword search | No n8n workflow, GitHub Action, Slack digest or state-file dedupe |
| [parseforge/jobrapido-scraper](https://apify.com/parseforge/jobrapido-scraper) | From `$18.75` per 1,000 result items on Free; 5 total users, 0 monthly; no ratings | Jobrapido scraper across 58 country subdomains by keyword, location or direct URL, with salary and full descriptions | No workflow package, Slack digest or GitHub Action |
| [solidcode/jobrapido-scraper](https://apify.com/solidcode/jobrapido-scraper) | From `$2.50` per 1,000 results on Free; 1 total user, 1 monthly; no ratings | Jobrapido scraper across 17 country markets with full description, employment type, ISO dates, recency filters and paging | No n8n workflow, GitHub Action or cross-run dedupe in a workflow |
| [BlackFalconData-org/jobrapido-scraper](https://github.com/BlackFalconData-org/jobrapido-scraper) | Free README; 0 stars | GitHub README describing the Black Falcon Data Actor and linking to its Apify listing | No n8n workflow, Action, runner, dedupe, digest or Sheets path |

The rivals return richer job records (salary, full descriptions, more country markets) at comparable or lower per-row prices. This package does not claim to beat them on field coverage or price; it adds a schedule-ready n8n workflow, a GitHub Action, 30-day new-job dedupe, Slack and Google Sheets delivery, and JSON and CSV output around the `benthepythondev/jobrapido-scraper` Actor.

## FAQ

**Is there an n8n workflow for Jobrapido jobs?**
Yes. This repository ships an importable n8n workflow, a composite GitHub Action and a standard-library Python runner that call the Jobrapido Scraper Apify Actor, dedupe jobs for 30 days, send a digest to Slack and append rows to Google Sheets. It needs an Apify token only.

**How do I get alerts only for new Jobrapido jobs in n8n?**
Import `workflows/jobrapido-job-watch.json` and activate the daily schedule. Each row gets a `job_key` of `jobrapido:<job_id>` (or the normalized job URL when no ID is present). The Code node keeps seen keys in workflow static data for `dedupeDays` (30 by default) and sends only unseen jobs to Slack and Google Sheets.

**How does the workflow avoid duplicate job alerts?**
Seen keys stay suppressed for 30 days in n8n workflow static data or in the CLI state file at `state_path`. The first run marks every returned job as new, so run once to seed the snapshot.

**Can I run the Jobrapido Scraper from GitHub Actions without n8n?**
Yes. Use `benthepythondev00/jobrapido-scraper-n8n-workflow@v1.0.0` with your `APIFY_TOKEN` secret. The Action writes JSON and CSV files and exposes `count`, `digest`, `output_path` and `csv_path` outputs.

**What does each Jobrapido job row include?**
Each row carries `job_key`, `job_id`, `title`, `company`, `location`, `posted`, `description`, `source_website`, `url`, `source` and `search`. The example file `examples/real-run.json` has ten real rows from 18 December 2026.

**Does the workflow need a Jobrapido login, LLM key or extra scraping vendor?**
No. The Actor reads public Jobrapido search-result pages and needs no Jobrapido account. The workflow uses deterministic dedupe and a plain-text digest. The only service is Apify, and the only credential is your Apify API token.

**How much does a Jobrapido job run cost?**
On the Free plan the Actor charges `$0.003` per saved job row plus `$0.00005` per run start event. That is `$3.00` per 1,000 rows. The Store page shows from `$2.40` per 1,000 results with plan discounts. Ten rows cost about `$0.03` plus the start event, and 25 rows about `$0.075` plus the start event. Check the [Actor page](https://apify.com/benthepythondev/jobrapido-scraper) for current pricing.

**Why do I get fewer jobs than maxResults?**
The Actor reads the cards present in one search results page per URL and does not paginate. `maxResults` caps how many of those cards are saved. Use several focused search URLs or narrower searches to cover more roles.

**Why is description empty or posted just "01 Dec"?**
The Actor returns only what the Jobrapido result card shows. Many cards have no description snippet, and the posted value is the card's date label rather than a full ISO timestamp. The Actor does not open detail pages, so it returns no salary or full description.

**What happens when a run returns no cards or the Actor fails?**
The current Actor build raises a run error when it cannot parse any result card after retries. The Apify run-sync call then returns an HTTP error, the runner exits with code 1 and prints the error, and n8n shows the failed request. The Code node still drops a `no_results` marker defensively.

**Can I search a Jobrapido country outside us, uk, de, fr, it, es, ca and au?**
Yes. Open that country's Jobrapido site in a browser, apply your search and copy the URL into `searchUrls` (or `search_urls` in the Action). Up to 20 search URLs are accepted.

**How is this different from the other Jobrapido scrapers?**
The four Jobrapido Actors listed above return rows but ship no importable n8n workflow, GitHub Action, Slack digest or cross-run state-file dedupe. This package wraps `benthepythondev/jobrapido-scraper` in two delivery paths and states its limits plainly: no salary, no full descriptions, one page per URL.

**Does the workflow charge me for jobs it drops as duplicates?**
Yes. Dedupe runs after the Actor saves rows, so a scheduled run pays the per-row price for rows already seen. Keep `maxResults` small and searches narrow for daily watches.

## Attribution

Jobs from Jobrapido: https://www.jobrapido.com/

Powered by Jobrapido Scraper on Apify: https://apify.com/benthepythondev/jobrapido-scraper

Jobrapido Scraper API and MCP: https://mcp.apify.com/?tools=benthepythondev/jobrapido-scraper

This project is not affiliated with or endorsed by Jobrapido.
