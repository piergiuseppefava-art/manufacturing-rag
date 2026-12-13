-- 0012: a database role for the API, with only what answering needs.
-- Until now the API connected as the database owner, which can rewrite
-- access levels, documents and the audit log: a flaw in the API would have
-- exposed all of it. rag_api can:
--   - read users' levels (user_access) and the index version;
--   - write and read back the audit log (query_log), for follow-up questions;
--   - switch to rag_level_1/2/3, the only way it reads documents (0008).
-- Ingestion, user administration, erasure and migrations keep the owner's
-- connection (SUPABASE_DB_URL); the API uses API_DB_URL.
--
-- The role is created without login and without a password, which must not
-- be in the repository. To use it, once per database cluster:
--   alter role rag_api login password '...';
-- (docs/operations.md, "Database role of the API").

do $$
begin
    if not exists (select from pg_roles where rolname = 'rag_api') then
        -- noinherit: the level roles' rights apply only after "set role",
        -- inside a search; never to the API's own queries.
        create role rag_api nologin noinherit;
    end if;
end
$$;

grant rag_level_1, rag_level_2, rag_level_3 to rag_api;

grant usage on schema rag to rag_api;

do $$
begin
    if exists (select from pg_namespace where nspname = 'extensions') then
        grant usage on schema extensions to rag_api;
    end if;
end
$$;

grant select on rag.user_access, rag.index_version to rag_api;
grant select, insert on rag.query_log to rag_api;

-- These tables have row level security and no policy for other roles: the
-- owner was exempt, rag_api is not.
create policy user_access_api on rag.user_access for select to rag_api using (true);
create policy index_version_api on rag.index_version for select to rag_api using (true);
create policy query_log_api_read on rag.query_log for select to rag_api using (true);
create policy query_log_api_write on rag.query_log for insert to rag_api with check (true);
