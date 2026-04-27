from pathlib import Path

from app.modules.storage import LocalStorage


def test_local_storage_writes_file_and_returns_url(tmp_path: Path) -> None:
    storage = LocalStorage(root=tmp_path, public_base_url="/static")
    url = storage.put_bytes("covers/test/foo.png", b"PNGDATA", "image/png")
    assert url == "/static/covers/test/foo.png"
    assert (tmp_path / "covers/test/foo.png").read_bytes() == b"PNGDATA"


def test_local_storage_strips_trailing_slash(tmp_path: Path) -> None:
    storage = LocalStorage(root=tmp_path, public_base_url="https://cdn.example.com/")
    url = storage.put_bytes("a.txt", b"x", "text/plain")
    assert url == "https://cdn.example.com/a.txt"
