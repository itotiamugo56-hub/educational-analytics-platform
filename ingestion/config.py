from dataclasses import dataclass


@dataclass(frozen=True)
class IngestionConfig:
    """
    Configuration for ingestion behavior.
    """

    max_batch_size: int = 1000
    deduplication_enabled: bool = True
    enforce_timestamp_range: bool = True
    min_timestamp: int = 946684800  # Jan 1, 2000
    max_future_skew_sec: int = 300  # 5 min