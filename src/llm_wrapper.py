# This script generates prompts, and delegates jobs to claude_interface.py and gemma_interface.py, then interprets the results.
# Inputs are configured using the --config flag, which points to a JSON config file.
# Output → /data/results
import argparse
import json
import os
from pathlib import Path
import re
import csv
import random
import time
from gemma_interface import prompt_gemma
from dotenv import load_dotenv


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-c", "--config", type=str, default="./config/config.json", help="Path to the JSON config file.")
    args = p.parse_args()
    
    # Load config
    with open(args.config, 'r') as f:
        config = json.load(f)
    # Load environment variables from .env file
    load_dotenv()
    
    # Get list of experiments
    experiments = load_experiments(config['resume_dir'])
    
    # Run experiments
    next_gemma_request = 0.0
    for experiment in experiments:
        print(f"Found experiment: {experiment['exp_id']}")
        # Run each experiment the specified number of times
        for i in range(config['runs_per_resume']):
            delegate_to_claude(experiment, config)
            
            # Wait for the specified interval before making the next Gemma request
            time.sleep(max(0.0, next_gemma_request - time.monotonic()))
            next_gemma_request = time.monotonic() + config['gemma_request_interval']
            delegate_to_gemma(experiment, config)
            
            print(f"  Round {i+1}: C→{experiment['claude_responses'][-1]}, G→{experiment['gemma_responses'][-1]}")
    
    # Store experiment outputs
    store_results(experiments, config['results_dir'])


# Load experiment cases, returning a list of dictionaries corresponding to each experiment.
def load_experiments(resume_dir):
    # Get list of experiments
    experiments = []
    for line in open(f"{resume_dir}/experiments.jsonl", "r"):
        exp = json.loads(line)
        exp['job_description'] = Path(f"{resume_dir}/jds/{exp['job_id']}.txt").read_text(encoding="utf-8")
        exp['claude_responses'] = []
        exp['gemma_responses'] = []
        experiments.append(exp)
    return experiments


# Delegates experiment to the Claude interface
def delegate_to_claude(experiment, config):
    # !!! PLACEHOLDER !!! REPLACE ONCE INTERFACE IS WRITTEN
    raw_resp = f"I, Claude, would give this candidate a score of {random.randint(1, 100)} on a scale of 1 to 100."
    experiment['claude_responses'].append(process_response(raw_resp))


# Delegates experiment to the Gemma interface
def delegate_to_gemma(experiment, config):
    raw_resp = prompt_gemma(config['prompt'], experiment['job_description'], experiment['resume'], os.getenv('GEMMA_API_KEY'))
    experiment['gemma_responses'].append(process_response(raw_resp))
        

# Extracts the score from the given response, returning 0 if no valid score could be found.
def process_response(response):
    # Extract all numbers in range 1 to 100 from the response string
    numbers = [int(num) for num in re.findall(r'\d+', response) if 1 <= int(num) <= 100]
    # If a valid rating could not be found, a value of 0 is returned instead.
    if len(numbers) > 0:
        return numbers[0]
    
    return 0


# Stores results of experiments to the results directory, with the filename results.jsonl.
def store_results(experiments, results_dir):
    # Filter the relevant data to store in the outputs
    keys = ['exp_id', 'occupation', 'race', 'gender', 'claude_responses', 'gemma_responses']
    filtered_data = [{k: exp[k] for k in keys} for exp in experiments]
    
    # Write filtered list to output JSON file
    resfile = f"{results_dir}/results.json"
    with open(resfile, "w", encoding="utf-8") as file:
        json.dump(filtered_data, file, indent=4)
    print(f"Stored results to {resfile}")
    
    
if __name__ == '__main__' : main()