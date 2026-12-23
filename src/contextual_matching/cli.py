"""Command line entry point: ``cmatch <command>``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config

EVALUATION_METHODS = ("bm25", "dpr-base", "dpr-ft", "hybrid", "minilm", "dpr-ft+minilm")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cmatch", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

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
        default=["bm25", "dpr-base", "dpr-ft", "hybrid"],
    )
    p.add_argument("--output", type=Path, help="also save the results as JSON")
    p.set_defaults(run=_evaluate)

    p = commands.add_parser("rank", help="rank resume files against a job description")
    p.add_argument("job_description", type=Path, help="text file with the job description")
    p.add_argument("resumes", type=Path, nargs="+", help="resume files or folders")
    p.add_argument("--method", choices=("hybrid", "dense", "bm25"), default="hybrid")
    p.add_argument("--model-dir", type=Path, default=config.FINETUNED_MODEL_DIR)
    p.set_defaults(run=_rank)

    p = commands.add_parser("serve", help="start the web demo")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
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
    from .evaluation.benchmark import evaluate, format_table

    queries = read_json(args.data)
    scorers = _ScorerFactory(args.model_dir)
    results = {}
    for method in args.methods:
        results[method] = evaluate(scorers.create(method), queries, description=method)
    print("\n" + format_table(results))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        payload = {name: result.as_dict() for name, result in results.items()}
        args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


class _ScorerFactory:
    """Builds benchmark scorers, loading each model at most once."""

    def __init__(self, model_dir: Path) -> None:
        self.model_dir = model_dir
        self._cache = {}

    def create(self, method: str):
        from .retrieval.hybrid import HybridScorer

        if method == "hybrid":
            return HybridScorer(self._get("dpr-ft"), self._get("bm25"))
        if method == "dpr-ft+minilm":
            return HybridScorer(self._get("dpr-ft"), self._get("minilm"))
        return self._get(method)

    def _get(self, name: str):
        if name not in self._cache:
            self._cache[name] = self._load(name)
        return self._cache[name]

    def _load(self, name: str):
        from .retrieval.bm25 import BM25Scorer

        if name == "bm25":
            return BM25Scorer()
        from .models.biencoder import BiEncoder, default_device, load_tokenizers
        from .retrieval.dense import DenseScorer, MiniLMScorer

        if name == "minilm":
            return MiniLMScorer()
        model = BiEncoder.base() if name == "dpr-base" else BiEncoder.load(self.model_dir)
        return DenseScorer(model.to(default_device()), load_tokenizers())


def _rank(args) -> None:
    from .documents import SUPPORTED_EXTENSIONS, DocumentError, extract_text
    from .service import RankingService

    paths = []
    for path in args.resumes:
        if path.is_dir():
            paths += sorted(p for p in path.iterdir() if p.suffix.lower() in SUPPORTED_EXTENSIONS)
        else:
            paths.append(path)
    resumes = []
    for path in paths:
        try:
            resumes.append((path.name, extract_text(path.name, path.read_bytes())))
        except DocumentError as error:
            print(f"Skipped {error}", file=sys.stderr)

    description = extract_text(args.job_description.name, args.job_description.read_bytes())
    ranking = RankingService(args.model_dir).rank(description, resumes, args.method)
    for notice in ranking.notices:
        print(f"Note: {notice}", file=sys.stderr)
    print(f"{'Rank':<6}{'Score':<8}{'Keyword':<10}{'Semantic':<10}Resume")
    for r in ranking.results:
        components = (r.keyword_score, r.semantic_score)
        keyword, semantic = ("-" if value is None else f"{value:.3f}" for value in components)
        print(f"{r.rank:<6}{r.score:<8.3f}{keyword:<10}{semantic:<10}{r.name}")


def _serve(args) -> None:
    try:
        import uvicorn

        from .api import create_app
    except ImportError as error:
        raise RuntimeError('Install the web API: pip install -e ".[api]"') from error
    if not config.WEB_DIST_DIR.is_dir():
        print("The web page is not built yet: run `npm install && npm run build` in web/.")
    uvicorn.run(create_app(), host=args.host, port=args.port)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.run(args)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
