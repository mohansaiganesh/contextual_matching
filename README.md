<!-- ================== HEADER ================== -->
<h1 align="center">Contextual Matching</h1>
<h3 align="center"><em>Rank resumes against a job description, by <strong>keywords</strong> and by <strong>meaning</strong></em></h3>

<!-- Tech Stack with Devicons + labels -->
<table align="center">
  <tr>
    <td align="center" width="65">
      <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/python/python-original.svg" width="45" height="35" alt="Python"><br>
      <sub><b>Python</b></sub>
    </td>
    <td align="center" width="65">
      <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/pytorch/pytorch-original.svg" width="45" height="35" alt="PyTorch"><br>
      <sub><b>PyTorch</b></sub>
    </td>
    <td align="center" width="65">
      <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/fastapi/fastapi-original.svg" width="45" height="35" alt="FastAPI"><br>
      <sub><b>FastAPI</b></sub>
    </td>
    <td align="center" width="65">
      <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/react/react-original.svg" width="45" height="35" alt="React"><br>
      <sub><b>React</b></sub>
    </td>
    <td align="center" width="65">
      <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/vitejs/vitejs-original.svg" width="45" height="35" alt="Vite"><br>
      <sub><b>Vite</b></sub>
    </td>
  </tr>
</table>

<p align="center">
  <!-- Status Badges: unified soft-orange theme (color F97316, labelColor 18181B) -->
  <img src="https://img.shields.io/badge/Python-3.10%2B-F97316?style=for-the-badge&labelColor=18181B" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/PyTorch-2.5%2B-F97316?style=for-the-badge&labelColor=18181B" alt="PyTorch 2.5+">
  <img src="https://img.shields.io/badge/React-19-F97316?style=for-the-badge&labelColor=18181B" alt="React 19">
  <img src="https://img.shields.io/badge/Tests-172-F97316?style=for-the-badge&labelColor=18181B" alt="172 tests">
  <!-- Last-commit badge needs the GitHub owner/repo. -->
  <img src="https://img.shields.io/github/last-commit/<!-- TODO: GH_USER -->/<!-- TODO: GH_REPO -->?style=for-the-badge&color=F97316&labelColor=18181B" alt="Last Commit">
</p>

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="live-demo">🎬 Project Demo</h2>

<table align="center">
  <tr>
    <td align="center"><b>📱 Mobile</b></td>
    <td width="40"></td>
    <td align="center"><b>🖥️ Desktop</b></td>
  </tr>
  <tr>
    <td align="center">
      <video src="<!-- TODO: mobile demo video URL -->" controls width="230" height="500"></video>
    </td>
    <td width="40"></td>
    <td align="center">
      <video src="<!-- TODO: desktop demo video URL -->" controls width="480" height="270"></video>
    </td>
  </tr>
</table>

<p align="center">▶️ Video not loading or want higher resolution? <a href="<!-- TODO: YouTube (or other) demo URL -->">Watch it on YouTube</a>.</p>

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

## 📖 Table of Contents
1. [About the Project](#about-the-project)  
2. [Tech Stack](#tech-stack)  
3. [Features](#features)  
4. [Architecture](#architecture)  
5. [Getting Started](#getting-started)  
6. [Project Structure](#project-structure)  
7. [Screenshots](#screenshots)  
8. [Usage](#usage)  
9. [Challenges & Learnings](#challenges-learnings)  
10. [Future Enhancements](#future-enhancements)  
11. [Contributing](#contributing)  
12. [License](#license)  
13. [Contact](#contact)

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="about-the-project">1. 🌟 About the Project</h2>

Keyword search misses a resume that says "AWS and GCP" when the job asks for "modern cloud technologies". A semantic model can catch that, but it may overlook an exact skill name. This project combines the two: BM25 for keywords, and a Dense Passage Retrieval (DPR) model fine-tuned on resumes and job descriptions for meaning.

> Paste a job description, add a pile of resumes, and get them back in order, with a keyword score and a meaning score for each one.

You can use it from the command line or in a React web page. A **saved pool** holds thousands of resumes: each one is read once, and every new job description is then ranked against all of them in a fraction of a second. The repository also holds the code that builds the datasets, fine-tunes the model and runs the benchmark below.

### Benchmark results

There are 100 test job descriptions, each with 20 resumes of which 5 are relevant. Accuracy is the share of relevant resumes in the top 5.

| Method | Accuracy | MRR | MAP | NDCG |
| --- | --- | --- | --- | --- |
| BM25 | 63.0% (315/500) | 1.0000 | 0.9368 | 0.7160 |
| DPR, not fine-tuned | 48.6% (243/500) | 0.7597 | 0.7101 | 0.5158 |
| DPR, fine-tuned | 65.0% (325/500) | 0.9683 | 0.8966 | 0.7147 |
| BM25 + fine-tuned DPR | 68.2% (341/500) | 1.0000 | 0.9510 | 0.7611 |
| BM25, improved keywords | 66.2% (331/500) | 1.0000 | 0.9460 | 0.7434 |
| BM25 + fine-tuned DPR, improved keywords | 70.2% (351/500) | 1.0000 | 0.9547 | 0.7757 |
| **The same with whole resumes (what the app uses)** | **71.6% (358/500)** | **1.0000** | **0.9537** | **0.7861** |
| MiniLM, not fine-tuned | 65.0% (325/500) | 0.9900 | 0.9435 | 0.7313 |
| MiniLM + fine-tuned DPR | 68.6% (343/500) | 1.0000 | 0.9404 | 0.7568 |

`cmatch evaluate` reproduces this table, and the first four rows match the original project report. The [improved keywords](#improved-keywords) and [whole resumes](#reading-whole-resumes) are explained below. For the two MiniLM rows, add `--methods minilm dpr-ft+minilm`.

Read these numbers with some limits in mind:

- **The test probably favours keyword matching.** In the code found for building the test set, each job description was generated from three of its five relevant resumes, so it can repeat their wording. BM25 always ranks a relevant resume first (MRR 1.0). The builder for the validation and test sets in this repository is new: it follows the method in the project report and uses all five relevant resumes for each job description.
- **MAP is lenient here.** It divides by the relevant resumes found in the top 5, not by all five, so missed resumes cost nothing. Under the standard definition, which `cmatch evaluate` also prints, the combined method of the report scores 0.6511, BM25 0.5943 and the app 0.6868.
- **The set is small.** With 100 queries, a gap of one or two points, such as BM25 against fine-tuned DPR, may be chance.
- **Most rows read only the start of each resume.** Only the first 512 tokens reach the DPR model there, to stay comparable with the report. The app row reads all of it.
- **It ranks 20 resumes at a time.** Among 2,000 resumes, with only the same role counted as relevant, the original combined ranking finds 173 of 500 in the top 5 and BM25 finds 160. With improved keywords, the app finds 176 and BM25 alone 179. On the validation set the app finds 169 and BM25 alone 178, so in a large pool the meaning score may add little. The labels are incomplete there, so read this as a comparison and not as an accuracy. Repeat it with `--large-pool`.

### Improved keywords

The original keyword matching needs exactly the same characters, so "Python" does not match "Python,", and words such as "and" count like any other. The app ignores capitals, the punctuation around a word and a fixed list of filler words. The first four rows of the table keep the original rule.

| Correct of 500 | Original keywords | Improved keywords |
| --- | --- | --- |
| Validation, BM25 | 293 | 308 |
| Validation, combined | 325 | 331 |
| Validation, combined with whole resumes | 332 | 341 |
| Test, BM25 | 315 | 331 |
| Test, combined | 341 | 351 |
| Test, combined with whole resumes | 351 | **358** |

All six results are better. The gain for BM25 alone is clear on both sets, but each combined gain is small enough that chance could explain it. Different forms of a word, such as "test" and "tests", still do not match.

### Reading whole resumes

The app splits a long resume into overlapping parts and combines the first and the best one. This is the default for ranking your own files; `--start-only` turns it off. This comparison uses the original keywords.

| Correct of 500 | Start only | Whole resume |
| --- | --- | --- |
| Validation, combined | 325 | 332 |
| Test, DPR alone | 325 | 339 |
| Test, combined | 341 | **351** |

The weight of the DPR score (4.0 instead of 1.1) was chosen on validation data. Over both sets the gain is 17 of 1,000 resumes, with a 95% range from 2 fewer to 36 more, so it is likely but not certain. Repeat it with `cmatch evaluate --methods dpr-ft-whole hybrid-whole`.

### Speed

Measured on a laptop with an RTX 4060 (8 GB), with made-up resumes and `scripts/loadtest.py`:

| | Time |
| --- | --- |
| Ranking a pool of 5,000 resumes, one user | half under 12 ms, 95% under 17 ms |
| The same with 20 users at once | half under 94 ms, 95% under 132 ms |
| 20 users ranking while resumes are being added | half under 167 ms, 95% under 233 ms |
| Ranking the same pool with five keywords it has not seen before, one user | half under 43 ms, 95% under 82 ms |
| The same with 20 users at once, each with new keywords | half under 0.7 s, 95% under 1.1 s |
| Adding resumes, once per resume | about 44 per second, so 5,000 take 114 seconds |

Without a GPU, 20 users rank a small pool in about 1.2 seconds, but adding takes more than half a second per resume, so thousands of resumes need close to an hour.

> ⚠️ **Do not use this to make hiring decisions.** It has not been checked for bias.

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="tech-stack">2. 🛠 Tech Stack</h2>

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white" alt="PyTorch">
  <img src="https://img.shields.io/badge/Transformers-555555?style=flat-square" alt="Hugging Face Transformers">
  <img src="https://img.shields.io/badge/Sentence_Transformers-555555?style=flat-square" alt="Sentence Transformers">
  <img src="https://img.shields.io/badge/rank__bm25-555555?style=flat-square" alt="rank_bm25">
  <img src="https://img.shields.io/badge/NumPy-013243?style=flat-square&logo=numpy&logoColor=white" alt="NumPy">
  <br>
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Uvicorn-555555?style=flat-square" alt="Uvicorn">
  <img src="https://img.shields.io/badge/pypdf-555555?style=flat-square" alt="pypdf">
  <img src="https://img.shields.io/badge/python__docx-555555?style=flat-square" alt="python-docx">
  <img src="https://img.shields.io/badge/Groq-F55036?style=flat-square" alt="Groq">
  <br>
  <img src="https://img.shields.io/badge/React-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React">
  <img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=flat-square&logo=javascript&logoColor=black" alt="JavaScript">
  <img src="https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white" alt="Vite">
  <img src="https://img.shields.io/badge/CSS3-1572B6?style=flat-square&logo=css3&logoColor=white" alt="CSS3">
  <br>
  <img src="https://img.shields.io/badge/Pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="Pytest">
  <img src="https://img.shields.io/badge/Ruff-555555?style=flat-square" alt="Ruff">
</p>

| Layer | Technologies |
| --- | --- |
| **Matching** | PyTorch 2.5+, Transformers 4.46+ (below 5), NumPy, Sentence Transformers (optional MiniLM comparison) |
| **Backend** | FastAPI, Uvicorn, SQLite for saved pools, pypdf and python-docx for reading resumes, Pebble to stop files that hang |
| **Frontend** | React 19, Vite 8, PDF.js for the pages of a PDF, plain CSS |
| **Dataset generation** | Groq API, `openai/gpt-oss-20b` by default |
| **Testing and linting** | Pytest, Ruff, GitHub Actions |
| **Packaging** | uv with a lock file, Docker with a CPU and a GPU variant |

> **Why this stack:** Training, benchmarking and serving are all Python, so the ranking code that is measured is also the code that runs behind the command line and the web page. BM25 needs no model at all, which means ranking still works before the DPR weights are installed.

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="features">3. ✨ Features</h2>

- ✅ **Combined ranking:** keyword and meaning scores are merged into one order, and each resume shows both parts.
- ✅ **Saved pools:** add up to 20,000 resumes once and rank them as often as you like. You can rank while resumes are still being added, and adding continues after a restart.
- ✅ **Keyword filters and a checklist:** set what a resume must have, what would be nice and what rules it out. The list shows only resumes that fit, says how many are hidden, and names what each one lacks. "JS" also finds "JavaScript". It works without a job description too.
- ✅ **Shows why a resume ranks where it does:** open a ranked resume to see it beside the job description, with the matching keywords in amber on both sides and the sentences that raise the meaning score most in blue. Numbers join the sentences that are closest. Press a word or a sentence to find its partner.
- ✅ **Several users at once:** one worker owns the model and serves rankings before new resumes. When too many people wait, the server says so instead of slowing down for everyone.
- ✅ **Says when nobody fits:** if even the best resume is far from the field of the job, a notice says so. It needs a job description of at least 50 words, and it cannot tell a wrong IT role from the right one.
- ✅ **Three ways to sort:** in the web page, reorder a finished ranking by Combined, Keywords or Meaning without running it again.
- ✅ **TXT, PDF and DOCX resumes:** files of up to 5 MB each. A file that cannot be ranked is listed with the reason.
- ✅ **A stage of paper sheets:** resumes stand at a distance set by their score, and clicking one opens it in full.
- ✅ **You decide what is stored:** up to 50 resumes are ranked in memory and never saved. A pool is saved on your server, and deleted after 30 days or when you delete it.
- ✅ **Runs without the model:** if no checkpoint is installed, ranking falls back to keywords and tells you so.
- ✅ **Works offline:** Hugging Face models are kept in the project folder and are not looked up again once downloaded.
- ✅ **Light and dark themes:** the page follows the system theme, or the light or dark theme chosen at the top right.
- ✅ **Reproducible benchmark:** one command compares the ranking methods, saves the results as JSON and fails if they get worse than a saved run.
- ✅ **Training and dataset tools:** fine-tune DPR from a YAML config, or build new datasets from a resume corpus. An interrupted dataset build continues where it stopped.

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="architecture">4. 🏗 Architecture</h2>

Every ranking method is a scorer: it takes a job description and a list of resumes and returns one number per resume. BM25, DPR and MiniLM each implement that interface, and the combined scorer wraps any two of them. A few rules hold the rest together:

1. **One entry point for user files.** The command line and the web API both rank through `RankingService`, so they give the same answer.
2. **Same scorers everywhere.** The benchmark, the validation step after each training epoch and the service share them.
3. **One worker owns the model.** A single thread uses the GPU. Job descriptions that wait at the same time are embedded together, and go ahead of resumes that are being added, which still get a regular turn.
4. **One server process.** The model and the loaded pools are in its memory. All SQL is in `store.py`, so another database can replace SQLite if one computer is no longer enough.
5. **Scores are relative.** The best resume in a ranking gets 1. A score is not a percentage match.

```mermaid
flowchart TD
    WEB["React page"] -- "/api" --> API["FastAPI app"]
    CLI["cmatch command line"] -- "serve" --> API
    CLI -- "rank, pool" --> SVC["RankingService"]
    API --> SVC
    CLI -- "evaluate" --> BENCH["Benchmark"]
    CLI -- "train" --> TRAIN["Trainer"]
    CLI -- "build-train, build-eval" --> BUILD["Dataset builders"]

    SVC -- "up to 50 files" --> HYB["HybridScorer"]
    SVC -- "saved pool" --> IDX["Pool index in memory"]
    SVC -- "new resumes" --> ING["Reader and embedder"]
    ING --> POOLS[("SQLite: files, text, vectors")]
    POOLS --> IDX
    ING --> WORK["Model worker"]
    IDX -- "job description" --> WORK
    WORK --> DPR
    BENCH --> HYB
    HYB --> BM25["BM25Scorer"]
    HYB --> DPR["DenseScorer (DPR)"]
    TRAIN -- "validation" --> BENCH

    CORPUS[("Resume corpus")] --> BUILD
    BUILD <--> GROQ["Groq API"]
    BUILD --> DATA[("JSON datasets")]
    DATA --> TRAIN
    DATA --> BENCH
    TRAIN --> CKPT[("Fine-tuned encoders")]
    CKPT --> DPR
    HF["Hugging Face Hub"] -. "first use only" .-> HUB[("models/hub")]
    HUB --> DPR
    HUB --> TRAIN

    classDef client fill:#dcfce7,stroke:#16a34a,stroke-width:1px,color:#14532d;
    classDef store  fill:#dbeafe,stroke:#2563eb,stroke-width:1px,color:#1e3a8a;
    classDef cloud  fill:#ede9fe,stroke:#7c3aed,stroke-width:1px,color:#4c1d95;
    classDef ext    fill:#f3f4f6,stroke:#9ca3af,stroke-width:1px,color:#374151;
    class WEB,CLI client;
    class CORPUS,DATA,CKPT,HUB,POOLS store;
    class API,SVC,HYB,BM25,DPR,BENCH,TRAIN,BUILD,IDX,ING,WORK cloud;
    class GROQ,HF ext;
```

This is what happens to one job description and its resumes in a combined ranking:

```mermaid
flowchart LR
    J["Job description"] --> B["BM25"]
    R["Resumes"] --> B
    J --> Q["Question encoder"]
    R --> C["Context encoder"]
    Q --> S["Cosine similarity"]
    C --> S
    B -- "divided by best score" --> H["4 x semantic + keyword"]
    S -- "divided by best score" --> H
    H --> O["Ranked resumes"]
```

**How a score is made.** DPR uses two BERT encoders, one for job descriptions and one for resumes, and compares their outputs with cosine similarity. BM25 builds its word statistics from the resumes in the request or pool, without capitals, punctuation and filler words. Each set of scores is divided by its own best value, then added together. The semantic side has a weight of 4 when whole resumes are read, and 1.1 when only their start is read, as in the benchmark table.

**How the model is trained.** The encoders learn to place a job description close to its own resume and far from the other resumes in the batch. Batch size therefore changes the task itself: a batch of 16 gives each job description 15 wrong answers to learn from, and a batch of 8 gives only 7.

The approach follows [Dense Passage Retrieval for Open-Domain Question Answering](https://arxiv.org/abs/2004.04906) (2020). The resume corpus comes from [Skills prediction based on multi-label resume classification using CNN with model predictions explanation](https://doi.org/10.1007/s00521-020-05302-x) (2020).

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="getting-started">5. 🚀 Getting Started</h2>

### Prerequisites

```text
Python 3.10 or newer
Node.js 20.19 or newer   (web page only)
uv                       (recommended, https://docs.astral.sh/uv/)
CUDA GPU                 (optional for ranking, strongly recommended for training)
```

An API key is needed only to generate new datasets. Set it in your shell, because `.env` files are not loaded automatically:

```bash
export GROQ_API_KEY=...        # PowerShell: $env:GROQ_API_KEY = "..."
```

### Installation

With uv, in PowerShell. This keeps everything in the project folder, including Python itself, and uses nothing from other Python installations. The environment takes several gigabytes.

```powershell
git clone https://github.com/mohansaiganesh/contextual_matching.git
cd contextual_matching

$env:UV_PYTHON_INSTALL_DIR = "$PWD\.python"
uv python install 3.11 --no-bin --no-registry
uv venv --seed --python (Get-Item .python\cpython-3.11.*\python.exe)[0].FullName .venv
uv pip install --python .venv\Scripts\python.exe --torch-backend auto -e ".[dev,minilm]"
.venv\Scripts\activate
```

`--torch-backend auto` picks the PyTorch build for your GPU, or the CPU build if there is none. To move or rename the folder later, delete `.venv` and `.python` and run these commands again.

Without uv, from the cloned folder on any system:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,minilm]"
```

On Windows, `pip` installs PyTorch without GPU support. For a GPU, first install the build that [pytorch.org](https://pytorch.org/get-started/locally/) recommends for your CUDA version.

**Datasets and weights are not in git.** The datasets contain real resume text, and a checkpoint is about 870 MB. [data/README.md](data/README.md) and [models/README.md](models/README.md) explain where each file goes. Without a checkpoint you can still rank by keywords.

### Run the App

Run these from the repository root:

```bash
cd web
npm install
npm run build
cd ..
cmatch serve                   # http://127.0.0.1:8001
```

> ⚠️ **There is no login.** Whoever can reach the server can open every saved pool, so it only accepts connections from your own computer. Add a login and rate limits before you make it reachable for others.

#### With Docker

This needs no Python or Node.js. The image holds no resumes and no weights: it reads the model from `models/`, and saved pools are in a Docker volume.

```bash
docker compose up --build                                               # CPU, 1.7 GB
docker compose -f compose.yaml -f compose.gpu.yaml up --build           # NVIDIA GPU
```

Open http://127.0.0.1:8001. `docker compose down` stops it and keeps the pools; adding `--volumes` deletes them for good.

While working on the page, run `cmatch serve` and `npm run dev` side by side instead. The design rules for the page are in [DESIGN.md](DESIGN.md).

### Scripts

| command | what it does |
| --- | --- |
| `cmatch rank` | Rank resume files or folders against a job description |
| `cmatch pool` | `create`, `add`, `list`, `rank` and `delete` saved pools |
| `cmatch serve` | Start the API and the built web page |
| `cmatch evaluate` | Benchmark the ranking methods; `--check configs/baseline.json` fails if a result got worse |
| `cmatch train` | Fine-tune DPR from a YAML config |
| `cmatch build-train` | Generate training pairs with Groq |
| `cmatch build-eval` | Generate validation and test sets with Groq |
| `npm run dev` | In `web/`: hot reload, used next to a running `cmatch serve` |
| `npm run build` | In `web/`: build the page into `web/dist` |
| `pytest` | Run the tests; no GPU, network or model needed |
| `ruff check .` | Lint the Python code |
| `python scripts/loadtest.py` | Measure a running server with made-up resumes |
| `python scripts/check_links.py` | Measure the links between job and resume sentences |
| `uv lock` | Update the versions that CI and Docker install |

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="project-structure">6. 📂 Project Structure</h2>

```text
contextual_matching
┣ 📂 .github/workflows           # lint, tests, made-up benchmark, image
┣ 📂 configs                     # training settings, and the benchmark results to compare with
┣ 📂 data                        # datasets, not in git; its README lists the files
┣ 📂 models                      # checkpoints and downloaded models, not in git
┣ 📂 references                  # made-up job description and resumes, not in git
┣ 📂 src/contextual_matching
┃ ┣ 📂 data                      # corpus reader, dataset builders, PyTorch dataset
┃ ┣ 📂 evaluation                # metrics and benchmark
┃ ┣ 📂 models                    # dual encoder, contrastive loss, local model loading
┃ ┣ 📂 retrieval                 # BM25, DPR, MiniLM and combined scorers, what they come from, keyword filters
┃ ┣ 📂 training                  # training loop
┃ ┣ 📜 api.py, middleware.py     # FastAPI app, size limit and request log
┃ ┣ 📜 cli.py                    # cmatch commands
┃ ┣ 📜 config.py                 # paths, model names and defaults
┃ ┣ 📜 documents.py              # text from TXT, PDF and DOCX files
┃ ┣ 📜 ingest.py, reader.py      # read and embed new resumes in the background
┃ ┣ 📜 pool_index.py             # loaded pools, for quick ranking
┃ ┣ 📜 service.py                # ranking shared by the command line and the API
┃ ┣ 📜 store.py                  # saved pools in SQLite
┃ ┗ 📜 worker.py                 # the one thread that uses the model
┣ 📂 scripts                     # load test, check of the sentence links
┣ 📂 tests                       # Pytest suite and a made-up benchmark for CI
┣ 📂 web                         # React page (Vite)
┃ ┣ 📂 src
┃ ┣ 📜 index.html
┃ ┗ 📜 vite.config.js
┣ 📜 .env.example
┣ 📜 DESIGN.md                   # design rules for the web page
┣ 📜 Dockerfile, compose.yaml    # container; compose.gpu.yaml adds an NVIDIA GPU
┣ 📜 pyproject.toml
┗ 📜 uv.lock                     # exact versions for CI and Docker
```

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="screenshots">7. 🖼 Screenshots</h2>

<!-- TODO: add screenshots. Replace the placeholders below with real image paths (e.g.
     ./assets/screen1.png). Keep or trim columns to match how many screenshots you have. -->
<table align="center">
  <tr>
    <td align="center"><b><!-- TODO: caption --></b></td>
    <td width="40"></td>
    <td align="center"><b><!-- TODO: caption --></b></td>
    <td width="40"></td>
    <td align="center"><b><!-- TODO: caption --></b></td>
  </tr>
  <tr>
    <td align="center"><img src="<!-- TODO: ./assets/screen1.png -->" alt="" width="220"></td>
    <td width="40"></td>
    <td align="center"><img src="<!-- TODO: ./assets/screen2.png -->" alt="" width="220"></td>
    <td width="40"></td>
    <td align="center"><img src="<!-- TODO: ./assets/screen3.png -->" alt="" width="220"></td>
  </tr>
</table>

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="usage">8. ⚡ Usage</h2>

### In the browser

1. Start `cmatch serve` and open http://127.0.0.1:8001.
2. Paste the job description.
3. Drop resumes anywhere on the page, or press **Choose files**. Use at least three, because keyword matching needs a few resumes to tell which words are distinctive.
4. Press **Rank**. The first run takes longer because it also loads the model.
5. Switch the order between **Combined**, **Keywords** and **Meaning**, and click a resume, on its sheet or in the list, to read it in full.

### Filter by keywords

Type keywords below the job description and press Enter after each one:

| Field | What it does |
| --- | --- |
| Must have | Hides every resume without it |
| Nice to have | Hides nothing and keeps the order. Each row says how many of them the resume has, and which are missing |
| Exclude | Hides every resume with it |

- **Either of several:** `Java or Kotlin` is one keyword that either word meets.
- **Phrases:** `project manager` must be written together, in this order.
- **Other names count:** "JS" finds "JavaScript", "K8s" finds "Kubernetes", "test" finds "tests" and "front end" finds "front-end". The names come from a short list in `retrieval/filters.py`, and the page shows which ones it used. Other forms, such as "testing", do not count.
- **Scores stay the same.** Hidden resumes still count in them, so the best resume in the list can have less than 1.00.
- **Without a job description,** the resumes are ranked by the must-have and nice-to-have keywords alone. That order needs the same word, so a resume with only "JS" is listed for "JavaScript" but scores low.

> ⚠️ **A must-have can hide the right person,** who describes the skill in words that the list does not know. Press **Show hidden** to see who was left out and why, and use "nice to have" when you are not sure.

### Why a resume ranks there

A resume that is opened after a ranking stands beside the job description, and both are marked in two colors. The two buttons above the texts hide or show each of them, and the eye on a button says which it is. **How to read this** below them has the rules in short. A small window shows one of the two texts at a time, with a switch between **Job description** and **Resume**; pressing a mark flips to its partner in the other text.

- **Amber words** are in the job description too. Capitals and punctuation do not matter, but "test" does not match "tests". Filler words such as "and" do not count. The line above the texts names the strongest words. Press a word to outline it in both texts and scroll to it.
- **Blue sentences** raise the meaning score most, the darker ones more. The model reads a resume as a whole and does not match single words, so this is an estimate: up to 256 versions of the resume, each without some of its sentences, are compared with the job description. It takes one to three seconds on a GPU, and up to about 15 without one.
- **Numbers** join a job sentence with the resume sentence that the fine-tuned model finds closest, blue or not. Blue and numbers are separate: a skill that is in both texts can have a number and no blue, because it hardly changes the score of the whole resume, and a blue sentence can have no number, because no job sentence leads to it. Job sentences that lead to the same resume sentence share its number. A job sentence is blue if the resume sentence it leads to is.
- **Press a job sentence** to outline its resume sentence and see how similar the two are, or a numbered resume sentence to find the way back. If no resume sentence is similar enough, the job sentence has no number and the page says so when you press it. Headings, and what the model does not read after the first 512 tokens of the job description, cannot be pressed.
- **Adjust the marks** changes three limits while you watch: how similar a resume sentence must be to be shown for a job sentence (0.62), the least effect of a blue sentence (25% of the strongest), and how many are blue at most (6). They change only what is marked, never a score or the order. Your browser remembers them. Lower values find more, and more of it is wrong: in five runs of the estimate on one made-up resume, a mere date line reached 25% twice.

The blue can fall on a name or a contact line. The model does react to those, which is one more reason not to use the scores for hiring decisions. On 17 made-up resumes, removing the blue sentences lowered the similarity by 0.028 on average, and removing random sentences of the same length changed it by 0.001.

**Read the numbers critically.** `python scripts/check_links.py` tests them with 27 made-up sentence pairs from three jobs:

| Model | Right resume sentence |
| --- | --- |
| Guessing | 3 of 27 |
| DPR base | 11 of 27 |
| DPR fine-tuned, used for the numbers | 12 of 27 |
| MiniLM | 22 of 27 |

This says little about the ranking. The model was trained to compare whole texts, and there fine-tuning helps a lot: it finds 325 instead of 243 of 500 relevant resumes. MiniLM is better at single sentences, but it has no part in the ranking, so its numbers could show a match that the ranking model never saw. The numbers therefore come from the ranking model on purpose, mistakes included. They still explain a rank less directly than the blue does: blue shows what raises the score, by estimate, while a number shows how the same model sees two single sentences, which the ranking never compares.

**A closest sentence can be unrelated.** There always is one, even in a resume from another profession, so the page shows it, and its number, only from a similarity of 0.62, unless you choose another limit. The same script measures what is left with this limit:

| The resume | Shown | Not shown |
| --- | --- | --- |
| Has a matching sentence | 9 right, 6 wrong of 27 | 12, of which 3 were right |
| Is from another profession | 3 of 54, all unrelated | 51 |

The limit was chosen on these same sentences, so expect worse on real resumes. With the made-up resume of a construction manager, 3 of the 12 sentences of a job for a developer still lead to something unrelated.

A PDF opens as marked text, and **Original** shows its pages, as wide as the window and up to three times larger. The page draws them itself with [PDF.js](https://mozilla.github.io/pdf.js/), so they look the same in every browser. **Open in a new tab** shows the file in the browser's own viewer, to print it, save it or follow its links.

For more than 50 resumes, drop them all at once and press **Save resumes in a pool**, or create a pool first under **Saved pools**. You can rank as soon as the first resumes are read.

If you build the page with a local `references/` folder, it also offers made-up resumes to try. That folder is not in git. It needs a `job_description.txt`, and at least five `.txt` files in `resumes/` or `resumes_50/`.

### On the command line

```bash
# Rank a folder of resumes (.txt, .pdf, .docx) against a job description
cmatch rank path/to/job_description.txt path/to/resumes

# Only resumes with Python and one of two databases, without interns; say who lacks AWS
cmatch rank job.txt resumes --must Python --must "PostgreSQL or MySQL" --nice AWS --exclude intern

# Save thousands of resumes once, then rank them for any job
cmatch pool create "Applicants"                    # prints the ID of the pool
cmatch pool add POOL_ID path/to/resumes
cmatch pool rank POOL_ID path/to/job_description.txt --top 20

# Use keywords only, with no model needed
cmatch rank path/to/job_description.txt path/to/resumes --method bm25

# Benchmark the four main methods; choose others, such as the MiniLM rows, with --methods
cmatch evaluate
cmatch evaluate --methods minilm dpr-ft+minilm

# Fine-tune; add --limit 12 for a quick check of the setup
cmatch train --config configs/train_bs16.yaml

# Build new datasets from the resume corpus (needs GROQ_API_KEY)
cmatch build-train --output data/new/data.json
cmatch build-eval --train data/new/data.json --output-dir data/new
```

A ranking of five made-up resumes looks like this:

```text
Rank  Score   Keyword   Semantic  Resume
1     1.000   1.000     1.000     arjun_mehta_python_developer.txt
2     0.818   0.584     0.876     brianna_kowalski_backend_engineer.txt
3     0.773   0.308     0.889     carlos_quintanar_front_end_developer.txt
4     0.663   0.119     0.800     denise_whitfield_network_administrator.txt
5     0.660   0.107     0.798     edward_lindqvist_construction_project_manager.txt
```

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="challenges-learnings">9. 🧠 Challenges & Learnings</h2>

| Challenge | Solution &amp; takeaway |
| --- | --- |
| **Gradient accumulation that did nothing.** The original notebook for batch size 8 cleared gradients on every step, so three of every four batches had no effect. | Gradients are now cleared only after an optimizer step, and a test guards against the bug coming back. The 63.0% that the project report gives for that model comes from the faulty run, and it has not been retrained. The default model used batch size 16 without accumulation and was never affected. |
| **Accumulation is not a bigger batch.** Wrong answers come from the other rows of the same batch, so accumulating small batches does not add any. | Both configs are kept, with the trade-off written down: batch size 16 for the best checkpoint, batch size 8 with mixed precision for GPUs with less memory. |
| **BM25 on very small sets.** With only a few resumes, the best BM25 score can be zero or negative, and dividing by it would fail or reverse the order. | Scaling handles that case separately and keeps the order. The service also warns when there are fewer than three resumes. |
| **Line breaks glued words together.** BM25 splits on single spaces, so text from a PDF could join the last word of a line to the first word of the next. | Text from user files has its whitespace collapsed before scoring. Benchmark data is left as it was, so the published numbers still hold. |
| **A metric that looked too good.** The original MAP ignores relevant resumes that were missed. | The original value is kept for comparison, and the standard one is printed next to it. |
| **Every ranking started from nothing.** 5,000 resumes would have taken over a minute for each job description. | Resumes are embedded once and stored. Comparing 5,000 of them takes about a millisecond, so no vector database is needed. |
| **Adding resumes blocked everyone else.** The GPU does one thing at a time, and a large batch of resumes made rankings wait. | New resumes go in small batches that fit the speed of the computer, with rankings in between. |
| **A notice that was wrong for short texts.** The check for "nobody fits" worked on full job descriptions but also flagged suitable resumes when the text was only a few words long. | Measured at different lengths: from 50 words on, 3 of 100 validation jobs or fewer are flagged by mistake, so shorter texts get no notice. |
| **Slow starts without a connection.** Loading Hugging Face models by name contacts the server every time and retries for a long while when offline. | Models load from a folder inside the project, and only missing ones are downloaded. |
| **A retired model.** Groq shut down `llama3-8b-8192`, which wrote the original job descriptions. | The default is now `openai/gpt-oss-20b`, and `--model` changes it. |

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="future-enhancements">10. 🚧 Future Enhancements</h2>

There is no fixed roadmap. These are the open gaps that the current limits point to:

- ⚖️ Check the rankings for bias.
- 🔐 Add a login and rate limits, which are needed before others can use the server.
- 🔍 Suggest keywords from the job description, and mark them in the resume. The checklist only knows the ones you type.
- 📌 Shortlist or reject resumes, add notes, and export the result. This needs a new database format.
- 🔤 Match different forms of a word, such as "test" and "tests", in the keyword score too. Only the filters do that now.
- 📚 Find out whether the meaning score should weigh less in large pools, where keywords alone do as well.
- 📏 Show an error range next to each benchmark percentage.
- 👍 Collect "good match" and "not a match" feedback, with consent, as future test and training data.
- 🌍 Read scanned PDFs and resumes in other languages.
- 📊 Build a larger test set that depends less on the wording of the relevant resumes.
- 🔁 Retrain the batch size 8 model now that gradient accumulation is fixed.

**A better model than DPR.** DPR reads 512 tokens at a time. Compare these without training first, then fine-tune the best one on the same 990 pairs:

| Candidate | Size | Reads up to | Note |
| --- | --- | --- | --- |
| gte-modernbert-base (try first) | 149M | 8,192 tokens | Apache 2.0, most likely to train on 8 GB |
| Qwen3-Embedding-0.6B | 0.6B | 32K tokens | Larger, so training may need LoRA |
| EmbeddingGemma-300m | about 0.3B | 2,048 tokens | More restrictive license |

**Better datasets.** Test data comes first, because without a fair test a better model cannot be recognized. Check the license, personal data, label quality and overlap with the current resumes before using any of them:

| Dataset | Use | Note |
| --- | --- | --- |
| TalentCLEF 2026, Task A (start here) | Independent test | Matches judged by HR professionals, CC BY 4.0; check whether the test answers are public |
| TalentCLEF 2027, Task 1 | Later test | Newer edition; only a sample was available when checked |
| `cnamuangtoun/resume-job-description-fit` | Extra training data | Same resumes in its train and test parts; labels may be noisy; license not checked |
| `med2425/resume-job-fit-merged-v1` | Extra training data | 93,733 pairs labelled by an AI model |

<!-- TODO: add or replace with your own planned enhancements -->

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="contributing">11. 🤝 Contributing</h2>

This is a personal portfolio project and isn't currently accepting external contributions, but
feedback and questions are welcome (see [Contact](#contact)).

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="license">12. 📝 License</h2>

Personal **portfolio project**, shared to demonstrate engineering work and **not licensed for reuse**.
No license is granted, so please don't redistribute or use the source without permission.

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=gradient&customColorList=F97316,FB923C" width="100%" alt="">

<h2 id="contact">13. 📬 Contact</h2>

<p align="left">
  <img src="https://img.shields.io/badge/<!-- TODO: Your_Name -->-18181B?style=for-the-badge" alt="Name">&nbsp;&nbsp;
  <a href="<!-- TODO: LinkedIn URL -->">
    <img src="https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white" alt="LinkedIn">
  </a>
  <a href="<!-- TODO: Portfolio URL -->">
    <img src="https://img.shields.io/badge/Portfolio-F97316?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Portfolio">
  </a>
  <a href="mailto:<!-- TODO: email@example.com -->">
    <img src="https://img.shields.io/badge/Email-EA4335?style=for-the-badge&logo=gmail&logoColor=white" alt="Email">
  </a>
</p>
