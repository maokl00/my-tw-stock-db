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

    # ADX／DMI（14）：趨勢強度。ADX ≥ 25 有趨勢、< 20 盤整；+DI > −DI 代表多方主導
    prev_c = c.shift()
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    up_move, dn_move = h.diff(), -l.diff()
    pdm = up_move.where((up_move > dn_move) & (up_move > 0), 0.0)
    mdm = dn_move.where((dn_move > up_move) & (dn_move > 0), 0.0)
    w = lambda x: x.ewm(alpha=1 / 14, adjust=False).mean()  # noqa: E731（Wilder 平滑）
    atr = w(tr)
    df['pdi'] = 100 * w(pdm) / atr.replace(0, np.nan)
    df['mdi'] = 100 * w(mdm) / atr.replace(0, np.nan)
    dx = 100 * (df['pdi'] - df['mdi']).abs() / (df['pdi'] + df['mdi']).replace(0, np.nan)
    df['adx'] = w(dx.fillna(0))
    df.loc[df.index < 27, ['pdi', 'mdi', 'adx']] = np.nan  # 前 27 天還不穩定

    # 週線：用「上一個已收完的週」判斷，避免偷看未來
    d = pd.to_datetime(df['date'])
    wk = df.set_index(d)['close'].resample('W-FRI').last().dropna()
    wk_ma10 = wk.rolling(10).mean()
    wk_bull = (wk > wk_ma10) & (wk_ma10 > wk_ma10.shift(1))
    wk_end = d.dt.to_period('W-FRI').dt.start_time - pd.Timedelta(days=1)  # 本週起點（週六）的前一天＝上週五
    df['wk_close'] = wk_end.map(wk).values
    df['wk_ma10'] = wk_end.map(wk_ma10).values
    df['wk_bull'] = wk_end.map(wk_bull.where(wk_ma10.notna())).values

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
