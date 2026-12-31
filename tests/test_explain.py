import threading

import numpy as np
import pytest
from fastapi.testclient import TestClient

from contextual_matching import api, service
from contextual_matching.retrieval import explain
from contextual_matching.retrieval.bm25 import KeywordIndex
from contextual_matching.retrieval.explain import (
    can_match,
    closest,
    matched_words,
    passage_effects,
    split_passages,
    strengths,
)
from contextual_matching.retrieval.words import spellings
from contextual_matching.worker import BusyError, ModelWorker
from helpers import PartEmbedder, WordEmbedder
from test_pools import FILES, add, fill, make_service, model_dir, wait_until  # noqa: F401
from test_retrieval import make_documents
from test_service_and_api import JOB, RESUMES, make_docx

RESUME = """Sam Example
Gardener who grows roses. Plants trees in spring.

We need Python and Django experience
Sells flowers at the market!  Drives a van.
"""
PLANTED = "We need Python and Django experience"
LONG_JOB = """Python duties:
Plan the budget of a hotel. Django and Python experience need.

Sweep floors.
"""

# Keywords


def test_what_the_words_add_sums_to_the_score():
    documents = make_documents(40)
    query = " ".join([documents[3], documents[7], documents[3], "unknown"])
    whole = KeywordIndex(documents)
    for index in (whole, KeywordIndex(documents[:25]).extended(documents[25:])):
        scores = index.score(query)
        order = list(range(len(documents)))[::-1]
        for position, words in zip(order, index.contributions(query, order), strict=True):
            assert sum(words.values()) == pytest.approx(scores[position])
            assert set(words) == set(query.split(" ")) & set(documents[position].split(" "))


def test_words_have_shares_and_are_shown_as_in_the_job():
    spelled = spellings("Django, and the API (rare)")
    words = matched_words({"api": 1.0, "django": 3.0, "rare": -2.0}, spelled)
    assert [(w.word, w.share) for w in words] == [("Django", 0.75), ("API", 0.25), ("rare", 0)]


def test_rankings_name_the_words(make_service):  # noqa: F811
    ranker = make_service()
    direct = {r.name: r.words for r in ranker.rank(JOB, RESUMES).results}
    pooled = {r.name: r.words for r in ranker.rank_pool(fill(ranker), JOB).results}
    assert {w.word for w in direct["python.txt"]} == {"Python", "Django"}
    assert direct == pooled
    assert ranker.rank(JOB, RESUMES, "dense").results[0].words == []


# Meaning


@pytest.mark.parametrize(
    "text", [RESUME, "", "\n\n", "one", " a\r\n\r\nb. C\t\n", "Uses C. 3 years\n- x.  Y", "é😀. Ü"]
)
def test_passages_are_the_whole_text(text):
    pieces = split_passages(text)
    assert "".join(pieces) == text
    assert all(pieces)


def test_a_long_line_that_goes_on_in_the_next_one_stays_whole():
    text = (
        "Built reporting tools and dashboards for retail and\ntelecom companies. Led a team\n\n"
        "skills\npython\ndjango"
    )
    assert [" ".join(piece.split()) for piece in split_passages(text)] == [
        "Built reporting tools and dashboards for retail and telecom companies.",
        "Led a team",
        "skills",
        "python",
        "django",
    ]


def test_a_planted_sentence_is_found_and_noise_is_not():
    rng = np.random.default_rng(5)
    pieces = [f"sentence{n}" for n in range(30)]

    def compare(texts):
        return np.array([0.5 + 0.02 * ("sentence7" in t.split()) for t in texts]) + rng.normal(
            0, 0.001, len(texts)
        )

    effects = passage_effects(pieces, compare)
    marked = strengths(effects)
    assert int(np.argmax(effects)) == 7
    assert effects[7] == pytest.approx(0.02, rel=0.2)
    assert (marked[7], sum(marked)) == (2, 2)


def test_at_most_six_passages_are_marked_and_none_without_an_effect():
    assert strengths(np.array([0.0, 0.0])) == [0, 0]
    assert strengths(np.zeros(0)) == []
    assert strengths(np.array([1.0, 0.7, 0.4, 0.1])) == [2, 2, 1, 0]
    assert sum(mark > 0 for mark in strengths(np.ones(20))) == explain.MAX_MARKED


def test_a_slow_computer_compares_fewer_versions(monkeypatch):
    monkeypatch.setattr(explain, "SLOW_BATCH_SECONDS", 0)
    sizes = []

    def compare(texts):
        sizes.append(len(texts))
        return np.ones(len(texts))

    passage_effects(["a", "b"], compare, seconds=0)
    assert sum(sizes) == explain.MIN_SAMPLES


def test_the_service_marks_the_matching_line_once(make_service):  # noqa: F811
    embedder = WordEmbedder()
    ranker = make_service(embedder=embedder)
    passages = ranker.explain(JOB, RESUME).passages
    assert "".join(p.text for p in passages) == RESUME
    assert max(passages, key=lambda p: p.strength).text.strip() == PLANTED
    compared = len(embedder.embedded)
    assert ranker.explain(JOB, RESUME).passages == passages
    assert len(embedder.embedded) == compared
    # Nothing of the text is kept.
    assert "Sam" not in repr(ranker._explained)


def test_only_the_first_and_the_best_part_are_examined(make_service):  # noqa: F811
    size = PartEmbedder.SIZE
    parts = [
        f"{word} line here.\n" * 20 for word in ("first", "second", "Python Django need", "fourth")
    ]
    text = "".join(part[: size - 1] + "\n" for part in parts)
    embedder = PartEmbedder()
    ranker = make_service(embedder=embedder)
    passages = ranker.explain("Python Django need", text).passages
    assert "".join(p.text for p in passages) == text
    assert embedder.embedded[0] == text
    versions = " ".join(embedder.embedded[1:])
    assert "first" in versions and "Python" in versions
    assert "second" not in versions and "fourth" not in versions
    assert all("Python" in p.text for p in passages if p.strength)


def test_without_the_model_nothing_is_marked(make_service, tmp_path):  # noqa: F811
    passages = make_service(model=tmp_path / "nothing").explain(JOB, RESUME).passages
    assert "".join(p.text for p in passages) == RESUME
    assert not any(p.strength or p.match for p in passages)


def test_headings_and_what_the_model_does_not_read_cannot_match():
    job = ["About you:\n", "Python.\n", "***\n", "Django. ", "SQL."]
    end = len("".join(job[:3])) + 1
    assert can_match(job, 1000) == [1, 3, 4]
    assert can_match(job, end) == [1, 3]
    assert can_match([], 0) == []


def test_the_closest_sentence_is_the_most_similar_one():
    job = np.array([[1.0, 0.0], [0.0, 1.0]])
    assert closest(np.array([[0.2, 0.9], [0.8, 0.1]]), job) == [1, 0]


def test_a_marked_sentence_leads_to_its_job_sentence(make_service):  # noqa: F811
    ranker = make_service()
    found = ranker.explain(LONG_JOB, RESUME)
    assert "".join(found.job) == LONG_JOB
    assert "".join(p.text for p in found.passages) == RESUME
    best = next(p for p in found.passages if p.text.strip() == PLANTED)
    assert found.job[best.match].strip() == "Django and Python experience need."
    assert all((p.match is not None) == (p.strength > 0) for p in found.passages)


def test_a_job_with_other_line_breaks_is_not_mixed_up(make_service):  # noqa: F811
    ranker = make_service()
    for job in (LONG_JOB, LONG_JOB.replace("\n", " "), LONG_JOB.replace(". ", ".\r\n")):
        found = ranker.explain(job, RESUME)
        assert "".join(found.job) == job
        best = next(p for p in found.passages if p.text.strip() == PLANTED)
        assert "Django and Python" in found.job[best.match]


def test_a_sentence_past_the_limit_of_the_model_is_not_linked(make_service):  # noqa: F811
    embedder = WordEmbedder()
    embedder.query_end = lambda text: text.index("Django")
    found = make_service(embedder=embedder).explain(LONG_JOB, RESUME)
    assert {found.job[p.match].strip() for p in found.passages if p.strength} == {
        "Plan the budget of a hotel."
    }


def test_rankings_go_before_explanations():
    started, go = threading.Event(), threading.Event()

    def first(_):
        started.set()
        go.wait(10)

    worker = ModelWorker(lambda: WordEmbedder())
    calls = [
        lambda: worker.in_background(first),
        lambda: worker.in_background(lambda _: None),
        lambda: worker.embed_query("job"),
    ]
    threads = [threading.Thread(target=call) for call in calls]
    threads[0].start()
    assert started.wait(10)
    threads[1].start()
    wait_until(lambda: worker._background)
    threads[2].start()
    wait_until(lambda: worker.waiting)
    jobs = []
    take = worker._next
    worker._next = lambda: jobs.append(take()) or jobs[-1]
    go.set()
    for thread in threads:
        thread.join(10)
    worker.close()
    assert [job[0].query for job in jobs[:2]] == ["job", None]


# The API


def test_api_explains_an_uploaded_resume(make_service):  # noqa: F811
    with TestClient(api.create_app(make_service())) as client:

        def ask(name, content, job=JOB):
            return client.post(
                "/api/explain", data={"job_description": job}, files={"file": (name, content)}
            )

        answer = ask("a.txt", RESUME.encode())
        assert "".join(p["text"] for p in answer.json()["passages"]) == RESUME
        assert any(p["strength"] == 2 for p in answer.json()["passages"])
        assert "".join(answer.json()["job"]) == JOB
        assert {p["match"] for p in answer.json()["passages"]} == {0, None}
        text = "".join(p["text"] for p in ask("a.docx", make_docx()).json()["passages"])
        assert text == "Python developer\nDjango in a table"
        assert ask("a.txt", b"x", job=" ").status_code == 422
        assert ask("a.txt", b"x", job="x" * 20_001).status_code == 413
        assert ask("a.png", b"x").status_code == 422


def test_api_explains_a_resume_of_a_pool(make_service, caplog):  # noqa: F811
    caplog.set_level("INFO")
    ranker = make_service()
    with TestClient(api.create_app(ranker)) as client:
        first, second = (
            client.post("/api/pools", json={"name": name}).json()["id"] for name in "ab"
        )
        add(client, first, [*FILES, ("sam.txt", RESUME.encode())])
        wait_until(lambda: client.get(f"/api/pools/{first}").json()["ready"] == 4)
        body = {"job_description": JOB}
        results = client.post(f"/api/pools/{first}/rank", json=body).json()["results"]
        best = next(r for r in results if r["name"] == "sam.txt")
        assert {"Python", "Django"} <= {word["word"] for word in best["words"]}

        def ask(pool, job=JOB):
            url = f"/api/pools/{pool}/resumes/{best['id']}/explain"
            return client.post(url, json={"job_description": job})

        assert "".join(p["text"] for p in ask(first).json()["passages"]) == RESUME
        assert "".join(ask(first).json()["job"]) == JOB
        assert ask(second).status_code == 404
        assert ask("missing").status_code == 404
        assert ask(first, "x" * 20_001).status_code == 413
        for _ in range(service.MAX_EXPLAINING):
            ranker._explaining.acquire()
        # A resume that was explained before is still answered.
        assert ask(first).status_code == 200
        busy = ask(first, "another job")
        assert (busy.status_code, busy.headers["retry-after"]) == (503, "2")
        with pytest.raises(BusyError):
            ranker.explain("another job", RESUME)
    ours = [r.getMessage() for r in caplog.records if r.name.startswith("contextual_matching")]
    assert any("/explain" in message for message in ours)
    assert not any(word in m for m in ours for word in ("sam.txt", "Django", "Gardener"))
