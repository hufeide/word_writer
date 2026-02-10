"""Configuration for the Report Writer workflow."""

import os
from typing import Optional


class Config:
    """Configuration settings for the Report Writer."""

    VLLM_BASE_URL: str = "http://192.168.1.159:19000"
    VLLM_MULTIMODAL_BASE_URL: str = "http://192.168.1.159:19001/v1"

    MAX_PARALLEL_WORKERS: int = 4
    MAX_RETRIES: int = 3
    RETRY_DELAY: int = 2

    LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO")
    DEBUG_MODE: bool = os.environ.get("DEBUG_MODE", "false").lower() == "true"


config = Config()
