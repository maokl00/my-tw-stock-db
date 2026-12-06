"""產生靜態網頁報告（docs/），可直接用 GitHub Pages 開。"""

import datetime as dt
import html
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'

CSS = """
:root{--fg:#1f2328;--muted:#656d76;--bg:#fff;--panel:#f6f8fa;--line:#d0d7de;--up:#cf222e;--down:#1a7f37;--warn:#bf8700}
@media (prefers-color-scheme:dark){:root{--fg:#e6edf3;--muted:#8d96a0;--bg:#0d1117;--panel:#161b22;--line:#30363d;--up:#f85149;--down:#3fb950;--warn:#d29922}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 -apple-system,"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif}
main{max-width:1100px;margin:0 auto;padding:20px 16px 60px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:32px 0 6px}
.muted{color:var(--muted);font-size:13px}.up{color:var(--up)}.down{color:var(--down)}.warn{color:var(--warn)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-top:16px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px}
.card .k{font-size:13px;color:var(--muted)}.card .v{font-size:24px;font-variant-numeric:tabular-nums}
.verdict{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--warn);border-radius:8px;padding:12px 16px;margin-top:16px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:13px;color:var(--muted);font-weight:600}td.n{text-align:right}
.wrap{overflow-x:auto}a{color:inherit}.chart{width:100%;height:520px}.chart.s{height:320px}
.pass{color:var(--down)}.fail{color:var(--up)}
"""

PLOTLY = '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>'

DISCLAIMER = ('本頁由程式自動產生，只是技術面框架整理，不構成投資建議，也不保證獲利；'
              '要不要買賣由你自己判斷並承擔風險。資料來源：臺灣證券交易所、證券櫃檯買賣中心公開資料。')


def _e(s):
    return html.escape(str(s))


def _page(title, body, head=''):
    return (f'<!DOCTYPE html><html lang="zh-Hant-TW"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{_e(title)}</title>'
            f'<style>{CSS}</style>{head}</head><body><main>{body}'
            f'<p class="muted" style="margin-top:40px">{_e(DISCLAIMER)}</p></main></body></html>')


def _signed(v, suffix=''):
    if v is None:
        return '—'
    cls = 'up' if v > 0 else ('down' if v < 0 else '')
    return f'<span class="{cls}">{"+" if v > 0 else ""}{v:g}{suffix}</span>'


def stock_page(code, name, df, a, chip):
    """df：加上指標的日 K；a：patterns.analyze 結果；chip：近 20 日法人 DataFrame。"""
    d = df.tail(260)
    series = {k: [None if v != v else round(float(v), 2) for v in d[k]] for k in
              ('open', 'high', 'low', 'close', 'ma20', 'ma60', 'vol_lots', 'kd_k', 'kd_d', 'macd_osc')}
    series['date'] = list(d['date'])
    lv = [x for x in a['levels'] if x['label'] in ('期間最高', '波段高點', 'N 字目標', 'N 字 C 點（回測低）', '波段低點')][:8]

    cards = [
        ('收盤', f"{a['close']:g}", f"較前一日 {_signed(a['change_pct'], '%')}"),
        ('距期間最高', f"{a['from_peak_pct']:g}%", f"最高 {a['peak']:g}（{a['peak_date']}）"),
        ('月線／季線', f"{a['ma20']:g} / {a['ma60']:g}", f"月線 5 日變化 {_signed(a['ma20_slope5'])}"),
        ('KD', f"{a['kd_k']:g} / {a['kd_d']:g}", f"RSI6 {a['rsi6']:g}"),
        ('成交量（張）', f"{a['volume_lots']:,.0f}", f"前 5 日均量的 {a['vol_ratio']:g} 倍"),
        ('檢查表', f"{a['score']} / {len(a['checks'])}", '符合的條件數'),
    ]
    cards_html = ''.join(f'<div class="card"><div class="k">{_e(k)}</div><div class="v">{v}</div>'
                         f'<div class="muted">{s}</div></div>' for k, v, s in cards)
    n = a['n']
    n_text = (f"A {n['A']['price']:g}（{n['A']['date']}）→ B {n['B']['price']:g}（{n['B']['date']}）→ "
              f"C {n['C']['price']:g}（{n['C']['date']}），目標 {n['target']:g}") if n else '近 40 個交易日沒有成立的 N 字底。'
    levels_rows = ''.join(
        f'<tr><td>{_e(x["label"])}</td><td class="n">{x["price"]:g}</td><td>{_e(x["date"] or "—")}</td>'
        f'<td class="{"up" if x["role"] == "壓力" else "down"}">{x["role"]}</td></tr>' for x in a['levels'])
    check_rows = ''.join(
        f'<tr><td>{_e(c["item"])}</td><td>{_e(c["detail"])}</td>'
        f'<td class="{"pass" if c["pass"] else "fail"}">{"符合" if c["pass"] else "不符合"}</td></tr>' for c in a['checks'])
    chip_html = '<p class="muted">沒有法人資料。</p>'
    if chip is not None and not chip.empty:
        chip = chip.sort_values('date', ascending=False).head(10)
        chip_html = '<div class="wrap"><table><tr><th>日期</th><th>外資</th><th>投信</th><th>自營商</th><th>合計</th></tr>' + ''.join(
            f'<tr><td>{r.date}</td>' + ''.join(f'<td class="n">{_signed(round(v / 1000)) if v == v else "—"}</td>'
                                                for v in (r.foreign, r.trust, r.dealer, r.total)) + '</tr>'
            for r in chip.itertuples()) + '</table></div><p class="muted">單位：張（正數買超、負數賣超）</p>'

    data_js = json.dumps({'s': series, 'lv': lv, 'n': n}, ensure_ascii=False)
    body = f"""
<p class="muted"><a href="../index.html">← 回總覽</a></p>
<h1>{_e(name)}（{_e(code)}）</h1>
<p class="muted">資料截至 {a['date']} · 技術面型態學分析</p>
<div class="verdict"><b>{_e(a['verdict'])}</b>：{_e(a['trend_text'])}
<ul>{''.join(f'<li>{_e(x)}</li>' for x in a['advice'])}</ul></div>
<div class="cards">{cards_html}</div>
<h2>日 K（近一年）</h2><p class="muted">紅 K 漲、綠 K 跌；橘線月線、灰線季線；虛線為關鍵價位。</p>
<div id="k" class="chart"></div>
<h2>N 字底</h2><p>{_e(n_text)}</p>
<h2>支撐與壓力</h2><div class="wrap"><table><tr><th>價位</th><th>價格</th><th>日期</th><th>角色</th></tr>{levels_rows}</table></div>
<h2>型態學檢查表</h2><div class="wrap"><table><tr><th>條件</th><th>數字</th><th>結果</th></tr>{check_rows}</table></div>
<h2>KD 與 MACD（近 60 日）</h2><div id="ind" class="chart s"></div>
<h2>近 10 日三大法人</h2>{chip_html}
<script>
const D = {data_js};
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const s = D.s, up = css('--up'), dn = css('--down'), fg = css('--fg'), line = css('--line');
const base = {{paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)', font:{{color:fg, size:12}},
  margin:{{l:10,r:50,t:10,b:30}}, showlegend:false, hovermode:'x unified', dragmode:'pan'}};
const ax = {{gridcolor:line, zerolinecolor:line}};
const shapes = D.lv.map(l => ({{type:'line', xref:'paper', x0:0, x1:1, y0:l.price, y1:l.price, yref:'y',
  line:{{dash:'dot', width:1, color: l.price > s.close[s.close.length-1] ? up : dn}}}}));
const ann = D.lv.map(l => ({{xref:'paper', x:0, y:l.price, yref:'y', text:l.label+' '+l.price, showarrow:false,
  xanchor:'left', yanchor:'bottom', font:{{size:11, color:css('--muted')}}}}));
Plotly.newPlot('k', [
  {{type:'candlestick', x:s.date, open:s.open, high:s.high, low:s.low, close:s.close, name:'K',
    increasing:{{line:{{color:up}}, fillcolor:up}}, decreasing:{{line:{{color:dn}}, fillcolor:dn}}}},
  {{type:'scatter', x:s.date, y:s.ma20, name:'月線', line:{{color:css('--warn'), width:1.5}}}},
  {{type:'scatter', x:s.date, y:s.ma60, name:'季線', line:{{color:'#888', width:1.5}}}},
  {{type:'bar', x:s.date, y:s.vol_lots, name:'量(張)', yaxis:'y2',
    marker:{{color:s.close.map((c,i) => c >= s.open[i] ? up : dn), opacity:0.45}}}}
], {{...base, shapes, annotations:ann,
  xaxis:{{...ax, type:'category', rangeslider:{{visible:false}}, nticks:8}},
  yaxis:{{...ax, side:'right', domain:[0.25,1]}}, yaxis2:{{...ax, side:'right', domain:[0,0.2]}}}},
  {{responsive:true, displaylogo:false}});
const k = 60, sl = (a) => a.slice(-k);
Plotly.newPlot('ind', [
  {{type:'scatter', x:sl(s.date), y:sl(s.kd_k), name:'K', line:{{color:up}}}},
  {{type:'scatter', x:sl(s.date), y:sl(s.kd_d), name:'D', line:{{color:'#888'}}}},
  {{type:'bar', x:sl(s.date), y:sl(s.macd_osc), name:'MACD柱', yaxis:'y2', marker:{{color:sl(s.macd_osc).map(v => v >= 0 ? up : dn)}}}}
], {{...base, xaxis:{{...ax, type:'category', nticks:6}},
  yaxis:{{...ax, side:'right', domain:[0.45,1], range:[0,100]}}, yaxis2:{{...ax, side:'right', domain:[0,0.38]}}}},
  {{responsive:true, displaylogo:false}});
</script>"""
    out = DOCS / 'stocks' / f'{code}.html'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_page(f'{name}（{code}）技術分析', body, PLOTLY), encoding='utf-8')
    (DOCS / 'stocks' / f'{code}.json').write_text(json.dumps(a, ensure_ascii=False, indent=1, default=str), encoding='utf-8')


def index_page(rows, screen, data_date, market):
    """rows：自選股摘要；screen：全市場篩選結果；market：大盤摘要 dict。"""
    trs = ''.join(
        f'<tr><td><a href="stocks/{_e(r["code"])}.html">{_e(r["name"])}（{_e(r["code"])}）</a></td>'
        f'<td class="n">{r["close"]:g}</td><td class="n">{_signed(r["change_pct"], "%")}</td>'
        f'<td>{_e(r["verdict"])}</td><td>{_e(r["alignment"])}</td><td class="n">{r["score"]}/{r["total"]}</td></tr>'
        for r in rows) or '<tr><td colspan="6">自選股還沒有資料。</td></tr>'
    def scr(title, items, note):
        if not items:
            return f'<h3>{_e(title)}</h3><p class="muted">今天沒有符合的股票。{_e(note)}</p>'
        return (f'<h3>{_e(title)}（{len(items)} 檔）</h3><p class="muted">{_e(note)}</p><div class="wrap"><table>'
                '<tr><th>股票（點名稱看分析）</th><th>收盤</th><th>漲跌</th><th>月線</th><th>日均量(張)</th><th>投信連買</th></tr>' + ''.join(
                    f'<tr><td><a href="stocks/{_e(x["code"])}.html">{_e(x["name"])}（{_e(x["code"])}）</a></td><td class="n">{x["close"]:g}</td>'
                    f'<td class="n">{_signed(x["change_pct"], "%")}</td><td class="n">{x["ma20"]:g}</td>'
                    f'<td class="n">{x["avg_lots"]:,.0f}</td><td class="n">{x["trust_streak"]}</td></tr>' for x in items[:50])
                + '</table></div>')
    mk = ''
    if market:
        mk = (f'<div class="verdict">加權指數 <b>{market["close"]:,.0f}</b>（{_signed(market["change_pct"], "%")}），'
              f'月線 {market["ma20"]:,.0f}、季線 {market["ma60"]:,.0f}。{_e(market["text"])}</div>')
    body = f"""<h1>我的台股分析資料庫</h1>
<p class="muted">資料截至 {data_date} · 更新時間 {dt.datetime.now(dt.timezone(dt.timedelta(hours=8))):%Y-%m-%d %H:%M}（台北）</p>
{mk}
<h2>自選股</h2><div class="wrap"><table><tr><th>股票（點名稱看分析）</th><th>收盤</th><th>漲跌</th><th>判讀</th><th>均線排列</th><th>檢查表</th></tr>{trs}</table></div>
<p class="muted">要加股票：編輯 repo 裡的 watchlist.txt。</p>
<h2>全市場篩選</h2>
{scr('四線多排、站上月線', screen.get('bull', []), '5>10>20>60 日均線、收盤在月線上、20 日均量 1,000 張以上，依量排序。')}
{scr('投信連買 3 天以上、外資也買超', screen.get('chip', []), '依投信連買天數排序；20 日均量 1,000 張以上。')}
"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / 'index.html').write_text(_page('我的台股分析資料庫', body), encoding='utf-8')
    (DOCS / '.nojekyll').write_text('')
