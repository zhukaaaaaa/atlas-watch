"""A bounded, read-only Atlas incident investigator. Python 3.13."""

import argparse
import http.client
import json
import os
import time
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path

from download import MODEL, verify

ROOT = Path(__file__).resolve().parent
CASES = {
    "Almaty": "1526384",
    "Алматы": "1526384",
    "Москва": "524901",
    "東京": "1850147",
}
ROUTES = {
    "ready": "/ready",
    "health": "/health",
    **{
        f"{mode}:{q}": "/search?"
        + urllib.parse.urlencode({"q": q, "mode": mode, "k": 1})
        for mode in ["hybrid", "bm25", "dense"]
        for q in CASES
    },
}
TOOLS = ("compare_modes", "check_health", "check_english")
BASE = ["ready", *["hybrid:" + q for q in CASES]]


# Only reviewed destinations. Update this constant after verifying EC2 ownership.
LIVE = "https://13.127.46.229"
LOCAL = "http://127.0.0.1:8765"


def http_reader(origin):
    if origin not in (LIVE, LOCAL):
        raise ValueError("Unapproved Atlas origin")
    target = urllib.parse.urlsplit(origin)
    connect = (
        http.client.HTTPSConnection if origin == LIVE else http.client.HTTPConnection
    )

    def read(key):
        conn = connect(target.hostname, target.port, timeout=6)
        try:
            conn.request("GET", ROUTES[key], headers={"Accept": "application/json"})
            with conn.getresponse() as res:
                if res.status != 200:
                    return f"http_{res.status}"
                if res.headers.get_content_type() != "application/json":
                    return "invalid"
                raw = res.read(65537)
                if len(raw) > 65536:
                    return "invalid"
                return inspect(key, json.loads(raw))
        except (OSError, http.client.HTTPException):
            return "unreachable"
        except (ValueError, RecursionError):
            return "invalid"
        finally:
            conn.close()

    return read


def inspect(key, data):
    if not isinstance(data, dict):
        return "invalid"
    if key == "ready":
        return "ok" if data.get("ready") is True else "not_ready"
    if key == "health":
        return "ok" if data.get("status") == "ok" else "unhealthy"
    rows = data.get("results")
    if not isinstance(rows, list):
        return "invalid"
    if len(rows) > 1:
        return "invalid"
    if not rows:
        return "empty"
    if not isinstance(rows[0], dict) or not isinstance(rows[0].get("url"), str):
        return "invalid"
    expected = CASES[key.split(":")[1]]
    return (
        "ok"
        if rows[0]["url"] == f"https://www.geonames.org/{expected}/"
        else "wrong_top"
    )


def fixture(scenario):
    count = {}

    def read(key):
        count[key] = count.get(key, 0) + 1
        if scenario == "outage":
            return "http_503"
        if scenario == "recovered" and key == "hybrid:Алматы" and count[key] == 1:
            return "http_503"
        if scenario == "ranking" and key == "hybrid:Almaty":
            return "wrong_top"
        if scenario == "alias" and key.endswith(":Алматы"):
            return "empty"
        return "ok"

    return read


class Planner:
    def __init__(self):
        self.llm = None

    def __call__(self, symptom):
        from llama_cpp import Llama, LlamaGrammar

        if not self.llm:
            if not MODEL.exists() and os.getenv("WATCH_FETCH") == "1":
                from download import fetch

                fetch()
            verify(MODEL)
            self.llm = Llama(
                model_path=str(MODEL),
                n_ctx=1024,
                n_threads=4,
                verbose=False,
                seed=42,
                chat_format="chatml",
            )
        grammar = LlamaGrammar.from_string(
            'root ::= "compare_modes" | "check_health" | "check_english"', verbose=False
        )
        prompt = (
            "Choose the next diagnostic tool. For availability errors select check_health. "
            "For missing localized results select check_english. For ranking errors select compare_modes. "
            "Output only the tool name. Incident: " + symptom
        )
        response = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            grammar=grammar,
            temperature=0,
            max_tokens=12,
        )
        return response["choices"][0]["message"]["content"].strip(), response["usage"][
            "total_tokens"
        ]


def stopped():
    return os.getenv("WATCH_DISABLED") == "1" or (ROOT / "STOP").exists()


def investigate(read, plan):
    start = time.monotonic()
    report = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "trace": [],
        "tokens": 0,
        "api_cost_usd": 0,
        "model_calls": 0,
        "tool": "none",
        "decision": "healthy",
        "evidence": "All baseline checks passed.",
    }

    def finish(decision, evidence):
        report.update(
            decision=decision,
            evidence=evidence,
            seconds=round(time.monotonic() - start, 2),
        )
        return report

    def run(key):
        if stopped():
            raise InterruptedError("Monitoring disabled")
        if key not in ROUTES or len(report["trace"]) >= 10:
            raise RuntimeError("Tool budget exceeded")
        t = time.monotonic()
        value = read(key)
        report["trace"].append(
            {
                "check": key,
                "status": value,
                "ms": round(1000 * (time.monotonic() - t), 1),
            }
        )
        return value

    for key in BASE:
        first = run(key)
        if first == "ok":
            continue
        second = run(key)
        if second != first:
            return finish(
                "recheck",
                "The failure did not repeat consistently. Run the full suite again.",
            )
        query = key.partition(":")[2]
        if first not in ("wrong_top", "empty"):
            symptom = "availability error"
        elif query == "Алматы" and first == "empty":
            symptom = "missing localized results"
        else:
            symptom = "ranking error"
        if stopped():
            raise InterruptedError("Monitoring disabled")
        report["model_calls"] = 1
        try:
            tool, tokens = plan(symptom)
            if (
                type(tool) is not str
                or tool not in TOOLS
                or type(tokens) is not int
                or not 1 <= tokens <= 1024
            ):
                raise ValueError()
        except Exception as e:  # noqa: BLE001 - fail closed at native model boundary
            return finish(
                "review",
                "Planner unavailable or invalid: "
                + type(e).__name__
                + ". No action taken.",
            )
        if stopped():
            raise InterruptedError("Monitoring disabled")
        report.update(tool=tool, tokens=tokens)
        if tool == "check_health" and symptom == "availability error":
            state = run("health")
            return finish(
                "review",
                f"{key} failed twice. Independent health check: {state}. Inspect service logs.",
            )
        if tool == "check_english" and symptom == "missing localized results":
            en = run("hybrid:Almaty")
            if en == "ok":
                return finish(
                    "alias_gap",
                    "Алматы returned no results twice while Almaty passed. Review alias handling.",
                )
        if tool == "compare_modes" and query and symptom == "ranking error":
            bm = run("bm25:" + query)
            dense = run("dense:" + query)
            if bm == dense == "ok" and first == "wrong_top":
                return finish(
                    "hybrid_gap",
                    "Both individual modes passed but hybrid failed twice. Check rank fusion.",
                )
            return finish(
                "review",
                f"Hybrid failed twice. BM25: {bm}. Dense: {dense}. Check index coverage.",
            )
        return finish(
            "review",
            "Inconclusive tool choice or conflicting evidence. Human review required.",
        )
    return finish("healthy", report["evidence"])


def save(report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name in (
        "latest.json",
        "report.html",
        "history.jsonl",
        "candidate.json",
        "review.md",
    ):
        dest = folder / name
        if dest.is_symlink() or (
            dest.exists() and (not dest.is_file() or dest.stat().st_nlink != 1)
        ):
            raise ValueError("Unsafe output file")
    (folder / "review.md").unlink(missing_ok=True)
    (folder / "latest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    with (folder / "history.jsonl").open("a", encoding="utf8") as f:
        f.write(json.dumps(report, ensure_ascii=False) + "\n")
    from dashboard import render

    render(report, folder)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", metavar="ORIGIN")
    mode.add_argument(
        "--demo", choices=["healthy", "alias", "ranking", "outage", "recovered"]
    )
    p.add_argument("--out", type=Path, default=ROOT / "runs")
    args = p.parse_args()
    if stopped():
        raise SystemExit("Disabled")
    source = args.live.rstrip("/") if args.live else "Simulation / " + args.demo
    result = investigate(
        http_reader(source) if args.live else fixture(args.demo), Planner()
    )
    result["source"] = source
    save(result, args.out)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if args.demo or result["decision"] == "healthy" else 2)
