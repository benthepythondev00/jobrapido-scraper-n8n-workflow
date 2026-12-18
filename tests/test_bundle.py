#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "jobrapido-job-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/jobrapido-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_jobrapido_jobs.py"

JOB_IDS = [
    "7565688350149967872",
    "893575677947674624",
    "4289811102935547904",
    "1290304727656955904",
    "9055595050385276928",
    "1888197332407681024",
    "3108754470163447808",
    "3814868997959057408",
    "3089597126095667200",
    "2602948469278638080",
]


def load_runner():
    spec = importlib.util.spec_from_file_location("run_jobrapido_jobs", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Send daily Jobrapido job alerts to Slack and Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Daily schedule",
            "Set watch settings",
            "Run Jobrapido Scraper Actor",
            "Keep only new jobs and build digest",
            "Send Slack digest",
            "Split job rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"],
            "Set watch settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"],
            "Run Jobrapido Scraper Actor",
        )
        self.assertEqual(
            self.workflow["connections"]["Run Jobrapido Scraper Actor"]["main"][0][0]["node"],
            "Keep only new jobs and build digest",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Keep only new jobs and build digest"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split job rows"])
        self.assertEqual(
            self.workflow["connections"]["Split job rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "searchUrls": "string",
            "keyword": "string",
            "location": "string",
            "country": "string",
            "maxResults": "number",
            "dedupeDays": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Jobrapido Scraper Actor"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~jobrapido-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("searchUrls", "keyword", "location", "country", "maxResults"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_input(self):
        self.assertEqual(
            self.runner.build_input(),
            {
                "keyword": "python",
                "location": "New York, NY",
                "country": "us",
                "maxResults": 25,
            },
        )
        self.assertEqual(
            self.runner.build_input(
                search_urls=(
                    "https://us.jobrapido.com/?w=python\n"
                    "https://uk.jobrapido.com/?w=developer, https://us.jobrapido.com/?w=python"
                ),
                keyword="ignored",
                location="ignored",
                country="de",
                max_results=15,
            ),
            {
                "searchUrls": [
                    "https://us.jobrapido.com/?w=python",
                    "https://uk.jobrapido.com/?w=developer",
                ],
                "maxResults": 15,
            },
        )
        self.assertEqual(
            self.runner.build_input(keyword=" nurse ", location=" Berlin ", country=" DE ", max_results=50),
            {
                "keyword": "nurse",
                "location": "Berlin",
                "country": "de",
                "maxResults": 50,
            },
        )
        self.assertEqual(
            self.runner.build_input(keyword="", location="", country=""),
            {
                "keyword": "python",
                "location": "New York, NY",
                "country": "us",
                "maxResults": 25,
            },
        )
        for bad in (
            {"max_results": 0},
            {"max_results": 1001},
            {"max_results": "abc"},
            {"country": "jp"},
            {"search_urls": "https://www.indeed.com/jobs?q=python"},
            {"search_urls": ",".join(f"https://us.jobrapido.com/?w=job{i}" for i in range(21))},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)

    def test_runner_parse_and_filters(self):
        raw = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
        jobs = self.runner.parse_jobs(
            [dict(row) for row in raw]
            + [
                {"status": "no_results"},
                {**raw[0], "job_id": None, "title": None},
            ]
        )
        self.assertEqual(len(jobs), 10)
        self.assertEqual([row["job_id"] for row in jobs], JOB_IDS)
        first = jobs[0]
        self.assertEqual(first["job_key"], "jobrapido:7565688350149967872")
        self.assertEqual(first["title"], "Senior DevSecOps Engineer (Python)")
        self.assertEqual(first["company"], "Pinnacle Technical Resources")
        self.assertEqual(first["location"], "New York City, NY")
        self.assertEqual(first["posted"], "01 Dec")
        self.assertEqual(first["description"], "")
        self.assertEqual(first["source_website"], "www.monster-je.com")
        self.assertEqual(first["source"], "Jobrapido")
        self.assertEqual(first["search"], "https://us.jobrapido.com/?w=python&l=New+York%2C+NY")
        self.assertTrue(first["url"].startswith("https://open.app.jobrapido.com/us/7565688350149967872/"))

        duplicate = self.runner.parse_jobs([raw[0], raw[0]])
        self.assertEqual(len(duplicate), 1)
        wrapped = self.runner.parse_jobs({"data": [raw[1]]})
        self.assertEqual(len(wrapped), 1)
        nested = self.runner.parse_jobs([[raw[1]]])
        self.assertEqual(len(nested), 1)
        self.assertEqual(self.runner.parse_jobs([{"status": "no_results"}]), [])
        self.assertEqual(self.runner.parse_jobs([{}]), [])
        self.assertEqual(self.runner.parse_jobs([]), [])
        url_only = self.runner.parse_jobs(
            [{"title": "Python Developer", "url": "https://Open.App.Jobrapido.com/us/42/?w=python&uuid=abc"}]
        )
        self.assertEqual(url_only[0]["job_key"], "jobrapido:url:https://open.app.jobrapido.com/us/42")
        self.assertEqual(url_only[0]["source"], "Jobrapido")
        spaced_id = self.runner.parse_jobs([{**raw[0], "job_id": "  42  "}])
        self.assertEqual(spaced_id[0]["job_key"], "jobrapido:42")

        committed = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(jobs, committed)

    def test_runner_format_digest(self):
        jobs = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        digest = self.runner.format_digest(jobs)
        self.assertIn("Jobrapido jobs: 10 new jobs across 7 companies", digest)
        self.assertIn("1. Senior DevSecOps Engineer (Python) - Pinnacle Technical Resources", digest)
        self.assertIn("New York City, NY | 01 Dec | www.monster-je.com", digest)
        self.assertIn("https://open.app.jobrapido.com/us/7565688350149967872/", digest)
        self.assertIn("Jobs from Jobrapido", digest)
        self.assertIn(f"Powered by {ACTOR_URL}", digest)
        single = self.runner.format_digest([jobs[0]])
        self.assertIn("Jobrapido jobs: 1 new job across 1 company", single)
        self.assertEqual(self.runner.format_digest([]), "Jobrapido jobs: 0 new jobs")
        bare = self.runner.format_digest(
            [{**jobs[0], "company": "", "description": "", "location": "", "posted": "", "source_website": ""}]
        )
        self.assertIn("1. Senior DevSecOps Engineer (Python)\n", bare)
        self.assertNotIn(" - \n", bare)
        clipped = self.runner.format_digest([{**jobs[0], "description": "x" * 300}])
        self.assertIn("x" * 240, clipped)
        self.assertNotIn("x" * 241, clipped)

    def test_runner_apply_seen(self):
        jobs = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        now = 1_800_000_000.0
        old_state = {
            "jobrapido:7565688350149967872": now - 40 * 24 * 60 * 60,
            "jobrapido:893575677947674624": now - 2 * 24 * 60 * 60,
            "jobrapido:999": now - 2 * 24 * 60 * 60,
        }
        fresh, state = self.runner.apply_seen(jobs[:2], old_state, dedupe_days=30, only_new=True, now=now)
        self.assertEqual([row["job_id"] for row in fresh], ["7565688350149967872"])
        self.assertEqual(state["jobrapido:7565688350149967872"], now)
        self.assertEqual(state["jobrapido:893575677947674624"], now - 2 * 24 * 60 * 60)
        self.assertIn("jobrapido:999", state)

        fresh_again, state_again = self.runner.apply_seen(fresh, state, dedupe_days=30, only_new=True, now=now + 60)
        self.assertEqual(fresh_again, [])
        self.assertEqual(state_again["jobrapido:7565688350149967872"], now)

        all_rows, untouched = self.runner.apply_seen(jobs, state, dedupe_days=30, only_new=False, now=now)
        self.assertEqual(len(all_rows), 10)
        self.assertIs(untouched, state)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--keyword", " nurse ", "--location", " Berlin ",
                "--country", "de", "--max-results", "15",
                "--only-new", "--dedupe-days", "14",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(
            data["input"],
            {"keyword": "nurse", "location": "Berlin", "country": "de", "maxResults": 15},
        )
        self.assertEqual(data["filters"], {"onlyNew": True, "dedupeDays": 14})
        self.assertEqual(
            data["endpoint"],
            "https://api.apify.com/v2/acts/benthepythondev~jobrapido-scraper/run-sync-get-dataset-items",
        )

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint_with_state(self):
        captured = {}
        rows = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["user_agent"] = self.headers.get("User-Agent")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "jobs.json"
                csv_path = pathlib.Path(tmp) / "jobs.csv"
                state_path = pathlib.Path(tmp) / "seen.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                env = {k: v for k, v in os.environ.items() if k not in ("APIFY_TOKEN", "JOBRAPIDO_ONLY_NEW")}
                base = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--keyword", "python",
                    "--location", "New York, NY",
                    "--country", "us",
                    "--max-results", "10",
                    "--only-new",
                    "--state-path", str(state_path),
                    "--output", str(out_path),
                    "--csv-output", str(csv_path),
                    "--probe",
                ]
                proc = subprocess.run(
                    base + ["--github-output", str(gh_path)],
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertEqual(captured["user_agent"], "jobrapido-scraper-n8n-workflow/1.0")
                self.assertIn("timeout=300", captured["path"])
                self.assertEqual(
                    captured["body"],
                    {
                        "keyword": "python",
                        "location": "New York, NY",
                        "country": "us",
                        "maxResults": 10,
                    },
                )
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 10)
                self.assertEqual(written[0]["job_id"], "7565688350149967872")
                self.assertEqual(written[0]["job_key"], "jobrapido:7565688350149967872")
                with csv_path.open(encoding="utf-8", newline="") as handle:
                    csv_rows = list(csv.DictReader(handle))
                self.assertEqual(len(csv_rows), 10)
                self.assertEqual(csv_rows[0]["job_id"], "7565688350149967872")
                self.assertEqual(csv_rows[0]["source_website"], "www.monster-je.com")
                self.assertEqual(
                    list(csv_rows[0].keys()),
                    [
                        "job_key", "job_id", "title", "company", "location", "posted",
                        "description", "source_website", "url", "source", "search",
                    ],
                )
                self.assertEqual(len(json.loads(state_path.read_text(encoding="utf-8"))), 10)
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=10", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("csv_path=", gh_text)
                self.assertIn("JOBRAPIDO_EOF", gh_text)
                self.assertIn("Jobrapido jobs: 10 new jobs across 7 companies", proc.stdout)

                second = subprocess.run(
                    base,
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(second.returncode, 0, second.stderr)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertIn("Jobrapido jobs: 0 new jobs", second.stdout)
                with csv_path.open(encoding="utf-8", newline="") as handle:
                    self.assertEqual(list(csv.DictReader(handle)), [])
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            proc = subprocess.run(
                [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        raw = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(raw), 10)
        self.assertEqual(raw[0]["job_id"], "7565688350149967872")
        self.assertEqual(raw[0]["title"], "Senior DevSecOps Engineer (Python)")
        self.assertEqual(raw[0]["company"], "Pinnacle Technical Resources")
        self.assertEqual(raw[0]["source_website"], "www.monster-je.com")
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 10)
        required = {
            "job_key", "job_id", "title", "company", "location", "posted",
            "description", "source_website", "url", "source", "search",
        }
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
            self.assertTrue(row["url"].startswith("https://open.app.jobrapido.com/"))
            self.assertEqual(row["source"], "Jobrapido")
        input_data = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(
            input_data,
            {"keyword": "python", "location": "New York, NY", "country": "us", "maxResults": 10},
        )
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/jobrapido-scraper")
        self.assertEqual(snapshot["actor_id"], "rQj6V6aY7xFVkympM")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        self.assertEqual(snapshot["pricing_model"], "PAY_PER_EVENT")
        self.assertIsNone(snapshot["upcoming_pricing"])
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertEqual(prices["apify-default-dataset-item"], 0.003)
        self.assertEqual(prices["apify-actor-start"], 5e-05)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("n8n", readme)
        self.assertIn(ACTOR_URL, readme)
        self.assertIn("Import from File", readme)
        self.assertIn("Authorization: Bearer", readme)
        self.assertIn("GitHub Action", readme)
        self.assertIn("FAQ", readme)
        self.assertIn("Jobs from Jobrapido", readme)
        self.assertIn("not affiliated with or endorsed by Jobrapido", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", action)
        self.assertIn("apify_token", action)
        self.assertIn("github.action_path", action)
        self.assertIn("csv_path", action)
        self.assertIn("keyword", action)
        self.assertIn("country", action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in (
            "# Listing research:", "## Search terms", "## Rivals", "## Applied",
            "## Feature baseline", "## AI search",
        ):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in (
                "github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com",
                "lemonsqueezy", "apify_api_", "listingrail",
            ):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
