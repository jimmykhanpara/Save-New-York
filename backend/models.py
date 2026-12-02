"""SQLAlchemy ORM models for Operation: Save New York."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # citizen | coordinator | reporter | responder
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    personnel_id: Mapped[int | None] = mapped_column(ForeignKey("personnel.id", ondelete="SET NULL"), nullable=True)
    oauth_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class Personnel(Base):
    __tablename__ = "personnel"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    department: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    role_type: Mapped[str] = mapped_column(String(64), nullable=False)
    team_size: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    vehicle: Mapped[str] = mapped_column(String(120), nullable=False)
    radio_channel: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Available", index=True)
    active_incident_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    borough: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index("ix_incidents_filter", "merged_into_id", "status", "severity", "borough"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    incident_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="Medium", index=True)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    borough: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    location_text: Mapped[str] = mapped_column(String(240), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    people_affected: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    potential_injuries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    structural_danger: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Reported", index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Citizen")
    reporter_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Citizen Report")
    verifying_authority: Mapped[str | None] = mapped_column(String(120), nullable=True)
    assigned_department: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    assigned_personnel_id: Mapped[int | None] = mapped_column(ForeignKey("personnel.id", ondelete="SET NULL"), nullable=True)
    official_contact: Mapped[str | None] = mapped_column(String(120), nullable=True)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    merged_into_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    reported_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    verified_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dispatched_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accepted_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    on_scene_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolved_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    media_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    logs: Mapped[list["IncidentLog"]] = relationship(
        "IncidentLog", back_populates="incident", cascade="all, delete-orphan", order_by="IncidentLog.created_at.desc()"
    )


class IncidentLog(Base):
    __tablename__ = "incident_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="logs")
