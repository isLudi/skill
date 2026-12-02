select qici, xiaozu, employee_email_name, grade_1, v_lead, pay_user, pay_sub, income, refund, promit, p_income, podan, sc,
format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd') as __snapshot_dt,
format_datetime(current_timestamp - interval '3' hour, 'HH') as __snapshot_hour
from (
{{SOURCE_SQL}}
) source_output
where qici = '{{PERIOD}}' and channel_1 = '图书' and channel_map_2 = '内部图书'
and grade_1 in ('高一','高二','高三','初三')
limit 1000
