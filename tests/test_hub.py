from pathlib import Path

import pytest

from contextual_matching.models import hub


@pytest.fixture
def requests(monkeypatch, tmp_path):
    """Replaces the download with one that creates an empty model folder."""
    calls = []

    def fake_download(name, cache_dir, local_files_only=False, ignore_patterns=None):
        calls.append("local" if local_files_only else "download")
        folder = tmp_path / name
        if not local_files_only:
            folder.mkdir(exist_ok=True)
            (folder / "weights").touch()
        elif not folder.exists():
            raise FileNotFoundError(name)
        return str(folder)

    monkeypatch.setattr(hub, "snapshot_download", fake_download)
    return calls


def load(folder):
    if not (Path(folder) / "weights").exists():
        raise OSError("no weights")
    return Path(folder).name


def test_missing_model_is_downloaded_once(requests):
    assert hub.load_from_hub(load, "model") == "model"
    assert hub.load_from_hub(load, "model") == "model"
    assert requests == ["local", "download", "local"]


def test_interrupted_download_is_completed(requests, tmp_path):
    (tmp_path / "model").mkdir()
    assert hub.load_from_hub(load, "model") == "model"
    assert requests == ["local", "download"]
