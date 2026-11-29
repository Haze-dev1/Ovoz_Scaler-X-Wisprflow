"""Transport-independent turns over the shared records transaction."""

import json
import sqlite3
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field, model_validator

import records
from record_models import (
    AppendEvent, CheckInDetail, DialogueCheckpoint, DialogueStep, DoseReason, Key, Model,
    Number, Outcome, RecordID, SavedEvent, ShortText,
)

SOURCE = 'hindi-dialogue'
SCRIPT = json.loads((Path(__file__).resolve().parents[1] / 'scripts/hi.json').read_text(encoding='utf-8'))
RED_SYMPTOMS = {'chest_pain', 'breathlessness', 'fainting', 'stroke_signs'}
HINDI_DIGITS = str.maketrans('0123456789', '०१२३४५६७८९')
ROUTINES = {'before breakfast': 'नाश्ते से पहले', 'after tea': 'चाय के बाद',
            'after breakfast': 'नाश्ते के बाद', 'after dinner': 'रात के खाने के बाद'}
APPEARANCES = {'safed lambi goli': 'सफ़ेद लंबी गोली', 'choti gulabi goli': 'छोटी गुलाबी गोली',
               'peeli goli': 'पीली गोली'}
SYMPTOM_STEPS = ('dizziness', 'chest_pain', 'breathlessness', 'swelling')


class Signal(Model):
    kind: Literal['start', 'yes', 'no', 'unclear', 'withdraw', 'disconnect']


class MissedReason(Model):
    kind: Literal['missed_reason']
    reason: DoseReason


class Glucose(Model):
    kind: Literal['glucose']
    value: Number
    context: ShortText | None = None


class BloodPressure(Model):
    kind: Literal['bp']
    systolic: Number | None = None
    diastolic: Number | None = None

    @model_validator(mode='after')
    def require_component(self):
        if self.systolic is None and self.diastolic is None:
            raise ValueError('Report at least one BP component')
        return self


class RedSymptom(Model):
    kind: Literal['red_symptom']
    symptom: Literal['chest_pain', 'breathlessness', 'fainting', 'stroke_signs']


class MoodReport(Model):
    kind: Literal['mood']
    report: ShortText


class MedicalQuestion(Model):
    kind: Literal['medical_question']
    missed_reason: DoseReason | None = None


Observation = Annotated[Signal | MissedReason | Glucose | BloodPressure | RedSymptom | MoodReport |
                        MedicalQuestion, Field(discriminator='kind')]


class Turn(Model):
    attempt_id: RecordID
    key: Key
    after_turn_id: RecordID | None = None
    observation: Observation
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)] | None = None


class TurnResult(Model):
    turn_id: RecordID
    step: DialogueStep
    prompts: list[str]


def is_managed(db: sqlite3.Connection, check_in_id: str) -> bool:
    return db.execute(f'''SELECT 1 {records.VISIBLE_CHECK_INS} AND c.id = ? AND EXISTS (
        SELECT 1 FROM events WHERE check_in_id = c.id AND source = ?)''',
        (check_in_id, SOURCE)).fetchone() is not None


def event_digest(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def spoken(value: int) -> str:
    return str(value).translate(HINDI_DIGITS)


def script_line(path: str, **values: str) -> str:
    group, key = path.split('.')
    lines = SCRIPT['interruptions'] if group == 'interruptions' else SCRIPT['steps'][group]
    return lines[key].format(**values)


class Exchange:
    def __init__(self, db: sqlite3.Connection, detail: CheckInDetail, turn: Turn, now: datetime,
                 event_key: str, previous: DialogueCheckpoint | None):
        self.db, self.detail, self.turn, self.now, self.event_key = db, detail, turn, now, event_key
        self.step: DialogueStep = previous.step if previous else 'identity'
        self.failures = previous.failures if previous else 0
        self.identified = previous.identified if previous else False
        self.opportunity_id = previous.opportunity_id if previous else None
        self.events: list[SavedEvent] = []
        self.prompts: list[str] = []

    def save(self, speaker: str, event_type: str, /, *, corrects: str | None = None, **fields) -> SavedEvent:
        event = records.append_event(self.db, self.detail.id, AppendEvent(
            source=SOURCE, source_event_id=f'{self.event_key}:{len(self.events)}', attempt_id=self.turn.attempt_id,
            speaker=speaker, occurred_at=self.now, corrects_event_id=corrects, payload={'type': event_type, **fields}),
            self.now, mode=self.detail.mode)
        self.events.append(event)
        return event

    def line(self, path: str, **values: str) -> None:
        self.prompts.append(script_line(path, **values))

    def end(self, outcome: Outcome, prompt: str | None = None) -> None:
        self.save('system', 'call_outcome', outcome=outcome)
        self.step = 'closed'
        if prompt:
            self.line(prompt)

    def consent(self, state: str) -> None:
        self.save('patient', 'consent', state=state, script_version=str(SCRIPT['version']))

    def red(self, *, early: bool = False) -> None:
        self.step = 'red'
        self.failures = 0
        self.prompts.clear()
        self.line('interruptions.synthetic_early_red' if early else 'interruptions.red')

    def dose(self):
        return next(dose for dose in self.detail.doses if dose.id == self.opportunity_id)

    def next_dose(self) -> None:
        # The current opportunity is already saved by this turn, but detail is its pre-turn snapshot.
        for dose in self.detail.doses:
            if dose.response is None and dose.id != self.opportunity_id:
                self.opportunity_id = dose.id
                self.ask('dose')
                return
        self.opportunity_id = None
        self.next_reading('glucose')

    def next_reading(self, kind: str) -> None:
        if not any(r.kind == kind and r.state == 'confirmed' for r in self.detail.readings):
            self.ask(f'{kind}_measured')
        elif kind == 'glucose':
            self.next_reading('bp')
        else:
            self.ask('dizziness')

    def ask(self, step: DialogueStep) -> None:
        self.step, self.failures = step, 0
        self.repeat()

    def repeat(self) -> None:
        step = self.step
        if step == 'dose':
            dose = self.dose()
            key = ('ask', 'retry', 'retry_yes_no')[self.failures]
            self.line(f'due_dose.{key}', routine=ROUTINES[dose.routine], appearance=APPEARANCES[dose.description])
        elif step in ('identity', 'consent', 'missed_reason'):
            first = {'identity': 'greeting', 'consent': 'request', 'missed_reason': 'ask'}[step]
            self.line(f'{step}.{"retry" if self.failures else first}')
        elif step in ('glucose_value', 'bp_value') and self.failures:
            self.line('readings.repeat_number' if step == 'glucose_value' else 'readings.bp_value')
        elif step in ('glucose_confirm', 'bp_confirm'):
            reading = self.reading_current().candidate
            self.read_back(reading.kind, value=reading.value, systolic=reading.systolic, diastolic=reading.diastolic)
        elif step in ('glucose_measured', 'bp_measured', 'glucose_value', 'bp_value'):
            self.line(f'readings.{step}')
        else:
            self.line(f'symptoms_mood.{step}')

    def reading_current(self):
        return next((r for r in self.detail.readings if r.kind == self.step.split('_')[0]), None)

    def save_reading(self, state: str, **fields) -> SavedEvent:
        kind = self.step.split('_')[0]
        prior = self.reading_current()
        return self.save('patient', 'reading', kind=kind, state=state, unit='mg/dL' if kind == 'glucose' else 'mmHg',
                         corrects=prior.source_event_id if prior else None, **fields)

    def read_back(self, kind: str, *, value=None, systolic=None, diastolic=None) -> None:
        if kind == 'glucose':
            self.line('readings.glucose_read_back', value=spoken(value))
        else:
            self.line('readings.bp_read_back', systolic=spoken(systolic), diastolic=spoken(diastolic))

    def after_reading(self) -> None:
        if self.step.startswith('glucose_'):
            self.next_reading('bp')
        else:
            self.ask('dizziness')

    def after_symptom(self) -> None:
        self.ask((*SYMPTOM_STEPS, 'mood')[SYMPTOM_STEPS.index(self.step) + 1])

    def clarify(self) -> None:
        if self.failures < 2:
            self.failures += 1
            self.repeat()
            return
        step = self.step
        if step in ('identity', 'consent'):
            self.end('failed', 'identity.unverified' if step == 'identity' else 'consent.unconfirmed')
            return
        self.save('system', 'follow_up', reason='unclear', step=step)
        self.line('interruptions.unclear')
        if step == 'dose':
            self.save('patient', 'dose', opportunity_id=self.opportunity_id, status='unclear')
            self.next_dose()
        elif step == 'missed_reason':
            self.next_dose()  # The observed miss is already persisted with reason unknown.
        elif step.startswith(('glucose_', 'bp_')):
            self.save_reading('unclear')
            self.after_reading()
        elif step == 'mood':
            self.save('patient', 'mood', report=None)
            self.end('completed', 'close.thanks')
        else:
            self.save('patient', 'symptom', symptom=step, reported=None)
            self.after_symptom()

    def missed_reason(self, reason: DoseReason) -> None:
        dose = self.dose()
        if reason != 'unknown':
            self.save('patient', 'dose', opportunity_id=dose.id, status='missed', reason=reason,
                      corrects=dose.source_event_id)
        self.next_dose()

    def red_observation(self, observation: Observation, consent_state: str) -> None:
        permitted = self.identified and consent_state == 'granted'
        if observation.kind == 'red_symptom':
            self.save('patient', 'symptom', symptom=observation.symptom, reported=True)
            self.red(early=not permitted)
        elif permitted and isinstance(observation, BloodPressure):
            if observation.systolic is None or observation.diastolic is None:
                raise HTTPException(422, 'Both BP components are required during interruption')
            prior = next((r for r in self.detail.readings if r.kind == 'bp'), None)
            self.save('patient', 'reading', corrects=prior.source_event_id if prior else None,
                      kind='bp', state='candidate', unit='mmHg',
                      systolic=observation.systolic, diastolic=observation.diastolic)
            self.step = 'red_bp_confirm'
            self.read_back('bp', systolic=observation.systolic, diastolic=observation.diastolic)
        elif permitted and self.step == 'red_bp_confirm' and observation.kind in ('yes', 'no', 'unclear'):
            if observation.kind == 'yes' and (self.turn.confidence is None or self.turn.confidence >= 0.8):
                candidate = next(r for r in self.detail.readings if r.kind == 'bp')
                self.save('patient', 'reading_confirmation', candidate_event_id=candidate.source_event_id)
            self.red()
        else:
            raise HTTPException(409, 'Routine dialogue has ended')

    def answer(self, observation: Observation, consent_state: str) -> None:
        step, kind = self.step, observation.kind
        opted_out = consent_state in ('refused', 'withdrawn')
        if kind == 'disconnect':
            self.end('disconnected')
        elif kind == 'withdraw' and self.identified:
            first_call = consent_state == 'unknown'
            if not opted_out:
                self.consent('refused' if first_call else 'withdrawn')
            self.end('refused', 'consent.declined' if first_call else 'interruptions.opt_out')
        elif step in ('red', 'red_bp_confirm') and not opted_out:
            self.red_observation(observation, consent_state)
        elif step == 'closed':
            raise HTTPException(409, 'Routine dialogue has ended')
        elif opted_out and step != 'identity':
            self.end('refused', 'interruptions.opt_out')
        elif kind == 'red_symptom':
            permitted = self.identified and consent_state == 'granted'
            if self.detail.mode == 'live' and not permitted:
                # Do not store the report, imply a handoff, or let later consent route it retroactively.
                self.clarify()
            else:
                self.save('patient', 'symptom', symptom=observation.symptom, reported=True)
                self.red(early=step in ('identity', 'consent'))
        elif kind == 'withdraw':
            self.end('failed', 'identity.unverified')
        elif kind == 'unclear' or (self.turn.confidence is not None and self.turn.confidence < 0.8):
            self.clarify()
        elif kind == 'medical_question' and step not in ('identity', 'consent'):
            self.save('system', 'follow_up', reason='medical_question', step=step)
            self.line('interruptions.medical_question')
            if step == 'missed_reason' and observation.missed_reason is not None:
                self.missed_reason(observation.missed_reason)
            else:
                self.repeat()
        elif step == 'identity' and kind == 'yes':
            self.identified = True
            if opted_out:
                self.end('refused', 'interruptions.opt_out')
            elif consent_state == 'granted':
                self.next_dose()
            else:
                self.ask('consent')
        elif step == 'identity' and kind == 'no':
            self.end('wrong_person', 'identity.wrong_person')
        elif step == 'consent' and kind in ('yes', 'no'):
            self.consent('granted' if kind == 'yes' else 'refused')
            if kind == 'yes':
                self.next_dose()
            else:
                self.end('refused', 'consent.declined')
        elif step == 'dose' and kind in ('yes', 'no'):
            self.save('patient', 'dose', opportunity_id=self.opportunity_id,
                      status='taken' if kind == 'yes' else 'missed', reason=None if kind == 'yes' else 'unknown')
            if kind == 'yes':
                self.next_dose()
            else:
                self.ask('missed_reason')
        elif step == 'missed_reason' and kind == 'missed_reason':
            self.missed_reason(observation.reason)
        elif step.endswith('_measured') and kind in ('yes', 'no'):
            if kind == 'yes':
                self.ask(step.replace('_measured', '_value'))
            else:
                self.save_reading('unmeasured')
                self.after_reading()
        elif step in ('glucose_value', 'glucose_confirm', 'bp_value', 'bp_confirm') and kind == step.split('_')[0]:
            fields = observation.model_dump(exclude={'kind'})
            # A third incomplete BP answer is still a real observation, not a complete candidate.
            candidate = self.save_reading('candidate', **fields)
            if kind == 'bp' and (observation.systolic is None or observation.diastolic is None):
                self.step = 'bp_value'
                if self.failures == 2:
                    self.save('system', 'follow_up', reason='unclear', step=self.step)
                    self.save('patient', 'reading', corrects=candidate.id, kind='bp', state='unclear', unit='mmHg')
                    self.line('interruptions.unclear')
                    self.after_reading()
                else:
                    self.failures += 1
                    self.line('readings.bp_fourteen' if observation.systolic == 14 else 'readings.bp_value')
            else:
                self.step, self.failures = f'{kind}_confirm', 0
                self.read_back(kind, **{k: v for k, v in fields.items() if k != 'context'})
        elif step.endswith('_confirm') and kind == 'yes':
            self.save('patient', 'reading_confirmation', candidate_event_id=self.reading_current().source_event_id)
            self.after_reading()
        elif step.endswith('_confirm') and kind == 'no':
            self.ask(step.replace('_confirm', '_value'))
        elif step.endswith('_value') and kind == 'no':
            self.save_reading('unclear')
            self.save('system', 'follow_up', reason='unclear', step=step)
            self.after_reading()
        elif step in SYMPTOM_STEPS and kind in ('yes', 'no'):
            self.save('patient', 'symptom', symptom=step, reported=kind == 'yes')
            if kind == 'yes' and step in RED_SYMPTOMS:
                self.red()
            else:
                self.after_symptom()
        elif step == 'mood' and kind == 'mood':
            self.save('patient', 'mood', report=observation.report)
            self.end('completed', 'close.thanks')
        else:
            raise HTTPException(422, 'Observation does not answer the current prompt')


def handle_turn(db: sqlite3.Connection, check_in_id: str, turn: Turn, now: datetime,
                *, on_events: records.OnEvents | None = None, mode: records.Mode = 'demo') -> TurnResult:
    """Accept one turn in a caller-owned write transaction. Live callers authenticate before entry."""
    detail = records.read_check_in(db, check_in_id, mode=mode)
    attempt = next((a for a in detail.attempts if a.id == turn.attempt_id), None)
    if attempt is None:
        raise HTTPException(422, 'Attempt does not belong to this check-in')

    event_key = event_digest(f'{turn.attempt_id}:{turn.key}')
    fingerprint = event_digest(turn.model_dump_json())
    previous = None
    managed = False
    for saved in reversed(detail.events):
        if not isinstance(saved.payload, DialogueCheckpoint):
            continue
        managed = True
        if saved.attempt_id != attempt.id:
            continue
        if saved.source_event_id.startswith(event_key + ':'):
            if saved.payload.fingerprint != fingerprint:
                raise HTTPException(409, 'Turn key already used with different input')
            prompts = [event.payload.text for event in detail.events[
                saved.sequence - 1 - saved.payload.prompt_count:saved.sequence - 1]]
            return TurnResult(turn_id=saved.id, step=saved.payload.step, prompts=prompts)
        if previous is None:
            previous = saved

    if attempt.ended_at is not None or detail.lifecycle == 'completed':
        raise HTTPException(409, 'Attempt or check-in already finished')
    if not managed and any(event.source != records.WORKER_SOURCE for event in detail.events):
        raise HTTPException(409, 'Check-in already has direct records events')
    if turn.after_turn_id != (previous.id if previous else None):
        raise HTTPException(409, 'Turn does not answer the latest prompt')

    exchange = Exchange(db, detail, turn, now, event_key, previous.payload if previous else None)
    consent_state = records.patient_row(db, detail.patient_id, mode=mode)['consent_state']
    opted_out = consent_state in ('refused', 'withdrawn')
    early = exchange.step in ('identity', 'consent')
    if previous is None:
        if turn.observation.kind != 'start':
            raise HTTPException(422, 'Start the attempt before answering')
        if opted_out:
            raise HTTPException(409, 'Patient has opted out')
        exchange.save('system', 'attempt_started')
        exchange.ask('identity')
    else:
        exchange.answer(turn.observation, consent_state)

    if on_events is not None and (mode == 'demo' or (exchange.identified and not early and consent_state == 'granted')):
        route_red = on_events(db, check_in_id, tuple(exchange.events))
        if route_red and exchange.step not in ('red', 'red_bp_confirm', 'closed'):
            exchange.red(early=early)
    for prompt in exchange.prompts:
        exchange.save('assistant', 'utterance', text=prompt)
    checkpoint = exchange.save('system', 'dialogue_checkpoint', fingerprint=fingerprint, step=exchange.step,
                               identified=exchange.identified,
                               failures=exchange.failures, opportunity_id=exchange.opportunity_id,
                               prompt_count=len(exchange.prompts))
    return TurnResult(turn_id=checkpoint.id, step=exchange.step, prompts=exchange.prompts)
