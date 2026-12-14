"""Tests for the command-line entry point. Settings and the LLM are replaced with fakes."""

import shutil
from pathlib import Path

import pytest

from claims import cli
from claims.config import ConfigError, Settings
from tests.factories import complete_extraction

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fake_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "load_settings", lambda: Settings("m", "k"))
    monkeypatch.setattr(cli, "load_input_folder", lambda: None)
    monkeypatch.setattr(
        cli,
        "build_extractor",
        lambda *args: lambda text: complete_extraction(),
    )


def test_missing_folder(fake_backend: None, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    missing = tmp_path / "nope"
    assert cli.main([str(missing)]) == 1
    assert f"Error: folder not found: {missing}" in capsys.readouterr().err


def test_config_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    def raise_config() -> Settings:
        raise ConfigError("missing 'groq-api-key' in .env")

    monkeypatch.setattr(cli, "load_settings", raise_config)
    assert cli.main([str(tmp_path)]) == 2
    assert "Error: missing 'groq-api-key' in .env" in capsys.readouterr().err


def test_valid_folder(fake_backend: None, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    shutil.copy(FIXTURES / "claim_complete.md", tmp_path / "claim_complete.md")
    assert cli.main([str(tmp_path)]) == 0
    assert "Summary: 1 files, 1 valid, 0 invalid" in capsys.readouterr().out


def test_default_folder(
    fake_backend: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    default = tmp_path / "documents" / "claims_intake"
    default.mkdir(parents=True)
    shutil.copy(FIXTURES / "claim_complete.md", default / "claim_complete.md")
    monkeypatch.chdir(tmp_path)
    assert cli.main([]) == 0
    assert "Summary: 1 files" in capsys.readouterr().out


def test_env_input_folder_is_default(
    fake_backend: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    shutil.copy(FIXTURES / "claim_complete.md", tmp_path / "claim_complete.md")
    monkeypatch.setattr(cli, "load_input_folder", lambda: tmp_path)
    assert cli.main([]) == 0
    assert "Summary: 1 files" in capsys.readouterr().out


def test_argument_overrides_env_input_folder(
    fake_backend: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "load_input_folder", lambda: tmp_path / "from_env")
    assert cli.main([str(tmp_path)]) == 0


def test_missing_env_input_folder_is_reported(
    fake_backend: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    missing = tmp_path / "nope"
    monkeypatch.setattr(cli, "load_input_folder", lambda: missing)
    assert cli.main([]) == 1
    assert f"Error: folder not found: {missing}" in capsys.readouterr().err
