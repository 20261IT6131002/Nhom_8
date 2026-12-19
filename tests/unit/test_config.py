import pytest

from task_workspace.config import load_config
from task_workspace.exceptions import ConfigError


def test_defaults():
    cfg = load_config(env_file=None, environ={})
    assert cfg.db.host == "127.0.0.1"
    assert cfg.db.port == 3306
    assert cfg.db.database == "task_workspace_db"
    assert cfg.log_level == "INFO"
    assert cfg.current_user_id is None


def test_reads_environment():
    cfg = load_config(
        env_file=None,
        environ={"TW_DB_HOST": "db", "TW_DB_PORT": "3307", "TW_LOG_LEVEL": "debug", "TW_CURRENT_USER_ID": "u1"},
    )
    assert (cfg.db.host, cfg.db.port, cfg.log_level, cfg.current_user_id) == ("db", 3307, "DEBUG", "u1")


def test_invalid_port_raises():
    with pytest.raises(ConfigError):
        load_config(env_file=None, environ={"TW_DB_PORT": "abc"})


def test_invalid_log_level_raises():
    with pytest.raises(ConfigError):
        load_config(env_file=None, environ={"TW_LOG_LEVEL": "LOUD"})
