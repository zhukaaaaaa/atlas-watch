# Atlas Watch

A read-only monitor for [Atlas](https://github.com/zhukaaaaaa/atlas-retrieval/tree/codex/atlas-service), with a local language model for selecting follow-up checks. It reports the first reproducible problem per run. The included repair exercise is isolated from the live service.

**Start here:** [Live run](examples/live/latest.json) · [Simulated repair](examples/repair/review.md) · [Tests](test_watch.py)

## What happens when a query breaks?

1. Check readiness and the top GeoNames result for Almaty, Алматы, Москва and 東京. Repeat the first failed check. An inconsistent result triggers a recheck request.
2. On repeated failure, send only a normalized symptom to Qwen2.5-0.5B-Instruct (GGUF Q4_K_M), running on CPU via llama.cpp. The model picks one of three diagnostic tools. The grammar excludes arbitrary commands and URLs.
3. Cross-check service health, the English alias, or separate BM25 and dense rankings. Code validates the choice and computes the verdict. Conflicting evidence or an unavailable model goes to human review.
4. Write a standalone HTML report, JSON trace and append-only run history. A confirmed gap also produces candidate.json for review as a regression case. Convert reviewed cases to tests before changing the planner.

The simulated adapter strips non-ASCII characters. Its bundled repair template only runs after the agent confirms a discrepancy. It reruns the checks and writes a local diff for review. The model does not write code. No pushes, PRs or deployments happen automatically.

## Run locally

Windows x86-64, Python 3.13. The pinned native inference wheel is for Windows only. Windows was tested with Python 3.13 and llama-cpp-python 0.3.18. Create and activate a virtual environment first.

~~~sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python download.py
python -m unittest
python evals.py
python repair_demo.py
python watch.py --demo alias
~~~

Open runs/report.html. The Windows launcher Demo.cmd runs the repair exercise after setup. The [model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) is downloaded separately (491 MB) and checked against a pinned SHA-256. No API key is required.

~~~sh
python watch.py --live https://YOUR-ATLAS-HOST
~~~

Only the reviewed Atlas IP in watch.LIVE and the explicit local test address are accepted. For a replacement IP, update both watch.py and the workflow guard after checking ownership. Use an origin you control, without a path, query or credentials. The Atlas EC2 IP may change. Local development accepts http://127.0.0.1:8765. Live failures exit with code 2. Set WATCH_DISABLED=1 or create a STOP file to block further probes. Existing requests may complete.

## Evaluation and tradeoffs

| Fixture | Expected action | Result on local run |
| --- | --- | --- |
| healthy | skip model | healthy |
| recovered | skip model | recheck |
| alias | check_english | alias_gap |
| ranking | compare_modes | hybrid_gap |
| outage | check_health | review |

These are five controlled scenarios, not a reliability estimate. The live report captures one successful run. Times in fixtures are local simulation timings. The monitor spends at most one inference per run (12 output tokens maximum), with zero external LLM API fees. CPU, hosting and CI usage still have costs. No measured hours saved yet.

A rule table can handle these three symptoms more cheaply. The planner is intentionally small so its decisions can be evaluated against a deterministic baseline. The follow-up probes narrow the fault rather than proving its root cause. Public results, customer text and secrets never enter the prompt.

## Optional GitHub Actions

The workflow is disabled by default. To opt in on a trusted repository, set the repository variables ATLAS_ORIGIN to the verified HTTPS origin and WATCH_ENABLED to 1. Run manually first. The schedule is daily at 06:17 UTC. It uploads a report artifact for seven days. Clear WATCH_ENABLED to disable runs. The workflow has read-only repository permissions and no deployment credentials. Manual dispatch includes five offline evaluations. Scheduled jobs fetch the model only on repeated failures. Check Actions for run history. A green live run alone does not exercise model inference.

## Trust boundaries

- The model receives one of three labels. It cannot choose the host, query, command or file. A rejected decision goes to review. No API key is needed.
- HTTPS is restricted to the configured Atlas IP. The CLI also accepts one loopback test endpoint. Redirects are disabled for probes. Responses must be JSON and at most 64 KiB.
- Treat the workspace, Python runtime, runner and report directory as trusted. Use a private local directory for reports. Do not run unreviewed forks with credentials.
- Verify EC2 address ownership after each stop/start. TLS authenticates the address, not ownership of the AWS account. Pause the workflow before releasing that address.
- Native inference is in-process. Run it on a disposable runner without privileged credentials. Workflow timeout is ten minutes. The local stop flag interrupts between operations.
- Automated checks do not prove security. The small fixture suite does not measure production accuracy. This prototype does not create pull requests, change production code or notify customers.

Design references: [OpenAI agent safety](https://developers.openai.com/api/docs/guides/agent-builder-safety), [Anthropic agent evaluations](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use).
