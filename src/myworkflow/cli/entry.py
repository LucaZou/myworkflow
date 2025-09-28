from __future__ import annotations

import sys

from .interactive import run_interactive
from .main import app


def main() -> None:
    """Entry point for the `mw` executable.

    当提供命令行参数时，直接交给 Typer 解析；
    否则进入交互式 shell（增强版）。
    """

    if len(sys.argv) > 1:
        app(prog_name="mw")
    else:
        run_interactive()


__all__ = ["main"]
