"""Kisnt KN85 control: open-source cross-platform configurator."""

__version__ = "0.1.0"


def main() -> None:
    from .app import main as _main
    _main()
