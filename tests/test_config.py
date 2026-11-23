"""Tests for configuration module."""

import os

from e621_downloader.config import AppConfig, get_config


class TestGetConfig:
    def test_returns_appconfig(self):
        cfg = get_config()
        assert isinstance(cfg, AppConfig)

    def test_defaults_when_no_env(self):
        # Save originals
        keys = ["E621_ORIG_USER", "E621_ORIG_KEY", "E621_PROXY",
                "E621_PROXY_ENABLED", "LOCAL_E621_URL", "LOCAL_E621_USER",
                "LOCAL_E621_KEY"]
        originals = {k: os.environ.pop(k, None) for k in keys}

        try:
            cfg = get_config()
            assert cfg.orig_user == ""
            assert cfg.orig_key == ""
            assert cfg.proxy is None
            assert cfg.proxy_enabled is True
            assert cfg.local_url == "http://127.0.0.1:3000"
            assert cfg.local_user == "admin"
            assert cfg.local_key == ""
        finally:
            # Restore
            for k, v in originals.items():
                if v is not None:
                    os.environ[k] = v
                elif k in os.environ:
                    del os.environ[k]

    def test_with_env_vars(self):
        os.environ["E621_ORIG_USER"] = "testuser"
        os.environ["E621_ORIG_KEY"] = "testkey123"
        os.environ["LOCAL_E621_URL"] = "http://localhost:8080"
        os.environ["E621_PROXY"] = "http://127.0.0.1:8080"
        os.environ["E621_PROXY_ENABLED"] = "true"

        try:
            cfg = get_config()
            assert cfg.orig_user == "testuser"
            assert cfg.orig_key == "testkey123"
            assert cfg.proxy == "http://127.0.0.1:8080"
            assert cfg.proxy_enabled is True
            assert cfg.local_url == "http://localhost:8080"
        finally:
            for k in ["E621_ORIG_USER", "E621_ORIG_KEY", "LOCAL_E621_URL",
                       "E621_PROXY", "E621_PROXY_ENABLED"]:
                os.environ.pop(k, None)

    def test_proxy_disabled(self):
        os.environ["E621_PROXY"] = "http://127.0.0.1:8080"
        os.environ["E621_PROXY_ENABLED"] = "false"

        try:
            cfg = get_config()
            assert cfg.proxy is None
            assert cfg.proxy_enabled is False
        finally:
            os.environ.pop("E621_PROXY", None)
            os.environ.pop("E621_PROXY_ENABLED", None)
