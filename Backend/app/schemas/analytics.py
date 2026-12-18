from pydantic import BaseModel


class ReconciliationAnalyticsResponse(BaseModel):
    total_runs: int
    total_records_processed: int
    matched_records: int
    mismatched_records: int
    missing_gateway_records: int
    missing_settlement_records: int
    duplicate_records: int
    unknown_gateway_records: int
    unknown_settlement_records: int
    avg_run_duration_seconds: float | None
    avg_records_per_run: float


class ExceptionAnalyticsResponse(BaseModel):
    total_exceptions: int
    open_exceptions: int
    investigating_exceptions: int
    resolved_exceptions: int
    dismissed_exceptions: int
    recurring_exceptions: int
    severity_distribution: dict[str, int]
    exception_type_distribution: dict[str, int]


class AnalyticsOverviewResponse(BaseModel):
    reconciliation: ReconciliationAnalyticsResponse
    exceptions: ExceptionAnalyticsResponse
