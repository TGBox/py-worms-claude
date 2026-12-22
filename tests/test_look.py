"""Plan 3: look and controls (gallery, camera zoom, UI toolkit, transitions)."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

pygame = pytest.importorskip("pygame")

from src.core import persistence


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))
    from src import options

    options.reset_cache()


# ------------------------------------------------------------------ gallery (16.1)
def test_every_gallery_scene_renders(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from src import screens

    written = screens.render(None, tmp_path / "bilder")
    assert len(written) == len(screens.scenes())
    sheet = screens.contact_sheet(written, tmp_path / "uebersicht.png")
    assert sheet.exists() and all(path.stat().st_size > 10_000 for path in written)
