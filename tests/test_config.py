"""Tests for crew config module."""

from pathlib import Path

from crew.config import get_config_dir, get_data_dir


def test_config_dir_returns_path() -> None:
    """Config dir should be a Path containing 'crew'."""
    result = get_config_dir()
    assert isinstance(result, Path)
    assert "crew" in str(result)


def test_data_dir_returns_path() -> None:
    """Data dir should be a Path containing 'crew'."""
    result = get_data_dir()
    assert isinstance(result, Path)
    assert "crew" in str(result)
