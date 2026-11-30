"""Tests for AWS Lambda entrypoint behavior used by Step Functions."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

from bigtree.entrypoints import lambda_analyze, lambda_transform
from bigtree.ingestion import handler as ingestion_handler


def test_ingestion_lambda_uses_s3_coordinates_key_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_run_ingestion_pipeline(**kwargs: Any) -> dict[str, Any]:
        captured.update(kwargs)
        return {"summary": {}}

    monkeypatch.setenv("S3_COORDINATES_KEY", "spatial/district_coordinates.csv")
    monkeypatch.setattr(ingestion_handler, "run_ingestion_pipeline", fake_run_ingestion_pipeline)

    result = ingestion_handler.lambda_handler({"bucket_name": "test-bucket"}, None)

    assert result["statusCode"] == 200
    assert captured["s3_coordinates_key"] == "spatial/district_coordinates.csv"


def test_transform_lambda_fails_when_no_weather_files_exist(monkeypatch: pytest.MonkeyPatch) -> None:
    class EmptyStorage:
        def list_keys(self, prefix: str) -> list[str]:
            return []

    monkeypatch.setattr(lambda_transform, "S3StorageAdapter", lambda **kwargs: EmptyStorage())

    with pytest.raises(FileNotFoundError, match="No weather files found"):
        lambda_transform.lambda_handler({"bucket_name": "test-bucket"}, None)


def test_analysis_lambda_propagates_empty_curated_csv_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingAnalysisUseCase:
        def __init__(self, storage: object) -> None:
            pass

        def execute(self, **kwargs: Any) -> None:
            raise pd.errors.EmptyDataError("No columns to parse from file")

    monkeypatch.setattr(lambda_analyze, "AnalyzeResearchQuestionsUseCase", FailingAnalysisUseCase)

    with pytest.raises(pd.errors.EmptyDataError, match="No columns to parse from file"):
        lambda_analyze.lambda_handler({"bucket_name": "test-bucket"}, None)
