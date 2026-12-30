"""Standalone incident review, no external scripts or fonts."""

import json
from html import escape


def render(r, folder):
    def esc(x):
        return escape(str(x))

    def badge(status):
        color = "#106047" if status in ("healthy", "ok") else "#973a12"
        return f'<b style="color:{color}">{esc(status)}</b>'

    items = "".join(
        f"<tr><td>{i:02}</td><td>{esc(a['check'])}</td><td>{badge(a['status'])}</td><td>{a['ms']:.1f} ms</td></tr>"
        for i, a in enumerate(r["trace"], 1)
    )
    label = "Qwen2.5 · 0.5B" if r["model_calls"] else "Skipped"
    page = f"""<!doctype html><html lang=en><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; style-src &apos;unsafe-inline&apos;; base-uri &apos;none&apos;"><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Atlas Watch | Run report</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f4f1;color:#182d34;font:16px/1.5 system-ui}}
main{{margin:5vh auto;padding:0 4%;max-width:980px}}header,section{{background:white;border:1px solid #d8dfdd;border-radius:16px;padding:24px;margin:18px 0}}
header{{background:#123440;color:#fff}}small,td:nth-child(2),footer{{font:14px/1.6 monospace}}
h1{{font-size:clamp(26px,5vw,42px);margin:14px 0}}h2{{font-size:21px;margin:0 0 10px}}
aside{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:15px}}strong{{display:block;font-size:18px}}
table{{width:100%;border-collapse:collapse;text-align:left}}td,th{{border-bottom:1px solid #e3eae8;padding:9px 2px}}
td:last-child,th:last-child{{text-align:right}}footer{{color:#48616a}}section{{overflow:auto}}
</style><main><header><small>ATLAS WATCH &nbsp; / &nbsp; {esc(r["time"])}</small>
<h1>{esc(r["source"])}</h1>
<aside><div>Planner<strong>{label}</strong></div><div>Tool<strong>{esc(r["tool"])}</strong></div>
<div>Tokens<strong>{r["tokens"]}</strong></div><div>LLM API fee<strong>$0.00</strong></div>
<div>Elapsed<strong>{r["seconds"]} s</strong></div></aside></header>
<section><h2>Decision &nbsp; {badge(r["decision"])}</h2>{esc(r["evidence"])}</section>
<section><h2>Evidence</h2><table><tr><th>#</th><th>Probe</th><th>Result</th><th>Elapsed</th></tr>{items}</table></section>
<footer>Read-only run. No deployment or external write. Local inference excludes hardware and hosting costs.</footer></main></html>"""
    (folder / "report.html").write_text(page, encoding="utf8")
    if r["decision"] in ("hybrid_gap", "alias_gap"):
        key = next(a["check"] for a in r["trace"] if a["status"] != "ok")
        q = key.split(":")[1]
        from watch import CASES

        case = {
            "query": q,
            "expected_url": "https://www.geonames.org/" + CASES[q] + "/",
        }
        (folder / "candidate.json").write_text(
            json.dumps(case, ensure_ascii=False, indent=2), encoding="utf8"
        )
    else:
        (folder / "candidate.json").unlink(missing_ok=True)
