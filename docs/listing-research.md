# Listing research: Jobrapido Job Watch with n8n, Slack, Google Sheets and a GitHub Action (github)

Date: 2026-12-18
Store: github

## Search terms

- `jobrapido n8n`: rank before: not found of 0 (GitHub repository search 2026-12-18)
- `jobrapido scraper n8n`: rank before: not found of 0 (GitHub repository search 2026-12-18)
- `jobrapido workflow`: rank before: not found of 0 (GitHub repository search 2026-12-18)
- `jobrapido scraper`: rank before: not found of 1 (GitHub repository search 2026-12-18; the only result is BlackFalconData-org/jobrapido-scraper with 0 stars, a README for a different Apify Actor)
- `n8n job scraper`: rank before: not found of 1 (GitHub repository search 2026-12-18; the result is Rahulbariki/job-scraper-agent with 0 stars)
- `jobrapido` in Apify Store: our Actor `benthepythondev/jobrapido-scraper` rank before: #3 of 6 (Apify Store API search 2026-12-18); `jobrapido scraper`: #4 of 50, `jobrapido jobs`: #6 of 50, `jobrapido api`: #2 of 50; `job scraper n8n`, `n8n job scraper` and `job scraper`: not found in the top 50
- `jobrapido` in n8n templates: rank before: not found of 0 (n8n template search 2026-12-18 returned `totalWorkflows: 0`)
- Target repository `benthepythondev00/jobrapido-scraper-n8n-workflow` was free on 2026-12-18 (`gh api repos/benthepythondev00/jobrapido-scraper-n8n-workflow` answered 404)

## Rivals

- [blackfalcondata/jobrapido-scraper](https://apify.com/blackfalcondata/jobrapido-scraper): "Jobrapido Scraper [Just 💰$2] - Jobs from 58 Countries"; from `$2.00` per 1,000 results on Free plus platform usage; 24 total users, 8 monthly users, no ratings; leads with 58 country markets, salary data, original source board URL, incremental mode, Telegram/Slack/Discord/WhatsApp/webhook notifications and email/phone extraction.
- [santamaria-automations/jobrapido-scraper](https://apify.com/santamaria-automations/jobrapido-scraper): "Jobrapido Scraper - Multi-Country Job Aggregator"; from `$2.10` per 1,000 job listings scraped on Free; 29 total users, 3 monthly users, no ratings; leads with 50+ countries, DACH coverage, salary parsing, resolved original source URL, ISO-8601 posted dates and multi-keyword search.
- [parseforge/jobrapido-scraper](https://apify.com/parseforge/jobrapido-scraper): "Jobrapido Jobs Scraper"; from `$18.75` per 1,000 result items on Free; 5 total users, 0 monthly users, no ratings; leads with 58 country subdomains, keyword/location/direct URL input, salary and full description fields.
- [solidcode/jobrapido-scraper](https://apify.com/solidcode/jobrapido-scraper): "Jobrapido Jobs Scraper"; from `$2.50` per 1,000 results on Free; 1 total user, 1 monthly user, no ratings; leads with 17 country markets, full description, employment type, ISO dates, recency filters and unlimited paging with cap 0.
- [BlackFalconData-org/jobrapido-scraper](https://github.com/BlackFalconData-org/jobrapido-scraper): free README for the Black Falcon Data Actor, 0 stars; leads with incremental mode, change classification, compact output and export links; contains no n8n workflow or GitHub Action.

## Applied

- Title: `Jobrapido Job Watch: n8n Workflow and GitHub Action`
- Repository: `benthepythondev00/jobrapido-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/jobrapido-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Jobrapido Scraper Apify Actor, keep unseen Jobrapido job cards for 30 days, send a digest to Slack and append normalized rows to Google Sheets, with JSON and CSV output.
- Description: Leads with the concrete output (11 flat fields per job: job_key, job_id, title, company, location, posted, description, source_website, url, source and search), both delivery paths (n8n and GitHub Action), 30-day job-key dedupe, Slack digest, Google Sheets rows, JSON and CSV output and dated Apify cost facts. The FAQ answers cost, dedupe, Jobrapido login, supported countries, one-page-per-URL limits, empty descriptions, card date labels and how the package differs from the other Jobrapido Actors.
- Why: No importable n8n workflow or GitHub Action exists for any Jobrapido Actor (n8n template search returned 0 and GitHub search returned 0 for `jobrapido n8n`). The four Jobrapido Actors return rows only; Black Falcon Data's Actor has incremental mode and notifications, but none ships a schedule-ready workflow with Slack and Google Sheets delivery, cross-run state-file dedupe or a GitHub Action. Our workflow calls the existing Actor at `$0.00005` start plus `$0.003` per saved row on Free (Store from `$2.40` per 1,000 results), which is not cheaper than the `$2.00` to `$2.50` rivals, so the README states that gap and positions the workflow package as the difference. The target repository name was free.

## Feature baseline

- Keyword and location search: baseline (4 of 4 Apify rivals: blackfalcondata query/location, santamaria searchQueries/location, parseforge keyword/location, solidcode keyword/location); ours: yes, tested by `test_runner_build_input`, `test_http_node_maps_inputs_to_actor` and `test_cli_dry_run`
- Multi-country country selection: baseline (4 of 4 Apify rivals list many country markets); ours: yes for the 8 Actor country shortcuts (`us`, `uk`, `de`, `fr`, `it`, `es`, `ca`, `au`) plus pasted `searchUrls` for any Jobrapido site, tested by `test_runner_build_input`; live run used the US site only
- Direct search URL input: baseline (2 of 4 Apify rivals: blackfalcondata startUrls/paste-mode and parseforge direct URL input; santamaria and solidcode publish keyword/country selectors); ours: yes, up to 20 `searchUrls` validated on jobrapido.com, tested by `test_runner_build_input` and `test_code_node_harness`
- Result cap (`maxResults`): baseline (4 of 4 Apify rivals expose a result cap); ours: yes, 1 to 1000 per search URL, tested by `test_runner_build_input` and `test_cli_dry_run`
- Structured job rows (title, company, location, posted date, URL): baseline (4 of 4 Apify rivals); ours: yes, 11 flat fields from card data, tested by `test_runner_parse_and_filters` and `test_committed_real_run_and_snapshot`
- No Jobrapido login or cookie: baseline (4 of 4 Apify rivals read public Jobrapido pages); ours: yes, one Apify token only, checked by `test_docs_and_metadata`
- Scheduled execution: baseline (4 of 4 Apify rivals support Apify schedules); ours: yes, daily n8n schedule and GitHub Actions cron, tested by `test_workflow_shape` and `test_docs_and_metadata`
- Cross-run new-job dedupe in a workflow: differentiator (1 of 4 rivals offers incremental mode inside the Actor and 0 of 4 wrap it in an n8n workflow); ours: yes, `jobrapido:<job_id>` or normalized URL key for 30 days, tested by `test_code_node_harness` and `test_runner_apply_seen`
- Importable n8n workflow JSON written for this Actor: differentiator (0 of 4 rivals); ours: yes, tested by `test_workflow_shape` and `test_code_node_harness`
- GitHub Action with state file and release in the same package: differentiator (0 of 4 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint_with_state` and published as tag `v1.0.0`
- Slack digest: differentiator in a workflow (0 of 4 rivals ship a workflow digest; blackfalcondata offers Slack notifications inside its Actor); ours: yes, configured in the workflow JSON and digest format tested by `test_code_node_harness` and `test_runner_format_digest`
- Google Sheets append: differentiator (0 of 4 rivals); ours: yes, configured in the workflow JSON and checked by `test_docs_and_metadata`
- JSON and CSV output from the CLI: differentiator (0 of 4 rivals ship a CLI; Actors export JSON/CSV/Excel from the Apify Console); ours: yes, tested by `test_cli_against_mock_apify_endpoint_with_state`
- Salary fields: differentiator (3 of 4 rivals: blackfalcondata, santamaria and parseforge; solidcode does not list salary); ours: missing, the Actor returns card fields only
- Full description and detail enrichment: differentiator (4 of 4 rivals: blackfalcondata, santamaria, parseforge and solidcode return full descriptions); ours: missing, the Actor returns the card snippet only and does not open detail pages
- Country coverage beyond 8 shortcuts: differentiator (4 of 4 rivals: 58, 50+, 58 and 17 country markets); ours: partial, 8 built-in shortcuts plus any Jobrapido search URL pasted in `searchUrls`
- Email and phone extraction: differentiator (blackfalcondata); ours: missing
- Recency filter or posted date normalization: differentiator (solidcode `postedSince`, santamaria ISO-8601 dates); ours: missing, `posted` is the card label

## AI search (GEO/AEO)

- "Is there an n8n workflow for Jobrapido scrapers?": answered by the README title, intro and FAQ "Is there an n8n workflow for Jobrapido jobs?"
- "How do I get alerts for new Jobrapido jobs in n8n?": answered by the README "Quick start in n8n", "Duplicate prevention" and FAQ "How do I get alerts only for new Jobrapido jobs in n8n?"
- "Can I run the Jobrapido Scraper Apify Actor from GitHub Actions without n8n?": answered by the README "GitHub Action" section, `action.yml` and FAQ "Can I run the Jobrapido Scraper from GitHub Actions without n8n?"
- "How much does a Jobrapido Scraper run cost on Apify?": answered by the README "Cost and data source" section with dated `$0.003` per saved row and `$0.00005` per start event on Free
- "Does the Jobrapido Scraper need a Jobrapido login or API key?": answered by the README intro and FAQ "Does the workflow need a Jobrapido login, LLM key or extra scraping vendor?"
- "How is this different from the other Jobrapido scrapers?": answered by the README "How it compares" table and FAQ "How is this different from the other Jobrapido scrapers?"

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
