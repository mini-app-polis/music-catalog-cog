"""Infra's handler names reach music_catalog_cog's handlers.

The functions' handlers in mini-app-polis/infra still say ``deejay_cog``;
the ``deejay_cog`` package in this build keeps them working until infra
points the functions at ``music_catalog_cog``.
"""

from __future__ import annotations

import importlib

import pytest


@pytest.mark.parametrize("module", ["library_worker", "intake_worker", "fingerprint"])
def test_each_shim_handler_is_the_music_catalog_cog_one(module: str) -> None:
    shim = importlib.import_module(f"deejay_cog.{module}")
    real = importlib.import_module(f"music_catalog_cog.{module}")

    assert shim.lambda_handler is real.lambda_handler
