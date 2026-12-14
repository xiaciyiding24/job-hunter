# -*- coding: utf-8 -*-
"""job-hunter engine: offline, stdlib-only job search toolkit.

The engine never invents a job posting or a candidate fact. It normalises what
the user provides, scores fit with an explainable formula, and produces
deliverables the agent can refine in conversation.
"""
from __future__ import annotations

__version__ = "1.1.0"
__all__ = ["__version__"]


# LOGGING_AND_COMMENTS_DECISIONS
# No logging in the package root: the library must stay silent on import so a stdio
# MCP server or CLI owns stdout/stderr. Versioning lives here as the single source of
# truth that _meta.json, SKILL.md and the manifest are checked against.
