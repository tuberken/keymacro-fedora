#!/usr/bin/env python3
"""Entry point for KeyMacro."""

import sys

from keymacro.app import KeyMacroApp


def main() -> int:
    app = KeyMacroApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
