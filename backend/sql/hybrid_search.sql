-- Hybrid (semantic + keyword) memory search. Run once in the Supabase SQL Editor. Safe to run again.

-- Keyword index: Postgres fills this column automatically for old and new rows
alter table user_memories
  add column if not exists fts tsvector
  generated always as (to_tsvector('english', content)) stored;

create index if not exists user_memories_fts_idx
  on user_memories using gin (fts);

create or replace function hybrid_search_user_memories(
  p_user_id         uuid,
  p_query_text      text,
  p_query_embedding vector(768) default null,
  p_match_count     int default 5,
  p_kinds           text[] default null,
  p_min_similarity  double precision default 0.3,
  p_rrf_k           int default 60
)
returns table (
  id          uuid,
  kind        text,
  content     text,
  metadata    jsonb,
  created_at  timestamptz,
  similarity  double precision,
  score       double precision
)
language sql
stable
set search_path = public, extensions
as $$
  with params as (
    -- Any of the words may match (OR), so long goal texts still find memories
    select nullif(
      replace(websearch_to_tsquery('english', p_query_text)::text, '&', '|'), ''
    )::tsquery as tsq
  ),
  semantic as (
    select m.id,
           row_number() over (order by m.embedding <=> p_query_embedding) as rank_ix
    from user_memories m
    where p_query_embedding is not null
      and m.user_id = p_user_id
      and (p_kinds is null or m.kind = any (p_kinds))
      and 1 - (m.embedding <=> p_query_embedding) >= p_min_similarity
    order by m.embedding <=> p_query_embedding
    limit 30
  ),
  keyword as (
    select m.id,
           row_number() over (order by ts_rank(m.fts, p.tsq) desc) as rank_ix
    from user_memories m, params p
    where p.tsq is not null
      and m.user_id = p_user_id
      and (p_kinds is null or m.kind = any (p_kinds))
      and m.fts @@ p.tsq
    order by ts_rank(m.fts, p.tsq) desc
    limit 30
  ),
  fused as (
    select coalesce(s.id, k.id) as id,
           coalesce(1.0 / (p_rrf_k + s.rank_ix), 0)
             + coalesce(1.0 / (p_rrf_k + k.rank_ix), 0) as score
    from semantic s
    full outer join keyword k on s.id = k.id
  )
  select
    m.id,
    m.kind,
    m.content,
    m.metadata,
    m.created_at,
    coalesce(1 - (m.embedding <=> p_query_embedding), 0)::double precision as similarity,
    f.score::double precision as score
  from fused f
  join user_memories m on m.id = f.id
  order by f.score desc
  limit least(p_match_count, 20);
$$;

-- Only the backend (service role) may call it
revoke all on function hybrid_search_user_memories(uuid, text, vector, int, text[], double precision, int)
  from public, anon, authenticated;
grant execute on function hybrid_search_user_memories(uuid, text, vector, int, text[], double precision, int)
  to service_role;