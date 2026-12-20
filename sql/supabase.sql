-- 在 Supabase SQL Editor 執行一次，建立選股系統所需的三張表。
-- 日期用 date、數值用 decimal，其餘欄位沿用 Google Sheet 的字串語意。

create table if not exists watchlist (
    stock_id text primary key,
    name     text,
    category text,
    enabled  boolean not null default true
);

create table if not exists signals (
    date             date,
    stock_id         text,
    name             text,
    action           text,
    signal_score     decimal,
    entry_price      decimal,
    stop_loss_price  decimal,
    target_price     decimal,
    rr_ratio         decimal,
    position_pct     decimal,
    winrate          decimal,
    samples          decimal,
    tech_signals     text,
    risk_notes       text,
    primary key (date, stock_id)
);

create table if not exists performance (
    signal_date date,
    stock_id    text,
    name        text,
    entry_close decimal,
    entry_open  decimal,
    t5_date     date,
    t5_close    decimal,
    t5_ret      decimal,
    t10_date    date,
    t10_close   decimal,
    t10_ret     decimal,
    t20_date    date,
    t20_close   decimal,
    t20_ret     decimal,
    hit_target  text,
    hit_stop    text,
    status      text,
    primary key (signal_date, stock_id)
);

create table taiwanstockinfo (
    stock_id     text primary key,
    industry_type text[] not null default '{}',
    name         text,
    market_type  text,
    update_date  date not null default '1900-01-01'::date
);

-- service_role 需要有表的讀寫權限；少了這段 PostgREST 會回 403 permission denied
grant usage on schema public to service_role;
grant select, insert, update, delete
  on public.watchlist, public.signals, public.performance, public.taiwanstockinfo
  to service_role;
