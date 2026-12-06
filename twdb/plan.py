"""把技術分析翻成白話的操作重點：適不適合買、買進區間、資金比例、停損、目標價、持有者怎麼做。

全部依型態學規則推算，不是預測，也不構成投資建議。
規則：
- 判斷：多頭結構（頭頭高或四線多排＋月線上揚）且檢查表分數夠高 → 可以考慮；
  漲離月線太遠（乖離 > 10%）→ 等拉回；空頭中的反彈、盤整 → 觀望；空頭且在月線下 → 不適合。
- 買進區間：現價下方最近的支撐，往上 3%。
- 停損：支撐再往下 3%，但離買進價最多 8%（老師的百分比停損 5%～8%）。
- 目標價：現價上方的壓力；上方沒有壓力（創新高）就用月線移動停利。
- 資金比例：看判斷與檢查表分數，大盤在季線下時再打對折。
"""

import math

MA_LABELS = ('月線', '季線')


def _f(x):
    """價格格式：100 元以上取整數到 0.5，以下保留兩位。"""
    if x is None:
        return '—'
    if x >= 1000:
        return f'{x:,.0f}'
    if x >= 100:
        return f'{round(x * 2) / 2:g}'
    return f'{x:.2f}'.rstrip('0').rstrip('.')


def _name(l, close):
    """把價位標籤講成白話。"""
    lab = l['label'].split('（')[0].replace('N 字 B 點', 'N 字反彈高點').replace('N 字 C 點', 'N 字回測低點')
    if lab == '波段低點' and l['price'] > close:
        return '前波低點，跌破後變壓力'
    if lab == '波段高點' and l['price'] < close:
        return '前波高點，突破後變支撐'
    return lab


def make_plan(a, market_weak=False):
    """a：patterns.analyze 的結果；market_weak：大盤是否在季線下。回傳 dict（皆為白話文字）。"""
    close, ma20, ma60 = a['close'], a['ma20'], a['ma60']
    slope = a.get('ma20_slope5') or 0
    score, total = a['score'], len(a['checks'])
    bias = (close / ma20 - 1) * 100 if ma20 else 0
    sup = [l for l in a['levels'] if l['price'] < close * 0.995]
    res = sorted([l for l in a['levels'] if l['price'] > close * 1.005], key=lambda l: l['price'])
    sup_swing = [l for l in sup if l['label'] not in MA_LABELS] or sup
    bull_struct = (a['trend'] == '多頭' or a['alignment'] == '多排') and close > ma20 and slope > 0
    strong = bull_struct and score >= total * 0.6

    # ---- 判斷 ----
    if strong and bias > 10:
        stance, color = '可以留意，但先等拉回', 'warn'
        why = f'趨勢偏多（檢查表 {score}/{total}），但股價已高於月線 {bias:.0f}%，追高容易買在短線高點。'
    elif strong:
        stance, color = '可以考慮分批買進', 'ok'
        why = f'多頭結構成立、檢查表 {score}/{total} 項符合，屬於型態學「回後買上漲」的順勢格局。'
    elif bull_struct:
        stance, color = '觀望為主，可小量試單', 'warn'
        why = f'股價在上揚的月線上，但確認條件還不夠（檢查表 {score}/{total}）。'
    elif a['trend'] == '空頭' and close < ma20:
        stance, color = '不適合買進', 'bad'
        why = '頭頭低、底底低，股價又在月線下，屬於下跌趨勢，買進等於接刀。'
    elif a['trend'] == '空頭':
        stance, color = '觀望，不建議追', 'bad'
        why = '大趨勢仍是頭頭低、底底低，現在的上漲比較像反彈，還不是轉多。'
    else:
        stance, color = '觀望', 'warn'
        why = f'方向不明確（檢查表 {score}/{total}），等趨勢表態再說。'

    # ---- 買進區間 ----
    # 拉回買點：最近的波段支撐；如果月線更高（股價漲很遠），就等拉回月線
    if sup_swing and sup_swing[0]['price'] >= ma20:
        s1 = sup_swing[0]['price']
        s1_label = '前波高點' if sup_swing[0]['label'] == '波段高點' else _name(sup_swing[0], close)
    else:
        s1, s1_label = ma20, '月線'
    if color == 'ok' and (close / s1 - 1) <= 0.05:
        buy_lo, buy_hi = s1, close
        buy_txt = f'{_f(buy_lo)}～{_f(buy_hi)} 元（現價附近即可，最好等盤中拉回不破 {_f(s1)}）'
    elif color in ('ok', 'warn') and bull_struct:
        buy_lo, buy_hi = s1, s1 * 1.03
        buy_txt = f'{_f(buy_lo)}～{_f(buy_hi)} 元（拉回到{s1_label}附近，且出現紅 K 站回 5 日線再買）'
    else:
        # 空頭或盤整：給「轉強確認價」而不是買進區間
        trigger = next((l for l in res if l['label'] in ('季線', '波段高點')), res[0] if res else None)
        buy_lo = buy_hi = None
        buy_txt = (f'暫不設定。要等帶量站上 {_f(trigger["price"])} 元（{_name(trigger, close)}）、月線翻揚後再重新評估'
                   if trigger else '暫不設定，等趨勢轉強再評估')

    # ---- 停損 ----
    if buy_lo:
        mid = (buy_lo + buy_hi) / 2
        stop = max(buy_lo * 0.97, mid * 0.92)
        stop_txt = f'收盤跌破 {_f(stop)} 元就賣出（約買進價下方 {(1 - stop / mid) * 100:.0f}%）'
    else:
        mid, stop = None, None
        below = sup_swing[0]['price'] if sup_swing else None
        stop_txt = (f'已持有者：收盤跌破 {_f(below)} 元（{_name(sup_swing[0], close)}）就出場' if below else '—')

    # ---- 目標價 ----
    t_list = [l for l in res if not mid or l['price'] > mid * 1.03][:2]
    if t_list:
        targets_txt = '；'.join(f'{_f(l["price"])} 元（{_name(l, close)}）' for l in t_list)
        t1 = t_list[0]['price']
    else:
        targets_txt = '上方沒有明顯壓力（接近或創新高），改用「收盤跌破月線就賣」的移動停利'
        t1 = None

    rr = None
    if mid and stop and t1 and mid > stop:
        rr = (t1 - mid) / (mid - stop)

    # ---- 資金比例 ----
    if color == 'ok':
        pos = 50 if score >= total * 0.8 else 30
    elif color == 'warn':
        pos = 20 if bull_struct else 10
    else:
        pos = 0
    if rr is not None and rr < 1.5 and pos:
        pos = max(10, pos // 2)
    pos_note = ''
    if market_weak and pos:
        pos = max(10, pos // 2)
        pos_note = '（大盤在季線下，已打對折）'
    pos_txt = f'這檔最多用你股票總資金的 {pos}%，分 2～3 次買進{pos_note}' if pos else '0%，先不要買'

    # ---- 已持有 ----
    if color == 'ok':
        hold = f'續抱。跌破 {_f(stop)} 元停損；漲到第一目標可先賣一半，剩下的跌破月線（現在 {_f(ma20)}）再賣。'
    elif color == 'warn' and bull_struct:
        below20 = [l for l in sup_swing if l['price'] < ma20 * 0.995]
        out_px = below20[0]['price'] if below20 else ma20 * 0.95
        hold = f'可以續抱，收盤跌破月線 {_f(ma20)} 元先減碼一半，跌破 {_f(out_px)} 元全部出場。'
    elif a['trend'] == '空頭':
        r1 = res[0]['price'] if res else None
        hold = (f'趁反彈到 {_f(r1)} 元附近減碼；' if r1 else '') + \
               (f'收盤跌破 {_f(sup_swing[0]["price"])} 元就全部出場。' if sup_swing else '跌破近期低點出場。')
    else:
        hold = f'跌破月線 {_f(ma20)} 元減碼，跌破 {_f(sup_swing[0]["price"]) if sup_swing else "近期低點"} 元出場。'

    # ---- 觀察重點 ----
    watch = []
    if close < ma20:
        watch.append(f'能不能站回月線 {_f(ma20)} 元')
    elif slope <= 0:
        watch.append(f'月線（{_f(ma20)}）能不能由下彎轉為上揚')
    if close < ma60:
        watch.append(f'能不能站上季線 {_f(ma60)} 元')
    if a.get('rs_rating') is not None and a['rs_rating'] < 80:
        watch.append(f'相對強弱 RS（現在 {a["rs_rating"]}）能不能升到 80 以上')
    if a.get('adx') is not None and a['adx'] < 20:
        watch.append(f'ADX（現在 {a["adx"]:.0f}）偏低代表盤整，等它升到 25 以上')
    if a.get('vol_ratio') is not None and color != 'bad':
        watch.append('上漲時成交量有沒有放大（至少前 5 日均量 1.5 倍）')
    if a.get('wk_bull') is False:
        watch.append('週線能不能翻多（週收盤站上上揚的 10 週線）')

    return {'stance': stance, 'color': color, 'why': why, 'buy': buy_txt, 'position': pos_txt,
            'stop': stop_txt, 'targets': targets_txt,
            'rr': None if rr is None or math.isnan(rr) else round(rr, 1), 'hold': hold, 'watch': watch[:4]}
