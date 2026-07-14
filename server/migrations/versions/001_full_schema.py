"""create ResearchOS lifecycle schema

Revision ID: 001_full_schema
Revises:
"""

from alembic import op

revision = "001_full_schema"
down_revision = None
branch_labels = None
depends_on = None


DDL = r"""
create extension if not exists vector;
create extension if not exists citext;
create extension if not exists pgcrypto;
create or replace function uuid_generate_v7() returns uuid language sql volatile as $$ select gen_random_uuid() $$;

create table users (id uuid primary key, email citext unique not null, name text, prefs jsonb not null default '{}', created_at timestamptz not null default now());
create table projects (id uuid primary key default uuid_generate_v7(), name text not null, research_question text, domain_pack text not null, settings jsonb not null default '{}', created_at timestamptz not null default now());
create table memberships (project_id uuid references projects, user_id uuid references users, role text not null check (role in ('owner','editor','viewer','advisor')), primary key (project_id, user_id));
create table events (id uuid primary key default uuid_generate_v7(), project_id uuid not null references projects, seq bigint generated always as identity, type text not null, actor text not null, object_type text, object_id uuid, payload jsonb not null default '{}', created_at timestamptz not null default now(), published_at timestamptz);
create index on events (project_id, seq);

create table sources (id uuid primary key default uuid_generate_v7(), project_id uuid not null references projects, kind text not null check (kind in ('paper','dataset','patent','webpage','note')), title text not null, authors jsonb, year int, venue text, abstract text, external_ids jsonb not null default '{}', pdf_status text not null default 'none' check (pdf_status in ('none','pending','ready','failed','paywalled')), triage text check (triage in ('include','maybe','exclude')), retracted bool not null default false, created_by text not null, created_at timestamptz not null default now());
create unique index on sources (project_id, (external_ids->>'doi')) where external_ids ? 'doi';
create table source_files (id uuid primary key default uuid_generate_v7(), source_id uuid not null references sources, sha256 text not null, mime text, bytes bigint, storage_key text not null);
create table chunks (id uuid primary key default uuid_generate_v7(), project_id uuid not null, source_id uuid not null references sources, ordinal int not null, section text, text text not null, char_start int, char_end int, is_table bool not null default false, embedding vector(1024), tsv tsvector generated always as (to_tsvector('english', text)) stored);
create index on chunks using hnsw (embedding vector_cosine_ops);
create index on chunks using gin (tsv);
create table claims (id uuid primary key default uuid_generate_v7(), project_id uuid not null, source_id uuid not null references sources, chunk_id uuid references chunks, claim_type text not null, text text not null, fields jsonb not null default '{}', supporting_span jsonb, confidence real, status text not null default 'proposed' check (status in ('proposed','verified','rejected','flagged')), extracted_form jsonb, trace_id uuid, created_by text not null, verified_by uuid references users, verified_at timestamptz, created_at timestamptz not null default now());
create index on claims (project_id, status);
create table entities (id uuid primary key default uuid_generate_v7(), project_id uuid not null, entity_type text not null, canonical_name text not null, ext jsonb not null default '{}', created_by text not null, merged_into uuid references entities, created_at timestamptz not null default now());
create table entity_aliases (entity_id uuid references entities, alias text, primary key (entity_id, alias));
create table relations (id uuid primary key default uuid_generate_v7(), project_id uuid not null, src uuid not null references entities, dst uuid not null references entities, predicate text not null, qualifiers jsonb not null default '{}', evidence_count int not null default 0, conflict bool not null default false, asserted_by_user bool not null default false, unique (project_id, src, dst, predicate, qualifiers));
create table relation_evidence (relation_id uuid references relations, claim_id uuid references claims, primary key (relation_id, claim_id));
create table conflicts (id uuid primary key default uuid_generate_v7(), project_id uuid not null, claim_a uuid references claims, claim_b uuid references claims, kind text not null, delta jsonb, status text not null default 'open' check (status in ('open','resolved','dismissed')));
create table gap_candidates (id uuid primary key default uuid_generate_v7(), project_id uuid not null, detector text not null, statement text not null, elements jsonb not null, evidence_refs jsonb not null default '[]', score real, basis_event_seq bigint, status text not null default 'candidate' check (status in ('candidate','confirmed','dismissed')), dismiss_reason text, trace_id uuid, created_at timestamptz not null default now());
create table hypotheses (id uuid primary key default uuid_generate_v7(), project_id uuid not null, gap_id uuid references gap_candidates, statement text not null, mechanism text, observable jsonb, status text not null default 'draft' check (status in ('draft','active','supported','refuted','inconclusive','abandoned')), priority jsonb, version int not null default 1, trace_id uuid, created_by text not null, created_at timestamptz not null default now());
create table hypothesis_evidence (hypothesis_id uuid references hypotheses, claim_id uuid references claims, stance text not null check (stance in ('supports','contradicts')), primary key (hypothesis_id, claim_id));
create table hypothesis_versions (id uuid primary key default uuid_generate_v7(), hypothesis_id uuid, snapshot jsonb not null, created_at timestamptz not null default now());
create table experiment_plans (id uuid primary key default uuid_generate_v7(), project_id uuid not null, hypothesis_id uuid references hypotheses, template_id text not null, fidelity text not null check (fidelity in ('mock','ml_potential','dft')), parameters jsonb not null, outcome_map jsonb, cost_estimate jsonb, status text not null default 'draft' check (status in ('draft','review','approved','frozen','executed')), version int not null default 1, created_by text not null, created_at timestamptz not null default now());
create table runs (id uuid primary key default uuid_generate_v7(), project_id uuid not null, plan_id uuid references experiment_plans, adapter text not null, status text not null default 'queued' check (status in ('draft','queued','submitted','running','completed','failed','cancelled')), external_ref text, fidelity text not null, params jsonb not null, code_versions jsonb, started_at timestamptz, finished_at timestamptz, failure jsonb, retry_of uuid references runs, created_by text not null, created_at timestamptz not null default now());
create table artifacts (id uuid primary key default uuid_generate_v7(), run_id uuid references runs, role text not null, sha256 text not null, storage_key text not null, mime text, bytes bigint);
create table results (id uuid primary key default uuid_generate_v7(), project_id uuid not null, run_id uuid references runs, entity_id uuid references entities, property_id uuid references entities, value double precision, unit text, uncertainty double precision, conditions jsonb, fidelity text not null, ext jsonb not null default '{}', created_at timestamptz not null default now());
create table findings (id uuid primary key default uuid_generate_v7(), project_id uuid not null, title text, body text not null, status text not null default 'draft' check (status in ('draft','saved')), trace_id uuid, created_by text not null, created_at timestamptz not null default now());
create table finding_evidence (finding_id uuid references findings, ref_type text not null check (ref_type in ('claim','result','run')), ref_id uuid not null, primary key (finding_id, ref_type, ref_id));
create table memory_items (id uuid primary key default uuid_generate_v7(), project_id uuid not null, category text not null check (category in ('decision','insight','failure','dead_end','preference')), text text not null, embedding vector(1024), provenance jsonb not null default '[]', status text not null default 'proposed' check (status in ('proposed','active','deprecated')), usage_count int not null default 0, created_by text not null, approved_by uuid, created_at timestamptz not null default now());
create table memory_usage_log (memory_id uuid references memory_items, trace_id uuid not null, used_at timestamptz not null default now());
create table traces (id uuid primary key default uuid_generate_v7(), project_id uuid, agent text not null, task text not null, prompt_version text not null, model text not null, tier text not null, context_manifest jsonb not null, output jsonb, validation jsonb, tokens_in int, tokens_out int, cost_usd numeric(10,5), latency_ms int, created_at timestamptz not null default now());
create table agent_jobs (id uuid primary key default uuid_generate_v7(), project_id uuid not null, agent text not null, focus jsonb not null, status text not null default 'queued' check (status in ('queued','running','completed','failed','deferred')), attempts int not null default 0, trace_id uuid, error text, created_at timestamptz not null default now());
create table recommendations (id uuid primary key default uuid_generate_v7(), project_id uuid not null, action text not null, rationale text not null, evidence_refs jsonb, basis_event_seq bigint, status text not null default 'fresh', created_at timestamptz not null default now());
create table annotations (id uuid primary key default uuid_generate_v7(), project_id uuid not null, kind text not null check (kind in ('decision','meeting','idea','note')), body text not null, anchor_event_seq bigint, created_by text not null, created_at timestamptz not null default now());
create table searches (id uuid primary key default uuid_generate_v7(), project_id uuid not null, query text not null, sources jsonb not null, status jsonb not null default '{}', created_by text not null, created_at timestamptz not null default now());
create table search_results (id uuid primary key default uuid_generate_v7(), search_id uuid references searches, source_api text not null, payload jsonb not null, triage_score real, rationale text, dedup_source_id uuid references sources);
"""


def upgrade() -> None:
    op.execute(DDL)


def downgrade() -> None:
    op.execute("drop schema public cascade; create schema public;")
