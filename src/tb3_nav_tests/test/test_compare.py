"""Unit tests for compare_reports.py."""
from tb3_nav_tests.compare_reports import build_table, load

HEADER = ('round,case,goal_x,goal_y,expect_success,outcome,error_code,error_name,'
          'category,passed,nav_time_s,path_len_m,recoveries,final_err_m,wall_sec\n')
LINE = '1,reach_near,0.5,0.0,True,SUCCEEDED,0,NONE,PASS,True,{t},2.5,{rec},0.2,12.0\n'


def write_report(path, lines):
    path.write_text(HEADER + ''.join(lines), encoding='utf-8')


def test_load_extracts_tag_from_file_name(tmp_path):
    path = tmp_path / 'report_my_cfg_20261203_204023.csv'
    write_report(path, [LINE.format(t=10.0, rec=0)])
    tag, rows = load(str(path))
    assert tag == 'my_cfg'
    assert len(rows) == 1


def test_build_table_two_configs(tmp_path):
    path_a = tmp_path / 'report_a_20261203_000000.csv'
    path_b = tmp_path / 'report_b_20261203_000001.csv'
    write_report(path_a, [LINE.format(t=10.0, rec=0), LINE.format(t=12.0, rec=2)])
    write_report(path_b, [LINE.format(t=20.0, rec=5)])
    table = build_table([load(str(path_a)), load(str(path_b))])
    assert '| reach_near | a | 2 | 100% | 11.0 | 10.0 | 12.0 | 2.50 | 1.0 |' in table
    assert '| reach_near | b | 1 | 100% | 20.0 | 20.0 | 20.0 | 2.50 | 5.0 |' in table
