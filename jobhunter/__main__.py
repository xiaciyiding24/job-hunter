# -*- coding: utf-8 -*-
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# No logging: `python -m jobhunter` is equivalent to the CLI entry point, whose output
# contract is documented in cli.py. This file exists only so the module can be run
# without installing a console script.
