import json
import re
import uuid
from dataclasses import dataclass
from typing import Any

from pint import UnitRegistry
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.ontology import UNMAPPABLE, canonical_property, canonical_unit, normalized_conditions, unit_is_compatible
from server.domain.sources.service import DEV_USER_ID, emit_event

NUMBER = re.compile(r"(?P<value>[+-]?\d+(?:\.\d+)?)\s*(?:±\s*(?P<uncertainty>\d+(?:\.\d+)?))?\s*(?P<unit>kJ\s*(?:mol[−-]?1|/mol(?:_H2)?|mol-1\s*H2)|eV|wt\s*%|°C|degC)", re.IGNORECASE)
UNITS = UnitRegistry()
UNITS.define("mol_H2 = mole")


@dataclass(frozen=True)
class NumericParse:
    value: float
    unit: str
    uncertainty: float | None


def numeric_parse_from_match(match: re.Match[str]) -> NumericParse:
    raw_unit = re.sub(r"\s+", "", match.group("unit").lower()).replace("−", "-")
    unit = "kJ/mol_H2" if raw_unit.startswith("kj") else "degC" if raw_unit in {"°c", "degc"} else "wt%" if raw_unit.startswith("wt") else "eV"
    value = float(match.group("value"))
    pint_unit = {"kJ/mol_H2": "kilojoule / mol_H2", "degC": "degC", "wt%": "percent", "eV": "electron_volt"}[unit]
    UNITS.Quantity(value, pint_unit)  # deterministic parse; invalid units never enter the record.
    return NumericParse(value, unit, float(match.group("uncertainty")) if match.group("uncertainty") else None)


def parse_numeric_quote(quote: str) -> NumericParse | None:
    match = NUMBER.search(quote)
    return numeric_parse_from_match(match) if match else None


def matching_claimed_numeric(quote: str, value: object, unit: object) -> NumericParse | None:
    """Find the model-attributed value rather than assuming the quote's first number."""
    try:
        claimed_value = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    for match in NUMBER.finditer(quote):
        parsed = numeric_parse_from_match(match)
        if parsed.value == claimed_value and canonical_unit(parsed.unit) == canonical_unit(unit):
            return parsed
    return None


def convert_energy(value: float, unit: str, target_unit: str) -> float:
    """Explicit per-H2 conversion; Pint normalizes the molar quantity first."""
    unit, target_unit = canonical_unit(unit), canonical_unit(target_unit)
    if unit == target_unit:
        return value
    if unit == "kJ/mol_H2" and target_unit == "eV":
        joules_per_mol = UNITS.Quantity(value, "kilojoule / mol_H2").to("joule / mole").magnitude
        avogadro = UNITS.Quantity(1, UNITS.avogadro_constant).to("1 / mole").magnitude
        electron_volt = UNITS.Quantity(1, "electron_volt").to("joule").magnitude
        return joules_per_mol / avogadro / electron_volt
    if unit == "eV" and target_unit == "kJ/mol_H2":
        joules_per_particle = UNITS.Quantity(value, "electron_volt").to("joule").magnitude
        avogadro = UNITS.Quantity(1, UNITS.avogadro_constant).to("1 / mole").magnitude
        return joules_per_particle * avogadro / 1000
    raise ValueError(f"Cannot convert {unit} to {target_unit}")


def normalized_span_offsets(chunk_text: str, quote: str) -> tuple[int, int] | None:
    """Locate a whitespace-normalized quote and return offsets in the original chunk.

    PDF extraction often inserts line breaks inside a sentence. The model sees the
    same words but returns ordinary spaces, so an exact substring check would
    falsely flag valid evidence. Only whitespace is normalized: punctuation,
    spelling, and word order must still match exactly.
    """
    normalized_quote = " ".join(quote.split())
    if not normalized_quote:
        return None

    normalized_chunk: list[str] = []
    original_starts: list[int] = []
    original_ends: list[int] = []
    previous_end: int | None = None
    for match in re.finditer(r"\S+", chunk_text):
        if previous_end is not None:
            normalized_chunk.append(" ")
            original_starts.append(previous_end)
            original_ends.append(match.start())
        for offset, character in enumerate(match.group()):
            original_index = match.start() + offset
            normalized_chunk.append(character)
            original_starts.append(original_index)
            original_ends.append(original_index + 1)
        previous_end = match.end()

    start = "".join(normalized_chunk).find(normalized_quote)
    if start < 0:
        return None
    end = start + len(normalized_quote)
    return original_starts[start], original_ends[end - 1]


def validate_span(chunk_text: str, quote: str) -> bool:
    return normalized_span_offsets(chunk_text, quote) is not None


def numeric_value_for_dedup(fields: dict[str, Any]) -> tuple[float, str] | None:
    try:
        return float(fields["value"]), canonical_unit(fields["unit"])
    except (KeyError, TypeError, ValueError):
        return None


def same_measurement_identity(left: dict[str, Any], right: dict[str, Any]) -> bool:
    """Identity used only to merge overlapping extraction claims from one source."""
    return (
        left.get("property") == right.get("property")
        and numeric_value_for_dedup(left) == numeric_value_for_dedup(right)
        and normalized_conditions(left.get("conditions")) == normalized_conditions(right.get("conditions"))
    )


async def duplicate_measurement_claim(session: AsyncSession, source_id: str, fields: dict[str, Any]) -> str | None:
    if fields.get("property") in {None, UNMAPPABLE} or numeric_value_for_dedup(fields) is None:
        return None
    rows = (await session.execute(text("""select id::text, fields from claims
      where source_id=cast(:source_id as uuid) and claim_type='measurement' and status in ('proposed','verified')"""), {"source_id": source_id})).mappings().all()
    for row in rows:
        if same_measurement_identity(fields, dict(row["fields"] or {})):
            return str(row["id"])
    return None


async def create_trace(session: AsyncSession, project_id: str, agent: str, task: str, prompt_version: str, model: str, tier: str, output: dict[str, Any], validation: dict[str, Any], latency_ms: int | None = None, tokens_in: int | None = None, tokens_out: int | None = None) -> str:
    trace_id = str(uuid.uuid4())
    await session.execute(text("""insert into traces (id, project_id, agent, task, prompt_version, model, tier, context_manifest, output, validation, latency_ms, tokens_in, tokens_out)
        values (cast(:id as uuid), cast(:project_id as uuid), :agent, :task, :prompt_version, :model, :tier, '{}'::jsonb, cast(:output as jsonb), cast(:validation as jsonb), :latency_ms, :tokens_in, :tokens_out)"""), {"id": trace_id, "project_id": project_id, "agent": agent, "task": task, "prompt_version": prompt_version, "model": model, "tier": tier, "output": json.dumps(output), "validation": json.dumps(validation), "latency_ms": latency_ms, "tokens_in": tokens_in, "tokens_out": tokens_out})
    return trace_id


async def create_agent_claim(session: AsyncSession, project_id: str, source_id: str, chunk_id: str, candidate: dict[str, Any], trace_id: str) -> str:
    chunk = (await session.execute(text("select text from chunks where id = cast(:id as uuid) and project_id = cast(:project_id as uuid)"), {"id": chunk_id, "project_id": project_id})).mappings().first()
    if not chunk:
        raise ValueError("Claim references a missing chunk")
    span = candidate.get("supporting_span") or {}
    quote = str(span.get("quote", ""))
    offsets = normalized_span_offsets(chunk["text"], quote)
    span_valid = offsets is not None
    fields = dict(candidate.get("fields") or {})
    flags = list(fields.get("flags") or [])
    numeric = parse_numeric_quote(quote)
    if candidate.get("claim_type") == "measurement" and numeric:
        claimed_value, claimed_unit = fields.get("value"), fields.get("unit")
        matched_claimed = matching_claimed_numeric(quote, claimed_value, claimed_unit)
        if claimed_value is not None and matched_claimed is None:
            flags.append("numeric_mismatch")
        selected_numeric = matched_claimed or numeric
        fields.update({"value": selected_numeric.value, "unit": selected_numeric.unit, "uncertainty": selected_numeric.uncertainty})
    property_id = canonical_property(fields.get("property"))
    if property_id:
        fields["property"] = property_id
        if fields.get("unit") is not None:
            fields["unit"] = canonical_unit(fields["unit"], property_id)
    elif fields.get("property"):
        fields["property"] = UNMAPPABLE
        flags.append("property_unmappable")
    if property_id and not unit_is_compatible(property_id, fields.get("unit")):
        flags.append("property_unit_mismatch")
    if not span_valid:
        flags.append("span_invalid")
    fields["flags"] = flags
    fields["entailment_status"] = "unchecked"
    if span_valid and "property_unit_mismatch" not in flags and candidate.get("claim_type") == "measurement":
        duplicate_id = await duplicate_measurement_claim(session, source_id, fields)
        if duplicate_id:
            return duplicate_id
    claim_id = str(uuid.uuid4())
    status = "proposed" if span_valid and "property_unit_mismatch" not in flags else "flagged"
    start, end = offsets if offsets is not None else (-1, -1)
    span = {"chunk_id": chunk_id, "start": start, "end": end, "quote": quote}
    await session.execute(text("""insert into claims (id, project_id, source_id, chunk_id, claim_type, text, fields, supporting_span, confidence, status, trace_id, created_by)
       values (cast(:id as uuid), cast(:project_id as uuid), cast(:source_id as uuid), cast(:chunk_id as uuid), :claim_type, :claim_text, cast(:fields as jsonb), cast(:span as jsonb), :confidence, :status, cast(:trace_id as uuid), 'agent:extractor')"""), {"id": claim_id, "project_id": project_id, "source_id": source_id, "chunk_id": chunk_id, "claim_type": candidate.get("claim_type", "finding"), "claim_text": candidate.get("text", quote), "fields": json.dumps(fields), "span": json.dumps(span), "confidence": candidate.get("confidence", 0.5), "status": status, "trace_id": trace_id})
    await emit_event(session, project_id, "claim.created", "agent:extractor", "claim", claim_id, {"status": status, "source_id": source_id})
    if span_valid:
        from server.domain.graph.service import materialize_claim
        await materialize_claim(session, project_id, claim_id)
    return claim_id


async def transition_claim(session: AsyncSession, project_id: str, claim_id: str, action: str, edits: dict[str, Any] | None = None) -> dict[str, Any]:
    claim = (await session.execute(text("select id::text, status, fields, supporting_span from claims where id = cast(:id as uuid) and project_id = cast(:project_id as uuid) for update"), {"id": claim_id, "project_id": project_id})).mappings().first()
    if not claim:
        raise LookupError("Claim not found")
    if action == "verify" and claim["status"] != "proposed":
        raise ValueError("CLAIM_NOT_PROPOSED")
    fields = dict(claim["fields"] or {})
    fields.update((edits or {}).get("fields") or {})
    status = "verified" if action == "verify" else "rejected" if action == "reject" else claim["status"]
    claim_text = (edits or {}).get("text") or None
    await session.execute(text("""update claims set status=:status, fields=cast(:fields as jsonb), extracted_form=case when :has_edits then jsonb_build_object('fields', claims.fields) else extracted_form end,
      text=coalesce(:claim_text, text), verified_by=case when :status='verified' then cast(:user_id as uuid) else verified_by end, verified_at=case when :status='verified' then now() else verified_at end where id=cast(:id as uuid)"""), {"status": status, "fields": json.dumps(fields), "has_edits": bool(edits), "claim_text": claim_text, "user_id": DEV_USER_ID, "id": claim_id})
    event_type = f"claim.{status}" if action != "edit" else "claim.updated"
    await emit_event(session, project_id, event_type, f"user:{DEV_USER_ID}", "claim", claim_id, {"edits": bool(edits)})
    if action in {"verify", "edit"}:
        from server.domain.graph.service import materialize_claim
        await materialize_claim(session, project_id, claim_id)
    await session.commit()
    return {"id": claim_id, "status": status, "fields": fields}
