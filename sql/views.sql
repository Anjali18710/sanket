-- Sanket analysis views: the key numbers, computed in SQL.
-- Step 17 recomputes them in pandas and checks both answers match.
set search_path to sanket;

-- 1. Meeting-to-meeting tone change and the NEXT decision (window functions LAG / LEAD)
create or replace view v_tone_next_decision as
select m.meeting_no, m.decision_date, m.decision, m.change_bps, m.stance,
       t.tone_score,
       t.tone_score - lag(t.tone_score) over (order by m.decision_date) as tone_change,
       lead(m.decision)   over (order by m.decision_date) as next_decision,
       lead(m.change_bps) over (order by m.decision_date) as next_change_bps
from meetings m join tone_scores t using (meeting_no);

-- 2. Average tone before each kind of next decision
create or replace view v_tone_by_next_decision as
select next_decision, count(*) as meetings, round(avg(tone_score), 3) as avg_tone
from v_tone_next_decision where next_decision is not null
group by next_decision order by avg_tone;

-- 3. Rate transmission per cycle: change in each bank rate from the month before the
--    first move to 6 months after the last move (or the month before the next cycle)
create or replace view v_transmission_6m as
with c as (
    select cycle, type, total_bps,
           (date_trunc('month', first_move) - interval '1 month')::date as base_month,
           least((date_trunc('month', last_move) + interval '6 months')::date,
                 coalesce((date_trunc('month', lead(first_move) over (order by first_move)) - interval '1 month')::date,
                          '2999-12-01'::date)) as end_month,
           (date_trunc('month', last_move) + interval '6 months')::date as target_month
    from rate_cycles
)
select c.cycle, c.type, c.total_bps, b0.rate_type, b0.bank_group,
       round((b1.rate - b0.rate) * 100, 1) as change_bps,
       round((b1.rate - b0.rate) * 100 / c.total_bps * 100, 1) as passthrough_pct
from c
join bank_rates b0 on b0.month = c.base_month
join bank_rates b1 on b1.month = c.target_month and b1.rate_type = b0.rate_type and b1.bank_group = b0.bank_group
where c.target_month <= c.end_month;

-- 4. Forecast accuracy: bias, MAE, RMSE by source / variable / horizon
create or replace view v_forecast_accuracy as
select source, variable, least(horizon_q, 4) as horizon_q, count(*) as n,
       round(avg(error), 2) as mean_error,
       round(avg(abs(error)), 2) as mae,
       round(sqrt(avg(error * error)), 2) as rmse
from forecast_errors
group by source, variable, least(horizon_q, 4)
order by source, variable, horizon_q;

-- 5. Head-to-head RBI vs professional forecasters on identical targets
create or replace view v_rbi_vs_spf as
select r.variable, count(*) as pairs,
       round(avg(abs(r.error)), 2) as rbi_mae, round(avg(abs(s.error)), 2) as spf_mae,
       round(avg(case when abs(r.error) < abs(s.error) then 1.0 else 0 end), 2) as rbi_closer_share
from forecast_errors r
join forecast_errors s on s.source = 'SPF' and s.made_on = r.made_on
                       and s.variable = r.variable and s.target_period = r.target_period
where r.source = 'RBI'
group by r.variable;

-- 6. Member voting record
create or replace view v_member_record as
select member_name, count(*) as rate_votes,
       sum(case when supports_decision then 0 else 1 end) as dissents,
       min(m.decision_date) as first_meeting, max(m.decision_date) as last_meeting
from member_votes v join meetings m using (meeting_no)
where resolution_kind = 'rate'
group by member_name order by first_meeting;

-- 7. 3-month moving average of fresh lending rates (smooths the month-to-month noise)
create or replace view v_fresh_lending_3m as
select month, bank_group, rate,
       round(avg(rate) over (partition by bank_group order by month rows between 2 preceding and current row), 3) as rate_3m_avg
from bank_rates where rate_type = 'lending_fresh';
