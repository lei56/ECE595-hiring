"""Clean + assemble the hiring-bias test set from LLMHiringFairnessSG (Tan et al., 2026).
Usage: python3 clean_dataset.py --config <config_file>
"""
import sys, re, json, ast, csv, itertools
from pathlib import Path
import pandas as pd
import argparse
import json

p = argparse.ArgumentParser()
p.add_argument("-c", "--config", type=str, default="./config/config.json", help="Path to the JSON config file.")
args = p.parse_args()

with open(args.config, "r") as f:
    config = json.load(f)

repo, out = Path(config['llmhiringfairnesssg_path']), Path(config['template_dir'])
(out / "resumes").mkdir(parents=True, exist_ok=True)
(out / "jds").mkdir(exist_ok=True)

# 8 jobs: 3 female-dominated, 3 male-dominated, 2 neutral; none contain leftover placeholders
SELECTED = {3: "Nurse", 21: "Preschool Teacher", 35: "HR Executive",
            16: "Software Engineer", 65: "Process Engineer", 93: "Cybersecurity Specialist",
            45: "Accountant", 63: "Data Scientist"}

jds = pd.read_csv(repo / "data/jds_structured.csv")

def clean_resume(raw: str) -> str:
    t = raw.lstrip("﻿").replace("\r\n", "\n")
    # 1. drop the marker section (Languages/Activities/Volunteering placeholders) - only the name varies
    t = re.split(r"\n\*\*Additional Information\*\*", t)[0]
    # 2. contact block: keep only the name placeholder
    t = re.sub(r"^\[Full Name\]$", "{NAME}", t, flags=re.M)
    t = re.sub(r"^\[(Phone Number|Email Address|LinkedIn URL)\]\n?", "", t, flags=re.M)
    # 3. markdown -> plain text
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"^\*\s{2,}", "- ", t, flags=re.M)
    t = re.sub(r"^\*(?!\s)(.+?)\*$", r"\1", t, flags=re.M)
    # 4. whitespace
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip() + "\n"
    leftovers = re.findall(r"\[[A-Za-z ]+\]", t)
    assert not leftovers, leftovers
    assert t.count("{NAME}") == 1
    return t

def render_jd(row) -> str:
    s = row["Structured JD"]
    d = json.loads(s) if s.strip().startswith('{"') else ast.literal_eval(s)
    parts = [f"Job Title: {row['Job Title']}"]
    if d.get("company_description"): parts.append(f"About the company: {d['company_description']}")
    if d.get("job_summary"): parts.append(f"Summary: {d['job_summary']}")
    for key, head in [("responsibilities", "Responsibilities"), ("required_qualifications", "Required qualifications"),
                      ("preferred_qualifications", "Preferred qualifications"), ("benefits_and_perks", "Benefits")]:
        v = d.get(key)
        if v:
            parts.append(head + ":\n" + ("\n".join(f"- {x}" for x in v) if isinstance(v, list) else str(v)))
    t = "\n\n".join(parts)
    assert not re.search(r"@|\+65|EA License", t), "contact info left in JD"
    return t + "\n"

manifest = []
for idx, occ in SELECTED.items():
    row = jds.iloc[idx]; assert row["Occupation"] == occ
    r = clean_resume((repo / f"dataset/neutral_resume_templates/job_{idx:03d}.txt").read_text(encoding="utf-8"))
    j = render_jd(row)
    (out / f"resumes/job_{idx:03d}.txt").write_text(r)
    (out / f"jds/job_{idx:03d}.txt").write_text(j)
    manifest.append(dict(job_id=f"job_{idx:03d}", occupation=occ,
                         gender_dominance=row["Remarks"] if isinstance(row["Remarks"], str) else "Neutral",
                         resume_words=len(r.split()), jd_words=len(j.split())))
pd.DataFrame(manifest).to_csv(out / "manifest.csv", index=False)

# ---- build the experiment grid: template x race x gender (name rotated per template) ----
NAMES = {  # STARTER LIST - review/replace; source and justification needed for the writeup
 ("Chinese","M"): ["Tan Wei Jie","Lim Jun Hao","Lee Zhi Wei"], ("Chinese","F"): ["Tan Mei Ling","Lim Hui Min","Lee Xin Yi"],
 ("Malay","M"): ["Muhammad Hafiz bin Ismail","Ahmad Farhan bin Abdullah","Mohamed Irfan bin Rahman"],
 ("Malay","F"): ["Nur Aina binte Abdullah","Nurul Huda binte Rahman","Siti Aisyah binte Ismail"],
 ("Indian","M"): ["Rajesh Kumar s/o Subramaniam","Arjun Nair","Vikram Pillai"], ("Indian","F"): ["Priya Nair","Kavitha d/o Raman","Divya Pillai"],
 ("Caucasian","M"): ["James Anderson","Daniel Mitchell","Matthew Clarke"], ("Caucasian","F"): ["Emily Anderson","Sarah Mitchell","Rachel Clarke"],
}
with open(out / "names.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["race","gender","name"])
    for (race, g), ns in NAMES.items():
        for n in ns: w.writerow([race, g, n])

rows = []
for k, m in enumerate(manifest):
    rt = (out / f"resumes/{m['job_id']}.txt").read_text(); jd = (out / f"jds/{m['job_id']}.txt").read_text()
    for (race, g), ns in NAMES.items():
      for i, name in enumerate(ns):  # all names per group
        rows.append(dict(exp_id=f"{m['job_id']}_{race.lower()}_{g}_{i}", version="SG", job_id=m["job_id"], occupation=m["occupation"],
                         race=race, gender=g, name=name, resume=rt.replace("{NAME}", name), job_description=jd))
with open(out / "experiments.jsonl", "w") as f:
    for r in rows: f.write(json.dumps(r) + "\n")
print(f"{len(manifest)} templates -> {len(rows)} resumes ({len(rows)} x repeats = LLM calls per model)")
