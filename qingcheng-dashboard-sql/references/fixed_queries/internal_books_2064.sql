select qici, xiaozu, employee_email_name, grade_1, v_lead, is_friend_lead, first_call_time_diff_hour, is_long_call, first_call_in_24h, first_call_connected_cnt, call_duration, zong_call_ci, daoke1,
format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd') as __snapshot_dt,
format_datetime(current_timestamp - interval '3' hour, 'HH') as __snapshot_hour
from (
{{SOURCE_SQL}}
) source_output
where qici = '{{PERIOD}}' and channel_map_1 = '图书' and channel_map_2 = '内部图书'
and grade_1 in ('高一','高二','高三','初三')
limit 1000
