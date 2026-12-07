"""資料庫：每個交易日一個 CSV 檔，放在 data/ 底下。

一天一個檔，每天只新增檔案、不改舊檔，git 歷史才不會越長越肥。

data/prices/2026/2026-12-01.csv        每日行情（上市＋上櫃）
data/institutional/2026/2026-12-01.csv 三大法人買賣超
data/index.csv                 加權指數
data/stocks.csv                股票代號、名稱、市場

同一天同一檔重複寫入時，以新的覆蓋舊的。
"""

import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'

KEYS = {'prices': ['date', 'code'], 'institutional': ['date', 'code'], 'index': ['date', 'code'],
        'actions': ['date', 'code']}
COLUMNS = {
    'prices': ['date', 'code', 'name', 'market', 'open', 'high', 'low', 'close', 'volume'],
    'institutional': ['date', 'code', 'foreign', 'trust', 'dealer', 'total'],
    'index': ['date', 'code', 'close'],
    'actions': ['date', 'code', 'prev_close', 'ref_price', 'kind'],
}
SINGLE_FILE = {'index': 'index.csv', 'actions': 'corporate_actions.csv'}  # 這兩種資料量小，存成單一檔


def _day_path(kind, day):
    return DATA / kind / day[:4] / f'{day}.csv'


def _upsert(path, df, keys, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    df = df.reindex(columns=columns)
    if path.exists():
        old = pd.read_csv(path, dtype={'code': str})
        df = pd.concat([old, df], ignore_index=True)
    df = df.drop_duplicates(keys, keep='last').sort_values(keys)
    df.to_csv(path, index=False, lineterminator='\n')
    return len(df)


def save(kind, rows):
    """存一批資料（list[dict]）。回傳寫入筆數。"""
    if not rows:
        return 0
    df = pd.DataFrame(rows)
    df['code'] = df['code'].astype(str)
    if kind in SINGLE_FILE:
        _upsert(DATA / SINGLE_FILE[kind], df, KEYS[kind], COLUMNS[kind])
        return len(df)
    for day, part in df.groupby(df['date']):
        _upsert(_day_path(kind, day), part, KEYS[kind], COLUMNS[kind])
    if kind == 'prices':
        names = df[['code', 'name', 'market']].drop_duplicates('code', keep='last')
        p = DATA / 'stocks.csv'
        if p.exists():
            names = pd.concat([pd.read_csv(p, dtype={'code': str}), names]).drop_duplicates('code', keep='last')
        names.sort_values('code').to_csv(p, index=False, lineterminator='\n')
    return len(df)


def has_date(kind, date):
    return _day_path(kind, date.isoformat()).exists()


def load(kind, codes=None, since=None):
    """讀出資料成 DataFrame。codes：只要哪些股票；since：'YYYY-MM-DD' 之後。"""
    if kind in SINGLE_FILE:
        p = DATA / SINGLE_FILE[kind]
        df = pd.read_csv(p, dtype={'code': str}) if p.exists() else pd.DataFrame(columns=COLUMNS[kind])
    else:
        files = sorted((DATA / kind).glob('*/*.csv'))
        if since:
            files = [f for f in files if f.stem >= since]
        parts = [pd.read_csv(f, dtype={'code': str}) for f in files]
        df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLUMNS[kind])
    if codes is not None:
        df = df[df['code'].isin([str(c) for c in codes])]
    if since:
        df = df[df['date'] >= since]
    return df.sort_values(['code', 'date']).reset_index(drop=True)


def stock_names():
    p = DATA / 'stocks.csv'
    if not p.exists():
        return {}
    df = pd.read_csv(p, dtype={'code': str})
    return dict(zip(df['code'], df['name']))


def has_market(date, market):
    """那一天的行情檔裡有沒有某個市場（TWSE／TPEx）的資料。"""
    p = _day_path('prices', date.isoformat())
    if not p.exists():
        return False
    return (pd.read_csv(p, usecols=['market'])['market'] == market).any()


# ---------- 產業分類與美股 ----------

def save_industries(rows):
    if not rows:
        return 0
    df = pd.DataFrame(rows).drop_duplicates('code', keep='last').sort_values('code')
    df.to_csv(DATA / 'industries.csv', index=False, lineterminator='\n')
    return len(df)


def load_industries():
    p = DATA / 'industries.csv'
    return (pd.read_csv(p, dtype={'code': str}) if p.exists()
            else pd.DataFrame(columns=['code', 'name', 'market', 'industry', 'shares']))


def _us_path(symbol):
    return DATA / 'us' / (symbol.replace('^', '_').replace('/', '-') + '.csv')


def save_us(symbol, rows):
    if not rows:
        return 0
    p = _us_path(symbol)
    p.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    if p.exists():
        df = pd.concat([pd.read_csv(p), df]).drop_duplicates('date', keep='last')
    df.sort_values('date').round(4).to_csv(p, index=False, lineterminator='\n')
    return len(df)


def load_us(symbol):
    p = _us_path(symbol)
    return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=['date', 'open', 'high', 'low', 'close', 'volume'])
