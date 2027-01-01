"""Command line entry point: ``cmatch <command>``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from . import config

# The first seven are the default. "plain" is the keyword matching of the app, and "hybrid-app"
# ranks like the app. The others keep the original keywords.
EVALUATION_METHODS = (
    "bm25",
    "dpr-base",
    "dpr-ft",
    "hybrid",
    "bm25-plain",
    "hybrid-plain",
    "hybrid-app",
    "dpr-ft-whole",
    "hybrid-whole",
    "minilm",
    "dpr-ft+minilm",
)
POOL_BATCH_FILES = 100
START_HELP = "read only the first 512 tokens of each resume: about 4 times faster, less thorough"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cmatch", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    keywords = argparse.ArgumentParser(add_help=False)
    for name, text in (
        ("must", 'leave out resumes without this keyword; "Java or Kotlin" accepts either'),
        ("nice", "say which resumes lack this keyword"),
        ("exclude", "leave out resumes with this keyword"),
    ):
        keywords.add_argument(
            f"--{name}", action="append", default=[], metavar="KEYWORD", help=f"{text}; repeatable"
        )

    p = commands.add_parser("build-train", help="generate training pairs with Groq")
    p.add_argument("--corpus", type=Path, default=config.CORPUS_DIR)
    p.add_argument("--output", type=Path, default=config.TRAIN_FILE)
    p.add_argument("--limit", type=int, default=1000, help="number of resumes")
    p.add_argument("--model", default=config.GROQ_MODEL)
    p.set_defaults(run=_build_train)

    p = commands.add_parser("build-eval", help="generate validation and test sets with Groq")
    p.add_argument("--corpus", type=Path, default=config.CORPUS_DIR)
    p.add_argument("--train", type=Path, default=config.TRAIN_FILE, help="resumes to leave out")
    p.add_argument("--output-dir", type=Path, default=config.DATA_DIR)
    p.add_argument("--queries-per-label", type=int, default=10)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--model", default=config.GROQ_MODEL)
    p.set_defaults(run=_build_eval)

    p = commands.add_parser("train", help="fine-tune DPR")
    p.add_argument("--config", type=Path, required=True, help="for example configs/train_bs16.yaml")
    p.add_argument("--limit", type=int, help="use only the first N records, to check the setup")
    p.add_argument("--output-dir", help="override output_dir from the config")
    p.set_defaults(run=_train)

    p = commands.add_parser("evaluate", help="benchmark ranking methods")
    p.add_argument("--data", type=Path, default=config.TEST_FILE)
    p.add_argument("--model-dir", type=Path, default=config.FINETUNED_MODEL_DIR)
    p.add_argument(
        "--methods",
        nargs="+",
        choices=EVALUATION_METHODS,
        default=EVALUATION_METHODS[:7],
    )
    p.add_argument("--output", type=Path, help="also save the results as JSON")
    p.add_argument("--check", type=Path, help="fail if a method is worse than in this saved output")
    p.add_argument(
        "--large-pool", action="store_true", help="rank all resumes of the file for every job"
    )
    p.set_defaults(run=_evaluate)

    p = commands.add_parser(
        "rank", parents=[keywords], help="rank resume files against a job description"
    )
    p.add_argument("job_description", type=Path, help="text file with the job description")
    p.add_argument("resumes", type=Path, nargs="+", help="resume files or folders")
    p.add_argument("--method", choices=("hybrid", "dense", "bm25"), default="hybrid")
    p.add_argument("--model-dir", type=Path, default=config.FINETUNED_MODEL_DIR)
    p.add_argument("--start-only", action="store_true", help=START_HELP)
    p.set_defaults(run=_rank)

    p = commands.add_parser("pool", help="save thousands of resumes once and rank them often")
    actions = p.add_subparsers(dest="action", required=True)
    pool_options = argparse.ArgumentParser(add_help=False)
    pool_options.add_argument("--pools-file", type=Path, default=config.POOLS_FILE)
    pool_options.add_argument("--model-dir", type=Path, default=config.FINETUNED_MODEL_DIR)
    pool_options.add_argument("--start-only", action="store_true", help=START_HELP)

    p = actions.add_parser("create", parents=[pool_options], help="make an empty pool")
    p.add_argument("name")
    p.add_argument("--days", type=float, default=30, help="delete it after this time; 0 for never")
    p.set_defaults(run=_pool_create)
    p = actions.add_parser("list", parents=[pool_options], help="show all pools")
    p.set_defaults(run=_pool_list)
    p = actions.add_parser("add", parents=[pool_options], help="add resume files or folders")
    p.add_argument("pool", help="ID of the pool")
    p.add_argument("resumes", type=Path, nargs="+")
    p.set_defaults(run=_pool_add)
    p = actions.add_parser("rank", parents=[pool_options, keywords], help="rank a pool")
    p.add_argument("pool", help="ID of the pool")
    p.add_argument("job_description", type=Path)
    p.add_argument("--method", choices=("hybrid", "dense", "bm25"), default="hybrid")
    p.add_argument("--top", type=int, default=20)
    p.set_defaults(run=_pool_rank)
    p = actions.add_parser("delete", parents=[pool_options], help="delete a pool and its resumes")
    p.add_argument("pool", help="ID of the pool")
    p.set_defaults(run=_pool_delete)

    p = commands.add_parser("serve", help="start the web page and its API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8001)
    p.add_argument(
        "--allow-host",
        action="append",
        default=[],
        help="another name this server is reached by; there is no login, so keep it private",
    )
    p.add_argument("--pools-file", type=Path, default=config.POOLS_FILE)
    p.add_argument("--model-dir", type=Path, default=config.FINETUNED_MODEL_DIR)
    p.add_argument("--start-only", action="store_true", help=START_HELP)
    p.set_defaults(run=_serve)
    return parser


def _build_train(args) -> None:
    from .data.build_train import build_train_data
    from .data.job_descriptions import JobDescriptionGenerator, create_groq_client

    generator = JobDescriptionGenerator(create_groq_client(), args.model)
    records = build_train_data(args.corpus, args.output, generator, args.limit)
    print(f"{len(records)} training pairs in {args.output}")


def _build_eval(args) -> None:
    from .data.build_eval import add_descriptions, sample_queries
    from .data.corpus import iter_resumes
    from .data.io import read_json
    from .data.job_descriptions import JobDescriptionGenerator, create_groq_client

    outputs = [args.output_dir / "valid_data.json", args.output_dir / "test_data.json"]
    training = {record["resume"] for record in read_json(args.train)}
    splits = sample_queries(
        iter_resumes(args.corpus), args.queries_per_label, exclude=training, seed=args.seed
    )
    for queries, output in zip(splits, outputs, strict=True):
        _check_same_queries(queries, output)
    generator = JobDescriptionGenerator(create_groq_client(), args.model)
    for queries, output in zip(splits, outputs, strict=True):
        add_descriptions(queries, output, generator)
        print(f"{len(queries)} queries in {output}")


def _check_same_queries(queries: list[dict], output: Path) -> None:
    """Refuse to overwrite a dataset that was sampled differently."""
    from .data.io import read_json

    if not output.exists():
        return
    known = {query["pos"][0] for query in queries}
    if any(query["pos"][0] not in known for query in read_json(output)):
        raise FileExistsError(
            f"{output} holds a different dataset. Move it or choose another --output-dir."
        )


def _train(args) -> None:
    from .training.trainer import train

    settings = config.TrainConfig.from_yaml(args.config)
    if args.output_dir:
        settings.output_dir = args.output_dir
    print(f"Best validation accuracy: {train(settings, args.limit):.1%}")


def _evaluate(args) -> None:
    from .data.io import read_json
    from .evaluation.benchmark import evaluate, find_drops, format_table, one_large_pool

    queries = read_json(args.data)
    if args.large_pool:
        queries = one_large_pool(queries)
    scorers = _ScorerFactory(args.model_dir, queries)
    results = {}
    for method in args.methods:
        results[method] = evaluate(scorers.create(method), queries, description=method)
    print("\n" + format_table(results))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        payload = {name: result.as_dict() for name, result in results.items()}
        args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.check:
        drops = find_drops(results, json.loads(args.check.read_text(encoding="utf-8")))
        if drops:
            raise RuntimeError(f"Worse than {args.check}: {'; '.join(drops)}.")
        print(f"Not worse than {args.check}")


class _ScorerFactory:
    """Builds benchmark scorers, loading each model and embedding each resume at most once."""

    def __init__(self, model_dir: Path, queries: list[dict]) -> None:
        self.model_dir = model_dir
        self.queries = queries
        self._cache = {}

    def create(self, method: str):
        from .retrieval.hybrid import HybridScorer

        if method == "hybrid":
            return HybridScorer(self._get("dpr-ft"), self._get("bm25"))
        if method == "hybrid-plain":
            return HybridScorer(self._get("dpr-ft"), self._get("bm25-plain"))
        if method in ("hybrid-whole", "hybrid-app"):
            keywords = self._get("bm25" if method == "hybrid-whole" else "bm25-plain")
            return HybridScorer(self._get("dpr-ft-whole"), keywords, config.WHOLE_DENSE_WEIGHT)
        if method == "dpr-ft+minilm":
            return HybridScorer(self._get("dpr-ft"), self._get("minilm"))
        return self._get(method)

    def _get(self, name: str):
        if name not in self._cache:
            self._cache[name] = self._load(name)
        return self._cache[name]

    def _load(self, name: str):
        from .retrieval.bm25 import CachedBM25Scorer
        from .retrieval.words import plain_words

        if name == "bm25":
            return CachedBM25Scorer()
        if name == "bm25-plain":
            return CachedBM25Scorer(plain_words)
        from .models.biencoder import BiEncoder, default_device, load_tokenizers
        from .retrieval.dense import CachedDenseScorer, DenseScorer, MiniLMScorer

        if name == "minilm":
            return MiniLMScorer()
        model = BiEncoder.base() if name == "dpr-base" else BiEncoder.load(self.model_dir)
        dense = DenseScorer(
            model.to(default_device()), load_tokenizers(), whole=name == "dpr-ft-whole"
        )
        scorer = CachedDenseScorer(dense)
        scorer.prepare([text for query in self.queries for text in query["pos"] + query["neg"]])
        return scorer


def _resume_paths(paths: list[Path]) -> list[Path]:
    """The files, and the supported files directly inside the folders."""
    from .documents import SUPPORTED_EXTENSIONS

    found = []
    for path in paths:
        if path.is_dir():
            found += sorted(p for p in path.iterdir() if p.suffix.lower() in SUPPORTED_EXTENSIONS)
        else:
            found.append(path)
    return found


def _rank(args) -> None:
    from .documents import DocumentError, extract_text
    from .service import RankingService

    filters = _filters(args)
    resumes = []
    for path in _resume_paths(args.resumes):
        try:
            resumes.append((path.name, extract_text(path.name, path.read_bytes())))
        except DocumentError as error:
            print(f"Skipped {error}", file=sys.stderr)

    description = extract_text(args.job_description.name, args.job_description.read_bytes())
    _print_ranking(
        RankingService(args.model_dir, whole=not args.start_only).rank(
            description, resumes, args.method, filters
        )
    )


def _filters(args):
    from .retrieval.filters import Filters

    return Filters.parse(args.must, args.nice, args.exclude)


def _print_ranking(ranking) -> None:
    for notice in ranking.notices:
        print(f"Note: {notice}", file=sys.stderr)
    print(f"{'Rank':<6}{'Score':<8}{'Keyword':<10}{'Semantic':<10}Resume")
    for r in ranking.results:
        components = (r.keyword_score, r.semantic_score)
        keyword, semantic = ("-" if value is None else f"{value:.3f}" for value in components)
        lacking = f"  (missing {', '.join(r.check.lacking)})" if r.check and r.check.lacking else ""
        print(f"{r.rank:<6}{r.score:<8.3f}{keyword:<10}{semantic:<10}{r.name}{lacking}")
    if ranking.hidden:
        print(f"{ranking.hidden} more left out by your keywords")


@contextmanager
def _pool_service(args):
    from .service import RankingService

    service = RankingService(args.model_dir, pools_file=args.pools_file, whole=not args.start_only)
    try:
        yield service
    finally:
        service.close()


def _pool_create(args) -> None:
    with _pool_service(args) as service:
        print(service.store.create_pool(args.name, args.days or None))


def _pool_list(args) -> None:
    with _pool_service(args) as service:
        print(f"{'ID':<18}{'Resumes':<9}{'Waiting':<9}{'Failed':<8}Name")
        for pool in service.pools():
            print(f"{pool.id:<18}{pool.total:<9}{pool.waiting:<9}{pool.failed:<8}{pool.name}")


def _pool_add(args) -> None:
    from tqdm import tqdm

    from .documents import MAX_FILE_BYTES

    paths = _resume_paths(args.resumes)
    with _pool_service(args) as service:
        service.pool(args.pool)
        added = 0
        for start in range(0, len(paths), POOL_BATCH_FILES):
            files = []
            for path in paths[start : start + POOL_BATCH_FILES]:
                if path.stat().st_size > MAX_FILE_BYTES:
                    print(f"Skipped {path.name}: too large.", file=sys.stderr)
                else:
                    files.append((path.name, path.read_bytes()))
            added += service.add_files(args.pool, files)
        print(f"{added} new resumes, {len(paths) - added} skipped or already in the pool")
        service.start()
        with tqdm(total=service.pool(args.pool).waiting, unit="resume") as progress:
            while waiting := service.pool(args.pool).waiting:
                progress.update(progress.total - waiting - progress.n)
                time.sleep(0.5)
            progress.update(progress.total - progress.n)
        for resume in service.store.resumes(args.pool, limit=-1, failed=True):
            print(f"Cannot be ranked: {resume.name}: {resume.problem}", file=sys.stderr)


def _pool_rank(args) -> None:
    from .documents import extract_text

    description = extract_text(args.job_description.name, args.job_description.read_bytes())
    filters = _filters(args)
    with _pool_service(args) as service:
        ranking = service.rank_pool(
            args.pool, description, args.method, limit=args.top, filters=filters
        )
        _print_ranking(ranking)
        print(f"{ranking.total + ranking.hidden} resumes ranked")


def _pool_delete(args) -> None:
    with _pool_service(args) as service:
        service.delete_pool(args.pool)


def _serve(args) -> None:
    try:
        import uvicorn

        from .api import create_app
    except ImportError as error:
        raise RuntimeError('Install the web API: pip install -e ".[api]"') from error
    from .service import RankingService

    if not config.WEB_DIST_DIR.is_dir():
        print("The web page is not built yet: run `npm install && npm run build` in web/.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    service = RankingService(args.model_dir, pools_file=args.pools_file, whole=not args.start_only)
    app = create_app(service, ["localhost", "127.0.0.1", args.host, *args.allow_host])
    # One process: it holds the model and the loaded pools. Requests are logged by the app.
    uvicorn.run(app, host=args.host, port=args.port, access_log=False)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.run(args)
    except (LookupError, OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
