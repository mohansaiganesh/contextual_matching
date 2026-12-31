# Data

Everything in this folder except this file is ignored by git, because the datasets contain the
text of real resumes.

| File | Contents | Used by |
|---|---|---|
| `data.json` | 990 training pairs: `resume`, `categories`, `job_description` | `cmatch train` |
| `valid_data.json` | 100 queries: `label`, `description`, 5 `pos` and 15 `neg` resumes | `cmatch train` |
| `test_data.json` | 100 queries in the same format | `cmatch evaluate` |
| `pools.db` | Saved pools: resume files, their text and embeddings. Made on first use | `cmatch pool`, `cmatch serve` |
| `resumes_corpus/` | About 30,000 resumes (`.txt`) with label files (`.lab`) | `cmatch build-*` |

`pools.db` is an SQLite database. Pools are deleted after 30 days unless you choose otherwise. To
back it up while the server runs, use `sqlite3 data/pools.db ".backup copy.db"`; when it is stopped,
copy the file. The backup contains personal data too. In Docker the file is in the volume
`contextual-matching_pools` instead of this folder.

Place the three JSON files here to train or run the benchmark. The corpus is needed only to build
new datasets. Download `resumes_corpus.zip` from
[florex/resume_corpus](https://github.com/florex/resume_corpus) and extract it so that
`data/resumes_corpus/00001.txt` exists.

The published results depend on the original JSON files. Newly generated ones contain different
resumes and job descriptions, so their results are not directly comparable. `cmatch build-train`
continues an existing `data.json`, and `cmatch build-eval` refuses to replace a different dataset;
use `--output` or `--output-dir` to write somewhere else.
