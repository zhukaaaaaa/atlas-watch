from watch import ROOT, Planner, fixture, investigate, save

planner = Planner()
for scenario, expected, tool in [
    ("healthy", "healthy", "none"),
    ("recovered", "recheck", "none"),
    ("ranking", "hybrid_gap", "compare_modes"),
    ("outage", "review", "check_health"),
    ("alias", "alias_gap", "check_english"),
]:
    r = investigate(fixture(scenario), planner)
    r["source"] = "Simulation / " + scenario
    save(r, ROOT / "examples" / scenario)
    print(scenario, r["decision"], r["tool"], r["tokens"])
    if (r["decision"], r["tool"]) != (expected, tool):
        raise SystemExit("Unexpected decision")
