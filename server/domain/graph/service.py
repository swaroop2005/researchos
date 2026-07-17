import json
import math
import re
import uuid
from typing import Any

from pymatgen.core import Composition
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.claims.service import convert_energy
from server.domain.ontology import canonical_property as canonical_property_id, canonical_unit, comparable_property_ids, comparison_transform, conditions_are_compatible, conflict_noise_floor
from server.domain.sources.service import emit_event


def material_mention(fields: dict[str, Any], claim_text: str) -> str | None:
    material = fields.get("material")
    if isinstance(material, dict):
        material = material.get("mention") or material.get("name")
    if isinstance(material, str) and material.strip():
        return material.strip()
    match = re.search(r"\b(?:[A-Z][a-z]?\d*){2,}\b", claim_text)
    return match.group(0) if match else None


def canonical_material(mention: str) -> str:
    aliases = {"magnesium hydride": "MgH2", "β-mgh2": "MgH2", "beta-mgh2": "MgH2"}
    compact = mention.replace("₂", "2").strip()
    if compact.lower() in aliases:
        return aliases[compact.lower()]
    # Extraction should emit MgH2 as the base material and place catalysts or
    # loadings in conditions. This defensive fallback keeps old/manual claims
    # from splitting the same MgH2 system into separate graph entities.
    if re.search(r"(?:^|[^A-Za-z0-9])(?:β-)?MgH2(?:$|[^A-Za-z0-9])", compact, re.IGNORECASE):
        return "MgH2"
    try:
        return Composition(compact).reduced_formula
    except Exception:
        return compact


def canonical_property(fields: dict[str, Any]) -> str | None:
    property_value = fields.get("property")
    if isinstance(property_value, dict):
        property_value = property_value.get("name") or property_value.get("canonical_name")
    if not isinstance(property_value, str):
        return None
    return canonical_property_id(property_value)


async def entity(session: AsyncSession, project_id: str, entity_type: str, canonical_name: str, aliases: list[str] | None = None) -> tuple[str, bool]:
    row = (await session.execute(text("""select id::text from entities where project_id=cast(:project_id as uuid)
        and entity_type=:entity_type and canonical_name=:name and merged_into is null"""), {"project_id": project_id, "entity_type": entity_type, "name": canonical_name})).mappings().first()
    if row:
        return row["id"], False
    entity_id = str(uuid.uuid4())
    await session.execute(text("""insert into entities (id, project_id, entity_type, canonical_name, ext, created_by)
       values (cast(:id as uuid), cast(:project_id as uuid), :entity_type, :name, '{}'::jsonb, 'agent:cartographer')"""), {"id": entity_id, "project_id": project_id, "entity_type": entity_type, "name": canonical_name})
    for alias in aliases or []:
        await session.execute(text("insert into entity_aliases (entity_id, alias) values (cast(:id as uuid), :alias) on conflict do nothing"), {"id": entity_id, "alias": alias})
    await emit_event(session, project_id, "entity.created", "agent:cartographer", "entity", entity_id, {"canonical_name": canonical_name, "entity_type": entity_type})
    return entity_id, True


def numeric_value(fields: dict[str, Any]) -> tuple[float, str, float | None] | None:
    try:
        return float(fields["value"]), canonical_unit(fields["unit"]), float(fields["uncertainty"]) if fields.get("uncertainty") is not None else None
    except (KeyError, TypeError, ValueError):
        return None


def comparable_values(left: tuple[float, str, float | None], right: tuple[float, str, float | None]) -> tuple[float, float, float | None, float | None] | None:
    value_a, unit_a, uncertainty_a = left
    value_b, unit_b, uncertainty_b = right
    unit_a, unit_b = canonical_unit(unit_a), canonical_unit(unit_b)
    if unit_a != unit_b:
        if {unit_a, unit_b} == {"kJ/mol_H2", "eV"}:
            value_b = convert_energy(value_b, unit_b, unit_a)
            if uncertainty_b is not None:
                uncertainty_b = convert_energy(uncertainty_b, unit_b, unit_a)
        else:
            return None
    return value_a, value_b, uncertainty_a, uncertainty_b


def apply_transform(value: float, transform: str) -> float | None:
    if transform == "identity":
        return value
    if transform == "negate":
        return -value
    return None


async def match_conflicts(session: AsyncSession, project_id: str, claim_id: str, material_id: str, fields: dict[str, Any]) -> int:
    candidate = numeric_value(fields)
    candidate_property = fields.get("property")
    if not candidate or not isinstance(candidate_property, str):
        return 0
    rows = (await session.execute(text("""select id::text, fields from claims where project_id=cast(:project_id as uuid)
       and id != cast(:claim_id as uuid) and status != 'rejected' and fields->>'material_entity_id'=:material_id
       and fields->>'property'=any(cast(:properties as text[]))"""), {"project_id": project_id, "claim_id": claim_id, "material_id": material_id, "properties": list(comparable_property_ids(candidate_property))})).mappings().all()
    created = 0
    for row in rows:
        previous = numeric_value(row["fields"])
        if not previous:
            continue
        previous_property = str(row["fields"].get("property"))
        if not conditions_are_compatible(fields.get("conditions"), row["fields"].get("conditions"), candidate_property, previous_property):
            continue
        transform = comparison_transform(candidate_property, previous_property)
        if transform == "incompatible":
            continue
        comparable = comparable_values(candidate, previous)
        if not comparable:
            continue
        current, prior, current_sigma, prior_sigma = comparable
        transformed_prior = apply_transform(prior, transform)
        if transformed_prior is None:
            continue
        prior = transformed_prior
        if abs(current - prior) < conflict_noise_floor(candidate_property, candidate[1]):
            continue
        relative = abs(current - prior) / max(abs(current), abs(prior), 1e-9)
        sigma_conflict = current_sigma is not None and prior_sigma is not None and abs(current - prior) > 2 * math.sqrt(current_sigma**2 + prior_sigma**2)
        if relative <= 0.15 and not sigma_conflict:
            continue
        existing = await session.scalar(text("""select count(*) from conflicts where project_id=cast(:project_id as uuid)
           and ((claim_a=cast(:a as uuid) and claim_b=cast(:b as uuid)) or (claim_a=cast(:b as uuid) and claim_b=cast(:a as uuid)))"""), {"project_id": project_id, "a": claim_id, "b": row["id"]})
        if existing:
            continue
        conflict_id = str(uuid.uuid4())
        delta = {"relative": relative, "value_a": current, "value_b": prior, "unit": candidate[1]}
        await session.execute(text("""insert into conflicts (id, project_id, claim_a, claim_b, kind, delta) values
          (cast(:id as uuid), cast(:project_id as uuid), cast(:a as uuid), cast(:b as uuid), 'numeric_disagreement', cast(:delta as jsonb))"""), {"id": conflict_id, "project_id": project_id, "a": claim_id, "b": row["id"], "delta": json.dumps(delta)})
        await session.execute(text("""update relations set conflict=true where id in
          (select relation_id from relation_evidence where claim_id in (cast(:a as uuid), cast(:b as uuid)))"""), {"a": claim_id, "b": row["id"]})
        await emit_event(session, project_id, "conflict.created", "system", "conflict", conflict_id, {"claim_a": claim_id, "claim_b": row["id"], "relative_delta": relative})
        created += 1
    return created


async def materialize_claim(session: AsyncSession, project_id: str, claim_id: str) -> None:
    claim = (await session.execute(text("""select id::text, source_id::text, claim_type, text, fields, status from claims
       where id=cast(:claim_id as uuid) and project_id=cast(:project_id as uuid)"""), {"claim_id": claim_id, "project_id": project_id})).mappings().first()
    if not claim or claim["status"] == "rejected" or claim["claim_type"] != "measurement":
        return
    fields = dict(claim["fields"] or {})
    mention, property_name = material_mention(fields, claim["text"]), canonical_property(fields)
    if not mention or not property_name or property_name == "UNMAPPABLE" or "property_unit_mismatch" in fields.get("flags", []):
        return
    material_name = canonical_material(mention)
    material_id, _ = await entity(session, project_id, "Material", material_name, [mention])
    property_id, _ = await entity(session, project_id, "Property", property_name)
    fields.update({"material_entity_id": material_id, "property_entity_id": property_id})
    await session.execute(text("update claims set fields=cast(:fields as jsonb) where id=cast(:id as uuid)"), {"fields": json.dumps(fields), "id": claim_id})
    qualifiers = {key: fields.get(key) for key in ("value", "unit", "uncertainty", "conditions", "method_class") if fields.get(key) is not None}
    relation = (await session.execute(text("""insert into relations (project_id, src, dst, predicate, qualifiers, evidence_count)
       values (cast(:project_id as uuid), cast(:src as uuid), cast(:dst as uuid), 'has_property', cast(:qualifiers as jsonb), 0)
       on conflict (project_id, src, dst, predicate, qualifiers) do update set predicate=excluded.predicate returning id::text"""), {"project_id": project_id, "src": material_id, "dst": property_id, "qualifiers": json.dumps(qualifiers)})).mappings().first()
    evidence = await session.execute(text("insert into relation_evidence (relation_id, claim_id) values (cast(:relation_id as uuid), cast(:claim_id as uuid)) on conflict do nothing"), {"relation_id": relation["id"], "claim_id": claim_id})
    if evidence.rowcount:
        await session.execute(text("update relations set evidence_count=evidence_count+1 where id=cast(:id as uuid)"), {"id": relation["id"]})
    await emit_event(session, project_id, "relation.updated", "agent:cartographer", "relation", relation["id"], {"claim_id": claim_id, "claim_status": claim["status"]})
    conflicts = await match_conflicts(session, project_id, claim_id, material_id, fields)
    await emit_event(session, project_id, "graph.updated", "agent:cartographer", "relation", relation["id"], {"claim_id": claim_id, "conflicts": conflicts})
