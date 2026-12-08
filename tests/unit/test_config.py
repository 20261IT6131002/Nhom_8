import pytest

from notes_app.config import load_config
from notes_app.exceptions import ConfigError


def test_defaults():
    cfg = load_config(env_file=None, environ={})
    assert cfg.db.host == "127.0.0.1"
    assert cfg.db.port == 3306
    assert cfg.db.database == "notes_app_db"
    assert cfg.log_level == "INFO"


def test_reads_environment():
    cfg = load_config(
        env_file=None,
        environ={"NOTES_DB_HOST": "db", "NOTES_DB_PORT": "3307", "NOTES_LOG_LEVEL": "debug"},
    )
    assert (cfg.db.host, cfg.db.port, cfg.log_level) == ("db", 3307, "DEBUG")


def test_invalid_port_raises():
    with pytest.raises(ConfigError):
        load_config(env_file=None, environ={"NOTES_DB_PORT": "abc"})


def test_invalid_log_level_raises():
    with pytest.raises(ConfigError):
        load_config(env_file=None, environ={"NOTES_LOG_LEVEL": "LOUD"})
