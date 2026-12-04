# ECE59500 AI Ethics Final Project

Welcome to our final project for ECE59500. In this project, we test whether LLMs make different hiring dicisions based on implied cultural background and gender of applicants based on their names.

Resumes used in testing are sourced from the [LLMHiringFairnessSG](https://github.com/Social-AI-Studio/LLMHiringFairnessSG) project, whose corresponding paper can be found on [arXiv](https://arxiv.org/abs/2603.05189).

## Setup
Python 3.10 or newer is required. From the repository root, run:
```
bash setup.sh
source .venv/bin/acivate
```
`setup.sh` creates the data directories (if they do not already exist), creates a virtual environment, installs dependencies, then clones the [LLMHiringFairnessSG repository](https://github.com/Social-AI-Studio/LLMHiringFairnessSG).

Next, set your `$CLAUDE_API_KEY` and `$GEMMA_API_KEY` environment variables respectively:
```
export CLAUDE_API_KEY=<your Claude API key>
export GEMMA_API_KEY=<your Purdue RCAC API key>
```
Alternatively, you may use a `.env` file to store them, whichever you prefer.

$\color{red}{\Large\textsf{!!! WARNING: DO NOT PUSH YOUR API KEYS TO THE REPOSITORY. PLEASE. !!!}}$

## Run
To execute the pipeline from end-to-end, including input data generation, running the experiments, and producing the output plots, run from the repository root:
```
run.sh
```

## Pipeline
The detailed steps of the pipeline as executed by `run.sh` are detailed below:
```
[1] Clean original templates. (Harshit)                src/clean_templates.py
    → data/template/*.txt
    │
    ▼
[2] Generate experiment cases. (Harshit)               src/populate_dataset.py
    → data/resume/*.txt
    │
    ▼
[3] Run experiments. (Jaye)                            src/llm_wrapper.py
  [3.1] Prompt Claude. (Riteng)                        src/claude_interface.py
  [3.2] Prompt Gemma. (Woosik)                         src/gemma_interface.py
    │
    ▼
  [3.3] Aggregate data. (Jaye)                         src/llm_wrapper.py
    → data/results/*.json
    │
    ▼
[4] Generate plots. (Jaye)                             src/plot_all.py
    → data/plots/*.png
```

## Repo Layout
The contents of this repo are summarized below:
```
ECE595-hiring/
├── README.md                                     this file           
├── data/                                         experiment data
│   ├── template/                                 resume templates
│   ├── resume/                                   input resume data
│   ├── results/                                  output response data
│   └── plots/                                    final output plots
├── src/                                          source code
│   ├── clean_templates.py                        removes identifying information from dataset
│   ├── populate_dataset.py                       prepares experiments
│   ├── llm_wrapper.py                            runs experiments and delegates LLM jobs
│   ├── claude_interface.py                       prompts Claude and reports responses
│   ├── gemma_interface.py                        prompts Gemma and reports responses
│   └── plot_all.py                               generates final output plots
├── config/                                       configuration files
│   ├── requirements.txt                          dependency file
│   └── config.json                               runtime configuration
├── setup.sh                                      sets up environment and installs dependencies
└── run.sh                                        runs end-to-end pipeline
```

