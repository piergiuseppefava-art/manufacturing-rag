-- 0005: audit log of every question: who asked what, what they were told and
-- from which documents. Personal data in questions and answers is masked
-- before it is written. Rows older than AUDIT_RETENTION_DAYS are purged with
-- `manufacturing-rag-audit purge`.

create table rag.query_log (
    id          bigint      generated always as identity primary key,
    reference   text        not null,   -- shown to the user, quoted in reports
    asked_at    timestamptz not null default now(),
    user_id     text        not null,
    user_level  smallint    not null,
    question    text        not null,
    status      text        not null check (status in (
                    'answered', 'not_found', 'unverified', 'refused', 'failed', 'blocked')),
    answer      text,                   -- null when blocked
    sources     jsonb       not null default '[]',  -- document, revision, pages
    model_used  text,
    cached      boolean     not null default false,
    latency_ms  integer,
    detail      text                    -- why an answer was withheld or blocked
);

create index query_log_asked_at on rag.query_log (asked_at);
create index query_log_user on rag.query_log (user_id, asked_at);
create index query_log_reference on rag.query_log (reference);

alter table rag.query_log enable row level security;

do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on rag.query_log from anon, authenticated;
    end if;
end
$$;
