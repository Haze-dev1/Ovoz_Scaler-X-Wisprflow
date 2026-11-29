from datetime import date, datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StrictInt, StringConstraints, model_validator
from typing_extensions import Required, TypedDict

Key = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[\w.:/-]+$")]
RecordID = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
ShortText = Annotated[str, Field(min_length=1, max_length=500)]
ConsentState = Literal['unknown', 'granted', 'refused', 'withdrawn']
Role = Literal['family', 'asha', 'doctor']
Mode = Literal['demo', 'live']
Origin = Literal['manual', 'scheduled', 'scenario']
Lifecycle = Literal['pending', 'in_progress', 'partial', 'completed']
Outcome = Literal['completed', 'busy', 'no_answer', 'wrong_person', 'refused', 'disconnected', 'failed']
Severity = Literal['normal', 'warning', 'red']
Speaker = Literal['patient', 'assistant', 'operator', 'system']
DoseReason = Literal['forgot', 'ran_out', 'side_effect', 'cost', 'felt_not_needed', 'unknown']
ReadingState = Literal['candidate', 'unmeasured', 'unclear']
Number = Annotated[StrictInt, Field(gt=0, le=999)]


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Recipient(Model):
    role: Role
    name: str


class Prescription(Model):
    id: str
    medicine: str
    description: str
    routine: str
    local_time: str


class Patient(Model):
    id: str
    name: str
    age: int
    location: str
    timezone: str
    synthetic: bool
    routine_time: str
    consent_state: ConsentState
    consent_script_version: str | None
    consent_at: datetime | None
    consent_event_id: RecordID | None
    recipients: list[Recipient]
    dose_schedule: list[Prescription]


class CreateCheckIn(Model):
    patient_id: Key
    local_date: date
    origin: Origin
    mode: Mode = 'demo'
    scenario_run_id: Key | None = None

    @model_validator(mode='after')
    def validate_scenario(self):
        if (self.origin == 'scenario') != (self.scenario_run_id is not None):
            raise ValueError('scenario_run_id is required only for scenario check-ins')
        return self


class CreatedCheckIn(CreateCheckIn):
    id: RecordID
    initial_attempt_id: RecordID
    created_at: datetime


class DoseOpportunity(Model):
    id: RecordID
    prescription_id: str
    medicine: str
    description: str
    routine: str
    due_at: datetime


class Attempt(Model):
    id: RecordID
    number: int
    due_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    provider_call_id: str | None
    outcome: Outcome | None


class CheckInSummary(CreateCheckIn):
    id: RecordID
    lifecycle: Lifecycle
    outcome: Outcome | None
    severity: Severity | None
    rule_reasons: list[str]
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    ended_at: datetime | None


class Dose(Model):
    type: Literal['dose']
    opportunity_id: RecordID
    status: Literal['taken', 'missed', 'unclear']
    reason: DoseReason | None = None

    @model_validator(mode='after')
    def validate_reason(self):
        if (self.status == 'missed') != (self.reason is not None):
            raise ValueError('Only missed doses require a reason; use unknown if not known')
        return self


class Reading(Model):
    type: Literal['reading']
    kind: Literal['glucose', 'bp']
    state: ReadingState
    unit: Literal['mg/dL', 'mmHg']
    value: Number | None = None
    systolic: Number | None = None
    diastolic: Number | None = None
    context: ShortText | None = None

    @model_validator(mode='after')
    def validate_shape(self):
        if self.kind == 'glucose':
            if self.unit != 'mg/dL' or self.systolic is not None or self.diastolic is not None:
                raise ValueError('Glucose uses a scalar in mg/dL')
            has_number = self.value is not None
        else:
            if self.unit != 'mmHg' or self.value is not None:
                raise ValueError('BP uses components in mmHg')
            has_number = self.systolic is not None or self.diastolic is not None
        if (self.state == 'candidate') != has_number:
            raise ValueError('Only a candidate can carry a numeric observation')
        return self

    def can_confirm(self) -> bool:
        return self.state == 'candidate' and (self.kind == 'glucose' or
            (self.systolic is not None and self.diastolic is not None))


class Confirmation(Model):
    type: Literal['reading_confirmation']
    candidate_event_id: RecordID


class Symptom(Model):
    type: Literal['symptom']
    symptom: ShortText
    reported: StrictBool | None  # null is unclear, not a denial


class Mood(Model):
    type: Literal['mood']
    report: ShortText | None


class Utterance(Model):
    type: Literal['utterance']
    text: Annotated[str, Field(min_length=1, max_length=2000)]


class Consent(Model):
    type: Literal['consent']
    state: ConsentState
    script_version: Key


class AttemptStarted(Model):
    type: Literal['attempt_started']


class CallOutcome(Model):
    type: Literal['call_outcome']
    outcome: Outcome


DialogueStep = Literal['identity', 'consent', 'dose', 'missed_reason', 'glucose_measured',
    'glucose_value', 'glucose_confirm', 'bp_measured', 'bp_value', 'bp_confirm',
    'dizziness', 'chest_pain', 'breathlessness', 'swelling', 'mood', 'red', 'red_bp_confirm', 'closed']


class FollowUp(Model):
    type: Literal['follow_up']
    reason: Literal['unclear', 'medical_question']
    step: DialogueStep


class DialogueCheckpoint(Model):
    type: Literal['dialogue_checkpoint']
    fingerprint: str
    step: DialogueStep
    identified: bool
    failures: Annotated[int, Field(ge=0, le=2)]
    opportunity_id: RecordID | None = None
    prompt_count: Annotated[int, Field(ge=0)]



Payload = Annotated[
    Dose | Reading | Confirmation | Symptom | Mood | Utterance | Consent | AttemptStarted | CallOutcome |
    FollowUp | DialogueCheckpoint, Field(discriminator='type'),
]


class AppendEvent(Model):
    source: Key
    source_event_id: Key
    speaker: Speaker
    occurred_at: AwareDatetime
    attempt_id: RecordID | None = None
    corrects_event_id: RecordID | None = None
    payload: Payload

    @model_validator(mode='after')
    def validate_relationship_shape(self):
        self.occurred_at = self.occurred_at.astimezone(timezone.utc)
        if self.corrects_event_id is not None and not isinstance(self.payload, (Dose, Reading)):
            raise ValueError('Only a replacement dose or reading observation can correct an event')
        if isinstance(self.payload, Confirmation) and self.speaker != 'patient':
            raise ValueError('Reading confirmation requires explicit patient agreement')
        if isinstance(self.payload, (AttemptStarted, CallOutcome)) and self.attempt_id is None:
            raise ValueError('Call lifecycle events require an attempt_id')
        return self


class SavedEvent(AppendEvent):
    id: RecordID
    check_in_id: RecordID
    sequence: int
    recorded_at: datetime


class CurrentReading(Model):
    kind: Literal['glucose', 'bp']
    state: ReadingState | Literal['confirmed']
    source_event_id: RecordID
    confirmation_event_id: RecordID | None
    candidate: Reading


class CurrentDose(DoseOpportunity):
    response: Dose | None
    source_event_id: RecordID | None


class DoseCounts(TypedDict):
    taken: int
    missed: int
    unclear: int
    unanswered: int


class MissedDoseSummary(TypedDict):
    medicine: str
    routine: str
    reason: DoseReason


class ReadingPreview(TypedDict, total=False):
    state: Required[Literal['confirmed', 'candidate', 'unclear', 'unmeasured', 'not_asked']]
    unit: Literal['mg/dL', 'mmHg']
    value: int
    systolic: int
    diastolic: int
    context: str


SymptomState = Literal['reported', 'denied', 'unclear', 'not_asked']


class ActionPayload(TypedDict, total=False):
    outcome: Outcome
    due: int
    doses: DoseCounts
    missed: list[MissedDoseSummary]
    readings: dict[str, ReadingPreview]
    symptoms: dict[str, SymptomState]
    reasons: list[str]
    attempts: int


class RecipientAction(Model):
    action_key: str
    incident_id: RecordID | None
    recipient_role: Role
    purpose: str
    mode: Mode
    status: Literal['created', 'simulated', 'attempted', 'delivered', 'failed', 'cancelled']
    provider_id: str | None
    failure_reason: str | None
    created_at: datetime
    updated_at: datetime
    payload: ActionPayload


class IncidentReceipt(Model):
    id: RecordID
    kind: Literal['acknowledged', 'resolved']
    actor: str
    method: str
    occurred_at: datetime
    note: str | None


class IncidentEvidence(Model):
    event_id: RecordID
    reason: str


class Incident(Model):
    id: RecordID
    check_in_id: RecordID
    source_event_id: RecordID
    rule_reasons: list[str]
    created_at: datetime
    handoff_state: str
    acknowledgement_due_at: datetime
    accelerated_demo: bool
    acknowledgement: IncidentReceipt | None
    resolution: IncidentReceipt | None
    evidence: list[IncidentEvidence]


class FollowUpTask(Model):
    id: RecordID
    check_in_id: RecordID
    patient_id: Key
    reason: str
    priority: str
    state: Literal['open', 'completed']
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    completed_by: str | None
    completion_note: str | None


class CompleteTask(Model):
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ResolveIncident(Model):
    pass


class CheckInDetail(CheckInSummary):
    attempts: list[Attempt]
    events: list[SavedEvent]
    doses: list[CurrentDose]
    readings: list[CurrentReading]
    actions: list[RecipientAction]
