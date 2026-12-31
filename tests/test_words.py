import re
from pathlib import Path

import numpy as np
import pytest

from contextual_matching.retrieval.bm25 import BM25Scorer, KeywordIndex
from contextual_matching.retrieval.words import PUNCTUATION, plain_words, spellings
from contextual_matching.service import RankingService


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("Python, (python) PYTHON.", ["python"] * 3),
        ("C++, C# and .NET", ["c++", "c#", "net"]),
        ("Node.js; CI/CD - 3.5", ["node.js", "ci/cd", "3.5"]),
        ("We use “Docker”\nwith\tGit!", ["use", "docker", "git"]),
        ("IT support: it works", ["it", "support", "works"]),
        ("and the -- & of", []),
        ("", []),
    ],
)
def test_words_of_the_app(text, words):
    assert plain_words(text) == words


def test_a_word_is_shown_as_it_is_first_written():
    assert spellings("the (AWS), aws and Git.") == {"aws": "AWS", "git": "Git"}


def test_the_rule_reaches_the_index_and_its_extensions():
    documents = ["Python, Django", "java", "Cisco routers.", "PYTHON and Flask", "sales"]
    whole = KeywordIndex(documents, plain_words)
    grown = KeywordIndex(documents[:2], plain_words).extended(documents[2:])
    for index in (whole, grown):
        assert (index.score("python") > 0).tolist() == [True, False, False, True, False]
    np.testing.assert_array_equal(whole.score("python cisco"), grown.score("python cisco"))
    assert BM25Scorer(plain_words).score("ROUTERS", documents).argmax() == 2
    # The original rule, which the benchmark keeps, finds neither.
    assert not KeywordIndex(documents).score("python").any()


def test_texts_without_a_useful_word_can_be_ranked(tmp_path):
    ranker = RankingService(tmp_path)
    empty = [("a.txt", "and"), ("b.txt", "the"), ("c.txt", "of")]
    full = [("a.txt", "Python"), ("b.txt", "Java"), ("c.txt", "and")]
    for job, resumes in (("and the", full), ("Python", empty), ("and", empty)):
        results = ranker.rank(job, resumes).results
        assert [(r.score, r.words) for r in results] == [(0, [])] * 3
    assert ranker.rank("PYTHON!", full).results[0].name == "a.txt"


def test_the_page_uses_the_same_punctuation():
    page = Path(__file__).parents[1] / "web" / "src" / "words.js"
    signs = re.search(r"START = /\^\[(.*)\]\+/", page.read_text(encoding="utf-8"))[1]
    assert set(signs.replace("\\", "")) == set(PUNCTUATION)
