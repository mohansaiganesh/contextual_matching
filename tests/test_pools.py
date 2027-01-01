import sqlite3
import threading
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from contextual_matching import api, cli, reader, service
from contextual_matching.config import CONTEXT_SUBDIR, QUESTION_SUBDIR
from contextual_matching.documents import DocumentError
from contextual_matching.reader import DocumentReader
from contextual_matching.retrieval.base import combine_parts
from contextual_matching.retrieval.filters import Filters
from contextual_matching.service import RankingService
from contextual_matching.store import PoolNotFoundError, PoolStore
from contextual_matching.worker import BusyError, ModelWorker
from helpers import WordEmbedder, hang
from test_service_and_api import JOB, RESUMES, make_docx, make_pdf

FILES = [(name, text.encode()) for name, text in RESUMES]


@pytest.fixture
def model_dir(tmp_path):
    for name in (QUESTION_SUBDIR, CONTEXT_SUBDIR):
        (tmp_path / "model" / name).mkdir(parents=True)
        (tmp_path / "model" / name / "config.json").write_text("{}")
    return tmp_path / "model"


@pytest.fixture
def make_service(tmp_path, model_dir):
    made = []

    def make(model=model_dir, embedder=None):
        embedder = embedder or WordEmbedder()
        made.append(
            RankingService(model, lambda _: embedder, pools_file=tmp_path / "db" / "pools.db")
        )
        return made[-1]

    yield make
    for item in made:
        item.close()


def wait_until(condition, seconds=20):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "Took too long"
        time.sleep(0.02)


def fill(ranker, files=FILES, name="Pool"):
    """Add files to a new pool and process them in this thread."""
    pool_id = ranker.store.create_pool(name, days=30)
    ranker.add_files(pool_id, files)
    process(ranker)
    return pool_id


def process(ranker):
    while ranker._ingestor.read_next() or ranker._ingestor.embed_next():
        pass


# Ranking


@pytest.mark.parametrize("method", ["hybrid", "dense", "bm25"])
def test_a_pool_ranks_like_the_same_files_without_a_pool(make_service, method):
    ranker = make_service()
    pool_id = fill(ranker)
    ranking = ranker.rank_pool(pool_id, JOB, method)
    assert ranking.results[0].name == "python.txt"
    assert ranking.results[0].score == 1
    assert ranking.total == 3
    if method != "dense":
        direct = ranker.rank(JOB, RESUMES, method)
        keywords = {r.name: r.keyword_score for r in direct.results}
        assert {r.name: r.keyword_score for r in ranking.results} == pytest.approx(keywords)


def test_pages_and_orders_cover_the_whole_pool(make_service):
    ranker = make_service()
    words = [("python " * n + "work " * (12 - n)).encode() for n in range(1, 11)]
    pool_id = fill(ranker, [("resume.txt", content) for content in words])
    whole = ranker.rank_pool(pool_id, "python", limit=100).results
    pages = [
        r for n in (0, 4, 8) for r in ranker.rank_pool(pool_id, "python", limit=4, offset=n).results
    ]
    assert pages == whole
    assert [r.rank for r in whole] == list(range(1, 11))
    # Equal file names stay apart.
    assert len({r.id for r in whole}) == 10
    by_keyword = ranker.rank_pool(pool_id, "python", order="keyword_score", limit=100).results
    values = [r.keyword_score for r in by_keyword]
    assert values == sorted(values, reverse=True)


@pytest.mark.parametrize("order", service.ORDERS)
def test_filters_split_a_pool_and_keep_its_scores(make_service, order):
    ranker = make_service()
    texts = ["python " * n + "work " * (12 - n) + "docker " * (n % 2) for n in range(1, 11)]
    pool_id = fill(ranker, [(f"{n}.txt", text.encode()) for n, text in enumerate(texts)])
    everyone = ranker.rank_pool(pool_id, "python", order=order, limit=100).results
    filters = Filters.parse(must=["Docker"])

    def page(offset, hidden):
        return ranker.rank_pool(pool_id, "python", "hybrid", order, 2, offset, filters, hidden)

    shown, hidden = (
        [r for offset in (0, 2, 4) for r in page(offset, side).results] for side in (False, True)
    )
    assert (page(0, False).total, page(0, False).hidden) == (5, 5)
    assert [r.rank for r in shown] == [r.rank for r in hidden] == [1, 2, 3, 4, 5]
    assert all(r.check.matches for r in shown)
    assert all(r.check.missing == ["Docker"] for r in hidden)
    # The same scores, and each list in the order of the whole ranking.
    for part in (shown, hidden):
        ids = {r.id for r in part}
        expected = [(r.id, r.score) for r in everyone if r.id in ids]
        assert [(r.id, r.score) for r in part] == expected
    assert {r.id for r in shown + hidden} == {r.id for r in everyone}


def test_filters_know_new_and_deleted_resumes(make_service):
    ranker = make_service()
    pool_id = fill(ranker)
    filters = Filters.parse(must=["Python"])
    assert ranker.rank_pool(pool_id, JOB, filters=filters).total == 1
    ranker.add_files(pool_id, [("new.txt", b"Python, Java"), ("other.txt", b"Java")])
    process(ranker)
    ranking = ranker.rank_pool(pool_id, JOB, filters=filters)
    assert ({r.name for r in ranking.results}, ranking.hidden) == ({"python.txt", "new.txt"}, 3)
    ranker.delete_resume(pool_id, next(r.id for r in ranking.results if r.name == "python.txt"))
    ranking = ranker.rank_pool(pool_id, JOB, filters=filters)
    assert ([r.name for r in ranking.results], ranking.hidden) == (["new.txt"], 3)
    nobody = ranker.rank_pool(pool_id, JOB, filters=Filters.parse(must=["welding"]))
    assert (nobody.results, nobody.total, nobody.hidden) == ([], 0, 4)


def test_new_and_deleted_resumes_change_the_next_ranking(make_service):
    ranker = make_service()
    pool_id = fill(ranker)
    assert ranker.rank_pool(pool_id, JOB).total == 3
    ranker.add_files(pool_id, [("best.txt", JOB.encode())])
    process(ranker)
    ranking = ranker.rank_pool(pool_id, JOB)
    assert (ranking.total, ranking.results[0].name) == (4, "best.txt")
    ranker.delete_resume(pool_id, ranking.results[0].id)
    ranking = ranker.rank_pool(pool_id, JOB)
    assert (ranking.total, ranking.results[0].name) == (3, "python.txt")


def test_a_pool_without_the_model_is_ranked_by_keywords_and_embedded_later(make_service, tmp_path):
    without = make_service(model=tmp_path / "nothing")
    pool_id = fill(without)
    ranking = without.rank_pool(pool_id, JOB)
    assert (ranking.method, ranking.total) == ("bm25", 3)
    embedder = WordEmbedder()
    ranker = make_service(embedder=embedder)
    assert ranker.pool(pool_id).waiting == 3
    process(ranker)
    assert ranker.rank_pool(pool_id, JOB).method == "hybrid"
    assert len(embedder.embedded) == 3


def test_a_weak_best_match_is_flagged(make_service):
    ranker = make_service()
    pool_id = fill(ranker)
    welder = "deep sea welder " * 20
    assert service.WEAK_MATCH in ranker.rank_pool(pool_id, welder).notices
    assert ranker.rank_pool(pool_id, f"{RESUMES[1][1]} " * 20).notices == []
    # A short text is too little to tell.
    assert ranker.rank_pool(pool_id, "deep sea welder").notices == []


def test_a_resume_in_parts_scores_the_mean_of_its_first_and_best_part():
    similarities = np.array([0.2, 0.6, 0.4, 0.5])
    np.testing.assert_allclose(combine_parts(similarities, np.array([0, 3])), [0.4, 0.5])


# Adding resumes


def test_every_file_is_read_once_and_problems_are_kept(make_service):
    embedder = WordEmbedder()
    ranker = make_service(embedder=embedder)
    files = [*FILES, ("a.docx", make_docx()), ("b.pdf", make_pdf("Rust")), ("c.pdf", b"broken")]
    pool_id = fill(ranker, files)
    pool = ranker.pool(pool_id)
    assert (pool.total, pool.ready, pool.failed, pool.waiting) == (6, 5, 1, 0)
    failed = ranker.store.resumes(pool_id, limit=10, failed=True)
    assert [(r.name, r.problem) for r in failed] == [("c.pdf", "the file could not be read.")]
    # The same files again, under another name.
    assert ranker.add_files(pool_id, [("copy.txt", FILES[0][1])]) == 0
    process(ranker)
    assert len(embedder.embedded) == 5


def test_work_continues_after_a_restart(make_service):
    first = make_service()
    pool_id = first.store.create_pool("Pool", days=None)
    first.add_files(pool_id, FILES)
    first._ingestor.read_next()  # read but not embedded
    first.add_files(pool_id, [("late.txt", b"Python and more")])  # not even read
    first.close()

    second = make_service()
    second.start()
    wait_until(lambda: second.pool(pool_id).ready == 4)
    # The pool in memory is replaced a moment after the last resume is saved.
    wait_until(lambda: len(second._indexes.get(pool_id, second.model_id())) == 4)
    assert second.rank_pool(pool_id, JOB).total == 4


def test_saved_pools_are_loaded_at_the_start(make_service):
    pool_id = fill(make_service())
    ranker = make_service()
    ranker.start()
    wait_until(lambda: ranker._indexes._entries and ranker.ready)
    wait_until(lambda: next(iter(ranker._indexes._entries.values())).index)
    assert next(iter(ranker._indexes._entries))[0] == pool_id


def test_a_slow_computer_gets_smaller_batches(make_service):
    ingestor = make_service()._ingestor
    sizes = []
    for seconds in (0.1, 2, 2, 2, 2, 0.3, 0.1, 0.1, 0.1, 0.1):
        ingestor._fit_batch(seconds)
        sizes.append(ingestor._batch)
    assert sizes == [8, 4, 2, 1, 1, 1, 2, 4, 8, 8]


def test_a_failing_model_loses_no_resumes(make_service, monkeypatch):
    monkeypatch.setattr("contextual_matching.ingest.RETRY_SECONDS", 0.05)
    embedder = WordEmbedder()
    works, embed = threading.Event(), embedder.embed_documents

    def unreliable(texts):
        if not works.is_set():
            raise RuntimeError("out of memory")
        return embed(texts)

    embedder.embed_documents = unreliable
    ranker = make_service(embedder=embedder)
    pool_id = ranker.store.create_pool("Pool", days=1)
    ranker.start()
    ranker.add_files(pool_id, FILES)
    wait_until(lambda: ranker.store.text(pool_id, 1))
    assert ranker.pool(pool_id).ready == 0
    works.set()
    wait_until(lambda: ranker.pool(pool_id).ready == 3)


def test_a_stuck_file_is_stopped_and_the_reader_goes_on(monkeypatch):
    slow = DocumentReader(processes=1, seconds=0.5)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(reader, "read_text", hang)
            with pytest.raises(DocumentError, match="too long"):
                slow.read("stuck.pdf", b"")
        slow._seconds = 20
        assert slow.read("good.pdf", make_pdf("Python")) == "Python"
    finally:
        slow.close()


# The database


def test_deleting_and_expiring_leave_nothing_behind(tmp_path):
    path = tmp_path / "pools.db"
    store = PoolStore(path)
    secret = b"Very private resume of Jordan Example"
    for days in (None, 1e-9):
        pool_id = store.create_pool("Private", days)
        store.add_files(pool_id, [("jordan.txt", secret)])
        store.save_texts([(store.unread(1)[0][0], secret.decode(), None)])
        time.sleep(0.01)
        if days is None:
            store.delete_pool(pool_id)
        else:
            with pytest.raises(PoolNotFoundError):  # already hidden before it is cleaned up
                store.pool(pool_id, None)
            assert store.delete_expired() == 1
        for file in tmp_path.iterdir():
            assert b"Jordan" not in file.read_bytes()
    store.close()


def test_a_pool_id_never_looks_like_an_option(tmp_path, monkeypatch):
    ids = iter(["-first", "-second", "third"])
    monkeypatch.setattr("contextual_matching.store.secrets.token_urlsafe", lambda _: next(ids))
    store = PoolStore(tmp_path / "pools.db")
    assert store.create_pool("Pool", 1) == "third"
    store.close()


def test_a_database_of_another_version_is_refused(tmp_path):
    path = tmp_path / "pools.db"
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version = 99")
    db.close()
    with pytest.raises(RuntimeError, match="another version"):
        PoolStore(path)


# The model worker


class SlowModel(WordEmbedder):
    def __init__(self):
        super().__init__()
        self.release = threading.Event()
        self.started = threading.Event()
        self.log = []

    def embed_queries(self, texts):
        self.log.append(("queries", len(texts)))
        return super().embed_queries(texts)

    def embed_documents(self, texts):
        self.log.append(("documents", len(texts)))
        self.started.set()
        self.release.wait(10)
        return super().embed_documents(texts)


def run(function, *args):
    thread = threading.Thread(target=function, args=args)
    thread.start()
    return thread


def test_rankings_go_before_resumes_and_share_a_batch():
    model = SlowModel()
    worker = ModelWorker(lambda: model)
    threads = [run(worker.embed_documents, ["one"])]
    model.started.wait(10)
    threads.append(run(worker.embed_documents, ["two"]))
    wait_until(lambda: worker._background)
    threads += [run(worker.embed_query, f"job {n}") for n in range(3)]
    wait_until(lambda: worker.waiting == 3)
    model.release.set()
    for thread in threads:
        thread.join(10)
    worker.close()
    assert model.log == [("documents", 1), ("queries", 3), ("documents", 1)]


def test_resumes_get_a_turn_while_rankings_keep_coming():
    model = SlowModel()
    worker = ModelWorker(lambda: model)
    threads = [run(worker.embed_documents, ["one"])]
    model.started.wait(10)
    threads.append(run(worker.embed_documents, ["two"]))
    # Quick rankings are not joined into one batch.
    threads += [run(worker.score, f"job {n}", ["resume"]) for n in range(12)]
    wait_until(lambda: worker._background and worker.waiting == 12)
    left = []
    embed = model.embed_documents
    model.embed_documents = lambda texts: left.append(worker.waiting) or embed(texts)
    model.release.set()
    for thread in threads:
        thread.join(10)
    worker.close()
    assert left == [8]


def test_a_full_queue_is_refused_and_an_error_does_not_stop_the_worker():
    model = SlowModel()
    worker = ModelWorker(lambda: model, max_waiting=1)
    blocker = run(worker.embed_documents, ["one"])
    model.started.wait(10)
    waiting = run(worker.embed_query, "first")
    wait_until(lambda: worker.waiting == 1)
    with pytest.raises(BusyError):
        worker.embed_query("second")
    model.release.set()
    blocker.join(10)
    waiting.join(10)
    with pytest.raises(TypeError):
        worker.score("job", None)
    assert worker.embed_query("still works").shape == (256,)
    worker.close()


# The API


@pytest.fixture
def client(make_service):
    with TestClient(api.create_app(make_service())) as client:
        yield client


def add(client, pool_id, files):
    return client.post(
        f"/api/pools/{pool_id}/resumes", files=[("files", (name, data)) for name, data in files]
    )


def test_api_pool_from_start_to_end(client):
    pool = client.post("/api/pools", json={"name": " Backend  jobs "}).json()
    url = f"/api/pools/{pool['id']}"
    assert (pool["name"], pool["total"]) == ("Backend jobs", 0)
    assert client.post(f"{url}/rank", json={"job_description": JOB}).status_code == 422

    body = add(client, pool["id"], [*FILES, ("again.txt", FILES[0][1]), ("photo.png", b"x")]).json()
    assert (body["added"], body["duplicates"], len(body["skipped"])) == (3, 1, 1)
    wait_until(lambda: client.get(url).json()["ready"] == 3)
    assert [p["id"] for p in client.get("/api/pools").json()] == [pool["id"]]
    assert len(client.get(f"{url}/resumes", params={"limit": 2}).json()) == 2

    ranking = client.post(f"{url}/rank", json={"job_description": JOB, "limit": 1}).json()
    best = ranking["results"][0]
    assert (ranking["total"], best["name"], best["score"]) == (3, "python.txt", 1)
    filters = {"must": ["Engineers"], "nice": ["js"]}
    wanted = {"job_description": JOB, "filters": filters}
    filtered = client.post(f"{url}/rank", json=wanted).json()
    assert (filtered["total"], filtered["hidden"]) == (2, 1)
    assert filtered["results"][0]["check"] == {"missing": [], "lacking": ["js"], "excluded": []}
    assert filtered["also"] == {"js": ["JavaScript"]}
    (left_out,) = client.post(f"{url}/rank", json={**wanted, "hidden": True}).json()["results"]
    assert left_out["name"] == "manager.txt"
    vague = {"job_description": JOB, "filters": {"must": ["the"]}}
    assert client.post(f"{url}/rank", json=vague).status_code == 422
    assert client.get(f"{url}/resumes/{best['id']}/text").json() == {"text": RESUMES[1][1]}
    file = client.get(f"{url}/resumes/{best['id']}/file")
    assert file.content == FILES[1][1]
    # A resume must not be able to run as a web page.
    assert file.headers["content-type"] == "application/octet-stream"
    assert file.headers["x-content-type-options"] == "nosniff"
    assert file.headers["content-disposition"] == "attachment"

    assert client.delete(f"{url}/resumes/{best['id']}").status_code == 204
    assert client.get(url).json()["total"] == 2
    assert client.delete(url).status_code == 204
    for path in (url, f"{url}/resumes", f"{url}/resumes/1/text", f"{url}/resumes/1/file"):
        assert client.get(path).status_code == 404
    assert client.post(f"{url}/rank", json={"job_description": JOB}).status_code == 404


def test_a_pool_that_was_empty_waits_for_its_first_resumes(make_service):
    ranker = make_service()
    pool_id = ranker.store.create_pool("Pool", days=30)
    with pytest.raises(ValueError, match="at least one"):
        ranker.rank_pool(pool_id, JOB)
    ranker.store.add_files(pool_id, FILES)
    ranker._indexes.refresh_used = lambda now=False: None
    process(ranker)
    # Another thread is loading the new resumes.
    (entry,) = ranker._indexes._entries.values()
    totals = []
    ranking = threading.Thread(target=lambda: totals.append(ranker.rank_pool(pool_id, JOB).total))
    with entry.lock:
        ranking.start()
        ranking.join(0.3)
        assert ranking.is_alive()
    ranking.join(10)
    assert totals == [3]


def test_a_resume_is_only_reachable_through_its_own_pool(client):
    first, second = (client.post("/api/pools", json={"name": n}).json()["id"] for n in "ab")
    add(client, first, FILES[:1])
    resume = client.get(f"/api/pools/{first}/resumes").json()[0]["id"]
    for call in (client.get, client.delete):
        suffix = "/file" if call == client.get else ""
        assert call(f"/api/pools/{second}/resumes/{resume}{suffix}").status_code == 404


def test_api_limits(client, monkeypatch):
    pool_id = client.post("/api/pools", json={"name": "a"}).json()["id"]
    assert client.post("/api/pools", json={"name": "  "}).status_code == 422
    assert client.post("/api/pools", json={"name": "a", "days": 9999}).status_code == 422
    assert add(client, pool_id, FILES[:1] * (api.MAX_BATCH_FILES + 1)).status_code == 413
    monkeypatch.setattr(api, "MAX_POOL_RESUMES", 2)
    assert add(client, pool_id, FILES).status_code == 413
    rank = {"job_description": JOB, "order": "name"}
    assert client.post(f"/api/pools/{pool_id}/rank", json=rank).status_code == 422
    long = {"job_description": "x" * 20_001}
    assert client.post(f"/api/pools/{pool_id}/rank", json=long).status_code == 413


def test_large_requests_are_refused_with_or_without_a_length(make_service, monkeypatch):
    monkeypatch.setattr(api, "MAX_REQUEST_BYTES", 1024)
    with TestClient(api.create_app(make_service())) as client:
        body = b'{"name": "' + b"x" * 5000 + b'"}'
        headers = {"content-type": "application/json"}
        assert client.post("/api/pools", content=body, headers=headers).status_code == 413
        chunks = (body[n : n + 100] for n in range(0, len(body), 100))
        assert client.post("/api/pools", content=chunks, headers=headers).status_code == 413


def test_other_host_names_and_a_full_queue_are_refused(make_service, monkeypatch):
    ranker = make_service()
    app = api.create_app(ranker, ["localhost"])
    with TestClient(app, base_url="http://evil.example") as client:
        assert client.get("/api/pools").status_code == 400
    with TestClient(api.create_app(make_service())) as client:

        def full(self, *_):
            raise BusyError("Too many rankings are running.")

        monkeypatch.setattr(ModelWorker, "score", full)
        files = [("files", file) for file in FILES]
        response = client.post("/api/rank", data={"job_description": JOB}, files=files)
        assert (response.status_code, response.headers["retry-after"]) == (503, "2")


def test_logs_hold_no_names_text_or_pool_ids(client, caplog):
    caplog.set_level("INFO")
    pool_id = client.post("/api/pools", json={"name": "Secretname"}).json()["id"]
    add(client, pool_id, FILES)
    wait_until(lambda: client.get(f"/api/pools/{pool_id}").json()["ready"] == 3)
    filters = {"must": ["Django"]}
    client.post(f"/api/pools/{pool_id}/rank", json={"job_description": JOB, "filters": filters})
    ours = [r.getMessage() for r in caplog.records if r.name.startswith("contextual_matching")]
    assert any("route=/api/pools/{pool_id}/rank" in m and "compare=" in m for m in ours)
    assert not any(word in m for m in ours for word in (pool_id, "Secretname", "python", "Django"))


# The command line


def test_pool_commands(tmp_path, capsys):
    folder = tmp_path / "resumes"
    folder.mkdir()
    for name, content in FILES:
        (folder / name).write_bytes(content)
    (tmp_path / "job.txt").write_text(JOB)
    options = ["--pools-file", str(tmp_path / "p.db"), "--model-dir", str(tmp_path / "none")]

    def cmatch(*args):
        assert cli.main(["pool", *args, *options]) == 0
        return capsys.readouterr().out

    pool_id = cmatch("create", "Backend").strip()
    assert "3 new resumes" in cmatch("add", pool_id, str(folder))
    assert "python.txt" in cmatch("rank", pool_id, str(tmp_path / "job.txt")).splitlines()[1]
    filtered = cmatch("rank", pool_id, str(tmp_path / "job.txt"), "--must", "Django")
    assert "2 more left out" in filtered and "3 resumes ranked" in filtered
    assert "Backend" in cmatch("list")
    cmatch("delete", pool_id)
    assert "Backend" not in cmatch("list")
    assert cli.main(["pool", "delete", pool_id, *options]) == 1
    assert "does not exist" in capsys.readouterr().err
