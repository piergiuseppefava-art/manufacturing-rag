-- 0001: RAG schema.
-- rag.documents holds one row per version of a source file; rag.chunks holds
-- the searchable pieces of each version.

-- Resolve pgvector wherever it is installed (Supabase: "extensions").
create schema if not exists extensions;
create extension if not exists vector with schema extensions;
set local search_path = rag, extensions, public;

create schema if not exists rag;

create table rag.documents (
    id            bigint      generated always as identity primary key,
    source        text        not null,  -- 'gdrive', 'filesystem', ...
    source_id     text        not null,  -- file id within the source (Drive id, path)
    doc_code      text,                  -- company document number, e.g. 'SOP-012'
    title         text        not null,
    revision      text,                  -- as printed on the document, e.g. 'C'
    status        text        not null default 'active'
                  check (status in ('active', 'superseded', 'archived')),
    -- Levels 1 and 2 that may read the document; level 3 reads everything.
    -- {1,2}: common to both. {} (default): level 3 only, so an unclassified
    -- document stays hidden instead of exposed.
    allowed_levels smallint[] not null default '{}'
                  check (allowed_levels <@ '{1,2}'::smallint[]),
    language      text,                  -- 'it', 'en', ...
    mime_type     text,
    source_url    text,
    content_hash  text        not null,  -- skip re-ingesting unchanged files
    valid_from    date,
    metadata      jsonb       not null default '{}',
    ingested_at   timestamptz not null default now(),
    superseded_at timestamptz,
    unique (source, source_id, content_hash)
);

-- Only the current revision may be answered from: at most one active version
-- per source file, and per document code and language (IT and EN translations
-- of the same SOP are both valid).
create unique index documents_one_active_per_file
    on rag.documents (source, source_id) where status = 'active';
create unique index documents_one_active_per_code
    on rag.documents (doc_code, language)
    where status = 'active' and doc_code is not null;

-- The single access rule: every query that returns document content uses it.
-- A null or unknown user level reads nothing.
create function rag.can_read(allowed_levels smallint[], user_level smallint)
returns boolean
language sql immutable
as $$ select user_level = 3 or user_level = any(allowed_levels) $$;

create table rag.chunks (
    id              bigint  generated always as identity primary key,
    document_id     bigint  not null references rag.documents (id) on delete cascade,
    chunk_index     integer not null,
    content         text    not null,
    section         text,              -- heading path, e.g. '4 Manutenzione > 4.2 Lubrificazione'
    page_start      integer,
    page_end        integer,
    token_count     integer,
    -- 1024 dimensions: native size of bge-m3, Voyage and Cohere multilingual,
    -- and a supported reduced size of OpenAI text-embedding-3.
    embedding       vector(1024) not null,
    -- Vectors from different models are not comparable: search filters on this.
    embedding_model text    not null,
    -- 'simple' config: no stemming or stop words, so part numbers and error
    -- codes match exactly and Italian and English text share one index.
    fts             tsvector generated always as (to_tsvector('simple', content)) stored,
    unique (document_id, chunk_index)
);

create index chunks_embedding_hnsw on rag.chunks using hnsw (embedding vector_cosine_ops);
create index chunks_fts_gin on rag.chunks using gin (fts);

-- Supabase exposes tables through its REST API. RLS without policies denies
-- that path; the backend connects as the table owner, which RLS does not limit.
alter table rag.documents enable row level security;
alter table rag.chunks enable row level security;

do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on schema rag from anon, authenticated;
        revoke all on all tables in schema rag from anon, authenticated;
    end if;
end
$$;
