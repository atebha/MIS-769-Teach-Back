from pathlib import Path

import pytest

import data


def test_existing_database_is_not_downloaded_again(sample_db, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("should not download")

    monkeypatch.setattr(data.urllib.request, "urlretrieve", boom)
    assert data.ensure_database(sample_db) == sample_db


def test_missing_database_is_downloaded(tmp_path, monkeypatch):
    def fake_retrieve(url, dest):
        Path(dest).write_bytes(b"SQLite format 3\x00" + b"\x00" * 100)

    monkeypatch.setattr(data.urllib.request, "urlretrieve", fake_retrieve)
    target = tmp_path / "data" / "chinook.sqlite"
    assert data.ensure_database(target) == target
    assert target.exists()


def test_non_sqlite_download_is_rejected(tmp_path, monkeypatch):
    def fake_retrieve(url, dest):
        Path(dest).write_bytes(b"<html>404 Not Found</html>")

    monkeypatch.setattr(data.urllib.request, "urlretrieve", fake_retrieve)
    target = tmp_path / "chinook.sqlite"
    with pytest.raises(RuntimeError):
        data.ensure_database(target)
    assert not target.exists()