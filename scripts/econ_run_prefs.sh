#!/bin/zsh
# 并行跑 3 路地级市公报抓取。参数: 项目根目录
B="$1"
cd /tmp
for i in 0 1 2; do
  $B/.venv/bin/python -I $B/scripts/econ_bulletin.py $B/data/clean/econ/_units_pref_$i.csv $B/data/raw/econ/city_bulletins_2025 $B/data/clean/econ/_pref_extract_$i.jsonl --count 6 --maxfetch 3 > $B/data/clean/econ/_pref_log_$i.txt 2>&1 &
done
wait
echo ALLDONE
