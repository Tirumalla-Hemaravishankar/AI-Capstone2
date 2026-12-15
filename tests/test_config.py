"""Tests for loading settings from .env."""

from pathlib import Path

import pytest

from claims import config
from claims.config import ConfigError, Settings, load_input_folder, load_settings


@pytest.fixture(autouse=True)
def no_settings_in_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's real environment variables out of these tests."""
    monkeypatch.delenv(config.MODEL_ENV_VAR, raising=False)
    monkeypatch.delenv(config.API_KEY_ENV_VAR, raising=False)
    monkeypatch.delenv(config.INPUT_FOLDER_ENV_VAR, raising=False)


def test_loads_model_and_key(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("model=test-model\napi-key=secret-value\n", encoding="utf-8")
    settings = load_settings(env)
    assert settings.model == "test-model"
    assert settings.api_key == "secret-value"
    assert "secret-value" not in repr(settings)


def test_extra_base_url_is_ignored(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\napi-key=k\nbase-url=https://example.test/v1\n", encoding="utf-8")
    settings = load_settings(env)
    assert settings == Settings("m", "k")


def test_missing_api_key_names_key_only(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("model=private-model-name\n", encoding="utf-8")
    with pytest.raises(ConfigError) as exc_info:
        load_settings(env)
    message = str(exc_info.value)
    assert "groq-api-key" in message
    assert "private-model-name" not in message


def test_reads_groq_api_key(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\ngroq-api-key=gk\napi-key=old\n", encoding="utf-8")
    assert load_settings(env) == Settings("m", "gk")


def test_finds_project_env_from_other_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / ".env").write_text("model=m\ngroq-api-key=gk\n", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", project)
    monkeypatch.chdir(elsewhere)
    assert load_settings() == Settings("m", "gk")


def test_project_env_wins_over_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / ".env").write_text("model=m\ngroq-api-key=gk\n", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / ".env").write_text("OTHER_APP=1\n", encoding="utf-8")
    monkeypatch.setattr(config, "PROJECT_ROOT", project)
    monkeypatch.chdir(elsewhere)
    assert load_settings() == Settings("m", "gk")


def test_falls_back_to_current_directory_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text("model=m\ngroq-api-key=gk\n", encoding="utf-8")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "no_such_project")
    monkeypatch.chdir(tmp_path)
    assert load_settings() == Settings("m", "gk")


def test_environment_variables_used_without_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "no_such_project")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(config.MODEL_ENV_VAR, "env-model")
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "env-key")
    assert load_settings() == Settings("env-model", "env-key")


def test_env_file_wins_over_environment_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = tmp_path / ".env"
    env.write_text("model=file-model\ngroq-api-key=file-key\n", encoding="utf-8")
    monkeypatch.setenv(config.MODEL_ENV_VAR, "env-model")
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "env-key")
    assert load_settings(env) == Settings("file-model", "file-key")


def test_missing_everywhere_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "no_such_project")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigError, match="missing 'model'"):
        load_settings()


def test_input_folder_from_env_file(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\ninput-folder='C:\\Claims\\intake'\n", encoding="utf-8")
    assert load_input_folder(env) == Path("C:\\Claims\\intake")


def test_input_folder_not_set(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\n", encoding="utf-8")
    assert load_input_folder(env) is None


def test_input_folder_from_environment_variable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\n", encoding="utf-8")
    monkeypatch.setenv(config.INPUT_FOLDER_ENV_VAR, str(tmp_path))
    assert load_input_folder(env) == tmp_path


@pytest.fixture
def no_path_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.REFERENCE_DB_ENV_VAR, raising=False)
    monkeypatch.delenv(config.REPORTS_FOLDER_ENV_VAR, raising=False)


def test_reference_db_and_reports_folder_from_env_file(
    tmp_path: Path, no_path_settings: None
) -> None:
    env = tmp_path / ".env"
    db_path = tmp_path / "ref.db"
    reports = tmp_path / "out"
    env.write_text(f"reference-db={db_path}\nreports-folder={reports}\n", encoding="utf-8")
    assert config.load_reference_db(env) == db_path
    assert config.load_reports_folder(env) == reports


def test_reference_db_and_reports_folder_from_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_path_settings: None
) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\n", encoding="utf-8")
    monkeypatch.setenv(config.REFERENCE_DB_ENV_VAR, str(tmp_path / "e.db"))
    monkeypatch.setenv(config.REPORTS_FOLDER_ENV_VAR, str(tmp_path / "r"))
    assert config.load_reference_db(env) == tmp_path / "e.db"
    assert config.load_reports_folder(env) == tmp_path / "r"


def test_path_defaults_resolve_against_project_root(tmp_path: Path, no_path_settings: None) -> None:
    env = tmp_path / ".env"
    env.write_text("model=m\n", encoding="utf-8")
    assert config.load_reference_db(env) == config.PROJECT_ROOT / "data" / "reference.db"
    assert config.load_reports_folder(env) == config.PROJECT_ROOT / "reports"
