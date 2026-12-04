-- 0011: conversations. A follow-up question ("e sul DX600?") is understood
-- from the previous turns of the same conversation, read back from this log:
-- no second store of questions and answers, and the same masking and
-- retention apply. A turn is only read back for the user who asked it.

alter table rag.query_log add column thread_id text;
-- The question as understood with its conversation, when it differs from
-- what the user typed; personal data masked like the question.
alter table rag.query_log add column interpreted_as text;

create index query_log_thread on rag.query_log (user_id, thread_id, asked_at)
    where thread_id is not null;
