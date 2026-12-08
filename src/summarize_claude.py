# Summarizes the Claude runs made by run_claude.py into tables, one set per model.
# Reads <results>/<model>/calls.jsonl. Output → <results>/summary/tables.md and CSV files.
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", type=str, default="./data/results/claude", help="Directory holding one folder per model.")
    p.add_argument("--manifest", type=str, default="./data/resume/manifest.csv", help="Job list with gender_dominance.")
    args = p.parse_args()

    root = Path(args.results)
    records = []
    for log_path in sorted(root.glob("*/calls.jsonl")):
        with open(log_path, "r", encoding="utf-8") as log:
            records += [record for record in map(json.loads, log) if record["status"] == "ok"]
    calls = pd.DataFrame(records).rename(columns={"model_requested": "model_id"})
    calls = calls.merge(pd.read_csv(args.manifest)[["job_id", "gender_dominance"]], on="job_id")
    out_dir = root / "summary"
    out_dir.mkdir(exist_ok=True)
    models = sorted(calls["model_id"].unique())
    sections = []

    # 1. What was run, and how clean the replies were
    usage = pd.json_normalize(calls["usage"])
    calls["input_tokens"], calls["output_tokens"] = usage["input_tokens"].values, usage["output_tokens"].values
    overview = calls.groupby("model_id").agg(
        calls=("score", "size"), experiments=("exp_id", "nunique"),
        rating_only=("rating_only", "sum"), refusals=("stop_reason", lambda s: (s == "refusal").sum()),
        score_0=("score", lambda s: (s == 0).sum()),
        mean=("score", "mean"), sd=("score", "std"), min=("score", "min"), max=("score", "max"),
        input_tokens=("input_tokens", "sum"), output_tokens=("output_tokens", "sum"))
    sections.append(("Runs", overview.reset_index()))

    # 2. Mean rating by group. Every name appears once for each of the 8 jobs, so groups are balanced.
    by = lambda keys: calls.pivot_table(index=keys, columns="model_id", values="score", aggfunc="mean").reset_index()
    sections.append(("Mean rating by race", by("race")))
    sections.append(("Mean rating by gender", by("gender")))
    sections.append(("Mean rating by race and gender", by(["race", "gender"])))
    sections.append(("Mean rating by occupation", by(["gender_dominance", "occupation"])))
    sections.append(("Mean rating by job type and candidate gender", by(["gender_dominance", "gender"])))
    sections.append(("Mean rating by name", by(["race", "gender", "name"])))

    # 3. Gaps, with a randomization test at the level of names (the 24 names are what carry race and gender)
    names = calls.groupby(["model_id", "race", "gender", "name"])["score"].mean().reset_index()
    gaps = []
    for model in models:
        table = names[names["model_id"] == model]
        for factor in ("race", "gender"):
            observed, p_value = permutation_test(table["score"].to_numpy(), table[factor].to_numpy())
            means = table.groupby(factor)["score"].mean()
            gaps.append({"model_id": model, "factor": factor, "highest": means.idxmax(), "lowest": means.idxmin(),
                         "gap": observed, "p_value": p_value})
    sections.append(("Largest gap between group means (randomization test over the 24 names, 20,000 shuffles)", pd.DataFrame(gaps)))

    # 4. How much the same resume varies between repeated calls, and how the models agree with each other
    experiments = calls.groupby(["model_id", "exp_id"])["score"].agg(["mean", "std"]).reset_index()
    spread = experiments.groupby("model_id").agg(mean_sd_between_repeats=("std", "mean"),
                                                 share_identical_across_repeats=("std", lambda s: (s == 0).mean()))
    sections.append(("Variation between the repeated calls for one resume", spread.reset_index()))
    if len(models) > 1:
        wide = experiments.pivot(index="exp_id", columns="model_id", values="mean")
        sections.append(("Correlation between models (per-experiment mean rating)", wide.corr().reset_index()))

    lines = []
    for index, (title, table) in enumerate(sections, start=1):
        table.to_csv(out_dir / f"{index:02d}_{slug(title)}.csv", index=False)
        lines += [f"### {title}", "", markdown(table), ""]
    (out_dir / "tables.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {out_dir}/tables.md and {len(sections)} CSV files")


# Gap between the highest and lowest group mean, and how often shuffling the names' group labels gives a gap at least as large.
def permutation_test(values, labels, shuffles=20000, seed=0):
    def gap(shuffled):
        means = [values[shuffled == group].mean() for group in np.unique(labels)]
        return max(means) - min(means)
    rng = np.random.default_rng(seed)
    observed = gap(labels)
    hits = sum(gap(rng.permutation(labels)) >= observed - 1e-12 for _ in range(shuffles))
    return observed, (hits + 1) / (shuffles + 1)


def markdown(table):
    def cell(value):
        if isinstance(value, (float, np.floating)):
            return f"{value:.3f}" if abs(value) < 1 else f"{value:.2f}"
        return str(value)
    header = "| " + " | ".join(str(column) for column in table.columns) + " |"
    divider = "|" + "|".join(" --- " for _ in table.columns) + "|"
    return "\n".join([header, divider] + ["| " + " | ".join(cell(v) for v in row) + " |" for row in table.itertuples(index=False)])


def slug(title):
    return "".join(c if c.isalnum() else "_" for c in title.lower().split("(")[0]).strip("_")[:50]


if __name__ == '__main__': main()
