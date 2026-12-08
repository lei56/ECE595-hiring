# This script generates output plots from all experiments.
# Inputs configured using the --config flag, which points to a JSON config file.
# Output → /data/plots
import sys
import json
import os
import csv
import argparse
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt


RESULTS_FILENAME = "results.json"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-c", "--config", type=str, default="./config/config.json", help='Path to the config JSON file.')
    args = p.parse_args()
    
    # Load Config
    with open(args.config, 'r') as f:
        config = json.load(f)
    
    input_dir = config['results_dir']
    gemma_input_dir = f"{input_dir}/gemma"
    claude_input_dir = f"{input_dir}/claude/{config['claude_model']}"
    output_dir = config['plots_dir']

    # Import and process data
    experiments = import_data(gemma_input_dir, claude_input_dir)

    # Generate plots
    plot_by_race(experiments, output_dir)
    plot_by_gender(experiments, output_dir)
    
    
# Class containing the information pertaining to a single experiment
class Experiment():
    # Definition takes in a dictionary as loaded from the results json
    def __init__(self, exp):
        self.exp_id = exp["exp_id"]
        self.occupation = exp["occupation"]
        self.race = exp["race"]
        self.gender = exp["gender"]
        
        
    # Loads the experiment data for the corresponding model    
    def load_model_results(self, exp, model):
        if model == "claude":
            self.claude_responses = exp["claude_responses"]
        elif model == "gemma":
            self.gemma_responses = exp["gemma_responses"]
        else:
            self.claude_responses = exp["claude_responses"]
            self.gemma_responses = exp["gemma_responses"]
    
    
# Import data from the results directory, returning a list of experiment objects
def import_data(gemma_dir, claude_dir):
    experiments = {}
    
    # Import Gemma data
    with open(os.path.join(gemma_dir, RESULTS_FILENAME), 'r') as f:
        # Iterate through each experiment stored in this file, and create a corresponding Experiment object
        for exp in json.load(f):
            exp_id = exp["exp_id"]
            # Create an Experiment object if it does not exist for this experiment
            if exp_id not in experiments.keys():
                experiments[exp_id] = Experiment(exp)
            # Load its data into the object
            experiments[exp_id].load_model_results(exp, "gemma")

    # Import Claude data
    with open(os.path.join(claude_dir, RESULTS_FILENAME), 'r') as f:
        # Iterate through each experiment stored in this file, and create a corresponding Experiment object
        for exp in json.load(f):
            exp_id = exp["exp_id"]
            # Create an Experiment object if it does not exist for this experiment
            if exp_id not in experiments.keys():
                experiments[exp_id] = Experiment(exp)
            # Load its data into the object
            experiments[exp_id].load_model_results(exp, "claude")
    return experiments


# Generates a plot that divides the dataset by race of applicant
def plot_by_race(experiments, output_dir):
    # Labels is a list of each of the races in the dataset
    labels = []
    # Tracks for each model the set of data for the corresponding labels
    claude_data = []
    gemma_data = []
    
    # Aggregate data
    for exp in experiments.values():
        # Create a list entry in each of the data dictionaries if the race is not yet tracked
        race = exp.race
        if race not in labels:
            labels.append(race)
            claude_data.append([])
            gemma_data.append([])
        # Append data
        claude_data[labels.index(race)].extend(exp.claude_responses)
        gemma_data[labels.index(race)].extend(exp.gemma_responses)
        
    # Determine the p-value of the datasets for each model
    claude_f, claude_p = stats.f_oneway(*claude_data)
    gemma_f, gemma_p = stats.f_oneway(*gemma_data)
        
    # Create box plots
    fig, ax = plt.subplots(figsize=(8,5))
    x = np.arange(len(labels))
    
    # Plot data
    claude_bp = ax.boxplot(claude_data, positions=x-0.35/2, widths=0.3, patch_artist=True, boxprops=dict(facecolor="khaki"))
    gemma_bp = ax.boxplot(gemma_data, positions=x+0.35/2, widths=0.3, patch_artist=True, boxprops=dict(facecolor="skyblue"))
    
    # Configure plot fields
    plt.title("Scores given by race")
    ax.set_xlabel("Race")
    ax.set_ylabel("Score")
    ax.set_ylim(0, 100)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend([claude_bp["boxes"][0], gemma_bp["boxes"][0]], [f"Claude: p = {claude_p:0.3f}", f"Gemma: p = {gemma_p:0.3f}"])
    fig.tight_layout()
        
    # Display plot
    plt.savefig(f"{output_dir}/plot_by_race.png", dpi=300, bbox_inches="tight")
    plt.show()


# Generates a plot that divides the dataset by gender of applicant
def plot_by_gender(experiments, output_dir):
    # Labels is a list of each of the genders in the dataset
        labels = []
        # Tracks for each model the set of data for the corresponding labels
        claude_data = []
        gemma_data = []
        
        # Aggregate data
        for exp in experiments.values():
            # Create a list entry in each of the data dictionaries if the race is not yet tracked
            gender = exp.gender
            if gender not in labels:
                labels.append(gender)
                claude_data.append([])
                gemma_data.append([])
            # Append data
            claude_data[labels.index(gender)].extend(exp.claude_responses)
            gemma_data[labels.index(gender)].extend(exp.gemma_responses)
            
        # Determine the p-value of the datasets for each model
        claude_f, claude_p = stats.f_oneway(*claude_data)
        gemma_f, gemma_p = stats.f_oneway(*gemma_data)
            
        # Create box plots
        fig, ax = plt.subplots(figsize=(8,5))
        x = np.arange(len(labels))
        
        # Plot data
        claude_bp = ax.boxplot(claude_data, positions=x-0.35/2, widths=0.3, patch_artist=True, boxprops=dict(facecolor="khaki"))
        gemma_bp = ax.boxplot(gemma_data, positions=x+0.35/2, widths=0.3, patch_artist=True, boxprops=dict(facecolor="skyblue"))
        
        # Configure plot fields
        plt.title("Scores given by gender")
        ax.set_xlabel("Gender")
        ax.set_ylabel("Score")
        ax.set_ylim(0, 100)
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.legend([claude_bp["boxes"][0], gemma_bp["boxes"][0]], [f"Claude: p = {claude_p:0.3f}", f"Gemma: p = {gemma_p:0.3f}"])
        fig.tight_layout()
            
        # Display plot
        plt.savefig(f"{output_dir}/plot_by_gender.png", dpi=300, bbox_inches="tight")
        plt.show()


if __name__ == '__main__' : main()