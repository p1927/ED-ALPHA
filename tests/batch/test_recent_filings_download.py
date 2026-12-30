"""A failed or interrupted submissions download must not leave its temp zip behind (the archive is large)."""

from __future__ import annotations

import sys
import tempfile
from types import SimpleNamespace

import pytest

import fetch_recent_filings as fetch


class FailingResponse:
    def __init__(self, error):
        self.error = error

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield b"PK partial"
        raise self.error


@pytest.mark.parametrize("error", [ConnectionError("cut"), KeyboardInterrupt()])
def test_failed_download_leaves_no_temp_file(monkeypatch, tmp_path, error):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(fetch.requests, "get", lambda *args, **kwargs: FailingResponse(error))
    with pytest.raises(type(error)):
        fetch.download_submissions_archive("https://example.invalid/submissions.zip", "test-agent")
    assert list(tmp_path.iterdir()) == []


def test_failed_db_connect_removes_the_downloaded_archive(monkeypatch, tmp_path):
    archive = tmp_path / "submissions.zip"
    archive.write_bytes(b"PK")

    def refuse(**kwargs):
        raise ConnectionError("db down")

    monkeypatch.setattr(sys, "argv", ["fetch_recent_filings.py"])
    monkeypatch.setattr(fetch, "load_configuration", lambda: {"user_email": "a@b.invalid", "database_config": {}})
    monkeypatch.setattr(fetch, "download_submissions_archive", lambda *args: str(archive))
    monkeypatch.setattr(fetch, "psycopg2", SimpleNamespace(connect=refuse))
    with pytest.raises(ConnectionError):
        fetch.main()
    assert not archive.exists()
