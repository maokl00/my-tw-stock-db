"""技術指標（台股常用參數）。輸入一檔股票依日期排序的 DataFrame（open/high/low/close/volume）。"""

import numpy as np
import pandas as pd


def add_indicators(df):
    df = df.sort_values('date').reset_index(drop=True).copy()
    c, h, l = df['close'], df['high'], df['low']
    for n in (5, 10, 20, 60):
        df[f'ma{n}'] = c.rolling(n).mean()
    df['vol_lots'] = df['volume'] / 1000
    df['vol_ma5'] = df['vol_lots'].rolling(5).mean()

    # KD（9,3,3）：RSV 用 9 日最高最低；K、D 起始值 50
    low9, high9 = l.rolling(9).min(), h.rolling(9).max()
    rsv = ((c - low9) / (high9 - low9).replace(0, np.nan) * 100).fillna(50)
    k, d, ks, ds = 50.0, 50.0, [], []
    for i, v in enumerate(rsv):
        if i < 8:
            ks.append(np.nan); ds.append(np.nan); continue
        k = k * 2 / 3 + v / 3
        d = d * 2 / 3 + k / 3
        ks.append(k); ds.append(d)
    df['kd_k'], df['kd_d'] = ks, ds

    # MACD（12,26,9）
    ema12, ema26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    df['macd_dif'] = ema12 - ema26
    df['macd_signal'] = df['macd_dif'].ewm(span=9, adjust=False).mean()
    df['macd_osc'] = df['macd_dif'] - df['macd_signal']

    # RSI（Wilder）
    diff = c.diff()
    for n in (6, 12):
        up = diff.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
        dn = (-diff.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
        df[f'rsi{n}'] = 100 - 100 / (1 + up / dn.replace(0, np.nan))

    df['bias20'] = (c / df['ma20'] - 1) * 100
    df['alignment'] = [_alignment(r) for r in df[['ma5', 'ma10', 'ma20', 'ma60']].itertuples(index=False)]
    return df


def _alignment(r):
    if any(pd.isna(x) for x in r):
        return '資料不足'
    a, b, c, d = r
    if a > b > c > d:
        return '多排'
    if a < b < c < d:
        return '空排'
    return '交叉混雜'
