-- 0007: validity periods (course lesson 4.1).
-- A document is valid from valid_from (included) to valid_to (excluded);
-- null means open on that side. Several active versions of one document code
-- may coexist when their periods do not overlap; an overlap is a conflict to
-- be fixed by a person, never resolved by picking one.

alter table rag.documents add column valid_to date;
alter table rag.documents add constraint documents_valid_period
    check (valid_from is null or valid_to is null or valid_to > valid_from);

-- Replaces "one active version per code": a trigger, because an exclusion
-- constraint on (code, period) needs btree_gist, which is not available
-- everywhere. The advisory lock makes two concurrent writers of the same code
-- wait for each other, so the check cannot be raced.
drop index rag.documents_one_active_per_code;
create index documents_active_code on rag.documents (doc_code)
    where status = 'active' and doc_code is not null;

create function rag.check_code_periods() returns trigger
language plpgsql
set search_path = ''
as $$
declare
    holder text;
begin
    if new.status <> 'active' or new.doc_code is null then
        return new;
    end if;
    perform pg_advisory_xact_lock(hashtext('documents.doc_code:' || new.doc_code));
    select d.source_id into holder
    from rag.documents d
    where d.status = 'active'
      and d.doc_code = new.doc_code
      and d.language is not distinct from new.language
      and d.id <> new.id
      and daterange(d.valid_from, d.valid_to, '[)')
          && daterange(new.valid_from, new.valid_to, '[)')
    limit 1;
    if holder is not null then
        raise exception 'document code % is already active from % in an overlapping period',
            new.doc_code, holder
            using errcode = 'exclusion_violation';
    end if;
    return new;
end
$$;

create trigger documents_code_periods
    before insert or update of status, doc_code, language, valid_from, valid_to
    on rag.documents
    for each row execute function rag.check_code_periods();

-- Whether search uses a document on a given day. Documents without a code,
-- and documents valid that day, are used. A document outside its period is
-- left out only when another active version of the same code is valid that
-- day; otherwise it is still used, and the answer says it has expired or is
-- not yet in force.
create function rag.used_on(d rag.documents, on_date date) returns boolean
language sql
stable
set search_path = ''
as $$
    select d.doc_code is null
        or daterange(d.valid_from, d.valid_to, '[)') @> on_date
        or not exists (
            select from rag.documents o
            where o.status = 'active'
              and o.doc_code = d.doc_code
              and o.language is not distinct from d.language
              and o.id <> d.id
              and daterange(o.valid_from, o.valid_to, '[)') @> on_date
        )
$$;
