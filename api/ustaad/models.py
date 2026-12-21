"""Data types shared by the stores, the engine and the API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Text = dict[str, str]
"""Text by language code. English ("en") is always present."""

Severity = Literal["stop", "soon", "plan"]
Outcome = Literal["fixed", "not_fixed", "handover"]


class Region(BaseModel):
    id: str
    name: str


class Workshop(BaseModel):
    id: str
    name: str
    region: str
    kind: Literal["dealer", "mobile", "independent"]


class Variant(BaseModel):
    id: str
    model: str
    name: str
    tags: list[str]
    planned: bool = False


class Symptom(BaseModel):
    id: str
    name: Text
    words: dict[str, list[str]]
    check_first: str | None = None
    """This check must say "no" before anybody runs the engine."""


class FaultCode(BaseModel):
    code: str
    name: str


class Check(BaseModel):
    id: str
    ask: Text
    how: str
    minutes: int
    runs_engine: bool = False
    """The engine is started, turned or already running during this check."""


class SafetyItem(BaseModel):
    id: str
    text: Text


class Part(BaseModel):
    id: str
    name: str
    price: int
    reman_price: int | None = None


class Repair(BaseModel):
    minutes: int
    parts: list[str]
    tools: list[str]
    steps: list[str]


class Fault(BaseModel):
    id: str
    name: Text
    owner: str
    system: str
    component: str
    applies: str
    severity: Severity
    rate: float
    hv: bool = False
    symptoms: dict[str, float]
    dtcs: dict[str, float]
    checks: dict[str, float]
    repair: Repair


class Knowledge(BaseModel):
    """Everything the engine knows, read from the graph once at start-up."""

    regions: dict[str, Region]
    workshops: dict[str, Workshop]
    variants: dict[str, Variant]
    symptoms: dict[str, Symptom]
    dtcs: dict[str, FaultCode]
    checks: dict[str, Check]
    safety: dict[str, SafetyItem]
    parts: dict[str, Part]
    faults: dict[str, Fault]

    def faults_for(self, variant_id: str) -> list[Fault]:
        tags = self.variants[variant_id].tags
        return [f for f in self.faults.values() if f.applies in tags]

    def symptoms_for(self, variant_id: str) -> list[Symptom]:
        known = {s for f in self.faults_for(variant_id) for s in f.symptoms}
        return [s for s in self.symptoms.values() if s.id in known]


class Case(BaseModel):
    """One closed repair job."""

    id: str
    variant_id: str
    workshop_id: str
    symptoms: list[str] = Field(default_factory=list)
    dtcs: list[str] = Field(default_factory=list)
    fault_id: str | None = None
    outcome: Outcome
    minutes: int = Field(ge=0, le=10_000)
    closed_at: datetime
    source: Literal["demo", "live"] = "live"
    passport_id: str | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=2_000_000)
    mechanic_id: str | None = None


class Mechanic(BaseModel):
    """A person who repairs cars. The record belongs to this person, not to a workshop."""

    id: str
    """Known to the workshops of this person, to mark who did a job."""
    link: str
    """The secret that opens the record. Only the mechanic gets it."""
    name: str
    workshops: list[str] = Field(default_factory=list)
    created_at: datetime


class Passport(BaseModel):
    """The service record of one car. Its id is a secret link. It names no owner."""

    id: str
    variant_id: str
    created_at: datetime
    example: bool = False
    """Made for the example fleet. Such cars do not count in the numbers of a recall."""


BookingStatus = Literal["waiting", "part_ready", "part_ordered", "arrived"]


class Booking(BaseModel):
    """A car on its way to a workshop. The owner is known only by the short code."""

    id: str
    code: str
    workshop_id: str
    variant_id: str
    symptoms: list[str] = Field(default_factory=list)
    dtcs: list[str] = Field(default_factory=list)
    checks: dict[str, Literal["yes", "no"]] = Field(default_factory=dict)
    """Checks that the car has measured."""
    passport_id: str | None = None
    recall_id: str | None = None
    """Set if the car comes because of a recall."""
    status: BookingStatus = "waiting"
    created_at: datetime


class Fleet(BaseModel):
    """Cars that one person looks after. Its id is a secret link to the board."""

    id: str
    name: str
    example: bool = False
    created_at: datetime


class FleetCar(BaseModel):
    """One car of a fleet, with the problems that are not repaired yet."""

    id: str
    key: str
    """The secret that lets the car report. It does not open the board."""
    fleet_id: str
    label: str
    variant_id: str
    passport_id: str
    symptoms: list[str] = Field(default_factory=list)
    dtcs: list[str] = Field(default_factory=list)
    other_codes: list[str] = Field(default_factory=list)
    """Fault codes that the graph does not know."""
    checks: dict[str, Literal["yes", "no"]] = Field(default_factory=dict)
    since: datetime | None = None
    """When the first problem that is still open was seen."""
    seen_at: datetime | None = None
    booking_id: str | None = None


class Notice(BaseModel):
    """A line from the manufacturer to every mechanic who meets this fault on this car."""

    id: str
    variant_id: str
    fault_id: str
    message: Text
    created_at: datetime
    ended_at: datetime | None = None


class Recall(BaseModel):
    """Work that the manufacturer asks for on every car of a model, or of some build months."""

    id: str
    variant_id: str
    fault_id: str
    severity: Severity
    message: Text
    built_from: str | None = None
    built_to: str | None = None
    """Months such as 2026-03, both included."""
    created_at: datetime
    ended_at: datetime | None = None


class RecallResult(BaseModel):
    """What a workshop recorded for one car."""

    recall_id: str
    passport_id: str
    workshop_id: str
    result: Literal["done", "not_affected"]
    at: datetime


class Evidence(BaseModel):
    """Counts from repairs that were confirmed and that held."""

    variant_fault: dict[str, dict[str, int]] = Field(default_factory=dict)
    fault: dict[str, int] = Field(default_factory=dict)
    fault_symptom: dict[str, dict[str, int]] = Field(default_factory=dict)
    fault_dtc: dict[str, dict[str, int]] = Field(default_factory=dict)
