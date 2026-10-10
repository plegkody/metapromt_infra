"""Shared, reusable helpers for the metapromt_infra repository.

This package groups logic that is common to every managed server: locating and
reading per-server environment files, and (later) other infrastructure helpers.
Tools under ``tools/`` import from here.

Import the environment helpers through their module to keep the namespace
explicit: ``from common import env as envlib``.
"""
