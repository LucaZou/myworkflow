"""Bundled task definitions."""

# Importing modules ensures tasks are registered via decorators
from . import common  # noqa: F401
from . import file_ops  # noqa: F401
from . import git_ops  # noqa: F401

__all__ = ["common", "file_ops", "git_ops"]
