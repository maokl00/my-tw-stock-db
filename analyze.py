"""讀資料庫 → 算指標 → 型態判讀 → 產生 docs/ 網頁報告。

用法：
    python analyze.py            # 自選股（watchlist.txt）＋全市場篩選
    python analyze.py 6239 2330  # 只分析指定股票
"""

import datetime as dt
import pathlib
import sys

from twdb import store
from twdb.indicators import add_indicators
from twdb.patterns import analyze
from twdb.report import index_page, stock_page

ROOT = pathlib.Path(__file__).resolve().parent
MIN_DAYS = 70  # 至少要有 70 個交易日才算得出季線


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
    return {'close': close, 'change_pct': round((close / prev - 1) * 100, 2), 'ma20': ma20, 'ma60': ma60, 'text': text}


def main():
    codes = sys.argv[1:] or read_watchlist()
    since = (dt.date.today() - dt.timedelta(days=550)).isoformat()
    prices = store.load('prices', since=since)
    if prices.empty:
        sys.exit('資料庫是空的，請先執行 python update.py --backfill 400')
    chip_all = store.load('institutional', since=(dt.date.today() - dt.timedelta(days=60)).isoformat())
    names = store.stock_names()
    data_date = prices['date'].max()

    rows = []
    for code in codes:
        df = prices[prices['code'] == code]
        if len(df) < MIN_DAYS:
            print(f'{code}：資料只有 {len(df)} 天，不足 {MIN_DAYS} 天，先跳過（多補一些歷史資料）')
            continue
        df = add_indicators(df)
        a = analyze(df)
        name = names.get(code, code)
        stock_page(code, name, df, a, chip_all[chip_all['code'] == code])
        rows.append({'code': code, 'name': name, 'close': a['close'], 'change_pct': a['change_pct'],
                     'verdict': a['verdict'], 'alignment': a['alignment'], 'score': a['score'], 'total': len(a['checks'])})
        print(f'{name}（{code}）：{a["verdict"]}，檢查表 {a["score"]}/{len(a["checks"])}')

    # 全市場篩選（只看最近 90 天，速度快）
    recent = prices[prices['date'] >= (dt.date.fromisoformat(data_date) - dt.timedelta(days=130)).isoformat()]
    bull, chip_picks = [], []
    for code, df in recent.groupby('code'):
        if len(df) < 60 or df['date'].iat[-1] != data_date or not code[0].isdigit() or code.startswith('0'):
            continue
        df = add_indicators(df)
        t, y = df.iloc[-1], df.iloc[-2]
        avg = df['vol_lots'].tail(20).mean()
        if avg < 1000:
            continue
        ch = chip_all[chip_all['code'] == code]
        item = {'code': code, 'name': names.get(code, code), 'close': float(t['close']),
                'change_pct': round((t['close'] / y['close'] - 1) * 100, 2), 'ma20': round(float(t['ma20']), 2),
                'avg_lots': avg, 'trust_streak': trust_streak(ch) if not ch.empty else 0}
        if t['alignment'] == '多排' and t['close'] > t['ma20']:
            bull.append(item)
        last = ch[ch['date'] == data_date]
        if item['trust_streak'] >= 3 and not last.empty and (last['foreign'].iat[0] or 0) > 0:
            chip_picks.append(item)
    bull.sort(key=lambda x: -x['avg_lots'])
    chip_picks.sort(key=lambda x: (-x['trust_streak'], -x['avg_lots']))

    # 篩選出來的股票也各做一頁分析（每類最多 50 檔，和總覽表格一致）
    made = set(r['code'] for r in rows)
    for item in bull[:50] + chip_picks[:50]:
        code = item['code']
        if code in made:
            continue
        df = prices[prices['code'] == code]
        if len(df) < MIN_DAYS:
            continue
        df = add_indicators(df)
        stock_page(code, item['name'], df, analyze(df), chip_all[chip_all['code'] == code])
        made.add(code)
    # 刪掉今天已經不在自選股或篩選名單裡的舊頁面，避免看到過期分析
    stock_dir = ROOT / 'docs' / 'stocks'
    for f in stock_dir.glob('*.*'):
        if f.stem not in made:
            f.unlink()

    index_page(rows, {'bull': bull, 'chip': chip_picks}, data_date, market_summary())
    print(f'報告已寫到 docs/（資料截至 {data_date}；多排 {len(bull)} 檔、法人雙買 {len(chip_picks)} 檔）')


if __name__ == '__main__':
    main()
