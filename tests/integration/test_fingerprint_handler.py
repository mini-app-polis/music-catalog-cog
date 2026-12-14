"""The fingerprint function's Lambda handler on its SQS events."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import MagicMock

import pytest

from music_catalog_cog import fingerprint as fp
from music_catalog_cog.fingerprint_jobs import FingerprintJobMessage


def _body(**overrides: Any) -> str:
    return FingerprintJobMessage.model_validate(
        {
            "type": "deejay.fingerprint",
            "payload": {"drive_file_id": "f1", "name": "untitled.mp3"},
            **overrides,
        }
    ).model_dump_json()


def _event(body: str, receive: str = "1") -> dict[str, Any]:
    return {
        "Records": [
            {
                "messageId": "m-1",
                "body": body,
                "attributes": {"ApproximateReceiveCount": receive},
            }
        ]
    }


def test_a_message_runs_its_file_under_the_message_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = MagicMock()
    monkeypatch.setattr(fp, "fingerprint", run)

    assert fp.lambda_handler(_event(_body()), None) == {"batchItemFailures": []}
    run.assert_called_once_with("f1", "untitled.mp3", run_id="m-1")


def test_a_failed_run_comes_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fp, "fingerprint", MagicMock(side_effect=RuntimeError("x")))

    result = fp.lambda_handler(_event(_body()), None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "m-1"}]}


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        json.dumps({"type": "deejay.run", "version": 1, "payload": {"mode": "x"}}),
        json.dumps({"type": "deejay.fingerprint", "version": 1, "payload": {}}),
    ],
)
def test_an_unprocessable_message_comes_back_and_is_reported_once(
    monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    reported = MagicMock()
    monkeypatch.setattr(fp, "post_run_finding", reported)
    run = MagicMock()
    monkeypatch.setattr(fp, "fingerprint", run)

    first = fp.lambda_handler(_event(body, "1"), None)
    fp.lambda_handler(_event(body, "2"), None)

    assert first == {"batchItemFailures": [{"itemIdentifier": "m-1"}]}
    run.assert_not_called()
    reported.assert_called_once()
    assert reported.call_args.args[:2] == ("deejay-fingerprint", "ERROR")


def test_settings_that_cannot_load_send_every_record_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(fp, "load_secrets", MagicMock(side_effect=RuntimeError("ssm")))
    run = MagicMock()
    monkeypatch.setattr(fp, "fingerprint", run)

    result = fp.lambda_handler(_event(_body()), None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "m-1"}]}
    run.assert_not_called()
