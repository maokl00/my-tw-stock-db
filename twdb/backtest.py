"""回測：用歷史資料檢驗各種條件組合「過去」的實際效果。

規則（每檔股票各自計算）：
- 進場：條件第一次成立的隔天開盤買進（已持有就不重複買）。
- 出場：收盤跌破月線（MA20）的隔天開盤賣出；最多持有 60 個交易日；資料結束時以最後收盤計算。
- 成本：手續費 0.1425% × 2 ＋ 證交稅 0.3%，每筆交易扣 0.585%。
- 只看 20 日均量 1,000 張以上的一般股票（排除 ETF）。

- 使用還原權值後的股價（除權息、減資已調整）。如果持有期間仍有超過漲跌幅限制（±10%）、
  又查不到公告的跳空（例如分割、資料錯誤），那筆交易會排除，避免算出假的大賺大賠。

注意：歷史結果不代表未來；資料期間短時，結果受當時行情影響很大。
"""

import numpy as np
import pandas as pd

COST = 0.00585
MAX_HOLD = 60
FWD = 20  # 另外算「訊號出現後 20 個交易日」的平均漲跌

STRATEGIES = [
    ('s1', '四線多排＋站上月線', '型態學基本多頭條件'),
    ('s2', '＋RS ≥ 80', '再要求近 3～6 個月漲幅贏過八成股票'),
    ('s3', '＋ADX ≥ 25 且 +DI > −DI', '再要求趨勢明確、多方主導'),
    ('s4', '＋週線多頭', '再要求週收盤在上揚的 10 週線上'),
    ('s5', '＋大盤在季線上', '再要求加權指數在季線之上（道氏理論：個股跟大盤同方向；全部條件）'),
]


def _conditions(df, mkt_ok=None):
    liquid = df['vol_lots'].rolling(20).mean() >= 1000
    s1 = (df['alignment'] == '多排') & (df['close'] > df['ma20']) & liquid
    s2 = s1 & (df['rs_rating'] >= 80)
    s3 = s2 & (df['adx'] >= 25) & (df['pdi'] > df['mdi'])
    s4 = s3 & (df['wk_bull'] == True)  # noqa: E712（含 NaN）
    s5 = s4 & (df['date'].map(mkt_ok).fillna(False).astype(bool) if mkt_ok is not None else False)
    return {'s1': s1, 's2': s2, 's3': s3, 's4': s4, 's5': s5}


def _gaps(df):
    """超過漲跌幅限制的跳空（除權、減資、分割、資料錯誤）。"""
    prev = df['close'].shift()
    return (((df['open'] / prev - 1).abs() > 0.105) | ((df['close'] / prev - 1).abs() > 0.105)).fillna(False).values


def _trades(df, cond, code, gaps=None):
    o, c, ma20, dates = df['open'].values, df['close'].values, df['ma20'].values, df['date'].values
    gaps = _gaps(df) if gaps is None else gaps
    cond = cond.fillna(False).values
    out, i, n = [], 1, len(df)
    while i < n - 1:
        if cond[i] and not cond[i - 1]:  # 條件「剛成立」的那天才算訊號
            e = i + 1
            if np.isnan(o[e]):
                i += 1
                continue
            j, x, reason = e, None, '資料結束'
            while j < n:
                if c[j] < ma20[j]:
                    x, reason = j + 1, '跌破月線'
                    break
                if j - e + 1 >= MAX_HOLD:
                    x, reason = j + 1, '持有滿 60 日'
                    break
                j += 1
            if x is not None and x < n:
                px, xd, xi = o[x], dates[x], x
            else:
                px, xd, xi, reason = c[-1], dates[-1], n - 1, '持有中（以最新收盤計）'
            if gaps[e + 1:xi + 1].any():  # 持有期間有除權／減資跳空，排除
                i = xi
                continue
            ret = px / o[e] - 1 - COST
            out.append({'code': code, 'entry': dates[e], 'exit': xd, 'entry_px': float(o[e]), 'exit_px': float(px),
                        'ret': float(ret), 'days': int(xi - e), 'reason': reason, 'exit_i': xi})
            i = xi
        else:
            i += 1
    return out


def _stats(trades):
    if not trades:
        return {'trades': 0}
    r = np.array([t['ret'] for t in trades])
    wins, losses = r[r > 0], r[r <= 0]
    return {'trades': int(len(r)), 'win_rate': float((r > 0).mean()), 'avg': float(r.mean()), 'median': float(np.median(r)),
            'avg_win': float(wins.mean()) if len(wins) else 0.0, 'avg_loss': float(losses.mean()) if len(losses) else 0.0,
            'payoff': float(wins.mean() / -losses.mean()) if len(wins) and len(losses) and losses.mean() < 0 else None,
            'worst': float(r.min()), 'best': float(r.max()), 'days': float(np.mean([t['days'] for t in trades]))}


def run(panel, taiex=None):
    """panel：{code: 加好指標與 RS 的 DataFrame}。回傳回測結果 dict。"""
    start = None
    for df in panel.values():
        d = df.loc[df['rs_rating'].notna(), 'date']
        if len(d):
            start = d.iat[0] if start is None else min(start, d.iat[0])
    if start is None:
        return None
    end = max(df['date'].iat[-1] for df in panel.values())

    mkt_ok = None
    if taiex is not None and len(taiex) > 60:
        tx = taiex.sort_values('date').set_index('date')['close']
        mkt_ok = (tx > tx.rolling(60).mean())
    trades = {k: [] for k, _, _ in STRATEGIES}
    fwd = {k: [] for k, _, _ in STRATEGIES}
    base_fwd = []
    for code, df in panel.items():
        if not code[0].isdigit() or code.startswith('0'):
            continue
        df = df[df['date'] >= start].reset_index(drop=True)
        if len(df) < 30:
            continue
        gaps = _gaps(df)
        f = df['close'].shift(-FWD) / df['open'].shift(-1) - 1 - COST
        bad = pd.Series(gaps).rolling(FWD + 1, min_periods=1).max().shift(-(FWD + 1)).fillna(1).astype(bool)
        f = f.where(~bad.values)
        liquid = df['vol_lots'].rolling(20, min_periods=1).mean() >= 1000
        base_fwd.append(f[liquid].dropna().values)
        for k, cond in _conditions(df, mkt_ok).items():
            trades[k] += _trades(df, cond, code, gaps)
            first = cond.fillna(False) & ~cond.shift(1, fill_value=False).fillna(False)
            fwd[k].append(f[first].dropna().values)

    base = np.concatenate(base_fwd) if base_fwd else np.array([])
    result = {'start': start, 'end': end, 'fwd_days': FWD, 'cost': COST, 'strategies': [],
              'baseline_fwd': {'n': int(len(base)), 'avg': float(base.mean()) if len(base) else None,
                               'win_rate': float((base > 0).mean()) if len(base) else None}}
    if taiex is not None and len(taiex):
        t = taiex[(taiex['date'] >= start) & (taiex['date'] <= end)]['close']
        if len(t) > 1:
            result['taiex_ret'] = float(t.iat[-1] / t.iat[0] - 1)
    for k, title, desc in STRATEGIES:
        fv = np.concatenate(fwd[k]) if fwd[k] else np.array([])
        st = _stats(trades[k])
        st.update({'key': k, 'title': title, 'desc': desc,
                   'fwd_n': int(len(fv)), 'fwd_avg': float(fv.mean()) if len(fv) else None,
                   'fwd_win': float((fv > 0).mean()) if len(fv) else None,
                   'recent': sorted(trades[k], key=lambda t: t['entry'], reverse=True)[:15]})
        result['strategies'].append(st)
    return result
