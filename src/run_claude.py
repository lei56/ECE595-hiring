# Runs only the Claude half of the experiments in llm_wrapper.py, so it can be done without a Gemma key.
# It reuses the wrapper's experiment loader, prompt, score parser and results writer, and adds an API log:
# every call is appended to calls.jsonl as it finishes, and a rerun skips the calls already logged.
# Output → <out>/calls.jsonl, <out>/results.json (same format as the wrapper), <out>/manifest.json
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time

import anthropic
from dotenv import load_dotenv

import claude_interface
import llm_wrapper


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-c", "--config", type=str, default="./config/config.json", help="Path to the JSON config file.")
    p.add_argument("-o", "--out", type=str, default="./data/results/claude", help="Directory for the log and results.")
    p.add_argument("--model", type=str, default=claude_interface.CLAUDE_MODEL, help="Claude model ID.")
    p.add_argument("--limit", type=int, default=None, help="Only run the first N experiments (for a small check).")
    p.add_argument("--runs", type=int, default=None, help="Override runs_per_resume from the config.")
    p.add_argument("--expect-org", type=str, default=None, help="Stop if a reply comes from a different organization ID.")
    p.add_argument("--gemma-results", type=str, default=None, help="A results.json from llm_wrapper.py whose gemma_responses are copied into the output.")
    args = p.parse_args()

    with open(args.config, "r") as f:
        config = json.load(f)
    load_dotenv()
    api_key = os.getenv("CLAUDE_API_KEY")

    experiments = llm_wrapper.load_experiments(config["resume_dir"])[:args.limit]
    runs = args.runs or config["runs_per_resume"]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "calls.jsonl"

    started_at = now()
    done = load_log(log_path)
    failures = 0
    with open(log_path, "a", encoding="utf-8") as log:
        for experiment in experiments:
            for run in range(runs):
                if (experiment["exp_id"], run) in done:
                    continue
                record = {k: experiment[k] for k in ("exp_id", "version", "job_id", "occupation", "race", "gender", "name")}
                record.update(run=run, at=now(), model_requested=args.model)
                try:
                    reply = claude_interface.call_claude(config["prompt"], experiment["job_description"],
                                                         experiment["resume"], api_key, args.model)
                except (anthropic.APIError, RuntimeError) as error:
                    # A failed call gets no score. It is logged and retried on the next run of this script.
                    message = str(error).replace(api_key or "\0", "[key]")[:300]
                    record.update(status="error", error_type=type(error).__name__, error=message)
                    failures += 1
                    # The SDK has already retried rate limits, server errors and timeouts; these four cannot succeed on a retry.
                    if isinstance(error, (anthropic.AuthenticationError, anthropic.PermissionDeniedError,
                                          anthropic.BadRequestError, anthropic.NotFoundError)):
                        failures = 5
                else:
                    if args.expect_org and reply["organization_id"] != args.expect_org:
                        raise SystemExit(f"Stopped: the reply came from organization {reply['organization_id']}, not the expected one.")
                    record.update(status="ok", response=reply.pop("text"), **reply)
                    record["score"] = llm_wrapper.process_response(record["response"])
                    # True when the reply is nothing but a rating (Markdown emphasis such as **85** is allowed).
                    record["rating_only"] = bool(re.fullmatch(r"[\s*_`]*(?:100|[1-9][0-9]?)(?:\s*/\s*100)?[\s*_`.]*", record["response"]))
                    done[(experiment["exp_id"], run)] = record
                    failures = 0
                log.write(json.dumps(record, ensure_ascii=False) + "\n")
                log.flush()
                print(f"{record['exp_id']} run {run + 1}: {record.get('response', record.get('error'))!r}")
                if failures >= 5:
                    raise SystemExit("Stopped: Claude rejected the request, or 5 calls failed in a row. Fix the cause and rerun to continue.")
                if record["status"] == "error":
                    time.sleep(10)

    # Store results in the wrapper's format, leaving out experiments that are not complete yet.
    gemma = {}
    if args.gemma_results:
        with open(args.gemma_results, "r", encoding="utf-8") as f:
            gemma = {result["exp_id"]: result["gemma_responses"] for result in json.load(f)}
    complete = []
    for experiment in experiments:
        records = [done.get((experiment["exp_id"], run)) for run in range(runs)]
        if all(records):
            experiment["claude_responses"] = [record["score"] for record in records]
            experiment["gemma_responses"] = gemma.get(experiment["exp_id"], [])
            complete.append(experiment)
    llm_wrapper.store_results(complete, str(out_dir))

    exp_ids = {experiment["exp_id"] for experiment in experiments}
    ok = [record for (exp_id, run), record in done.items() if exp_id in exp_ids and run < runs]
    manifest = {
        "started_at": started_at, "finished_at": now(),
        "config_file": args.config, "config": config,
        "dataset": f"{config['resume_dir']}/experiments.jsonl",
        "dataset_sha256": hashlib.sha256(Path(f"{config['resume_dir']}/experiments.jsonl").read_bytes()).hexdigest(),
        "model_requested": args.model, "models_returned": sorted({r["model"] for r in ok}),
        "sampling": "API defaults (no temperature, top_p or top_k sent)", "max_tokens": claude_interface.CLAUDE_MAX_TOKENS,
        "anthropic_sdk": anthropic.__version__,
        "experiments": len(experiments), "runs_per_experiment": runs,
        "calls_expected": len(experiments) * runs, "calls_ok": len(ok),
        "experiments_complete": len(complete),
        "replies_not_rating_only": sum(not r["rating_only"] for r in ok),
        "stop_reasons": {reason: sum(r["stop_reason"] == reason for r in ok) for reason in sorted({r["stop_reason"] for r in ok})},
        "input_tokens": sum(r["usage"].get("input_tokens", 0) for r in ok),
        "output_tokens": sum(r["usage"].get("output_tokens", 0) for r in ok),
        "thinking_tokens": sum((r["usage"].get("output_tokens_details") or {}).get("thinking_tokens", 0) for r in ok),
        "organization_ids": sorted({r["organization_id"] for r in ok if r.get("organization_id")}),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{manifest['calls_ok']}/{manifest['calls_expected']} calls done. Wrote {out_dir}/manifest.json")


# Reads the successful calls already in the log, keyed by (exp_id, run).
def load_log(log_path):
    done = {}
    if log_path.exists():
        with open(log_path, "r", encoding="utf-8") as log:
            for line in log:
                record = json.loads(line)
                if record["status"] == "ok":
                    done[(record["exp_id"], record["run"])] = record
    return done


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


if __name__ == '__main__': main()
