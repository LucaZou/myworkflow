"""Bundled task definitions."""

# Importing modules ensures tasks are registered via decorators
from . import common  # noqa: F401
from . import file_ops  # noqa: F401
from . import git_ops  # noqa: F401
from . import network_ops  # noqa: F401
from . import data_ops  # noqa: F401
from . import system_ops  # noqa: F401

__all__ = ["common", "file_ops", "git_ops", "network_ops", "data_ops", "system_ops"]
