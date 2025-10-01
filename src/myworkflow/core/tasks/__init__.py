"""Bundled task definitions."""

# Importing modules ensures tasks are registered via decorators
from . import (
    common,  # noqa: F401
    data_ops,  # noqa: F401
    file_ops,  # noqa: F401
    git_ops,  # noqa: F401
    llm,  # noqa: F401
    mcp,  # noqa: F401
    network_ops,  # noqa: F401
    system_ops,  # noqa: F401
)

__all__ = ["common", "file_ops", "git_ops", "network_ops", "data_ops", "system_ops", "mcp", "llm"]
