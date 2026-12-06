"""每日更新資料庫。

用法：
    python update.py                 # 抓今天（台北時間）
    python update.py --date 2026-12-01
    python update.py --backfill 250  # 往回補最近 250 個日曆天（約 8 個月），已有的日子會跳過

週六、週日自動跳過；遇到假日官方沒資料，也會自動跳過。
"""

import argparse
import datetime as dt
import sys

from twdb import sources, store

TAIPEI = dt.timezone(dt.timedelta(hours=8))


def update_day(date, force=False):
    if date.weekday() >= 5:
        return 'weekend'
    if not force and store.has_date('prices', date) and store.has_date('institutional', date):
        return 'skip'
    msgs = []
    try:
        prices, index_rows = sources.twse_prices_and_index(date)
    except sources.FetchError as e:
        print(f'  ! 上市行情：{e}', file=sys.stderr)
        prices, index_rows = [], []
    if not prices:
        return 'no-data'  # 上市沒資料＝休市
    try:
        prices += sources.tpex_prices(date)
    except sources.FetchError as e:
        print(f'  ! 上櫃行情：{e}', file=sys.stderr)
    msgs.append(f'行情 {store.save("prices", prices)} 筆')
    store.save('index', index_rows)

    insti = []
    for name, fn in (('上市法人', sources.twse_institutional), ('上櫃法人', sources.tpex_institutional)):
        try:
            insti += fn(date)
        except sources.FetchError as e:
            print(f'  ! {name}：{e}', file=sys.stderr)
    msgs.append(f'法人 {store.save("institutional", insti)} 筆')
    return '、'.join(msgs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', help='YYYY-MM-DD，預設今天')
    ap.add_argument('--backfill', type=int, default=0, help='往回補幾個日曆天')
    ap.add_argument('--force', action='store_true', help='已經有的日子也重抓')
    a = ap.parse_args()

    end = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(TAIPEI).date()
    days = [end - dt.timedelta(days=i) for i in range(max(1, a.backfill))]
    ok = 0
    for d in sorted(days):
        r = update_day(d, force=a.force or (a.backfill == 0))
        if r not in ('weekend', 'skip', 'no-data'):
            ok += 1
        if r != 'weekend':
            print(f'{d}：{ {"skip": "已有資料，跳過", "no-data": "休市或尚未公布"}.get(r, r) }')
    print(f'完成，更新 {ok} 個交易日。')


if __name__ == '__main__':
    main()
