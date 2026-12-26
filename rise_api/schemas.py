"""Strict request models for identity, case, assignment, and note APIs."""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(StrictModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class UserCreateRequest(StrictModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")
    email: str = Field(min_length=5, max_length=254)
    full_name: str = Field(min_length=2, max_length=160)
    role_slugs: list[str] = Field(default_factory=lambda: ["investigator"], min_length=1, max_length=5)

    @field_validator("email")
    @classmethod
    def valid_email_shape(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized.count("@") != 1 or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("A valid email address is required.")
        return normalized

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("full_name")
    @classmethod
    def valid_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name must not be blank.")
        return normalized

    @field_validator("full_name")
    @classmethod
    def valid_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name must not be blank.")
        return normalized


class UserStatusRequest(StrictModel):
    is_active: bool


class UserRolesRequest(StrictModel):
    role_slugs: list[str] = Field(min_length=1, max_length=5)


class CaseCreateRequest(StrictModel):
    title: str = Field(min_length=3, max_length=200)
    summary: str = Field(min_length=1, max_length=10000)
    category: str = Field(min_length=2, max_length=80)
    priority: Literal["low", "normal", "high", "critical"] = "normal"
    classification: Literal["internal", "restricted", "confidential"] = "internal"
    assigned_to_user_id: UUID | None = None

    @field_validator("title", "summary", "category")
    @classmethod
    def non_blank_case_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Case title, summary, and category must not be blank.")
        return normalized

    @field_validator("title", "summary", "category")
    @classmethod
    def non_blank_case_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Case title, summary, and category must not be blank.")
        return normalized


class CaseUpdateRequest(StrictModel):
    expected_version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=3, max_length=200)
    summary: str | None = Field(default=None, min_length=1, max_length=10000)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    status: Literal["open", "in_progress", "closed", "archived"] | None = None
    priority: Literal["low", "normal", "high", "critical"] | None = None
    classification: Literal["internal", "restricted", "confidential"] | None = None

    @field_validator("title", "summary", "category")
    @classmethod
    def non_blank_update_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Case title, summary, and category must not be blank.")
        return normalized

    @field_validator("title", "summary", "category")
    @classmethod
    def non_blank_update_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Case title, summary, and category must not be blank.")
        return normalized


class AssignmentRequest(StrictModel):
    expected_version: int = Field(ge=1)
    assigned_to_user_id: UUID | None


class NoteCreateRequest(StrictModel):
    body: str = Field(min_length=1, max_length=20000)


class SimulationCommand(StrictModel):
    scenario: dict
    disruption_threshold: float | None = Field(default=None, gt=0, le=1, allow_inf_nan=False)


class ComparisonCommand(StrictModel):
    baseline: dict
    scenario: dict
    disruption_threshold: float | None = Field(default=None, gt=0, le=1, allow_inf_nan=False)
