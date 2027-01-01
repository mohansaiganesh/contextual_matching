"""Measure how well a model finds the sentences of a job and a resume that belong together.

    python scripts/check_links.py

The page shows such links in an opened resume, in both directions. Every pair below says the same
in other words, and all of them are made up. This does not measure rankings, which compare whole
texts: `cmatch evaluate` does.
"""

from __future__ import annotations

import argparse

import numpy as np

from contextual_matching.config import CLEAR_MATCH_SIMILARITY, FINETUNED_MODEL_DIR
from contextual_matching.models.biencoder import BiEncoder, default_device, load_tokenizers
from contextual_matching.retrieval.dense import DenseScorer
from contextual_matching.retrieval.explain import closest, nearest

# For every job, its sentences and what a matching resume says. None has no partner.
JOBS = {
    "developer": [
        (
            "We are looking for a backend developer to design, build and maintain web services "
            "that support our internal reporting products.",
            None,
        ),
        (
            "You will work with a small team to turn business needs into reliable, well tested "
            "software.",
            None,
        ),
        (
            "Develop REST APIs in Python using Django or Flask.",
            "Built web endpoints with a Python framework for other teams to call.",
        ),
        (
            "Design relational database schemas and write efficient SQL queries.",
            "Modelled tables and tuned slow database lookups.",
        ),
        (
            "Write automated tests and take part in code reviews.",
            "Wrote pytest suites and gave feedback on colleagues' pull requests.",
        ),
        (
            "Deploy services to a cloud platform and monitor them in production.",
            "Released applications to Azure and watched dashboards and alerts after launch.",
        ),
        (
            "Work with front end developers to define clear interfaces.",
            "Agreed on data formats with the people building the user interface.",
        ),
        (
            "Bachelor's degree in computer science or a related field.",
            "BSc Informatics, State University, 2016.",
        ),
        ("Three or more years of experience in Python development.", None),
        (
            "Experience with PostgreSQL or MySQL, Git and Linux.",
            "Daily use of relational databases, version control and Ubuntu servers.",
        ),
        (
            "Experience with AWS, Docker and continuous integration.",
            "Packaged software in containers and ran build pipelines on Amazon.",
        ),
        (
            "Knowledge of data processing with Pandas.",
            "Cleaned and transformed large tables with dataframes.",
        ),
    ],
    "nurse": [
        ("We need a registered nurse for a busy surgical ward.", None),
        (
            "Assess patients and record vital signs.",
            "Checked blood pressure, pulse and temperature on every round.",
        ),
        (
            "Give medication and intravenous fluids safely.",
            "Administered drugs and drips to 20 people per shift.",
        ),
        (
            "Teach patients and families about care at home.",
            "Explained wound treatment to relatives before discharge.",
        ),
        (
            "Work with doctors and therapists on care plans.",
            "Joined daily rounds with physicians to agree on treatment.",
        ),
        ("Supervise nursing assistants.", "Led a group of six aides."),
        ("A valid state license is required.", "RN, Ohio Board of Nursing, active until 2027."),
        ("Basic life support certification is required.", "BLS and CPR certified."),
        (
            "Must be able to work nights and weekends.",
            "Rotating shifts, including Sundays and overnight.",
        ),
        ("Experience with electronic health records is preferred.", "Charting in Epic and Cerner."),
    ],
    "accountant": [
        ("We are hiring an accountant for a growing manufacturer.", None),
        (
            "Prepare monthly financial statements.",
            "Closed the books and produced the balance sheet and income statement.",
        ),
        (
            "Reconcile bank accounts and resolve differences.",
            "Matched ledger entries to bank records and cleared discrepancies.",
        ),
        (
            "Process supplier invoices and payments on time.",
            "Ran accounts payable for 300 vendors.",
        ),
        ("File sales tax returns.", "Submitted VAT and state tax filings each quarter."),
        ("Help with the yearly audit.", "Prepared schedules for external auditors."),
        (
            "Build budgets and compare them with results.",
            "Forecast spending and explained variances to managers.",
        ),
        ("A degree in accounting or finance is required.", "BBA, Accounting, 2014."),
        ("Strong Excel skills are needed.", "Pivot tables, lookups and spreadsheet macros."),
        ("A CPA is a plus.", "Certified Public Accountant since 2018."),
    ],
}


def count_right(embed_job, embed_resume) -> list[int]:
    """For every job, how many resume sentences lead to the right job sentence."""
    counts = []
    for pairs in JOBS.values():
        partners = [(at, said) for at, (_, said) in enumerate(pairs) if said]
        found = closest(
            embed_resume([said for _, said in partners]), embed_job([asked for asked, _ in pairs])
        )
        counts.append(sum(at == row for (at, _), row in zip(partners, found, strict=True)))
    return counts


def count_shown(embed_job, embed_resume) -> None:
    """Print what job sentences lead to in a resume for the same job, and in one for another."""
    right = wrong = missed = nothing = unrelated = others = 0
    for name, pairs in JOBS.items():
        asked = embed_job([asked for asked, said in pairs if said])
        for other, other_pairs in JOBS.items():
            resume = embed_resume([said for _, said in other_pairs if said])
            pairs_found = nearest(asked, resume)
            found = [
                row if similarity >= CLEAR_MATCH_SIMILARITY else None
                for row, similarity in pairs_found
            ]
            if other != name:
                unrelated += sum(row is not None for row in found)
                others += len(found)
                continue
            right += sum(row == at for at, row in enumerate(found))
            wrong += sum(row not in (at, None) for at, row in enumerate(found))
            nothing += found.count(None)
            missed += sum(
                row is None and best == at
                for at, (row, (best, _)) in enumerate(zip(found, pairs_found, strict=True))
            )
    print(f"\nFrom the job to the resume, fine-tuned, with the limit {CLEAR_MATCH_SIMILARITY}:")
    print(f"  same job:    {right} right, {wrong} wrong, {nothing} not shown ({missed} were right)")
    print(f"  another job: {unrelated} of {others} shown, all unrelated")


def dpr(model: BiEncoder):
    scorer = DenseScorer(model.to(default_device()), load_tokenizers())
    return scorer.embed_queries, lambda texts: np.concatenate(scorer.embed_documents(texts))


def minilm():
    from contextual_matching.retrieval.dense import MiniLMScorer

    model = MiniLMScorer().model
    return (lambda texts: model.encode(texts, normalize_embeddings=True),) * 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=FINETUNED_MODEL_DIR, help="fine-tuned model to measure")
    args = parser.parse_args()
    sizes = [sum(said is not None for _, said in pairs) for pairs in JOBS.values()]
    guess = sum(size / len(pairs) for size, pairs in zip(sizes, JOBS.values(), strict=True))
    print(f"{'':12}{''.join(f'{name:>12}' for name in JOBS)}{'all':>12}")
    print(f"{'pairs':12}{''.join(f'{size:12}' for size in sizes)}{sum(sizes):12}")
    print(f"{'guessing':12}{'':{12 * len(JOBS)}}{guess:12.1f}")
    models = {
        "DPR base": lambda: dpr(BiEncoder.base()),
        "fine-tuned": lambda: dpr(BiEncoder.load(args.model)),
        "MiniLM": minilm,
    }
    for name, load in models.items():
        try:
            embedders = load()
            counts = count_right(*embedders)
        except RuntimeError as error:
            print(f"{name:12}{error}")
            continue
        print(f"{name:12}{''.join(f'{count:12}' for count in counts)}{sum(counts):12}")
        if name == "fine-tuned":
            tuned = embedders
    count_shown(*tuned)


if __name__ == "__main__":
    main()
