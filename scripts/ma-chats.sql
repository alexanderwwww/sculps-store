-- Mysterious Archive on-page chat ("Make an offer" panel, 4 Dec 2026). Additive only, idempotent.
-- Apply: node scripts/ma-chats.mjs   (needs DATABASE_URL)

-- One conversation started from a product page: the piece, what the customer wrote, the number to text back.
create table if not exists ma_chats (
  id uuid primary key default gen_random_uuid(),
  store_id uuid not null references stores(id) on delete cascade,
  product_id uuid not null,
  variant_id uuid not null,
  product_title text not null,
  product_handle text not null,
  product_image text,
  phone text not null,            -- E.164, e.g. +12125550142
  phone_country text,             -- ISO 3166-1 alpha-2
  phone_display text,             -- as a person writes it, e.g. +1 212 555 0142
  messages jsonb not null default '[]'::jsonb,   -- [{body, at}] customer messages, oldest first
  page_url text,
  ip text,
  user_agent text,
  token_hash text not null,       -- lets the same browser add a follow-up message
  replied_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists ma_chats_store_idx on ma_chats (store_id, created_at desc);
create index if not exists ma_chats_ip_idx on ma_chats (ip, created_at);

-- Browsers (Alex's Home-Screen "MA Admin" app) that get a web push for every new chat.
create table if not exists ma_chat_push (
  id uuid primary key default gen_random_uuid(),
  store_id uuid not null references stores(id) on delete cascade,
  endpoint text not null unique,
  p256dh text not null,
  auth text not null,
  label text,
  last_status integer,
  last_sent_at timestamptz,
  created_at timestamptz not null default now()
);

-- What happened to the notification for the newest message: {push:[http statuses], email:{ok, reason}, at}. Evidence, so "did it ring?" has an answer.
alter table ma_chats add column if not exists notify jsonb;
