-- 0008: one database role per access level.
-- Search and calculations run as rag_level_1, _2 or _3 for the asking user,
-- so the database itself returns only rows that level may read: a second
-- defence next to the can_read() filter in every query. If a future query
-- forgets that filter, the rows a level may not read are still not returned.
--
-- The roles cannot log in and can only read the four tables that hold
-- document content. Users, the audit log and the query log stay closed.
-- Roles belong to the whole database cluster, so every schema (rag,
-- rag_ferrarini, ...) shares them and grants them its own tables.

do $$
declare
    level int;
begin
    foreach level in array array[1, 2, 3] loop
        if not exists (select from pg_roles where rolname = 'rag_level_' || level) then
            execute format('create role %I nologin', 'rag_level_' || level);
        end if;
        -- The backend user switches to the role inside a transaction.
        execute format('grant %I to current_user', 'rag_level_' || level);
    end loop;
end
$$;

-- The level a role stands for; null for any other user.
create function rag.role_level() returns smallint
language sql
stable
set search_path = ''
as $$
    select case current_user
        when 'rag_level_1' then 1
        when 'rag_level_2' then 2
        when 'rag_level_3' then 3
    end::smallint
$$;

grant usage on schema rag to rag_level_1, rag_level_2, rag_level_3;
grant select on rag.documents, rag.chunks, rag.data_tables, rag.data_rows
    to rag_level_1, rag_level_2, rag_level_3;

-- pgvector types and operators live in "extensions".
do $$
begin
    if exists (select from pg_namespace where nspname = 'extensions') then
        grant usage on schema extensions to rag_level_1, rag_level_2, rag_level_3;
    end if;
end
$$;

create policy documents_by_level on rag.documents
    for select to rag_level_1, rag_level_2, rag_level_3
    using (rag.can_read(allowed_levels, rag.role_level()));

-- The other tables follow their document; the documents policy applies
-- inside these subqueries too.
create policy chunks_by_level on rag.chunks
    for select to rag_level_1, rag_level_2, rag_level_3
    using (exists (select from rag.documents d where d.id = document_id));

create policy data_tables_by_level on rag.data_tables
    for select to rag_level_1, rag_level_2, rag_level_3
    using (exists (select from rag.documents d where d.id = document_id));

create policy data_rows_by_level on rag.data_rows
    for select to rag_level_1, rag_level_2, rag_level_3
    using (exists (select from rag.data_tables t where t.id = table_id));
