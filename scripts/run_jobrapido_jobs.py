#!/usr/bin/env python3
"""Run the Jobrapido Scraper Apify Actor and save normalized job rows plus a digest.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~jobrapido-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/jobrapido-scraper"
SOURCE = "jobrapido-scraper"
COUNTRY_CODES = ("us", "uk", "de", "fr", "it", "es", "ca", "au")
MAX_RESULTS_LIMIT = 1000
MAX_URLS = 20
CSV_FIELDS = (
    "job_key",
    "job_id",
    "title",
    "company",
    "location",
    "posted",
    "description",
    "source_website",
    "url",
    "source",
    "search",
)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def clean(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def validate_url(value: str) -> str:
    parsed = urllib.parse.urlsplit(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or not (host == "jobrapido.com" or host.endswith(".jobrapido.com")):
        raise ValueError(f"search URL must be on jobrapido.com, got {value!r}")
    return value


def split_urls(value: object) -> list[str]:
    if isinstance(value, (list, tuple)):
        parts = [str(item).strip() for item in value]
    else:
        parts = [part.strip() for part in re.split(r"[\r\n,]+", str(value or ""))]
    urls: list[str] = []
    for part in parts:
        if part and part not in urls:
            urls.append(part)
    if len(urls) > MAX_URLS:
        raise ValueError(f"search_urls accept at most {MAX_URLS} URLs")
    return [validate_url(url) for url in urls]


def build_input(
    *,
    search_urls: object = "",
    keyword: object = "python",
    location: object = "New York, NY",
    country: object = "us",
    max_results: int = 25,
) -> dict:
    try:
        limit = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 1000") from exc
    if not 1 <= limit <= MAX_RESULTS_LIMIT:
        raise ValueError("max_results must be between 1 and 1000")
    urls = split_urls(search_urls)
    if urls:
        return {"searchUrls": urls, "maxResults": limit}
    code = clean(country).lower() or "us"
    if code not in COUNTRY_CODES:
        raise ValueError(
            "country must be one of us, uk, de, fr, it, es, ca, au; "
            "paste a Jobrapido search URL in search_urls for another country site"
        )
    return {
        "keyword": clean(keyword) or "python",
        "location": clean(location) or "New York, NY",
        "country": code,
        "maxResults": limit,
    }


def job_key(job_id: str, url: str) -> str:
    if job_id:
        return f"jobrapido:{job_id}"
    if url:
        base = re.split(r"[?#]", url, maxsplit=1)[0].rstrip("/").lower()
        return f"jobrapido:url:{base}"
    return ""


def normalize_row(row: object) -> dict | None:
    if not isinstance(row, dict) or row.get("status") == "no_results":
        return None
    job_id = clean(row.get("job_id"))
    url = clean(row.get("url"))
    title = clean(row.get("title"))
    key = job_key(job_id, url)
    if not key or not title:
        return None
    return {
        "job_key": key,
        "job_id": job_id,
        "title": title,
        "company": clean(row.get("company")),
        "location": clean(row.get("location")),
        "posted": clean(row.get("posted")),
        "description": clean(row.get("description")),
        "source_website": clean(row.get("source_website")),
        "url": url,
        "source": clean(row.get("source")) or "Jobrapido",
        "search": clean(row.get("search")),
    }


def parse_jobs(response: object) -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], list):
        rows = rows[0]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    jobs: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        item = normalize_row(row)
        if not item or item["job_key"] in seen:
            continue
        seen.add(item["job_key"])
        jobs.append(item)
    return jobs


def apply_seen(
    jobs: list[dict],
    state: dict,
    *,
    dedupe_days: int = 30,
    only_new: bool = True,
    now: float | None = None,
) -> tuple[list[dict], dict]:
    if not only_new:
        return jobs, state
    stamp = time.time() if now is None else now
    cutoff = stamp - dedupe_days * 24 * 60 * 60
    pruned = {
        key: value
        for key, value in (state or {}).items()
        if isinstance(value, (int, float)) and value >= cutoff
    }
    fresh = [item for item in jobs if item.get("job_key") not in pruned]
    for item in fresh:
        pruned[item["job_key"]] = stamp
    return fresh, pruned


def format_digest(jobs: list[dict]) -> str:
    if not jobs:
        return "Jobrapido jobs: 0 new jobs"
    companies = {item.get("company") or "Unknown company" for item in jobs}
    blocks: list[str] = []
    for index, item in enumerate(jobs, start=1):
        title = item.get("title") or "Untitled job"
        company = item.get("company") or ""
        heading = f"{index}. {title} - {company}" if company else f"{index}. {title}"
        meta = [
            str(item[field])
            for field in ("location", "posted", "source_website")
            if item.get(field)
        ]
        block = heading
        if meta:
            block += "\n   " + " | ".join(meta)
        description = clean(item.get("description"))
        if description:
            block += "\n   " + description[:240]
        if item.get("url"):
            block += "\n   " + str(item["url"])
        blocks.append(block)
    count = len(jobs)
    job_word = "job" if count == 1 else "jobs"
    company_word = "company" if len(companies) == 1 else "companies"
    return (
        f"Jobrapido jobs: {count} new {job_word} across {len(companies)} {company_word}\n\n"
        + "\n\n".join(blocks)
        + f"\n\nJobs from Jobrapido | Powered by {ACTOR_URL}"
    )


def request_jobs(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "jobrapido-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<JOBRAPIDO_EOF\n{value}\nJOBRAPIDO_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def _load_state(path: pathlib.Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_atomic(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def write_csv(path: pathlib.Path, jobs: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in jobs:
            writer.writerow(row)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Jobrapido Scraper Actor and save normalized job rows.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("JOBRAPIDO_APIFY_TOKEN"))
    parser.add_argument("--search-urls", default=os.environ.get("JOBRAPIDO_SEARCH_URLS", ""))
    parser.add_argument("--keyword", default=os.environ.get("JOBRAPIDO_KEYWORD", "python"))
    parser.add_argument("--location", default=os.environ.get("JOBRAPIDO_LOCATION", "New York, NY"))
    parser.add_argument("--country", default=os.environ.get("JOBRAPIDO_COUNTRY", "us"))
    parser.add_argument("--max-results", type=int, default=env_int("JOBRAPIDO_MAX_RESULTS", 25))
    parser.add_argument(
        "--only-new",
        action="store_true",
        default=env_bool("JOBRAPIDO_ONLY_NEW", False),
        help="Drop job keys already recorded in --state-path within --dedupe-days",
    )
    parser.add_argument("--state-path", default=os.environ.get("JOBRAPIDO_STATE_PATH", "jobrapido-jobs-seen.json"))
    parser.add_argument("--dedupe-days", type=int, default=env_int("JOBRAPIDO_DEDUPE_DAYS", 30))
    parser.add_argument("--output", default=os.environ.get("JOBRAPIDO_OUTPUT_PATH", "jobrapido-jobs.json"))
    parser.add_argument("--csv-output", default=os.environ.get("JOBRAPIDO_CSV_PATH", "jobrapido-jobs.csv"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("JOBRAPIDO_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--timeout", type=int, default=env_int("JOBRAPIDO_TIMEOUT", 300))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(
            search_urls=args.search_urls,
            keyword=args.keyword,
            location=args.location,
            country=args.country,
            max_results=args.max_results,
        )
        if args.dedupe_days < 1:
            raise ValueError("dedupe_days must be at least 1")
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(
            json.dumps(
                {
                    "endpoint": args.endpoint,
                    "input": payload,
                    "filters": {
                        "onlyNew": bool(args.only_new),
                        "dedupeDays": args.dedupe_days,
                    },
                },
                indent=2,
            )
        )
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_jobs(args.endpoint, payload, args.token, probe=args.probe, timeout=args.timeout)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    jobs = parse_jobs(response)
    state_path = pathlib.Path(args.state_path)
    new_state = None
    if args.only_new:
        state = _load_state(state_path)
        jobs, new_state = apply_seen(jobs, state, dedupe_days=args.dedupe_days, only_new=True)

    digest = format_digest(jobs)
    output_path = pathlib.Path(args.output)
    _write_atomic(output_path, json.dumps(jobs, indent=2, ensure_ascii=False) + "\n")

    csv_path = pathlib.Path(args.csv_output)
    write_csv(csv_path, jobs)

    if new_state is not None:
        _write_atomic(state_path, json.dumps(new_state, indent=2, sort_keys=True) + "\n")

    print(digest)
    print(f"\nSaved {len(jobs)} job rows to {output_path} and {csv_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(jobs)),
                "digest": digest,
                "output_path": str(output_path),
                "csv_path": str(csv_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
