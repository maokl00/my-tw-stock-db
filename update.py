"""每日更新資料庫。

用法：
    python update.py                 # 抓今天（台北時間）
    python update.py --date 2026-12-01
    python update.py --backfill 250  # 往回補最近 250 個日曆天（約 8 個月），已有的日子會跳過
    python update.py --backfill 400 --tpex-only  # 只補缺少的上櫃行情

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


def update_actions(end, days):
    """抓除權息、減資事件（用來還原股價），每 60 天一段。"""
    total = {'上市除權息': 0, '上市減資': 0, '上櫃除權息': 0}
    start = end - dt.timedelta(days=days)
    while start <= end:
        stop = min(start + dt.timedelta(days=59), end)
        for name, fn in (('上市除權息', sources.twse_ex_rights), ('上市減資', sources.twse_capital_reduction),
                         ('上櫃除權息', sources.tpex_ex_rights)):
            try:
                total[name] += store.save('actions', fn(start, stop))
            except sources.FetchError as e:
                print(f'  ! {name} {start}～{stop}：{e}', file=sys.stderr)
        start = stop + dt.timedelta(days=1)
    print('還原股價用的事件：' + '、'.join(f'{k} {v} 筆' for k, v in total.items()), flush=True)


def update_industries():
    """產業分類：一週更新一次就夠。"""
    p = store.DATA / 'industries.csv'
    if p.exists() and (dt.datetime.now().timestamp() - p.stat().st_mtime) < 6 * 86400:
        return
    n = store.save_industries(sources.industries())
    print(f'產業分類：{n} 家公司', flush=True)


def update_us():
    """抓 us_peers.csv 裡所有美股的日 K。"""
    from twdb.peers import all_symbols
    syms = all_symbols()
    ok = 0
    for sym in syms:
        if store.save_us(sym, sources.us_history(sym)):
            ok += 1
    print(f'美股：{ok}/{len(syms)} 檔更新成功', flush=True)


def update_tpex_only(date):
    if date.weekday() >= 5:
        return 'weekend'
    if not store.has_market(date, 'TWSE'):
        return 'no-data'  # 那天上市也沒資料＝休市或還沒補
    if store.has_market(date, 'TPEx'):
        return 'skip'
    try:
        rows = sources.tpex_prices(date)
    except sources.FetchError as e:
        print(f'  ! 上櫃行情：{e}', file=sys.stderr)
        rows = []
    if not rows:
        return '上櫃行情抓不到'
    return f'上櫃行情 {store.save("prices", rows)} 筆'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', help='YYYY-MM-DD，預設今天')
    ap.add_argument('--backfill', type=int, default=0, help='往回補幾個日曆天')
    ap.add_argument('--force', action='store_true', help='已經有的日子也重抓')
    ap.add_argument('--tpex-only', action='store_true', help='只補缺少的上櫃行情')
    a = ap.parse_args()

    end = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(TAIPEI).date()
    days = [end - dt.timedelta(days=i) for i in range(max(1, a.backfill))]
    ok = 0
    for d in sorted(days):
        r = update_tpex_only(d) if a.tpex_only else update_day(d, force=a.force or (a.backfill == 0))
        if r not in ('weekend', 'skip', 'no-data'):
            ok += 1
        if r != 'weekend':
            print(f'{d}：{ {"skip": "已有資料，跳過", "no-data": "休市或尚未公布"}.get(r, r) }', flush=True)
    print(f'完成，更新 {ok} 個交易日。')
    # 除權息／減資：第一次抓最近 450 天，之後每次抓最近 30 天
    first = not (store.DATA / store.SINGLE_FILE['actions']).exists()
    update_actions(end, 450 if first else max(30, a.backfill + 5))
    if not a.tpex_only:
        update_industries()
        update_us()


if __name__ == '__main__':
    main()
