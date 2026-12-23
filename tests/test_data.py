import json
from types import SimpleNamespace

import pytest

from contextual_matching import cli
from contextual_matching.data.build_eval import add_descriptions, sample_queries
from contextual_matching.data.build_train import build_train_data
from contextual_matching.data.corpus import Resume, iter_resumes
from contextual_matching.data.job_descriptions import JobDescriptionGenerator, create_groq_client
from helpers import FakeGroq


def write_resume(folder, name, text, labels):
    (folder / f"{name}.txt").write_text(text, encoding="utf-8")
    (folder / f"{name}.lab").write_text("\n".join(labels) + "\n", encoding="utf-8")


def make_pool(count=200):
    return [Resume(str(i), f"resume {i}", ("A",) if i % 2 else ("B",)) for i in range(count)]


def test_corpus_reads_labels_and_skips_unusable_files(tmp_path):
    write_resume(tmp_path, "00002", "second", ["A", "B"])
    write_resume(tmp_path, "00001", "first", ["A"])
    write_resume(tmp_path, "00003", "no labels", [])
    (tmp_path / "00004.txt").write_text("no label file")
    assert list(iter_resumes(tmp_path)) == [
        Resume("00001", "first", ("A",)),
        Resume("00002", "second", ("A", "B")),
    ]


def test_missing_corpus_is_explained(tmp_path):
    with pytest.raises(FileNotFoundError, match="data/README.md"):
        list(iter_resumes(tmp_path / "missing"))


def test_train_builder_skips_duplicates_and_resumes(tmp_path):
    for i, text in enumerate(["one", "one", "two", "three"]):
        write_resume(tmp_path, f"{i:05}", text, ["A"])
    output = tmp_path / "out" / "data.json"

    build_train_data(tmp_path, output, JobDescriptionGenerator(FakeGroq()), limit=2)
    client = FakeGroq()
    build_train_data(tmp_path, output, JobDescriptionGenerator(client), limit=3)

    records = json.loads(output.read_text())
    assert [r["resume"] for r in records] == ["one", "two", "three"]
    assert set(records[0]) == {"resume", "categories", "job_description"}
    assert len(client.prompts) == 1


def test_train_builder_keeps_progress_when_generation_fails(tmp_path):
    for i, text in enumerate(["one", "two"]):
        write_resume(tmp_path, f"{i:05}", text, ["A"])
    client = FakeGroq()
    generator = JobDescriptionGenerator(client)
    original = generator.generate

    def fail_on_second(resumes):
        if client.prompts:
            raise RuntimeError("stopped")
        return original(resumes)

    generator.generate = fail_on_second
    with pytest.raises(RuntimeError, match="stopped"):
        build_train_data(tmp_path, tmp_path / "data.json", generator)
    assert len(json.loads((tmp_path / "data.json").read_text())) == 1


def test_eval_queries_are_labelled_correctly_and_never_overlap():
    pool = make_pool()
    labels = {resume.text: resume.labels for resume in pool}
    excluded = {"resume 0", "resume 1"}
    valid, test = sample_queries(pool, queries_per_label=2, labels=("A", "B"), exclude=excluded)

    used = []
    for query in valid + test:
        assert (len(query["pos"]), len(query["neg"])) == (5, 15)
        assert all(query["label"] in labels[text] for text in query["pos"])
        assert all(query["label"] not in labels[text] for text in query["neg"])
        used += query["pos"] + query["neg"]
    assert len(valid) == len(test) == 4
    assert len(used) == len(set(used))
    assert not excluded & set(used)


def test_eval_sampling_reports_a_corpus_that_is_too_small():
    with pytest.raises(ValueError, match="Not enough"):
        sample_queries(make_pool(30), queries_per_label=2, labels=("A", "B"))


def test_eval_descriptions_are_reused_after_an_interruption(tmp_path):
    valid, _ = sample_queries(make_pool(), queries_per_label=1, labels=("A", "B"))
    output = tmp_path / "valid.json"
    add_descriptions(valid[:1], output, JobDescriptionGenerator(FakeGroq()))
    client = FakeGroq()
    finished = add_descriptions(valid, output, JobDescriptionGenerator(client))
    assert len(client.prompts) == 1
    assert all(text in client.prompts[0] for text in valid[1]["pos"])
    assert json.loads(output.read_text()) == finished
    assert len(finished) == 2


def test_eval_command_refuses_to_overwrite_another_dataset(tmp_path):
    output = tmp_path / "test_data.json"
    output.write_text(json.dumps([{"pos": ["existing"]}]))
    with pytest.raises(FileExistsError):
        cli._check_same_queries([{"pos": ["new"]}], output)


class ApiError(Exception):
    def __init__(self, status_code, retry_after=None):
        self.status_code = status_code
        self.response = SimpleNamespace(headers={"retry-after": retry_after} if retry_after else {})


def test_generator_waits_when_rate_limited():
    waits = []
    client = FakeGroq(errors=[ApiError(429, "7"), ApiError(503)])
    generator = JobDescriptionGenerator(client, sleep=waits.append)
    assert generator.generate(["resume"]) == "description 1"
    assert waits == [7.0, 2.0]


def test_generator_does_not_retry_a_bad_key():
    generator = JobDescriptionGenerator(FakeGroq(errors=[ApiError(401)]), sleep=pytest.fail)
    with pytest.raises(ApiError):
        generator.generate(["resume"])


def test_missing_api_key_is_explained(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        create_groq_client()
