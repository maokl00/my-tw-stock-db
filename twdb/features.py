"""全市場一起算的特徵：相對強弱 RS。

RS 分數 = 2 × 近 63 日漲幅 + 近 126 日漲幅（近一季權重加倍，參考歐尼爾的做法），
每天把全部股票的 RS 分數排名換成 1～99 的 RS 等級：99 代表比 99% 的股票強。
"""

import pandas as pd

from .indicators import add_indicators

RS_SHORT, RS_LONG = 63, 126


def rs_ratings(prices):
    """prices：全市場日 K。回傳 DataFrame（date, code, rs_score, rs_rating）。"""
    close = prices.pivot_table(index='date', columns='code', values='close').sort_index()
    score = 2 * close.pct_change(RS_SHORT, fill_method=None) + close.pct_change(RS_LONG, fill_method=None)
    rating = score.rank(axis=1, pct=True).mul(98).add(1).round()
    out = pd.concat({'rs_score': score.stack(), 'rs_rating': rating.stack()}, axis=1).reset_index()
    return out


def build_panel(prices, codes=None, min_days=70):
    """幫每檔股票算好指標＋RS，回傳 {code: DataFrame}。codes=None 代表全部一般股票。"""
    rs = rs_ratings(prices)
    panel = {}
    for code, df in prices.groupby('code'):
        if codes is not None and code not in codes:
            continue
        if len(df) < min_days:
            continue
        df = add_indicators(df)
        df = df.merge(rs[rs['code'] == code][['date', 'rs_score', 'rs_rating']], on='date', how='left')
        panel[code] = df
    return panel
