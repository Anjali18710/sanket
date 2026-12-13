-- Sanket database schema (PostgreSQL / Supabase)
-- Plain words: one table per kind of fact. Re-running this file rebuilds empty tables.

drop schema if exists sanket cascade;
create schema sanket;
set search_path to sanket;

create table meetings (
    meeting_no      int primary key,
    decision_date   date not null unique,
    meeting_type    text not null check (meeting_type in ('scheduled','off-cycle','special')),
    decision        text not null,
    repo_before     numeric(4,2) not null check (repo_before between 0 and 20),
    repo_after      numeric(4,2) not null check (repo_after between 0 and 20),
    change_bps      int not null,
    stance          text,
    governor        text,
    vote_for        int,
    vote_against    int,
    resolution_prid int,
    minutes_prid    int
);

create table member_votes (
    meeting_no        int references meetings(meeting_no),
    member_name       text not null,
    resolution_kind   text not null,          -- 'rate' or 'stance'
    vote              text not null check (vote in ('Yes','No')),
    magnitude_bps     int,                    -- size the member backed, when RBI published it
    supports_decision boolean not null,
    primary key (meeting_no, member_name, resolution_kind)
);

create table statement_sentences (
    sentence_id   int primary key,
    meeting_no    int references meetings(meeting_no),
    doc_type      text not null check (doc_type in ('resolution','minutes')),
    member_name   text,
    sentence_no   int not null,
    text          text not null,
    label_auto    text not null check (label_auto in ('hawkish','dovish','neutral')),
    label_manual  text check (label_manual in ('hawkish','dovish','neutral')),
    hawk_hits     text,
    dove_hits     text
);

create table tone_scores (
    meeting_no      int primary key references meetings(meeting_no),
    hawkish_count   int not null,
    dovish_count    int not null,
    neutral_count   int not null,
    tone_score      numeric(6,4) not null check (tone_score between -1 and 1),
    minutes_tone    numeric(6,4),
    top_words       text
);

create table policy_rates (
    month      date primary key,
    repo_rate  numeric(4,2) not null check (repo_rate between 0 and 20)
);

create table bank_rates (
    month       date not null,
    bank_group  text not null check (bank_group in ('public','private','foreign','all_scb')),
    rate_type   text not null,
    rate        numeric(6,3) not null check (rate between 0 and 20),
    primary key (month, bank_group, rate_type)
);

create table benchmark_shares (
    month       date not null,
    bank_group  text not null,
    benchmark   text not null,
    share_pct   numeric(6,2) not null,
    primary key (month, bank_group, benchmark)
);

create table rate_cycles (
    cycle       text primary key,
    type        text not null check (type in ('easing','tightening')),
    first_move  date not null,
    last_move   date not null,
    total_bps   int not null,
    n_moves     int not null
);

create table forecasts (
    source          text not null check (source in ('RBI','SPF')),
    made_on         date not null,
    variable        text not null check (variable in ('CPI','GDP')),
    target_period   text not null,              -- e.g. 'Q3:2026-27', 'H1:2019-20', 'FY:2025-26'
    forecast_value  numeric(6,2) not null,
    forecast_low    numeric(6,2),
    forecast_high   numeric(6,2),
    source_sentence text,
    primary key (source, made_on, variable, target_period)
);

create table actuals (
    variable      text not null,
    period        text not null,
    base          text not null,                 -- CPI '2012=100' / '2024=100'; GDP '2011-12' / '2022-23'
    actual_value  numeric(6,2) not null,
    primary key (variable, period, base)
);

create table cpi_monthly (
    month      date primary key,
    series     text not null,
    cpi_index  numeric(7,2),
    inflation  numeric(5,2) not null check (inflation between -5 and 15)
);

create table forecast_errors (
    source          text not null,
    made_on         date not null,
    variable        text not null,
    target_period   text not null,
    horizon_q       int not null check (horizon_q >= 0),
    era             text not null,
    forecast_value  numeric(6,2) not null,
    actual_value    numeric(6,2) not null,
    error           numeric(6,2) not null,
    primary key (source, made_on, variable, target_period)
);

create table data_checks (
    run_at    timestamptz default now(),
    check_name text not null,
    passed    boolean not null,
    detail    text
);
