"""Layout: the defaults of the stages are subfolders of the install dir, overrides win.

The default model is the constant `DEFAULT_MODEL`, so the name `model_v3.pt` is written
in exactly one place: the config, the selftest of the build and the catalogues are checked
against the constant, and a script that keeps an old name fails a test.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from yofunscripter.config import paths as config_paths
from yofunscripter.config.constants import DEFAULT_MODEL, MODELS_DIR
from yofunscripter.config.settings import Settings
from yofunscripter.locales import CATALOG
from yofunscripter.pipeline import funscript_common, paths, scenedetect_run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def restore_layout():
    yield
    paths.configure(root=ROOT)


def test_defaults_are_relative_to_the_install_dir(tmp_path):
    lay = paths.configure(root=tmp_path)
    assert lay.scenes_dir == tmp_path / "scenes"
    assert lay.scripts_dir == tmp_path / "scripts"
    assert lay.result_dir == tmp_path / "result"
    assert lay.work_dir == tmp_path / "work"
    assert lay.model_path.name == DEFAULT_MODEL


def test_overrides_win(tmp_path):
    lay = paths.configure(root=tmp_path, scenes_dir=tmp_path / "s", scripts_dir="D:/x",
                          result_dir=tmp_path / "r", model_path=tmp_path / "m.pt")
    assert lay.scenes_dir == tmp_path / "s"
    assert lay.scripts_dir == Path("D:/x")
    assert lay.result_dir == tmp_path / "r"
    assert lay.model_path == tmp_path / "m.pt"


def test_pipeline_roots_follow_the_layout(tmp_path):
    paths.configure(root=tmp_path)
    assert funscript_common.ROOT == tmp_path
    assert scenedetect_run.ROOT == tmp_path


def test_bundled_configs_are_resolved():
    lay = paths.configure(root=ROOT)
    assert lay.resources == ROOT
    assert paths.scenes_config().is_file()
    assert paths.funscript_config().is_file()
    assert paths.classes_config().is_file()
    # a path of the installation, never a bare name that Windows would take from PATH
    assert Path(lay.ffmpeg_bin).is_absolute()
    assert Path(lay.ffmpeg_bin).name == "ffmpeg.exe"
    assert Path(lay.ffprobe_bin).name == "ffprobe.exe"


def _isolated_dirs(monkeypatch, tmp_path):
    """The test decides which `bin/` of the installation exists."""
    monkeypatch.setattr(config_paths, "resource_dir", lambda: tmp_path / "res")
    monkeypatch.setattr(config_paths, "application_dir", lambda: tmp_path / "app")


def test_bundled_binary_never_uses_path(tmp_path, monkeypatch):
    """An ffmpeg of the machine in PATH is not a candidate: only the bundled copy is."""
    fake = tmp_path / "pathdir"
    fake.mkdir()
    (fake / "ffmpeg.exe").write_bytes(b"")
    monkeypatch.setenv("PATH", str(fake))
    _isolated_dirs(monkeypatch, tmp_path)
    assert config_paths._bundled("ffmpeg.exe") == str(tmp_path / "res" / "bin" / "ffmpeg.exe")


def test_bundled_binary_prefers_the_resources_then_the_install(tmp_path, monkeypatch):
    _isolated_dirs(monkeypatch, tmp_path)
    app_bin = tmp_path / "app" / "bin"
    app_bin.mkdir(parents=True)
    (app_bin / "ffmpeg.exe").write_bytes(b"")
    assert config_paths._bundled("ffmpeg.exe") == str(app_bin / "ffmpeg.exe")
    res_bin = tmp_path / "res" / "bin"
    res_bin.mkdir(parents=True)
    (res_bin / "ffmpeg.exe").write_bytes(b"")
    assert config_paths._bundled("ffmpeg.exe") == str(res_bin / "ffmpeg.exe")


def test_binaries_state_reports_a_missing_binary(tmp_path, monkeypatch):
    _isolated_dirs(monkeypatch, tmp_path)
    version, problem = config_paths.binaries_state()
    assert version == ""
    assert problem is not None and "ffmpeg.exe" in problem


def test_resolve_bin_never_returns_a_bare_name(tmp_path):
    assert paths._resolve_bin(None, tmp_path, "ffmpeg.exe") == \
        str(tmp_path / "bin" / "ffmpeg.exe")
    # a relative override is a name of the bundled bin/, not a command of PATH
    assert paths._resolve_bin("ffmpeg.exe", tmp_path, "ffmpeg.exe") == \
        str(tmp_path / "bin" / "ffmpeg.exe")
    # an absolute override is kept as it is, even when the file is missing
    missing = tmp_path / "custom" / "ffmpeg.exe"
    assert paths._resolve_bin(str(missing), tmp_path, "ffmpeg.exe") == str(missing)


def test_config_bin_names_resolve_to_the_bundled_bin(tmp_path, monkeypatch):
    """`ffmpeg: ffmpeg` of a config becomes the file of bin/, never a name of PATH."""
    fake = tmp_path / "pathdir"
    fake.mkdir()
    for n in ("ffmpeg.exe", "ffprobe.exe"):
        (fake / n).write_bytes(b"")
    monkeypatch.setenv("PATH", str(fake))
    monkeypatch.setattr(paths, "resource_root", lambda: tmp_path)
    bins = tmp_path / "bin"
    bins.mkdir()
    for n in ("ffmpeg.exe", "ffprobe.exe"):
        (bins / n).write_bytes(b"")
    cfg = paths.resolve_bins({"ffmpeg": "ffmpeg", "ffprobe_bin": "ffprobe"},
                             ("ffmpeg", "ffprobe_bin"))
    assert cfg["ffmpeg"] == str(bins / "ffmpeg.exe")
    assert cfg["ffprobe_bin"] == str(bins / "ffprobe.exe")


def test_a_missing_bundled_binary_never_becomes_a_name_of_path(tmp_path, monkeypatch):
    fake = tmp_path / "pathdir"
    fake.mkdir()
    (fake / "ffmpeg.exe").write_bytes(b"")
    monkeypatch.setenv("PATH", str(fake))
    monkeypatch.setattr(paths, "resource_root", lambda: tmp_path)
    cfg = paths.resolve_bins({"ffmpeg": "ffmpeg"}, ("ffmpeg",))
    # the path of the installation, missing: the GUI names the file, nobody runs PATH
    assert cfg["ffmpeg"] == str(tmp_path / "bin" / "ffmpeg.exe")


def test_model_path_resolves_relative_weights():
    paths.configure(root=ROOT)
    cfg = {"weights": f"{MODELS_DIR}/{DEFAULT_MODEL}"}
    assert paths.model_path(cfg) == ROOT / MODELS_DIR / DEFAULT_MODEL


def test_model_path_keeps_absolute_weights(tmp_path):
    paths.configure(root=ROOT)
    other = tmp_path / "other.pt"
    assert paths.model_path({"weights": str(other)}) == other


def test_layout_is_cached_until_configured():
    assert paths.layout() is paths.layout()


def test_the_config_weights_are_the_default_model():
    """`weights:` of configs/funscript.yaml is the model of the constant, not an old name."""
    cfg = yaml.safe_load(paths.funscript_config().read_text(encoding="utf-8-sig"))
    assert cfg["weights"] == f"{MODELS_DIR}/{DEFAULT_MODEL}"


def test_the_models_of_the_build_exist():
    """The build ships the default model and the two models the settings offer next to it."""
    for name in (DEFAULT_MODEL, "model_v2.pt", "model_v1.pt"):
        assert (ROOT / MODELS_DIR / name).is_file(), name


def test_the_selftest_checks_the_default_model():
    """`tools/selftest.py` loads the model of the constant, so a build without it fails there."""
    text = (ROOT / "tools" / "selftest.py").read_text(encoding="utf-8-sig")
    assert DEFAULT_MODEL in text


def test_the_settings_name_the_default_model():
    """The tooltip and the placeholder name the model of the constant in both languages."""
    for lang in CATALOG:
        assert "{model}" in CATALOG[lang]["model_default"], f"{lang}:model_default"
        tip = CATALOG[lang]["model_tip"]
        assert "{bundled}" in tip and DEFAULT_MODEL in tip, f"{lang}:model_tip"


def test_empty_model_is_the_model_of_the_build(tmp_path, monkeypatch):
    """An empty field (the «Default model» button) is the bundled `model_v3.pt`; a path the
    user typed wins over it, and the same empty field is what `install_layout` applies."""
    _isolated_dirs(monkeypatch, tmp_path)
    bundled = tmp_path / "res" / MODELS_DIR / DEFAULT_MODEL
    assert config_paths.app_layout(Settings()).model_path == bundled
    assert config_paths.app_layout(Settings(model_path=str(tmp_path / "my_model.pt"))) \
        .model_path == tmp_path / "my_model.pt"
    lay = config_paths.install_layout(Settings())
    assert lay.model_path == bundled
