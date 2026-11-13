-- 0009: the validity rule of 0007 moves into the search query
-- (retrieval/search.py, IN_FORCE). As a function with a subquery the planner
-- could not expand it, and gave up the HNSW index for an exact scan of every
-- chunk. One definition, in the code.

drop function rag.used_on(rag.documents, date);
