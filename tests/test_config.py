import os

import pytest

from xms_dns.config import load_config, parse_config_file


def test_parse_config_file_ignores_comments_and_blank_lines(tmp_path):
    config = tmp_path / "config"
    config.write_text(
        "# comment\n\n"
        "XMS_BASE_URL=https://xms.example.test\n"
        'XMS_LOGIN="admin#example.test"\n'
        "XMS_PASSWORD=secret\n"
    )
    values = parse_config_file(config)
    assert values["XMS_BASE_URL"] == "https://xms.example.test"
    assert values["XMS_LOGIN"] == "admin#example.test"
    assert "XMS_PASSWORD" not in values


def test_load_config_does_not_override_existing_env(tmp_path, monkeypatch):
    config = tmp_path / "config"
    config.write_text(
        "XMS_BASE_URL=https://from-file.test\n"
        "XMS_LOGIN=from-file\n"
    )
    monkeypatch.setenv("XMS_BASE_URL", "https://from-env.test")
    monkeypatch.delenv("XMS_LOGIN", raising=False)

    load_config(config)
    assert os.environ["XMS_BASE_URL"] == "https://from-env.test"
    assert os.environ["XMS_LOGIN"] == "from-file"


def test_load_config_ignores_password_in_file(tmp_path, monkeypatch):
    config = tmp_path / "config"
    config.write_text(
        "XMS_BASE_URL=https://from-file.test\n"
        "XMS_PASSWORD=secret-from-file\n"
    )
    monkeypatch.delenv("XMS_PASSWORD", raising=False)

    load_config(config)
    assert os.environ.get("XMS_PASSWORD") is None
