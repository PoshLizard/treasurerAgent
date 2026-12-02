-- Database tables. To set up a new environment, run this in the Supabase SQL Editor.
-- Safe to run more than once.

create table if not exists receipts (
    id uuid primary key,
    merchant text,
    purchase_date date,
    subtotal numeric,
    tax numeric,
    tip numeric,
    total numeric,
    issues text[] not null default '{}',
    status text not null default 'needs_review' check (status in ('needs_review', 'approved')),
    image_path text not null,
    created_at timestamptz not null default now()
);

create table if not exists line_items (
    id uuid primary key default gen_random_uuid(),
    receipt_id uuid not null references receipts (id) on delete cascade,
    position integer not null,
    raw_text text not null,
    item_code text,
    quantity numeric not null,
    unit_price numeric,
    line_total numeric not null,
    unique (receipt_id, position)
);

-- One Request for Check Form submission. queued (made in the web app) -> filling (the laptop worker
-- claimed it) -> ready (filled up to Student Central's review page, waiting for the treasurer to submit)
-- or failed (error says why)
create table if not exists check_requests (
    id uuid primary key default gen_random_uuid(),
    -- shortcut: an array has no foreign key, so deleting a receipt leaves its id here; use a join table
    -- if receipts in a check request ever need protecting from deletion
    receipt_ids uuid[] not null,
    purchased text not null,
    purpose text not null,
    balance numeric not null,
    total numeric not null,
    status text not null default 'queued' check (status in ('queued', 'filling', 'ready', 'failed')),
    error text,
    created_at timestamptz not null default now()
);

-- Added after the table above, so a table made by an earlier version of this file gets them too
alter table check_requests
    add column if not exists claimed_at timestamptz,
    -- The submission in Student Central: its Guid while it's a draft (the review page, with Submit),
    -- the id its Submissions page lists it under, and the status shown there (Pending, Approved, Denied...)
    add column if not exists submission_guid uuid,
    add column if not exists submission_id uuid,
    add column if not exists submission_status text,
    -- A copy of the check details when the request was made, so editing them later doesn't change it.
    -- Null on requests made before check details were saved in the web app
    add column if not exists organization text,
    add column if not exists payee text,
    add column if not exists mailing_address text,
    -- What the worker read back from the form after filling it, field by field, and the receipts it uploaded
    add column if not exists filled jsonb;

-- What goes on every Request for Check Form, saved once on the Check requests page. A single row:
-- id can only be true
create table if not exists check_details (
    id boolean primary key default true check (id),
    organization text not null,
    payee text not null,
    mailing_address text not null,
    updated_at timestamptz not null default now()
);

-- With no policies, row level security blocks everything arriving through Supabase's public APIs.
-- The backend connects as the table owner, which row level security doesn't apply to.
alter table receipts enable row level security;
alter table line_items enable row level security;
alter table check_requests enable row level security;
alter table check_details enable row level security;
