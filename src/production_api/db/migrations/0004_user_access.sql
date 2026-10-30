-- 0004: access level of each user, and a log of every change to it.
-- Users log in with Supabase Auth (auth.users); a level is assigned
-- explicitly by an administrator. No row means no access.

create table rag.user_access (
    user_id    uuid        primary key,
    level      smallint    not null check (level between 1 and 3),
    granted_by text        not null,
    granted_at timestamptz not null default now()
);

-- Kept when a user is deleted: who had which access, granted by whom.
create table rag.access_log (
    id         bigint      generated always as identity primary key,
    user_id    uuid        not null,
    email      text,
    level      smallint,   -- null: access revoked
    changed_by text        not null,
    changed_at timestamptz not null default now()
);

-- On Supabase, deleting a login also deletes its access level. The auth
-- schema does not exist in plain Postgres (local tests).
do $$
begin
    if to_regclass('auth.users') is not null then
        alter table rag.user_access
            add constraint user_access_user_id_fkey
            foreign key (user_id) references auth.users (id) on delete cascade;
    end if;
end
$$;

alter table rag.user_access enable row level security;
alter table rag.access_log enable row level security;

do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on rag.user_access, rag.access_log from anon, authenticated;
    end if;
end
$$;
