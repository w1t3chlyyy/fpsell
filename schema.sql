create table if not exists orders(
  platform text, id text, title text, price numeric, currency text,
  buyer text, status text, created timestamptz,
  primary key (platform, id));
create table if not exists kv(key text primary key, value jsonb);
create table if not exists locks(name text primary key, until timestamptz not null);
insert into locks values ('funpay', now()), ('playerok', now()) on conflict do nothing;

-- доступ только по секретному ключу сервера
alter table orders enable row level security;
alter table kv enable row level security;
alter table locks enable row level security;

create or replace function stats(since timestamptz)
returns table(platform text, currency text, n bigint, total numeric)
language sql as $$
  select platform, currency, count(*), sum(price) from orders
  where created >= since and status <> 'refund' group by 1, 2
$$;
