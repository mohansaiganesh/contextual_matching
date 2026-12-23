# contextual_matching

Project that matches resumes with a job description based on a combination of keyword and semantic
matching.

Keyword search misses a resume that says "AWS and GCP" when the job asks for "modern cloud
technologies". A semantic model can catch that, but may overlook an exact skill name. This project
combines both: BM25 for keywords, and a Dense Passage Retrieval (DPR) model fine-tuned on resumes
and job descriptions for meaning. You can use it from the command line or in a React web demo.

## How it works

```mermaid
flowchart LR
    J[Job description] --> B[BM25]
    R[Resumes] --> B
    J --> Q[Question encoder]
    R --> C[Context encoder]
    Q --> S[Cosine similarity]
    C --> S
    B -->|divided by best score| H["1.1 x semantic + keyword"]
    S -->|divided by best score| H
    H --> O[Ranked resumes]
```

The two DPR encoders are BERT models. They are trained so that a job description lands close to its
own resume and far from the other resumes in the batch.

## Results

100 test job descriptions, each with 20 resumes of which 5 are relevant. Accuracy is the share of
relevant resumes in the top 5.

| Method | Accuracy | MRR | MAP | NDCG |
|---|---|---|---|---|
| BM25 | 63.0% (315/500) | 1.0000 | 0.9368 | 0.7160 |
| DPR, not fine-tuned | 48.6% (243/500) | 0.7597 | 0.7101 | 0.5158 |
| DPR, fine-tuned | 65.0% (325/500) | 0.9683 | 0.8966 | 0.7147 |
| **BM25 + fine-tuned DPR** | **68.2% (341/500)** | **1.0000** | **0.9510** | **0.7611** |
| MiniLM, not fine-tuned | 65.0% (325/500) | 0.9900 | 0.9435 | 0.7313 |
| MiniLM + fine-tuned DPR | 68.6% (343/500) | 1.0000 | 0.9404 | 0.7568 |

`cmatch evaluate` reproduces this table. The first four rows match the original project report.

Read the numbers with these limits in mind:

- **The test probably favours keyword matching.** In the code found for building the test set, each
  job description was generated from three of the five relevant resumes, so it can repeat their
  wording. BM25 always ranks a relevant resume first (MRR 1.0).
- **MAP is lenient.** It divides by the relevant resumes found in the top 5, not by all five, so
  missed resumes cost nothing. `cmatch evaluate` also prints the standard version, where the
  combined method scores 0.6511 and BM25 0.5943.
- **The set is small.** With 100 queries, a gap of one or two points, such as BM25 against
  fine-tuned DPR, may be chance.
- **Only the first 512 tokens** of a resume reach the DPR model.
- **Do not use this to make hiring decisions.** It has not been checked for bias.

## Setup

Requires Python 3.10 or newer, and Node.js 20.19 or newer for the web page. A CUDA GPU is optional
for ranking and strongly recommended for training.

With [uv](https://docs.astral.sh/uv/), in PowerShell. This keeps everything in the project folder,
including Python itself, and uses nothing from other Python installations:

```powershell
$env:UV_PYTHON_INSTALL_DIR = "$PWD\.python"
uv python install 3.11 --no-bin --no-registry
uv venv --seed --python (Get-Item .python\cpython-3.11.*\python.exe)[0].FullName .venv
uv pip install --python .venv\Scripts\python.exe --torch-backend auto -e ".[dev,minilm]"
.venv\Scripts\activate
```

`--torch-backend auto` picks the PyTorch build for your GPU, or the CPU build if there is none. The
environment takes several gigabytes. To move or rename the project folder, delete `.venv` and
`.python` and run these commands again.

Without uv, on any system with Python installed:

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS and Linux: source .venv/bin/activate
pip install -e ".[dev,minilm]"
```

On Windows, `pip` installs PyTorch without GPU support. For a GPU, first install the build that
[pytorch.org](https://pytorch.org/get-started/locally/) recommends for your CUDA version.

Datasets and the fine-tuned model are not in git. See [data/README.md](data/README.md) and
[models/README.md](models/README.md).

## Usage

Run commands from the repository root.

```bash
# Rank a folder of resumes (.txt, .pdf, .docx) against a job description
cmatch rank path/to/job_description.txt path/to/resumes

# Run the benchmark; choose methods with --methods
cmatch evaluate

# Fine-tune; add --limit 12 for a quick check of the setup
cmatch train --config configs/train_bs16.yaml

# Build new datasets from the resume corpus (needs GROQ_API_KEY)
cmatch build-train --output data/new/data.json
cmatch build-eval --train data/new/data.json --output-dir data/new
```

For the MiniLM rows, add `--methods minilm dpr-ft+minilm`.

### Web demo

```bash
cd web
npm install
npm run build
cd ..
cmatch serve                      # http://127.0.0.1:8000
```

While working on the page, run `cmatch serve` and `npm run dev` side by side instead. Uploaded
resumes are processed in memory and are not saved. Click a resume, on its sheet or in the list, to
read it in full.

The page offers made-up resumes to try only if it was built with a local `references/` folder, which
is not in git: `job_description.txt`, and at least five `.txt` files in `resumes/` or `resumes_50/`.

The page follows the system theme, or the light or dark theme chosen at the top right. The design
rules are in [DESIGN.md](DESIGN.md).

## Project structure

```
configs/                    training settings
references/                 made-up job description and resumes (not in git)
src/contextual_matching/
  data/                     corpus reader, dataset builders, PyTorch dataset
  models/                   dual encoder and contrastive loss
  retrieval/                BM25, DPR, MiniLM and combined scorers
  training/                 training loop
  evaluation/               metrics and benchmark
  service.py                ranking shared by the command line and the API
  api.py, cli.py            FastAPI app and `cmatch` commands
tests/                      run with `pytest`; no GPU, network or model needed
web/                        React page (Vite)
```

## Differences from the original notebooks

- **Gradient accumulation is fixed.** The batch-size-8 notebook cleared gradients on every step, so
  three of every four batches had no effect. The 63.0% that the report gives for that model comes
  from the faulty run; it has not been retrained. The model used here (batch size 16) did not use
  accumulation and is unaffected.
- **Groq model.** The original `llama3-8b-8192` has been shut down. The default is now
  `openai/gpt-oss-20b`; change it with `--model`.
- **The validation and test set builder is new.** It follows the method in the report and uses all
  five relevant resumes for each job description.

## References

- [Skills prediction based on multi-label resume classification using CNN with model predictions
  explanation](https://doi.org/10.1007/s00521-020-05302-x), 2020. Source of the resume corpus.
- [Dense Passage Retrieval for Open-Domain Question Answering](https://arxiv.org/abs/2004.04906),
  2020. The DPR model.
