"""產業強弱與美股連動。"""

import functools

import numpy as np
import pandas as pd

from . import store
from .peers import US_NAMES, peers_for


def industry_strength(panel, industries, chip, data_date):
    """每個產業：檔數、平均 RS、站上月線比例、多排比例、5／20 日平均漲跌、近 5 日法人合計（張）。
    回傳 (產業表 DataFrame, 個股表 DataFrame)。"""
    ind = dict(zip(industries['code'], industries['industry'])) if not industries.empty else {}
    rows = []
    recent_dates = sorted(chip['date'].unique())[-5:] if not chip.empty else []
    chip5 = chip[chip['date'].isin(recent_dates)].groupby('code')['total'].sum() / 1000 if len(recent_dates) else pd.Series(dtype=float)
    for code, df in panel.items():
        if code not in ind or df['date'].iat[-1] != data_date or len(df) < 21:
            continue
        t = df.iloc[-1]
        rows.append({'code': code, 'industry': ind[code], 'close': float(t['close']),
                     'rs': None if pd.isna(t.get('rs_rating')) else float(t['rs_rating']),
                     'above20': bool(t['close'] > t['ma20']), 'bull': t['alignment'] == '多排',
                     'r5': float(t['close'] / df['close'].iat[-6] - 1), 'r20': float(t['close'] / df['close'].iat[-21] - 1),
                     'chip5': float(chip5.get(code, 0.0)), 'vol': float(df['vol_lots'].tail(20).mean())})
    stocks = pd.DataFrame(rows)
    if stocks.empty:
        return pd.DataFrame(), stocks
    g = stocks.groupby('industry')
    out = pd.DataFrame({
        'n': g.size(), 'rs': g['rs'].mean(), 'above20': g['above20'].mean(), 'bull': g['bull'].mean(),
        'r5': g['r5'].median(), 'r20': g['r20'].median(), 'chip5': g['chip5'].sum(),
    })
    out = out[out['n'] >= 3]
    # 綜合分數：RS 平均、站上月線比例、20 日漲跌的排名平均
    out['score'] = (out['rs'].rank(pct=True) + out['above20'].rank(pct=True) + out['r20'].rank(pct=True)) / 3 * 100
    out = out.sort_values('score', ascending=False)
    out['rank'] = range(1, len(out) + 1)
    return out.reset_index(), stocks


def industry_label(score):
    if score >= 70:
        return '強勢'
    if score <= 30:
        return '弱勢'
    return '中性'


@functools.lru_cache(maxsize=None)
def _us(symbol):
    return store.load_us(symbol)


@functools.lru_cache(maxsize=None)
def us_stats(symbol):
    """單一美股的近況：收盤、1／5／20 日漲跌、是否在月線（20 日）與季線（60 日）上、趨勢。"""
    df = _us(symbol)
    if len(df) < 61:
        return None
    c = df['close'].astype(float)
    ma20, ma60 = c.rolling(20).mean().iat[-1], c.rolling(60).mean().iat[-1]
    slope20 = ma20 - c.rolling(20).mean().iat[-6]
    last = c.iat[-1]
    if last > ma20 > ma60 and slope20 > 0:
        trend = '多頭'
    elif last < ma20 < ma60 and slope20 < 0:
        trend = '空頭'
    else:
        trend = '整理'
    return {'symbol': symbol, 'name': US_NAMES.get(symbol, symbol), 'date': df['date'].iat[-1], 'close': float(last),
            'r1': float(last / c.iat[-2] - 1), 'r5': float(last / c.iat[-6] - 1), 'r20': float(last / c.iat[-21] - 1),
            'above20': bool(last > ma20), 'above60': bool(last > ma60), 'trend': trend}


def us_corr(tw_df, symbol, days=120):
    """連動係數：美股「前一個交易日」漲跌 vs 台股「當天」漲跌（美股收盤在台股開盤前），近 days 日的相關係數。"""
    us = _us(symbol)
    if len(us) < 30 or len(tw_df) < 30:
        return None
    u = us[['date', 'close']].copy()
    u['ur'] = u['close'].astype(float).pct_change()
    t = tw_df[['date', 'close']].copy()
    t['tr'] = t['close'].pct_change()
    t = t.tail(days + 1)
    # 每個台股交易日，對到「日期早於它」的最近一個美股交易日
    m = pd.merge_asof(t.assign(d=pd.to_datetime(t['date'])).sort_values('d'),
                      u.assign(d=pd.to_datetime(u['date']) + pd.Timedelta(days=1)).sort_values('d')[['d', 'ur']],
                      on='d', direction='backward').dropna(subset=['tr', 'ur'])
    if len(m) < 30:
        return None
    return float(np.corrcoef(m['tr'], m['ur'])[0, 1])


def corr_label(c):
    if c is None:
        return '—'
    if c >= 0.5:
        return '高度連動'
    if c >= 0.3:
        return '中度連動'
    if c >= 0.1:
        return '低度連動'
    return '幾乎不連動'


def us_context(code, industry, tw_df, peer_map):
    """個股頁用：美股同業清單與一句話摘要。"""
    items = []
    for sym in peers_for(code, industry, peer_map):
        st = us_stats(sym)
        if not st:
            continue
        st = dict(st)
        st['corr'] = us_corr(tw_df, sym)
        st['corr_label'] = corr_label(st['corr'])
        items.append(st)
    if not items:
        return {'items': [], 'summary': '還沒有美股資料（下一次每日更新會抓）。'}
    up = sum(i['trend'] == '多頭' for i in items)
    down = sum(i['trend'] == '空頭' for i in items)
    tone = '偏多' if up > down else '偏空' if down > up else '分歧'
    best = max(items, key=lambda i: i['corr'] or -1)
    summary = f'美股同業近期{tone}（{up} 檔多頭、{down} 檔空頭）'
    if best['corr'] is not None and best['corr'] >= 0.3:
        summary += f'；跟{best["name"]}{best["corr_label"]}（係數 {best["corr"]:.2f}），前一晚它的漲跌值得留意'
    elif best['corr'] is not None:
        summary += '；不過連動程度都不高，美股對這檔的短線影響有限'
    return {'items': items, 'summary': summary + '。', 'tone': tone}
