"""讀資料庫 → 算指標 → 型態判讀 → 產生 docs/ 網頁報告。

用法：
    python analyze.py              # 自選股＋全市場篩選，並幫「所有股票」做分析頁（搜尋框用）
    python analyze.py --quick      # 只做自選股與篩選名單的分析頁（比較快）
    python analyze.py 6239 2330    # 指定自選股（取代 watchlist.txt）
"""

import argparse
import datetime as dt
import pathlib
import re
import shutil
import sys

import pandas as pd

from twdb import store
from twdb.adjust import adjust_prices
from twdb.features import build_panel
from twdb.heatmap import heatmap_svg
from twdb.patterns import analyze
from twdb.plan import make_plan
from twdb import backtest
from twdb.industry import industry_label, industry_strength, us_context
from twdb.peers import load_map
from twdb.report import backtest_page, index_page, industry_page, search_list, stock_page

ROOT = pathlib.Path(__file__).resolve().parent
MIN_DAYS = 70  # 至少要有 70 個交易日才算得出季線
STOCK = re.compile(r'^[1-9]\d{3}$')


def read_watchlist():
    p = ROOT / 'watchlist.txt'
    if not p.exists():
        return []
    codes = []
    for line in p.read_text(encoding='utf-8').splitlines():
        line = line.split('#')[0].strip()
        if line:
            codes.append(line.split()[0])
    return codes


def trust_streak(chip):
    s = 0
    for v in chip.sort_values('date', ascending=False)['trust']:
        if v > 0:
            s += 1
        else:
            break
    return s


def market_summary():
    idx = store.load('index', codes=['TAIEX'])
    if len(idx) < 61:
        return None
    c = idx['close']
    ma20, ma60 = c.rolling(20).mean().iat[-1], c.rolling(60).mean().iat[-1]
    close, prev = c.iat[-1], c.iat[-2]
    slope20 = ma20 - c.rolling(20).mean().iat[-6]
    if close > ma20 > ma60 and slope20 > 0:
        text = '大盤多頭：可提高部位、抱波段。'
    elif close < ma60:
        text = '大盤在季線下：老師的原則是部位降到 4 成以下，只做短線。'
    else:
        text = '大盤整理：部位中等，選強勢股。'
    return {'weak': bool(close < ma60), 'close': close, 'change_pct': round((close / prev - 1) * 100, 2), 'ma20': ma20, 'ma60': ma60, 'text': text}


def heat_section(panel, industries, names, data_date):
    """熱力圖區塊：方塊大小用市值（有發行股數時），否則用近 20 日平均成交金額。"""
    ind = dict(zip(industries['code'], industries['industry'])) if not industries.empty else {}
    shares = {}
    if 'shares' in industries:
        shares = {c: v for c, v in zip(industries['code'], industries['shares']) if v == v and v}
    items = []
    for code, df in panel.items():
        if not STOCK.match(code) or df['date'].iat[-1] != data_date or len(df) < 21:
            continue
        t = df.iloc[-1]
        pct = (t['close'] / df['close'].iat[-2] - 1) * 100
        items.append({'code': code, 'name': names.get(code, code), 'industry': ind.get(code, '未分類'), 'pct': float(pct),
                      'cap': float(t['raw_close'] * shares[code]) if code in shares else None,
                      'turn': float((df['raw_close'] * df['volume']).tail(20).mean())})
    use_cap = items and sum(i['cap'] is not None for i in items) >= 0.8 * len(items)
    for i in items:
        i['size'] = (i['cap'] or 0) if use_cap else i['turn']
    up = sum(i['pct'] > 0 for i in items)
    down = sum(i['pct'] < 0 for i in items)
    svg = heatmap_svg(items)
    if not svg:
        return ''
    return (f'<h2 id="heatmap">{data_date} 個股漲跌熱力圖</h2>'
            f'<p class="muted">紅漲綠跌：漲越多紅色越深、跌越多綠色越深，±7% 以上最深；灰色為平盤；方塊大小＝{"市值" if use_cap else "近 20 日平均成交金額"}；'
            f'依產業分區，產業名稱後是加權平均漲跌。上漲 {up} 檔、下跌 {down} 檔。點方塊看個股分析，滑鼠停在方塊上看數字；手機可左右滑動。</p>'
            f'<div class="wrap">{svg}</div>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('codes', nargs='*')
    ap.add_argument('--quick', action='store_true')
    args = ap.parse_args()
    codes = args.codes or read_watchlist()
    shutil.rmtree(ROOT / 'docs' / 'stocks', ignore_errors=True)  # 每次重做，避免留下過期頁面
    (ROOT / 'docs').mkdir(exist_ok=True)
    since = (dt.date.today() - dt.timedelta(days=550)).isoformat()
    prices = store.load('prices', since=since)
    if prices.empty:
        sys.exit('資料庫是空的，請先執行 python update.py --backfill 400')
    actions = store.load('actions')
    prices = adjust_prices(prices, actions)
    n_adj = (prices['adj_factor'] != 1).groupby(prices['code']).any().sum()
    print(f'還原股價：{len(actions)} 筆除權息／減資事件，影響 {n_adj} 檔股票', flush=True)
    chip_all = store.load('institutional', since=(dt.date.today() - dt.timedelta(days=60)).isoformat())
    names = store.stock_names()
    data_date = prices['date'].max()

    print('計算全市場指標與 RS…', flush=True)
    general = prices[prices['code'].str.match(r'^[1-9]\d{3}$') | prices['code'].isin(codes)]
    panel = build_panel(general, min_days=MIN_DAYS)

    market = market_summary()
    weak = bool(market and market['weak'])

    # 產業強弱
    industries = store.load_industries()
    ind_map = dict(zip(industries['code'], industries['industry'])) if not industries.empty else {}
    ind_tbl, ind_stocks = industry_strength(panel, industries, chip_all, data_date)
    industry_page(ind_tbl, ind_stocks, names, data_date, heat_section(panel, industries, names, data_date))
    ind_info = {r.industry: r for r in ind_tbl.itertuples()} if not ind_tbl.empty else {}
    peer_map = load_map()

    def context(code, df):
        ctx = {}
        ind = ind_map.get(code)
        r = ind_info.get(ind)
        if r is not None:
            mem = ind_stocks[ind_stocks['industry'] == ind].sort_values('rs', ascending=False, na_position='last')
            codes_sorted = list(mem['code'])
            ctx['industry'] = {'name': ind, 'rank': int(r.rank), 'total': len(ind_tbl), 'label': industry_label(r.score),
                               'above20': r.above20, 'r20': r.r20, 'chip5': r.chip5, 'n': int(r.n),
                               'my_rank': codes_sorted.index(code) + 1 if code in codes_sorted else None,
                               'top': [{'code': m.code, 'name': names.get(m.code, m.code), 'rs': m.rs}
                                       for m in mem.head(5).itertuples() if m.code != code and not pd.isna(m.rs)][:4]}
        ctx['us'] = us_context(code, ind, df, peer_map)
        return ctx

    def context_line(ctx):
        parts = []
        i = ctx.get('industry')
        if i:
            parts.append(f'{i["name"]}產業強弱排第 {i["rank"]}/{i["total"]}（{i["label"]}）')
        u = ctx.get('us')
        if u and u.get('tone'):
            parts.append(f'美股同業{u["tone"]}')
        if not parts:
            return ''
        warn = ''
        if (i and i['label'] == '弱勢') or (u and u.get('tone') == '偏空'):
            warn = '，順風不足，進場要更保守'
        elif (i and i['label'] == '強勢') and (u and u.get('tone') == '偏多'):
            warn = '，產業和美股都順風'
        return '、'.join(parts) + warn + '。'

    made = {}

    def page(code, name, df, write_json=False):
        a = analyze(df)
        p = make_plan(a, weak)
        ctx = context(code, df)
        p['context'] = context_line(ctx)
        stock_page(code, name, df, a, chip_all[chip_all['code'] == code], p, write_json=write_json, ctx=ctx)
        made[code] = (code, name, p['stance'])
        return a, p

    rows = []
    for code in codes:
        df = panel.get(code)
        if df is None:
            print(f'{code}：資料不足 {MIN_DAYS} 天，先跳過（多補一些歷史資料）')
            continue
        name = names.get(code, code)
        a, p = page(code, name, df, write_json=True)
        rows.append({'stance': p['stance'], 'code': code, 'name': name, 'close': a['close'], 'change_pct': a['change_pct'],
                     'verdict': a['verdict'], 'alignment': a['alignment'], 'rs': a['rs_rating'],
                     'score': a['score'], 'total': len(a['checks'])})
        print(f'{name}（{code}）：{a["verdict"]}，檢查表 {a["score"]}/{len(a["checks"])}')

    # 全市場篩選
    bull, chip_picks, strong = [], [], []
    for code, df in panel.items():
        if df['date'].iat[-1] != data_date or not STOCK.match(code):
            continue
        t, y = df.iloc[-1], df.iloc[-2]
        avg = df['vol_lots'].tail(20).mean()
        if avg < 1000:
            continue
        ch = chip_all[chip_all['code'] == code]
        rs = t.get('rs_rating')
        item = {'code': code, 'name': names.get(code, code), 'close': float(t['close']),
                'change_pct': round((t['close'] / y['close'] - 1) * 100, 2), 'ma20': round(float(t['ma20']), 2),
                'avg_lots': avg, 'trust_streak': trust_streak(ch) if not ch.empty else 0,
                'rs': None if pd.isna(rs) else int(rs), 'adx': None if pd.isna(t['adx']) else round(float(t['adx']), 1)}
        is_bull = t['alignment'] == '多排' and t['close'] > t['ma20']
        if is_bull:
            bull.append(item)
        if (is_bull and item['rs'] is not None and item['rs'] >= 80 and item['adx'] is not None
                and item['adx'] >= 25 and t['pdi'] > t['mdi'] and t['wk_bull'] is True):
            strong.append(item)
        last = ch[ch['date'] == data_date]
        if item['trust_streak'] >= 3 and not last.empty and (last['foreign'].iat[0] or 0) > 0:
            chip_picks.append(item)
    bull.sort(key=lambda x: -x['avg_lots'])
    strong.sort(key=lambda x: -(x['rs'] or 0))
    chip_picks.sort(key=lambda x: (-x['trust_streak'], -x['avg_lots']))

    print('回測中…', flush=True)
    bt = backtest.run(panel, store.load('index', codes=['TAIEX']))
    backtest_page(bt, names)

    # 分析頁：篩選名單、回測最近交易的股票，以及（非 --quick 時）其他所有股票
    need = [x['code'] for x in strong[:50] + bull[:50] + chip_picks[:50]]
    if bt:
        need += [t['code'] for t in bt['strategies'][-1]['recent']]
    if not args.quick:
        need += sorted(panel)
        print(f'產生全部 {len(panel)} 檔股票的分析頁…', flush=True)
    for code in need:
        if code not in made and code in panel:
            try:
                page(code, names.get(code, code), panel[code])
            except Exception as e:  # noqa: BLE001  單一股票資料異常不影響其他
                print(f'  ! {code} 分析頁失敗：{e}')
    search_list(list(made.values()))

    index_page(rows, {'strong': strong, 'bull': bull, 'chip': chip_picks}, data_date, market)
    print(f'報告已寫到 docs/（{len(made)} 檔分析頁；資料截至 {data_date}；強勢 {len(strong)} 檔、多排 {len(bull)} 檔、法人雙買 {len(chip_picks)} 檔）')


if __name__ == '__main__':
    main()
