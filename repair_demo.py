"""Offline repair exercise. Only the bundled synthetic adapter is modified in memory."""

import inspect as source
from difflib import unified_diff

from watch import ROOT, Planner, inspect, investigate, save


def original(query):
    aliases = {"almaty": "1526384", "алматы": "1526384"}
    key = query.encode("ascii", "ignore").decode().casefold()
    return aliases.get(key)


def repaired(query):
    aliases = {"almaty": "1526384", "алматы": "1526384"}
    key = query.casefold()
    return aliases.get(key)


def replay(lookup):
    def read(key):
        if key == "ready":
            return "ok"
        q = key.split(":")[1]
        if q not in ("Almaty", "Алматы"):
            return "ok"
        hit = lookup(q)
        rows = [{"url": f"https://www.geonames.org/{hit}/"}] if hit else []
        return inspect(key, {"results": rows})

    return read


def drill():
    folder = ROOT / "examples" / "repair"
    r = investigate(replay(original), Planner())
    r["source"] = "Simulation / Unicode adapter"
    save(r, folder)
    if r["decision"] != "alias_gap":
        raise SystemExit("No matching playbook")
    before = source.getsource(original).replace("def original(", "def lookup(")
    candidate = source.getsource(repaired).replace("def repaired(", "def lookup(")
    rerun = investigate(replay(repaired), lambda _: ("reject", 0))
    if rerun["decision"] != "healthy":
        raise SystemExit("Verification failed")
    diff = "".join(
        unified_diff(
            before.splitlines(True),
            candidate.splitlines(True),
            fromfile="a/demo_adapter.py",
            tofile="b/demo_adapter.py",
        )
    )
    (folder / "review.md").write_text(
        f"""# Preserve Unicode when looking up city aliases

**Simulation only.** Draft for human review. No production code changed.

The adapter removed Cyrillic characters before lookup. Almaty still resolved but Алматы returned no records.
The model selected {r["tool"]}. A fixed repair template removed the ASCII conversion.
The test uses a two-entry alias map. Other cities are stubbed, so this does not establish a fix for Atlas.

| Input | Before | After |
|---|---|---|
| Almaty | {replay(original)("hybrid:Almaty")} | {replay(repaired)("hybrid:Almaty")} |
| Алматы | {replay(original)("hybrid:Алматы")} | {replay(repaired)("hybrid:Алматы")} |

~~~diff
{diff}~~~

Reproduce with python repair_demo.py. Check mixed scripts and Unicode normalization before extending this rule.
""",
        encoding="utf8",
    )
    print("Reproduced failure. Verified local repair. See examples/repair/review.md")


if __name__ == "__main__":
    drill()
