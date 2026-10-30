-- 0002: a document whose language could not be detected (null) must still
-- conflict with another active file using the same document code.
-- Plain unique indexes treat nulls as distinct, which let both stay active.

drop index rag.documents_one_active_per_code;
create unique index documents_one_active_per_code
    on rag.documents (doc_code, language) nulls not distinct
    where status = 'active' and doc_code is not null;
