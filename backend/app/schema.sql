create extension if not exists vector;

create table if not exists jobs (
    id            bigserial primary key,
    source        text not null,              -- greenhouse | lever | ashby
    external_id   text not null,
    company       text not null,
    title         text not null,
    location      text not null default '',
    remote        boolean not null default false,
    department    text not null default '',
    url           text not null,
    description   text not null,
    content_hash  text not null,
    embedding     vector(384),
    first_seen_at timestamptz not null default now(),
    last_seen_at  timestamptz not null default now(),
    closed_at     timestamptz,
    search_tsv    tsvector generated always as (
        setweight(to_tsvector('english', title), 'A') ||
        setweight(to_tsvector('english', company || ' ' || department), 'B') ||
        setweight(to_tsvector('english', description), 'C')
    ) stored,
    unique (source, external_id)
);

create index if not exists jobs_tsv_idx on jobs using gin (search_tsv);
create index if not exists jobs_embedding_idx on jobs using hnsw (embedding vector_cosine_ops);
create index if not exists jobs_open_idx on jobs (closed_at) where closed_at is null;

create table if not exists sessions (
    id         uuid primary key,
    profile    jsonb not null default '{}'::jsonb,
    messages   jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists matches (
    session_id uuid not null references sessions(id) on delete cascade,
    job_id     bigint not null references jobs(id) on delete cascade,
    rank       int not null,
    score      real not null,
    reason     text not null,
    evidence   jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    primary key (session_id, job_id)
);

-- Thumbs up/down on a match. This is the start of a real eval set.
create table if not exists feedback (
    session_id uuid not null references sessions(id) on delete cascade,
    job_id     bigint not null references jobs(id) on delete cascade,
    verdict    text not null check (verdict in ('good', 'bad')),
    note       text not null default '',
    created_at timestamptz not null default now(),
    primary key (session_id, job_id)
);
