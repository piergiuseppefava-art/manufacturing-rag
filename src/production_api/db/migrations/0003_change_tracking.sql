-- 0003: change tracking on documents.
-- updated_at: when each document row last changed (new version, superseded,
-- archived, reclassified).

alter table rag.documents add column updated_at timestamptz not null default now();

create function rag.touch_updated_at() returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at = now();
    return new;
end
$$;

create trigger documents_touch_updated_at
    before update on rag.documents
    for each row execute function rag.touch_updated_at();

-- A counter bumped by every statement that changes documents. The answer
-- cache keys on it: unlike "row count + latest timestamp", it never returns
-- to an earlier value, so two different document sets never share a version.
create table rag.index_version (
    id      boolean primary key default true check (id),  -- single row
    version bigint  not null
);
insert into rag.index_version (version) values (0);

create function rag.bump_index_version() returns trigger
language plpgsql
set search_path = ''
as $$
begin
    update rag.index_version set version = version + 1;
    return null;
end
$$;

create trigger documents_bump_index_version
    after insert or update or delete on rag.documents
    for each statement execute function rag.bump_index_version();

alter table rag.index_version enable row level security;

do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on rag.index_version from anon, authenticated;
    end if;
end
$$;
