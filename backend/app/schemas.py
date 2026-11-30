"""Typed API contracts for the versioned backend endpoints."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response model for the liveness and service health endpoints."""

    status: Literal["ok"] = Field(..., description="Service health status.")
    service: str = Field(..., description="Application name reported by the backend.")
    version: str = Field(..., description="Backend application version.")
    environment: str = Field(..., description="Deployment environment label.")


class LSMStorageStats(BaseModel):
    """Deep detail returned for the in-memory storage engine statistics."""

    memtable_entries: int = Field(..., ge=0)
    immutable_runs: int = Field(..., ge=0)
    run_entries: int = Field(..., ge=0)


class StorageStatus(BaseModel):
    """Storage impact and safety metadata for the current backend foundation."""

    persistent: bool = Field(..., description="Whether storage survives a process restart.")
    sensitive_data_allowed: bool = Field(
        ..., description="Whether sensitive or patient data is allowed in storage."
    )
    stats: LSMStorageStats = Field(..., description="Basic LSM engine statistics.")


class CapabilitiesResponse(BaseModel):
    """Response model for the development foundation capability report."""

    status: Literal["development"] = Field(
        ..., description="Current backend maturity classification."
    )
    capabilities: list[str] = Field(..., description="Implemented foundation capabilities.")
    storage: StorageStatus = Field(..., description="Current storage characteristics.")
    not_implemented: list[str] = Field(
        ..., description="Known missing capabilities and safety gaps."
    )
