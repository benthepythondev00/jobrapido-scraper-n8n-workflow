# Launch week: Jobrapido Job Watch with n8n, Slack, Google Sheets and a GitHub Action (github)

Date: 2026-12-18

## Day 1

- Engine job publishes `benthepythondev00/jobrapido-scraper-n8n-workflow`, pushes the verified bundle, creates the `v1.0.0` release for the GitHub Action, reads back the raw README, workflow JSON, `action.yml`, runner, snapshot and examples, and records the asset through `ecosystem_dist.record_asset` and `organic.record_route`.
- Engine job adds repository topics for `n8n`, `n8n-workflow`, `jobrapido`, `job-search`, `job-scraper`, `recruiting`, `apify`, `github-actions` and `slack`.

## Day 2-3

- Engine job reads GitHub repository traffic (views, clones), stars, forks and release downloads for `jobrapido-scraper-n8n-workflow`.
- Draft for Ben only: one short factual reply in an n8n community or recruiting automation thread where someone asks for Jobrapido job alerts or job-board automation, disclosing authorship and linking the repository. No unsolicited posts and no n8n template submission, since Ben skipped n8n template submissions on 2026-10-06.
- Engine job watches Apify Actor runs for `jobrapido-scraper` and refreshes the real-run example and README run date after later successful runs.

## Day 4-7

- Engine job compares the Apify Actor run count for `jobrapido-scraper` with the day 1 baseline (2 total users, 1 monthly user, 153 total runs after the live probe on 2026-12-18, 0 reviews) to check for referral runs.
- Engine job verifies the Jobrapido Terms and Conditions and robots.txt still allow the public search-result reads this package describes, and updates the README if they change.
- Engine job answers any GitHub issue with setup problems and fixes the workflow JSON, runner or CSV output if a real import error is reported.

## Measure

- GitHub repository views: at least 50 by day 7
- GitHub clones and release downloads: at least 10 by day 7
- New Apify runs for `jobrapido-scraper`: at least 1 attributable to the repository by day 7
- Workflow import or CLI failures reported: 0 unresolved by day 7
