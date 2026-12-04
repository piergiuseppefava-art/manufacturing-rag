-- 0010: record of documents erased for good with `manufacturing-rag-forget`
-- (GDPR right to erasure, or a document that should never have been indexed).
-- Erasing deletes every version of the document, its passages, embeddings and
-- data tables; this log keeps only what was erased, when, by whom and why,
-- never the content. Like access_log, it is not readable by the level roles.

create table rag.erasure_log (
    id            bigint      generated always as identity primary key,
    erased_at     timestamptz not null default now(),
    erased_by     text        not null,
    reason        text,
    source        text        not null,
    source_id     text        not null,
    doc_code      text,
    title         text        not null,
    revision      text,
    language      text,
    status        text        not null,   -- status of the version when erased
    chunks        integer     not null,
    audit_entries integer     not null default 0  -- audit log entries erased with it
);

create index erasure_log_erased_at on rag.erasure_log (erased_at);

alter table rag.erasure_log enable row level security;

do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on rag.erasure_log from anon, authenticated;
    end if;
end
$$;
