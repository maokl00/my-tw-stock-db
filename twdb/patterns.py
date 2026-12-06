"""型態學判讀：波段高低點、趨勢、N 字底、支撐壓力、進場檢查表與結論。

方法依朱家紅、林穎老師型態學的公開教學重點整理（頭頭高底底高、四線多排、
N 字測量、回後買上漲／彈後空下跌）。只是技術面框架，不構成投資建議。
"""

import math

import pandas as pd

PIVOT = 5        # 左右各 5 根 K 棒都比它低（高）才算波段高（低）點
N_LOOKBACK = 40  # N 字底在最近 40 個交易日內找


def _r(x, nd=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return int(round(float(x))) if nd == 0 else round(float(x), nd)


def _ok(x):
    return x is not None and not (isinstance(x, float) and math.isnan(x)) and not pd.isna(x)


def swings(df, k=PIVOT):
    """回傳 (高點 list, 低點 list)，每個是 {'date', 'price', 'i'}，舊到新。"""
    highs, lows = [], []
    h, l = df['high'].values, df['low'].values
    for i in range(k, len(df) - k):
        if h[i] == max(h[i - k:i + k + 1]) and h[i] > max(h[i - k:i]):
            highs.append({'i': i, 'date': df['date'].iat[i], 'price': float(h[i])})
        if l[i] == min(l[i - k:i + k + 1]) and l[i] < min(l[i - k:i]):
            lows.append({'i': i, 'date': df['date'].iat[i], 'price': float(l[i])})
    return highs, lows


def trend(highs, lows):
    if len(highs) < 2 or len(lows) < 2:
        return '資料不足', '波段高低點不夠，無法判斷'
    h1, h2, l1, l2 = highs[-2]['price'], highs[-1]['price'], lows[-2]['price'], lows[-1]['price']
    if h2 > h1 and l2 > l1:
        return '多頭', f'頭頭高（{h1:g}→{h2:g}）、底底高（{l1:g}→{l2:g}）'
    if h2 < h1 and l2 < l1:
        return '空頭', f'頭頭低（{h1:g}→{h2:g}）、底底低（{l1:g}→{l2:g}）'
    return '盤整', f'高點 {h1:g}→{h2:g}、低點 {l1:g}→{l2:g}，方向不一致'


def n_pattern(df, lookback=N_LOOKBACK):
    """近期 N 字底：A＝最近 lookback 日最低點；C＝A 之後的最低點；B＝A、C 之間最高點。
    C > A 才成立，目標＝C + (B − A)。"""
    recent = df.tail(lookback)
    if len(recent) < 5:
        return None
    ai = recent['low'].idxmin()
    after = df.loc[ai + 1:]
    if len(after) < 2:
        return None
    ci = after['low'].idxmin()
    between = df.loc[ai + 1:ci - 1]
    if between.empty:
        return None
    bi = between['high'].idxmax()
    a, b, c = df.at[ai, 'low'], df.at[bi, 'high'], df.at[ci, 'low']
    if not (c > a and b > c):
        return None
    return {'A': {'date': df.at[ai, 'date'], 'price': float(a)},
            'B': {'date': df.at[bi, 'date'], 'price': float(b)},
            'C': {'date': df.at[ci, 'date'], 'price': float(c)},
            'target': round(float(c + (b - a)), 2)}


def analyze(df):
    """df：已加上指標（indicators.add_indicators）的單一股票資料。回傳 dict。"""
    df = df.reset_index(drop=True)
    t, y = df.iloc[-1], df.iloc[-2]
    highs, lows = swings(df)
    tr, tr_text = trend(highs, lows)
    n = n_pattern(df)
    peak_i = df['high'].idxmax()
    prev5 = df['vol_lots'].iloc[-6:-1].mean()
    ma20_slope = t['ma20'] - df['ma20'].iloc[-6] if len(df) > 6 else float('nan')
    ma60_slope = t['ma60'] - df['ma60'].iloc[-6] if len(df) > 6 else float('nan')
    close = float(t['close'])

    levels = [{'label': '期間最高', 'price': float(df.at[peak_i, 'high']), 'date': df.at[peak_i, 'date']}]
    for s in highs[-3:]:
        levels.append({'label': '波段高點', 'price': s['price'], 'date': s['date']})
    for s in lows[-3:]:
        levels.append({'label': '波段低點', 'price': s['price'], 'date': s['date']})
    for k in ('ma20', 'ma60'):
        if not pd.isna(t[k]):
            levels.append({'label': '月線' if k == 'ma20' else '季線', 'price': round(float(t[k]), 2), 'date': t['date']})
    if n:
        levels += [{'label': 'N 字 B 點（反彈高）', 'price': n['B']['price'], 'date': n['B']['date']},
                   {'label': 'N 字 C 點（回測低）', 'price': n['C']['price'], 'date': n['C']['date']},
                   {'label': 'N 字目標', 'price': n['target'], 'date': ''}]
    seen, uniq = set(), []
    for lv in sorted(levels, key=lambda x: -x['price']):
        key = (round(lv['price'], 2), lv['label'])
        if key in seen:
            continue
        seen.add(key)
        lv['role'] = '壓力' if lv['price'] > close else '支撐'
        uniq.append(lv)

    vol_ratio = float(t['vol_lots'] / prev5) if prev5 else float('nan')
    checks = [
        ('收盤站上月線', f"收盤 {close:g}／月線 {_r(t['ma20'])}", close > t['ma20']),
        ('月線上揚', f'月線 5 日變化 {_r(ma20_slope, 1)}', ma20_slope > 0),
        ('站上季線', f"收盤 {close:g}／季線 {_r(t['ma60'])}", close > t['ma60']),
        ('季線上揚', f'季線 5 日變化 {_r(ma60_slope, 1)}', ma60_slope > 0),
        ('四線多排（5>10>20>60）', f"均線排列：{t['alignment']}", t['alignment'] == '多排'),
        ('波段頭頭高、底底高', tr_text, tr == '多頭'),
        ('短線 N 字底（底底高）', f"A {n['A']['price']:g} → B {n['B']['price']:g} → C {n['C']['price']:g}" if n else '近期沒有 N 字底', n is not None),
        ('KD 黃金交叉（K>D）', f"K {_r(t['kd_k'], 1)}／D {_r(t['kd_d'], 1)}", t['kd_k'] > t['kd_d']),
        ('MACD 柱狀體為正', f"柱狀體 {_r(t['macd_osc'])}", t['macd_osc'] > 0),
        ('帶量（≥ 前 5 日均量 1.5 倍）', f'量比 {_r(vol_ratio)} 倍', vol_ratio >= 1.5),
    ]
    rs = t.get('rs_rating')
    adx, pdi, mdi = t.get('adx'), t.get('pdi'), t.get('mdi')
    wk = t.get('wk_bull')
    checks += [
        ('相對強弱 RS ≥ 80（贏過八成股票）', f'RS 等級 {_r(rs, 0)}' if _ok(rs) else 'RS：資料不足（需 126 個交易日）', _ok(rs) and rs >= 80),
        ('ADX ≥ 25 且多方主導（+DI > −DI）', f'ADX {_r(adx, 1)}、+DI {_r(pdi, 1)}、−DI {_r(mdi, 1)}' if _ok(adx) else 'ADX：資料不足',
         _ok(adx) and adx >= 25 and pdi > mdi),
        ('週線多頭（週收盤在 10 週線上、10 週線上揚）',
         f"上週收 {_r(t.get('wk_close'))}／10 週線 {_r(t.get('wk_ma10'))}" if _ok(t.get('wk_ma10')) else '週線：資料不足',
         bool(wk) if _ok(wk) else False),
    ]
    checks = [{'item': a, 'detail': b, 'pass': bool(c) if not pd.isna(c) else False} for a, b, c in checks]

    verdict, advice = _verdict(tr, close, t, ma20_slope, n)
    if _ok(adx):
        advice = advice + ([f'ADX {adx:.0f}：趨勢明確，順勢操作的訊號可信度較高。'] if adx >= 25 else
                           [f'ADX {adx:.0f}：偏盤整，突破和均線訊號容易失敗，宜縮小部位或等 ADX 上升。'] if adx < 20 else [])
    return {
        'date': t['date'], 'close': close,
        'change': _r(close - y['close']), 'change_pct': _r((close / y['close'] - 1) * 100),
        'peak': float(df.at[peak_i, 'high']), 'peak_date': df.at[peak_i, 'date'],
        'from_peak_pct': _r((close / df.at[peak_i, 'high'] - 1) * 100, 1),
        'ma5': _r(t['ma5']), 'ma20': _r(t['ma20']), 'ma60': _r(t['ma60']),
        'ma20_slope5': _r(ma20_slope, 1), 'kd_k': _r(t['kd_k'], 1), 'kd_d': _r(t['kd_d'], 1),
        'macd_osc': _r(t['macd_osc']), 'rsi6': _r(t['rsi6'], 1), 'alignment': t['alignment'],
        'volume_lots': _r(t['vol_lots'], 0), 'vol_ratio': _r(vol_ratio),
        'rs_rating': _r(rs, 0) if _ok(rs) else None, 'adx': _r(adx, 1) if _ok(adx) else None,
        'pdi': _r(pdi, 1) if _ok(pdi) else None, 'mdi': _r(mdi, 1) if _ok(mdi) else None,
        'wk_bull': bool(wk) if _ok(wk) else None,
        'trend': tr, 'trend_text': tr_text, 'n': n, 'levels': uniq, 'checks': checks,
        'score': sum(c['pass'] for c in checks), 'verdict': verdict, 'advice': advice,
        'swing_highs': highs[-4:], 'swing_lows': lows[-4:],
    }


def _verdict(tr, close, t, ma20_slope, n):
    above20, above60 = close > t['ma20'], close > t['ma60']
    stop = f"{n['C']['price']:g}" if n else f"{t['ma20']:.1f}（月線）"
    if tr == '多頭' and above20 and ma20_slope > 0 and t['alignment'] == '多排':
        return ('多頭格局', [
            '頭頭高、底底高，均線多排：林穎「回後買上漲」——拉回不破前低、紅 K 站回 5 日線再買。',
            '朱家紅三段式：回測不破是加碼點；停損守前一個轉折低點或進場 K 棒低點。',
            '已有持股可續抱，跌破月線且月線下彎再減碼。'])
    if tr == '空頭' and above20:
        return ('空頭中的反彈', [
            f'趨勢仍是頭頭低、底底低，季線{"之上" if above60 else "還在上方"}；這裡比較像反彈，不是確認買點。',
            f'偏多：拉回不破 {stop} 元、再出現紅 K 站回 5 日線才考慮短線，部位要小。',
            '偏空：反彈到前高或季線受壓、黑 K 跌破 5 日線，就是林穎說的「彈後空下跌」。'])
    if tr == '空頭':
        return ('空頭', [
            '頭頭低、底底低，股價在月線下：不攤平、不接刀。',
            '等出現底底高（例如 N 字底）且站回月線，再重新評估。',
            '已有持股：趨勢停損原則是「頭部走低就出場」。'])
    if above20 and above60:
        return ('偏多整理', [
            '股價在月線、季線之上，但波段方向還不明確。',
            '等帶量突破前一個波段高點，才算確認；突破後回測不破是較好的進場點。',
            f'停損參考 {stop} 元。'])
    return ('偏弱整理', [
        '波段方向不明確，股價在均線附近或之下。',
        '觀望為主，等站上月線且月線翻揚。',
        f'支撐參考 {stop} 元。'])
