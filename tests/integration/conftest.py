"""Fixtures for the tests that run the Lambda handlers on SQS events."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from music_catalog_cog import worker


@pytest.fixture
def reported(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """The run finding the worker posts, recorded instead of sent."""
    fake = MagicMock()
    monkeypatch.setattr(worker, "post_run_finding", fake)
    return fake


@pytest.fixture
def flows(monkeypatch: pytest.MonkeyPatch, reported: MagicMock) -> dict[str, MagicMock]:
    """Replace every flow; the tests are about routing, not the flows."""
    fakes = {mode: MagicMock(name=mode) for mode in worker.MODES}
    monkeypatch.setattr(worker, "MODES", fakes)
    return fakes
