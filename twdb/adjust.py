"""還原股價（還原權值）：把除權息、減資造成的跳空調掉，讓歷史價格可以直接比較。

每一個事件的調整係數 = 參考價 ÷ 前一天收盤價（例如收 100、配 5 元 → 95 / 100 = 0.95），
事件「之前」的開高低收都乘上這個係數（多個事件會連乘）。最近的價格不變。
成交量不調整。
"""

import numpy as np
import pandas as pd


def adjust_prices(prices, actions):
    """prices：日 K（含 code, date, open/high/low/close）；actions：除權息／減資事件。
    回傳加上 adj_factor 欄位、且開高低收已還原的新 DataFrame（原始收盤保留在 raw_close）。"""
    df = prices.copy()
    df['raw_close'] = df['close']
    df['adj_factor'] = 1.0
    if actions is None or actions.empty:
        return df
    a = actions.copy()
    a['f'] = a['ref_price'] / a['prev_close']
    a = a[(a['f'] > 0.05) & (a['f'] < 5)]  # 排除明顯錯誤的資料
    # 同一天同一檔有多筆（例如除權又除息分開列）時連乘
    a = a.groupby(['code', 'date'], as_index=False)['f'].prod()
    out = []
    for code, g in df.groupby('code', sort=False):
        ev = a[a['code'] == code]
        if ev.empty:
            out.append(g)
            continue
        g = g.sort_values('date').copy()
        factor = np.ones(len(g))
        dates = g['date'].values
        for d, f in zip(ev['date'], ev['f']):
            factor[dates < d] *= f  # 事件日之前的價格都乘上係數
        for col in ('open', 'high', 'low', 'close'):
            g[col] = g[col] * factor
        g['adj_factor'] = factor
        out.append(g)
    return pd.concat(out, ignore_index=True)
