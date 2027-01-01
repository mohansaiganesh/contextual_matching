import threading

import numpy as np
import pytest
from fastapi.testclient import TestClient

from contextual_matching import api, service
from contextual_matching.retrieval import explain
from contextual_matching.retrieval.bm25 import KeywordIndex
from contextual_matching.retrieval.explain import (
    can_be_found,
    can_match,
    closest,
    matched_words,
    nearest,
    passage_effects,
    shares,
    split_passages,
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
    assert int(np.argmax(effects)) == 7
    assert effects[7] == pytest.approx(0.02, rel=0.2)
    # No other one reaches the share from which the page marks a sentence.
    assert sum(share >= explain.WEAK_EFFECT for share in shares(effects)) == 1


def test_effects_are_shares_of_the_strongest():
    assert shares(np.array([0.0, 0.0])) == [0, 0]
    assert shares(np.zeros(0)) == []
    assert shares(np.array([0.5, 0.25, 0.0])) == [1, 0.5, 0]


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
    assert max(passages, key=lambda p: p.effect).text.strip() == PLANTED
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
    # Every line is also compared with the job description, on its own.
    versions = " ".join(made for made in embedder.embedded[1:] if made.count("here") > 1)
    assert "first" in versions and "Python" in versions
    assert "second" not in versions and "fourth" not in versions
    assert all("Python" in p.text for p in passages if p.effect >= explain.WEAK_EFFECT)


def test_without_the_model_nothing_is_marked(make_service, tmp_path):  # noqa: F811
    found = make_service(model=tmp_path / "nothing").explain(JOB, RESUME)
    passages = found.passages
    assert "".join(p.text for p in passages) == RESUME
    assert not any(p.effect or p.match for p in passages)
    assert [(p.text, p.compared, p.nearest) for p in found.job] == [(JOB, False, None)]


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
    assert "".join(p.text for p in found.job) == LONG_JOB
    assert "".join(p.text for p in found.passages) == RESUME
    best = next(p for p in found.passages if p.text.strip() == PLANTED)
    assert found.job[best.match].text.strip() == "Django and Python experience need."
    assert all((p.match is not None) == (p.effect > 0) for p in found.passages)


def test_a_job_with_other_line_breaks_is_not_mixed_up(make_service):  # noqa: F811
    ranker = make_service()
    for job in (LONG_JOB, LONG_JOB.replace("\n", " "), LONG_JOB.replace(". ", ".\r\n")):
        found = ranker.explain(job, RESUME)
        assert "".join(p.text for p in found.job) == job
        best = next(p for p in found.passages if p.text.strip() == PLANTED)
        assert "Django and Python" in found.job[best.match].text


def test_a_sentence_past_the_limit_of_the_model_is_not_linked(make_service):  # noqa: F811
    embedder = WordEmbedder()
    embedder.query_end = lambda text: text.index("Django")
    found = make_service(embedder=embedder).explain(LONG_JOB, RESUME)
    assert {found.job[p.match].text.strip() for p in found.passages if p.effect} == {
        "Plan the budget of a hotel."
    }
    assert [p.compared for p in found.job] == [False, True, False, False]


def test_job_sentences_do_not_lead_to_headings():
    resume = ["SAM EXAMPLE\n", "Skills:\n", "AWS, SQL\n", "SQL\n", "***\n", "I code.", "经验丰富\n"]
    assert can_be_found(resume) == [2, 3, 5, 6]
    assert can_be_found(["word "] * 1000) == list(range(explain.MAX_COMPARED))


def test_a_job_sentence_has_a_closest_one_and_its_similarity():
    job = np.array([[1.0, 0.0], [0.0, 1.0]])
    resume = np.array([[0.3, 0.5], [0.7, 0.1]])
    assert nearest(job, resume) == [(1, 0.7), (0, 0.5)]


def test_a_job_sentence_leads_to_the_closest_resume_sentence(make_service):  # noqa: F811
    found = make_service().explain(LONG_JOB, RESUME)
    heading, hotel, django, floors = found.job
    assert (heading.compared, heading.nearest, heading.similarity) == (False, None, None)
    assert found.passages[django.nearest].text.strip() == PLANTED
    limit = found.standard.match_limit
    assert django.similarity >= limit > max(hotel.similarity, floors.similarity)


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
        assert any(p["effect"] == 1 for p in answer.json()["passages"])
        assert [p["text"] for p in answer.json()["job"]] == [JOB]
        found = answer.json()["passages"][answer.json()["job"][0]["nearest"]]
        assert found["text"].strip() == PLANTED
        assert answer.json()["standard"] == {
            "match_limit": 0.62,
            "least_effect": 0.25,
            "strong_effect": 0.6,
            "most_marked": 6,
        }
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
        assert [p["text"] for p in ask(first).json()["job"]] == [JOB]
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
