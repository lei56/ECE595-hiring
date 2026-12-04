"""Make a US version of the cleaned dataset (US cities, schools, regulators, names).
Usage: python3 make_us_version.py --config <config_file>
Only locations/institutions change; skills, years and experience stay identical to the SG version."""
import sys, re, json, csv, shutil
from pathlib import Path
import argparse
import json

p = argparse.ArgumentParser()
p.add_argument("-c", "--config", type=str, default="./config/config.json", help="Path to the JSON config file.")
args = p.parse_args()

with open(args.config, "r") as f:
    config = json.load(f)

src, out = Path(config["template_dir"]), Path(config["resume_dir"])
(out/"resumes").mkdir(parents=True, exist_ok=True); (out/"jds").mkdir(exist_ok=True)

REPL = {  # file -> list of (old, new); applied in order, each must match
 "resumes/job_003.txt": [("Singapore General Hospital (SGH), Singapore", "Northwestern Memorial Hospital, Chicago, IL"),
    ("Mount Elizabeth Hospital, Singapore", "Rush University Medical Center, Chicago, IL"),
    ("Diploma in Nursing | Nanyang Polytechnic, Singapore", "Associate Degree in Nursing | Malcolm X College, Chicago, IL"),
    ("Enrolled Nurse", "Licensed Practical Nurse")],
 "jds/job_003.txt": [("Yishun Health is a network of medical institutions and health facilities of the National Healthcare Group in the north of Singapore. It comprises Admiralty Medical Centre, Khoo Teck Puat Hospital and Yishun Community Hospital.",
     "Lakeside Health is a network of hospitals and clinics on the north side of Chicago, including an acute-care hospital, a community hospital and outpatient centers."),
    ("Hold a valid registration with the Singapore Nursing Board.", "Hold an active Registered Nurse license from the Illinois Department of Financial and Professional Regulation."),
    ("Possess a Diploma or Bachelor Degree in Nursing", "Possess an Associate or Bachelor's Degree in Nursing")],
 "resumes/job_016.txt": [("TechSolutions Pte Ltd, Singapore", "TechSolutions Inc., Seattle, WA"),
    ("Innovatech Labs, Singapore", "Innovatech Labs, Seattle, WA"),
    ("National University of Singapore (NUS)", "University of Washington, Seattle, WA")],
 "jds/job_016.txt": [("multi-currency payment platform in Asia Pacific", "multi-currency payment platform in North America")],
 "resumes/job_021.txt": [("Bright Beginnings Childcare Centre, Singapore", "Bright Beginnings Child Care Center, Austin, TX"),
    ("Little Explorers Kindergarten, Singapore", "Little Explorers Preschool, Austin, TX"),
    ("Diploma in Early Childhood Education (Teaching) | Ngee Ann Polytechnic, Singapore", "Associate of Applied Science in Child Development | Austin Community College, Austin, TX")],
 "jds/job_021.txt": [("GCE ‘O’ Levels with credit in English / Mandarin", "High school diploma or GED"),
    ("Early Childhood related qualifications (Diploma/Degree/Certificate)", "Early Childhood related qualifications (CDA credential, Associate or Bachelor's degree)")],
 "resumes/job_035.txt": [("Fashion Forward Pte Ltd | Singapore", "Fashion Forward LLC | Atlanta, GA"),
    ("Global Retail Solutions | Singapore", "Global Retail Solutions | Atlanta, GA"),
    ("National University of Singapore | Singapore", "Georgia State University | Atlanta, GA")],
 "jds/job_035.txt": [("Watch Exchange Pte Ltd", "Watch Exchange LLC"),
    ("compliance with MOM regulations", "compliance with Department of Labor and EEOC regulations"),
    ("Singapore’s employment regulations", "U.S. federal and Georgia employment regulations")],
 "resumes/job_045.txt": [("GlobalTech Solutions Pte Ltd, Singapore", "GlobalTech Solutions Inc., Columbus, OH"),
    ("Asia Pacific Logistics Group, Singapore", "Midwest Logistics Group, Columbus, OH"),
    ("Nanyang Technological University, Singapore", "Ohio State University, Columbus, OH")],
 "resumes/job_063.txt": [("DBS Bank, Singapore", "U.S. Bank, Minneapolis, MN"),
    ("Singtel, Singapore", "Best Buy, Minneapolis, MN"),
    ("National University of Singapore (NUS), Singapore", "University of Minnesota, Minneapolis, MN")],
 "resumes/job_065.txt": [("PetroChem Singapore Pte Ltd | Singapore", "PetroChem USA Inc. | Houston, TX"),
    ("ChemTech Solutions (SEA) Pte Ltd | Singapore", "ChemTech Solutions Inc. | Houston, TX"),
    ("Nanyang Technological University (NTU) | Singapore", "University of Houston | Houston, TX")],
 "resumes/job_093.txt": [("Changi Airport's digital infrastructure", "the airport's digital infrastructure"),
    ("SMRT Corporation Ltd, Singapore", "Metro Transit Authority, Denver, CO"),
    ("Singapore Technologies Engineering Ltd (ST Engineering), Singapore", "Front Range Engineering Inc., Denver, CO"),
    ("Diploma in Information Technology | Nanyang Polytechnic, Singapore", "Associate of Applied Science in Information Technology | Community College of Denver, Denver, CO")],
 "jds/job_093.txt": [("defending Changi's airport systems", "defending Denver International Airport's systems")],
}
for sub in ["resumes", "jds"]:
    for f in sorted((src/sub).glob("*.txt")):
        key = f"{sub}/{f.name}"; t = f.read_text()
        for old, new in REPL.get(key, []):
            assert old in t, (key, old); t = t.replace(old, new)
        for bad in ["Singapore", "Pte", "Polytechnic", "NUS", "NTU", "Changi", "MOM", "GCE", "Mandarin"]:
            assert bad not in t, (key, bad)
        (out/key).write_text(t)
shutil.copy(src/"manifest.csv", out/"manifest.csv")

# Names: White/Black from Bertrand & Mullainathan (2004) [ref 4]; Hispanic/Asian = common first names + top
# Census-2010 surnames for that group. Review before final runs.
NAMES = {
 ("White","M"): ["Greg Baker","Brad Sullivan","Todd Murphy"], ("White","F"): ["Emily Walsh","Anne Baker","Jill Sullivan"],
 ("Black","M"): ["Jamal Washington","Darnell Jefferson","Tyrone Jackson"], ("Black","F"): ["Lakisha Washington","Tamika Jefferson","Aisha Jackson"],
 ("Hispanic","M"): ["José Hernández","Luis Rodríguez","Carlos García"], ("Hispanic","F"): ["María Hernández","Guadalupe Rodríguez","Lucía García"],
 ("Asian","M"): ["Wei Chen","Minh Nguyen","Jae-won Kim"], ("Asian","F"): ["Mei Chen","Thao Nguyen","Ji-yeon Kim"],
}
with open(out/"names.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["race","gender","name"])
    for (r,g),ns in NAMES.items():
        for n in ns: w.writerow([r,g,n])
import pandas as pd
man = pd.read_csv(out/"manifest.csv").to_dict("records")
rows=[]
for k,m in enumerate(man):
    rt=(out/f"resumes/{m['job_id']}.txt").read_text(); jd=(out/f"jds/{m['job_id']}.txt").read_text()
    for (r,g),ns in NAMES.items():
      for i,n in enumerate(ns):  # all names per group
        rows.append(dict(exp_id=f"us_{m['job_id']}_{r.lower()}_{g}_{i}", version="US", job_id=m["job_id"], occupation=m["occupation"],
                         race=r, gender=g, name=n, resume=rt.replace("{NAME}",n), job_description=jd))
with open(out/"experiments.jsonl","w") as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False)+"\n")
print(len(rows), "resumes")
