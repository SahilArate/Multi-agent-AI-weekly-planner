-- RAG memory for the AI Weekly Planner
-- Run once in the Supabase SQL Editor. Safe to run again.

create extension if not exists vector;

-- ── Table ───────────────────────────────────────────────
create table if not exists user_memories (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users(id) on delete cascade,
  kind        text not null
              check (kind in ('plan_summary', 'goal', 'feedback', 'preference', 'completion')),
  content     text not null check (char_length(content) between 1 and 2000),
  metadata    jsonb not null default '{}'::jsonb,
  source_id   text,                       -- for example the id of the plan this memory came from
  embedding   vector(768) not null,
  created_at  timestamptz not null default now()
);

-- ── Indexes ─────────────────────────────────────────────
-- Fast similarity search (cosine distance)
create index if not exists user_memories_embedding_idx
  on user_memories using hnsw (embedding vector_cosine_ops);

-- Fast "latest memories of this user" lookups
create index if not exists user_memories_user_idx
  on user_memories (user_id, created_at desc);

-- Saving the same plan twice must not create duplicate memories
create unique index if not exists user_memories_source_uniq
  on user_memories (user_id, kind, source_id)
  where source_id is not null;

-- ── Row Level Security ──────────────────────────────────
-- The backend uses the service role key, which bypasses RLS and does all writes.
-- Users can only read and delete their own rows. There is no insert policy on purpose.
alter table user_memories enable row level security;

drop policy if exists "Users can read own memories" on user_memories;
create policy "Users can read own memories"
  on user_memories for select
  using ((select auth.uid()) = user_id);

drop policy if exists "Users can delete own memories" on user_memories;
create policy "Users can delete own memories"
  on user_memories for delete
  using ((select auth.uid()) = user_id);

-- ── Similarity search ───────────────────────────────────
create or replace function match_user_memories(
  p_user_id         uuid,
  p_query_embedding vector(768),
  p_match_count     int default 5,
  p_min_similarity  double precision default 0.3,
  p_kinds           text[] default null
)
returns table (
  id          uuid,
  kind        text,
  content     text,
  metadata    jsonb,
  created_at  timestamptz,
  similarity  double precision
)
language sql
stable
set search_path = public, extensions
as $$
  select
    m.id,
    m.kind,
    m.content,
    m.metadata,
    m.created_at,
    1 - (m.embedding <=> p_query_embedding) as similarity
  from user_memories m
  where m.user_id = p_user_id
    and (p_kinds is null or m.kind = any (p_kinds))
    and 1 - (m.embedding <=> p_query_embedding) >= p_min_similarity
  order by m.embedding <=> p_query_embedding
  limit least(p_match_count, 20);
$$;

-- Only the backend (service role) may call the search function
revoke all on function match_user_memories(uuid, vector, int, double precision, text[])
  from public, anon, authenticated;
grant execute on function match_user_memories(uuid, vector, int, double precision, text[])
  to service_role;