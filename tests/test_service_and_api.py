import io
import json

import pytest
from docx import Document
from fastapi.testclient import TestClient

from contextual_matching import api, cli
from contextual_matching.config import CONTEXT_SUBDIR, QUESTION_SUBDIR
from contextual_matching.documents import DocumentError, extract_text
from contextual_matching.retrieval.filters import Filters
from contextual_matching.service import RankingService
from helpers import WordOverlapScorer

RESUMES = [
    ("network.txt", "Network engineer with Cisco routers and firewalls"),
    ("python.txt", "Backend engineer building Python services with Django"),
    ("manager.txt", "Project manager responsible for budgets and planning"),
]
JOB = "We need Python and Django experience"


@pytest.fixture
def service(tmp_path):
    for name in (QUESTION_SUBDIR, CONTEXT_SUBDIR):
        (tmp_path / name).mkdir()
        (tmp_path / name / "config.json").write_text("{}")
    return RankingService(tmp_path, load_dense=lambda _: WordOverlapScorer())


@pytest.fixture
def client(service):
    return TestClient(api.create_app(service))


def upload(client, files, job=JOB, method="hybrid"):
    return client.post(
        "/api/rank",
        data={"job_description": job, "method": method},
        files=[("files", (name, content)) for name, content in files],
    )


@pytest.mark.parametrize("method", ["hybrid", "dense", "bm25"])
def test_every_method_puts_the_best_resume_first(service, method):
    ranking = service.rank(JOB, RESUMES, method)
    best = ranking.results[0]
    assert (best.name, best.rank, best.score) == ("python.txt", 1, 1.0)
    assert (best.keyword_score is None) == (method == "dense")
    assert (best.semantic_score is None) == (method == "bm25")
    assert ranking.notices == []


def test_model_is_loaded_once(tmp_path, service):
    calls = []
    service._load_dense = lambda path: calls.append(path) or WordOverlapScorer()
    service.rank(JOB, RESUMES)
    service.rank(JOB, RESUMES)
    assert len(calls) == 1


def test_missing_model_falls_back_to_keywords(tmp_path):
    ranking = RankingService(tmp_path).rank(JOB, RESUMES)
    assert ranking.method == "bm25"
    assert "keywords only" in ranking.notices[0]


def test_too_few_resumes_for_keywords_is_flagged(service):
    assert "at least 3" in service.rank(JOB, RESUMES[:2]).notices[0]


def test_line_breaks_do_not_hide_keywords(service):
    resumes = [*RESUMES[:1], ("lines.txt", "Skills\nPython\nDjango\n"), *RESUMES[2:]]
    assert service.rank(JOB, resumes, "bm25").results[0].name == "lines.txt"


def test_filters_leave_resumes_out_and_keep_the_scores(service):
    scores = {r.name: r.score for r in service.rank(JOB, RESUMES).results}
    filters = Filters.parse(must=["engineers"], nice=["Docker"], exclude=["Cisco"])
    ranking = service.rank(JOB, RESUMES, filters=filters)
    (only,) = ranking.results
    assert (only.name, only.rank, only.check.lacking) == ("python.txt", 1, ["Docker"])
    assert (ranking.total, ranking.hidden) == (1, 2)
    ranking = service.rank(JOB, RESUMES, filters=Filters.parse(exclude=["Python"]))
    assert [r.rank for r in ranking.results] == [1, 2]
    assert all(r.score == scores[r.name] < 1 for r in ranking.results)
    nobody = service.rank(JOB, RESUMES, filters=Filters.parse(must=["welding"]))
    assert (nobody.results, nobody.total, nobody.hidden) == ([], 0, 3)


def make_docx():
    document = Document()
    document.add_paragraph("Python developer")
    document.add_table(rows=1, cols=1).cell(0, 0).text = "Django in a table"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_pdf(text):
    """A minimal one-page PDF."""
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(output)
    output += b"xref\n0 6\n0000000000 65535 f \n"
    output += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return output + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % xref


def test_text_extraction():
    assert extract_text("a.TXT", b"\xef\xbb\xbfone\r\n two") == "one two"
    assert extract_text("a.docx", make_docx()) == "Python developer Django in a table"
    assert extract_text("a.pdf", make_pdf("Python developer")) == "Python developer"


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("a.exe", b"x", "unsupported"),
        ("a.docx", b"not a zip", "could not be read"),
        ("a.pdf", b"not a pdf", "could not be read"),
        ("a.txt", b"  \n", "no text"),
    ],
)
def test_unusable_documents_are_explained(name, content, message):
    with pytest.raises(DocumentError, match=message):
        extract_text(name, content)


def test_api_ranks_uploads_and_reports_skipped_files(client):
    files = [(name, text.encode()) for name, text in RESUMES] + [("photo.png", b"x")]
    response = upload(client, files)
    assert response.status_code == 200
    body = response.json()
    assert [r["rank"] for r in body["results"]] == [1, 2, 3]
    assert body["results"][0]["name"] == "python.txt"
    assert len(body["skipped"]) == 1 and "photo.png" in body["skipped"][0]


def test_api_rejects_bad_requests(client, monkeypatch):
    good = [(name, text.encode()) for name, text in RESUMES]
    assert upload(client, good, job="  ").status_code == 422
    assert upload(client, good, method="magic").status_code == 422
    assert upload(client, [("a.png", b"x")]).status_code == 422
    assert upload(client, good, job="x" * 20_001).status_code == 413
    assert upload(client, good[:1] * (api.MAX_FILES + 1)).status_code == 413
    monkeypatch.setattr(api, "MAX_FILE_BYTES", 10)
    assert upload(client, good).status_code == 422


def test_api_returns_text_with_line_breaks(client, monkeypatch):
    def read(name, content):
        return client.post("/api/text", files={"file": (name, content)})

    response = read("a.docx", make_docx())
    assert response.status_code == 200
    assert response.json() == {"text": "Python developer\nDjango in a table"}

    broken = read("a.docx", b"not a zip")
    assert broken.status_code == 422
    assert "could not be read" in broken.json()["detail"]

    monkeypatch.setattr(api, "MAX_FILE_BYTES", 10)
    assert read("a.txt", b"x" * 11).status_code == 413


def check(client, files, **filters):
    data = {"filters": json.dumps(filters)}
    return client.post("/api/check", data=data, files=[("files", file) for file in files])


def test_api_checks_files_without_the_model(tmp_path, client, service):
    def fail(_):
        raise AssertionError("The model was loaded.")

    service._load_dense = fail
    files = [("a.docx", make_docx()), ("b.txt", b"Intern, JS"), ("c.pdf", b"x"), ("d.png", b"x")]
    answer = check(client, files, must=["Python or js"], nice=["Django"], exclude=["intern"])
    assert answer.status_code == 200
    assert answer.json() == {
        "checks": {
            "a.docx": {"missing": [], "lacking": [], "excluded": []},
            "b.txt": {"missing": [], "lacking": ["Django"], "excluded": ["intern"]},
        },
        "also": {"Python or js": ["JavaScript"]},
    }


def test_api_refuses_bad_keywords(client):
    files = [("a.txt", b"Python")]
    vague = check(client, files, must=["and the"])
    assert vague.status_code == 422
    assert "and the" in vague.json()["detail"]
    assert check(client, files, must=["x"] * (api.MAX_KEYWORDS + 1)).status_code == 422
    assert check(client, files, nice=["x" * (api.MAX_KEYWORD_CHARS + 1)]).status_code == 422
    broken = client.post("/api/check", data={"filters": "{"}, files={"files": files[0]})
    assert broken.status_code == 422
    assert check(client, files * (api.MAX_FILES + 1)).status_code == 413


def test_api_health(client):
    response = client.get("/api/health")
    assert response.json() == {"status": "ok", "model_available": True, "waiting": 0}
    assert response.headers["x-request-id"]


def test_rank_command(tmp_path, capsys):
    folder = tmp_path / "resumes"
    folder.mkdir()
    for name, text in RESUMES:
        (folder / name).write_text(text)
    job = tmp_path / "job.txt"
    job.write_text(JOB)
    assert cli.main(["rank", str(job), str(folder), "--method", "bm25"]) == 0
    assert "python.txt" in capsys.readouterr().out.splitlines()[1]
    keywords = ["--must", "Python or Cisco", "--nice", "Django", "--exclude", "budget"]
    assert cli.main(["rank", str(job), str(folder), "--method", "bm25", *keywords]) == 0
    _, first, second, last = capsys.readouterr().out.splitlines()
    assert first.endswith("python.txt")
    assert second.endswith("network.txt  (missing Django)")
    assert last == "1 more left out by your keywords"
    assert cli.main(["rank", str(job), str(folder), "--must", "the"]) == 1
    assert "no word to look for" in capsys.readouterr().err


def test_cli_reports_errors_without_a_traceback(tmp_path, capsys):
    assert cli.main(["evaluate", "--data", str(tmp_path / "none.json")]) == 1
    assert "data/README.md" in capsys.readouterr().err
