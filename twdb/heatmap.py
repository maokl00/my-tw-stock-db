"""前一個交易日的個股漲跌熱力圖（依產業分區、方塊大小＝市值或成交金額、紅漲綠跌）。

用 Python 自己排版（squarified treemap），輸出一張 SVG，不需要任何外部程式庫，手機也能縮放。
"""

import html
import math

W, H = 1200, 760          # SVG 座標大小（實際會依螢幕寬度縮放）
HEADER = 16               # 產業標題列高度
MIN_SHARE = 0.0004        # 小於全部 0.04% 的股票併成「其他」
MAX_PER_IND = 40


def _worst(row, w):
    s = sum(row)
    if s == 0 or w == 0:
        return math.inf
    return max(max(w * w * r / (s * s), (s * s) / (w * w * r)) for r in row)


def squarify(values, x, y, w, h):
    """values 已由大到小排序。回傳每個值的 (x, y, w, h)。"""
    total = sum(values)
    if total <= 0 or w <= 0 or h <= 0:
        return [(x, y, 0, 0)] * len(values)
    scaled = [v * w * h / total for v in values]
    rects, i = [], 0
    while i < len(scaled):
        short = min(w, h)
        row = [scaled[i]]
        j = i + 1
        while j < len(scaled) and _worst(row + [scaled[j]], short) <= _worst(row, short):
            row.append(scaled[j])
            j += 1
        s = sum(row)
        if w >= h:  # 直的一欄放在左邊
            cw = s / h
            cy = y
            for r in row:
                rh = r / cw
                rects.append((x, cy, cw, rh))
                cy += rh
            x, w = x + cw, w - cw
        else:       # 橫的一列放在上面
            rh = s / w
            cx = x
            for r in row:
                rw = r / rh
                rects.append((cx, y, rw, rh))
                cx += rw
            y, h = y + rh, h - rh
        i = j
    return rects


def _color(pct):
    """台股慣例：紅漲綠跌；漲越多紅越深、跌越多綠越深，±7% 以上最深。平盤為灰色。"""
    if pct is None:
        return '#4b5563'
    if abs(pct) < 0.005:
        return '#9ca3af'
    a = min(abs(pct) / 7.0, 1.0) ** 0.8
    light, deep = ((255, 205, 205), (140, 0, 0)) if pct > 0 else ((200, 238, 208), (0, 90, 35))
    return '#%02x%02x%02x' % tuple(round(l + (d - l) * a) for l, d in zip(light, deep))


def _text_color(fill):
    r, g, b = (int(fill[i:i + 2], 16) for i in (1, 3, 5))
    return '#111' if 0.299 * r + 0.587 * g + 0.114 * b > 150 else '#fff'


def heatmap_svg(stocks, link_prefix='stocks/'):
    """stocks：list of dict(code, name, industry, size, pct)。回傳 SVG 字串。"""
    stocks = [s for s in stocks if s['size'] and s['size'] > 0]
    if not stocks:
        return ''
    total = sum(s['size'] for s in stocks)
    groups = {}
    for s in stocks:
        groups.setdefault(s['industry'] or '未分類', []).append(s)
    inds = sorted(groups.items(), key=lambda kv: -sum(s['size'] for s in kv[1]))
    ind_rects = squarify([sum(s['size'] for s in g) for _, g in inds], 0, 0, W, H)

    e = html.escape
    out = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="前一交易日個股漲跌熱力圖" '
           f'style="background:#1f2329;border-radius:8px;font-family:sans-serif;min-width:820px">']
    for (ind, g), (x, y, w, h) in zip(inds, ind_rects):
        if w < 2 or h < 2:
            continue
        g = sorted(g, key=lambda s: -s['size'])
        big = [s for s in g if s['size'] / total >= MIN_SHARE][:MAX_PER_IND]
        rest = g[len(big):]
        items = big + ([{'code': None, 'name': f'其他 {len(rest)} 檔', 'size': sum(s['size'] for s in rest),
                          'pct': None}] if rest else [])
        hd = HEADER if h > 40 and w > 40 else 0
        out.append(f'<g><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#111418"/>')
        if hd:
            avg = sum((s['pct'] or 0) * s['size'] for s in g) / max(sum(s['size'] for s in g), 1)
            label = f'{ind} {avg:+.1f}%'
            fs = min(12, w / max(len(label), 1) * 1.6)
            out.append(f'<text x="{x + 3:.1f}" y="{y + 12:.1f}" font-size="{fs:.1f}" fill="#e5e7eb" '
                       f'font-weight="700">{e(label)}</text>')
        rects = squarify([s['size'] for s in items], x + 1, y + hd + 1, max(w - 2, 0), max(h - hd - 2, 0))
        for s, (sx, sy, sw, sh) in zip(items, rects):
            if sw < 0.5 or sh < 0.5:
                continue
            pct = s['pct']
            tip = f'{s["name"]}（{s["code"]}）{pct:+.2f}%' if s['code'] and pct is not None else s['name']
            fill = _color(pct)
            tc = _text_color(fill)
            body = (f'<rect x="{sx + .5:.1f}" y="{sy + .5:.1f}" width="{max(sw - 1, .5):.1f}" height="{max(sh - 1, .5):.1f}" '
                    f'fill="{fill}"><title>{e(tip)}</title></rect>')
            name = s['name'] if s['code'] else s['name']
            fs = min(sh / 2.6, sw / max(len(name) * 1.05, 3), 26)
            if fs >= 6:
                cx, cy = sx + sw / 2, sy + sh / 2
                body += (f'<text x="{cx:.1f}" y="{cy - fs * 0.15:.1f}" font-size="{fs:.1f}" fill="{tc}" '
                         f'text-anchor="middle" font-weight="700" pointer-events="none">{e(name)}</text>')
                if pct is not None:
                    body += (f'<text x="{cx:.1f}" y="{cy + fs * 0.95:.1f}" font-size="{fs * 0.75:.1f}" fill="{tc}" '
                             f'text-anchor="middle" pointer-events="none">{pct:+.2f}%</text>')
            if s['code']:
                body = f'<a href="{link_prefix}{e(s["code"])}.html">{body}</a>'
            out.append(body)
        out.append('</g>')
    out.append('</svg>')
    return ''.join(out)
