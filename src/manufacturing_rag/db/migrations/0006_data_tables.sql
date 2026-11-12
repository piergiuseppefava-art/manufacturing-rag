-- 0006: data tables (CSV exports such as invoices and purchases).
-- Counts and sums are computed on these rows, never read from text chunks.
-- Each table belongs to one document version: it shares its access levels,
-- its revisions and its removal (course lessons 4.2 and 8.1).

create table rag.data_tables (
    id           bigint  generated always as identity primary key,
    document_id  bigint  not null unique references rag.documents (id) on delete cascade,
    name         text    not null,            -- file name without extension
    -- [{"name": "data", "type": "date", "date_min": "...", "date_max": "..."}, ...]
    column_types jsonb   not null,
    row_count    integer not null
);

create table rag.data_rows (
    table_id    bigint  not null references rag.data_tables (id) on delete cascade,
    line        integer not null,             -- line in the file, for reports
    -- Canonical strings: ISO dates, plain decimals; cast by column type.
    cells       jsonb   not null,
    primary key (table_id, line)
);

alter table rag.data_tables enable row level security;
alter table rag.data_rows enable row level security;

do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on rag.data_tables, rag.data_rows from anon, authenticated;
    end if;
end
$$;
