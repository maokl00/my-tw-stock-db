"""產生靜態網頁報告（docs/），可直接用 GitHub Pages 開。"""

import datetime as dt
import html

import pandas as pd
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
.plan{border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-top:16px;background:var(--panel)}
.badge{display:inline-block;padding:4px 12px;border-radius:999px;font-weight:700;font-size:17px;color:#fff}
.badge.ok{background:var(--down)}.badge.warn{background:var(--warn)}.badge.bad{background:var(--up)}
.plan table td:first-child{white-space:nowrap;color:var(--muted);width:9em}.plan table td{border-bottom:1px dashed var(--line)}
"""

PLOTLY = '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>'

DISCLAIMER = ('本頁由程式自動產生，只是技術面框架整理，不構成投資建議，也不保證獲利；'
              '要不要買賣由你自己判斷並承擔風險。資料來源：臺灣證券交易所、證券櫃檯買賣中心公開資料。')


def _e(s):
    return html.escape(str(s))


SEARCH_CSS = """
.search{position:relative;margin:14px 0 4px;max-width:520px}
.search input{width:100%;font:inherit;font-size:16px;padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--fg)}
.search ul{position:absolute;z-index:5;left:0;right:0;margin:4px 0 0;padding:4px 0;list-style:none;background:var(--bg);border:1px solid var(--line);border-radius:10px;box-shadow:0 6px 20px rgba(0,0,0,.12);max-height:360px;overflow:auto}
.search li a{display:block;padding:8px 14px;text-decoration:none}
.search li a:hover,.search li a.on{background:var(--panel)}
.search li .m{color:var(--muted);font-size:13px;margin-left:6px}
"""


def search_html(prefix=''):
    """搜尋框：讀 stocks-list.json，輸入代號或名稱，點選就進入個股分析。prefix：相對路徑（個股頁用 '../'）。"""
    return f"""<div class="search" role="search">
<input id="q" type="search" placeholder="輸入股票代號或名稱，例如 2330、力成" autocomplete="off" aria-label="搜尋股票">
<ul id="qr" hidden></ul></div>
<script>
(function(){{
  const P = '{prefix}', box = document.getElementById('q'), ul = document.getElementById('qr');
  let list = [], sel = 0, hits = [];
  fetch(P + 'stocks-list.json').then(r => r.json()).then(d => {{ list = d; }}).catch(() => {{}});
  const go = (h) => {{ location.href = P + 'stocks/' + h[0] + '.html'; }};
  function draw() {{
    const q = box.value.trim().toLowerCase();
    if (!q) {{ ul.hidden = true; return; }}
    hits = list.filter(s => s[0].startsWith(q) || s[1].toLowerCase().includes(q))
               .sort((a, b) => (b[0].startsWith(q) - a[0].startsWith(q)) || (b[1].toLowerCase().startsWith(q) - a[1].toLowerCase().startsWith(q)) || a[0].localeCompare(b[0])).slice(0, 12);
    ul.replaceChildren(...(hits.length ? hits.map((h, i) => {{
      const li = document.createElement('li'), a = document.createElement('a');
      a.href = P + 'stocks/' + h[0] + '.html'; if (i === sel) a.className = 'on';
      a.textContent = h[1] + '（' + h[0] + '）';
      const m = document.createElement('span'); m.className = 'm'; m.textContent = h[2]; a.appendChild(m);
      li.appendChild(a); return li; }}) : [Object.assign(document.createElement('li'), {{textContent: '　找不到（只有資料滿 70 個交易日的股票才有分析頁）'}})]));
    ul.hidden = false;
  }}
  box.addEventListener('input', () => {{ sel = 0; draw(); }});
  box.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowDown') {{ sel = Math.min(sel + 1, hits.length - 1); draw(); e.preventDefault(); }}
    else if (e.key === 'ArrowUp') {{ sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }}
    else if (e.key === 'Enter' && hits[sel]) go(hits[sel]);
    else if (e.key === 'Escape') ul.hidden = true;
  }});
  document.addEventListener('click', (e) => {{ if (!e.target.closest('.search')) ul.hidden = true; }});
}})();
</script>"""


def search_list(items):
    """items：[(code, name, 白話建議)]，寫成搜尋用的清單。"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / 'stocks-list.json').write_text(json.dumps(sorted(items), ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def _page(title, body, head=''):
    return (f'<!DOCTYPE html><html lang="zh-Hant-TW"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="robots" content="noindex,nofollow,noarchive"><title>{_e(title)}</title>'
            f'<style>{CSS}{SEARCH_CSS}</style>{head}</head><body><main>{body}'
            f'<p class="muted" style="margin-top:40px">{_e(DISCLAIMER)}</p></main></body></html>')


def _signed(v, suffix=''):
    if v is None:
        return '—'
    cls = 'up' if v > 0 else ('down' if v < 0 else '')
    return f'<span class="{cls}">{"+" if v > 0 else ""}{v:g}{suffix}</span>'


def plan_html(p):
    rr = (f'<tr><td>賺賠比</td><td>{p["rr"]:g}（賺的空間是賠的 {p["rr"]:g} 倍；低於 1.5 倍不划算）</td></tr>'
          if p.get('rr') is not None else '')
    watch = ''.join(f'<li>{_e(w)}</li>' for w in p['watch'])
    return (f'<div class="plan"><div><span class="badge {p["color"]}">{_e(p["stance"])}</span></div>'
            f'<p style="margin:10px 0 6px">{_e(p["why"])}</p><table>'
            f'<tr><td>買進區間</td><td>{_e(p["buy"])}</td></tr>'
            f'<tr><td>資金比例</td><td>{_e(p["position"])}</td></tr>'
            f'<tr><td>停損（賣出離場）</td><td>{_e(p["stop"])}</td></tr>'
            f'<tr><td>目標價（獲利了結）</td><td>{_e(p["targets"])}</td></tr>{rr}'
            f'<tr><td>已經持有的人</td><td>{_e(p["hold"])}</td></tr>'
            + (f'<tr><td>產業與美股</td><td>{_e(p["context"])}</td></tr>' if p.get('context') else '')
            + '</table>'
            + (f'<p style="margin:10px 0 0"><b>接下來觀察</b></p><ul style="margin:4px 0">{watch}</ul>' if watch else '')
            + '<p class="muted" style="margin:6px 0 0">以上依型態學規則自動推算，不是預測，也不構成投資建議。</p></div>')


def _corr_txt(c):
    return f'（{c:.2f}）' if c is not None else ''


def context_html(ctx):
    """所屬產業與美股同業區塊。"""
    if not ctx:
        return ''
    out = ''
    ind = ctx.get('industry')
    if ind:
        peers = ''.join(f'<a href="{_e(x["code"])}.html">{_e(x["name"])}</a>（RS {x["rs"]:.0f}）　' for x in ind.get('top', []))
        out += (f'<h2>所屬產業：{_e(ind["name"])}</h2>'
                f'<p>產業強弱排名 <b>{ind["rank"]} / {ind["total"]}</b>（{_e(ind["label"])}）：'
                f'產業內 {ind["above20"] * 100:.0f}% 的股票站上月線，20 日中位數漲跌 {_signed(round(ind["r20"] * 100, 1), "%")}，'
                f'近 5 日法人合計 {_signed(round(ind["chip5"]))} 張。'
                f'{"這檔的 RS 在產業裡排第 " + str(ind["my_rank"]) + " / " + str(ind["n"]) + "。" if ind.get("my_rank") else ""}</p>'
                + (f'<p class="muted">產業內最強：{peers}</p>' if peers else '')
                + '<p class="muted"><a href="../industry.html">→ 看全部產業強弱排行</a></p>')
    us = ctx.get('us')
    if us:
        rows = ''.join(
            f'<tr><td>{_e(i["name"])}（{_e(i["symbol"])}）</td><td class="n">{i["close"]:,.2f}</td>'
            f'<td class="n">{_signed(round(i["r1"] * 100, 2), "%")}</td><td class="n">{_signed(round(i["r20"] * 100, 1), "%")}</td>'
            f'<td class="{"up" if i["trend"] == "多頭" else "down" if i["trend"] == "空頭" else ""}">{_e(i["trend"])}</td>'
            f'<td>{_e(i["corr_label"])}{_corr_txt(i["corr"])}</td></tr>'
            for i in us['items'])
        out += (f'<h2>美股同業</h2><p>{_e(us["summary"])}</p>'
                + (f'<div class="wrap"><table><tr><th>美股</th><th>收盤（美元）</th><th>前一交易日</th><th>20 日</th><th>趨勢</th>'
                   f'<th>跟這檔的連動</th></tr>{rows}</table></div>' if rows else '')
                + '<p class="muted">連動＝近 120 個交易日，美股前一晚漲跌和這檔隔天漲跌的相關係數（0～1 越高越同步）。'
                  '對照表可以在 repo 的 us_peers.csv 修改。</p>')
    return out


def stock_page(code, name, df, a, chip, plan=None, write_json=True, ctx=None):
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
        ('相對強弱 RS', f"{a['rs_rating']:g}" if a.get('rs_rating') is not None else '—',
         f"ADX {a['adx']:g}" if a.get('adx') is not None else 'ADX —'),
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
{search_html('../')}
<h1>{_e(name)}（{_e(code)}）</h1>
<p class="muted">資料截至 {a['date']} · 技術面型態學分析</p>
{plan_html(plan) if plan else ''}
<h2>技術面判讀</h2>
<div class="verdict"><b>{_e(a['verdict'])}</b>：{_e(a['trend_text'])}
<ul>{''.join(f'<li>{_e(x)}</li>' for x in a['advice'])}</ul></div>
<div class="cards">{cards_html}</div>
<h2>日 K（近一年，還原權值）</h2><p class="muted">紅 K 漲、綠 K 跌；橘線月線、灰線季線；虛線為關鍵價位。過去的價格已依除權息、減資調整，所以會比當時的實際成交價低一些。</p>
<div id="k" class="chart"></div>
{context_html(ctx)}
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
    if write_json:
        (DOCS / 'stocks' / f'{code}.json').write_text(json.dumps(a, ensure_ascii=False, indent=1, default=str), encoding='utf-8')


def index_page(rows, screen, data_date, market):
    """rows：自選股摘要；screen：全市場篩選結果；market：大盤摘要 dict。"""
    trs = ''.join(
        f'<tr><td><a href="stocks/{_e(r["code"])}.html">{_e(r["name"])}（{_e(r["code"])}）</a></td>'
        f'<td class="n">{r["close"]:g}</td><td class="n">{_signed(r["change_pct"], "%")}</td>'
        f'<td><b>{_e(r.get("stance", ""))}</b><div class="muted">{_e(r["verdict"])}</div></td><td>{_e(r["alignment"])}</td><td class="n">{r.get("rs") if r.get("rs") is not None else "—"}</td>'
        f'<td class="n">{r["score"]}/{r["total"]}</td></tr>'
        for r in rows) or '<tr><td colspan="7">自選股還沒有資料。</td></tr>'
    def scr(title, items, note):
        if not items:
            return f'<h3>{_e(title)}</h3><p class="muted">今天沒有符合的股票。{_e(note)}</p>'
        return (f'<h3>{_e(title)}（{len(items)} 檔）</h3><p class="muted">{_e(note)}</p><div class="wrap"><table>'
                '<tr><th>股票（點名稱看分析）</th><th>收盤</th><th>漲跌</th><th>RS</th><th>ADX</th><th>日均量(張)</th><th>投信連買</th></tr>' + ''.join(
                    f'<tr><td><a href="stocks/{_e(x["code"])}.html">{_e(x["name"])}（{_e(x["code"])}）</a></td><td class="n">{x["close"]:g}</td>'
                    f'<td class="n">{_signed(x["change_pct"], "%")}</td><td class="n">{x.get("rs") if x.get("rs") is not None else "—"}</td>'
                    f'<td class="n">{x.get("adx") if x.get("adx") is not None else "—"}</td>'
                    f'<td class="n">{x["avg_lots"]:,.0f}</td><td class="n">{x["trust_streak"]}</td></tr>' for x in items[:50])
                + '</table></div>')
    mk = ''
    if market:
        mk = (f'<div class="verdict">加權指數 <b>{market["close"]:,.0f}</b>（{_signed(market["change_pct"], "%")}），'
              f'月線 {market["ma20"]:,.0f}、季線 {market["ma60"]:,.0f}。{_e(market["text"])}</div>')
    body = f"""<h1>我的台股分析資料庫</h1>
{search_html('')}
<p class="muted">資料截至 {data_date} · 更新時間 {dt.datetime.now(dt.timezone(dt.timedelta(hours=8))):%Y-%m-%d %H:%M}（台北）</p>
{mk}
<h2>自選股</h2><div class="wrap"><table><tr><th>股票（點名稱看分析）</th><th>收盤</th><th>漲跌</th><th>白話建議／判讀</th><th>均線排列</th><th>RS</th><th>檢查表</th></tr>{trs}</table></div>
<p class="muted">要加股票：編輯 repo 裡的 watchlist.txt。　<a href="industry.html">→ 產業強弱排行與熱力圖</a>　<a href="backtest.html">→ 回測報告</a></p>
<h2>全市場篩選</h2>
{scr('強勢股：四線多排＋RS≥80＋ADX≥25＋週線多頭', screen.get('strong', []), '多個角度同時確認的多頭股，依 RS 排序。RS＝近 3～6 個月漲幅贏過多少比例的股票（1～99）。')}
{scr('四線多排、站上月線', screen.get('bull', []), '5>10>20>60 日均線、收盤在月線上、20 日均量 1,000 張以上，依量排序。')}
{scr('投信連買 3 天以上、外資也買超', screen.get('chip', []), '依投信連買天數排序；20 日均量 1,000 張以上。')}
"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / 'index.html').write_text(_page('我的台股分析資料庫', body), encoding='utf-8')
    (DOCS / '.nojekyll').write_text('')
    (DOCS / 'robots.txt').write_text('User-agent: *\nDisallow: /\n')  # 請搜尋引擎不要收錄


def backtest_page(r, names):
    """回測報告頁 docs/backtest.html。"""
    pct = lambda v: '—' if v is None else f'{v * 100:+.2f}%'  # noqa: E731
    if not r:
        body = '<p class="muted"><a href="index.html">← 回總覽</a></p><h1>回測報告</h1><p>資料還不夠（RS 需要 126 個交易日）。</p>'
    else:
        def sg(v, nd=2):
            return _signed(round(v * 100, nd), '%') if v is not None else '—'
        rows = ''
        for s in r['strategies']:
            if not s['trades']:
                rows += f'<tr><td><b>{_e(s["title"])}</b></td><td colspan="8">沒有交易</td></tr>'
                continue
            payoff = f'{s["payoff"]:.2f}' if s.get('payoff') is not None else '—'
            fwd = (f'{sg(s["fwd_avg"])}<div class="muted">勝率 {s["fwd_win"] * 100:.0f}%</div>'
                   if s.get('fwd_avg') is not None else '—')
            rows += (f'<tr><td><b>{_e(s["title"])}</b><div class="muted">{_e(s["desc"])}</div></td>'
                     f'<td class="n">{s["trades"]}</td><td class="n">{s["win_rate"] * 100:.0f}%</td>'
                     f'<td class="n">{sg(s["avg"])}</td><td class="n">{sg(s["median"])}</td>'
                     f'<td class="n">{sg(s["avg_win"], 1)} / {sg(s["avg_loss"], 1)}</td>'
                     f'<td class="n">{payoff}</td><td class="n">{s["days"]:.1f}</td><td class="n">{fwd}</td></tr>')
        b = r['baseline_fwd']
        base_txt = (f'同期間任一股票、任一天買進持有 {r["fwd_days"]} 日的平均報酬 {_signed(round(b["avg"] * 100, 2), "%")}'
                    f'（勝率 {b["win_rate"] * 100:.0f}%，{b["n"]:,} 個樣本）') if b.get('avg') is not None else ''
        tx = r.get('taiex_ret')
        best = max(r['strategies'], key=lambda s: s.get('avg', -9) if s['trades'] else -9)
        last = r['strategies'][-1]
        recent = ''.join(
            f'<tr><td><a href="stocks/{_e(t["code"])}.html">{_e(names.get(t["code"], t["code"]))}（{_e(t["code"])}）</a></td>'
            f'<td>{_e(t["entry"])}</td><td>{_e(t["exit"])}</td><td class="n">{t["entry_px"]:g} → {t["exit_px"]:g}</td>'
            f'<td class="n">{_signed(round(t["ret"] * 100, 2), "%")}</td><td>{_e(t["reason"])}</td></tr>' for t in last['recent'])
        body = f"""
<p class="muted"><a href="index.html">← 回總覽</a></p>
<h1>回測報告：這些條件過去的實際效果</h1>
<p class="muted">期間 {r['start']} ～ {r['end']}（RS 需要 126 個交易日暖身，所以從這天開始）· 同期間加權指數 {pct(tx)}</p>
<div class="verdict">在這段期間，條件最多的「{_e(last['title'])}」平均每筆 {_signed(round(last['avg'] * 100, 2), '%') if last['trades'] else '—'}，
最好的是「{_e(best['title'])}」平均每筆 {_signed(round(best['avg'] * 100, 2), '%')}。{base_txt}。
<br>每天更新資料後會重新回測；資料越長，結果越有參考價值。</div>
<h2>各條件組合比較</h2>
<p class="muted">每一列都包含上一列的所有條件。「訊號後 {r['fwd_days']} 日」＝條件剛成立隔天開盤買、持有 {r['fwd_days']} 個交易日的平均報酬，可直接跟上面的基準比較。</p>
<div class="wrap"><table><tr><th>條件</th><th>交易數</th><th>勝率</th><th>平均報酬</th><th>中位數</th><th>平均賺／賠</th><th>賺賠比</th><th>平均持有(日)</th><th>訊號後 {r['fwd_days']} 日</th></tr>{rows}</table></div>
<h2>怎麼看這張表</h2>
<ul>
<li><b>勝率低但賺賠比高</b>是順勢操作的常態：常常小賠出場，靠少數大波段賺回來。重點是「平均報酬」是否為正。</li>
<li>加了條件之後，如果平均報酬、訊號後 {r['fwd_days']} 日報酬<b>沒有變好</b>，代表那個條件在這段期間沒有幫助。</li>
<li>這段期間如果大盤大起大落，結果會被行情主導；多頭年和空頭年的結果可能完全相反。</li>
</ul>
<h2>最近 15 筆交易（{_e(last['title'])}）</h2>
<div class="wrap"><table><tr><th>股票</th><th>買進</th><th>賣出</th><th>價格</th><th>報酬（已扣成本）</th><th>出場原因</th></tr>{recent}</table></div>
<details><summary class="muted">回測規則</summary><ul class="muted">
<li>進場：條件剛成立的隔天開盤買進；出場：收盤跌破月線的隔天開盤賣出，最多持有 60 個交易日。</li>
<li>每筆扣手續費 0.1425%×2 與證交稅 0.3%（共 0.585%）；只看 20 日均量 1,000 張以上的一般股票。</li>
<li>使用還原權值股價（依證交所、櫃買中心的除權息與減資公告調整）；仍有查不到公告、超過 ±10% 的跳空時，該筆交易排除。</li>
<li>只包含資料庫裡有歷史行情的股票；目前上櫃股票的歷史行情若還沒補齊，就只有上市股票。</li>
</ul></details>"""
    (DOCS / 'backtest.html').write_text(_page('回測報告', body), encoding='utf-8')


def industry_page(ind, stocks, names, data_date, heat=''):
    """產業強弱排行頁 docs/industry.html。"""
    if ind is None or ind.empty:
        body = ('<p class="muted"><a href="index.html">← 回總覽</a></p><h1>產業強弱排行</h1>'
                '<p>還沒有產業分類資料（下一次每日更新會抓）。</p>' + heat)
    else:
        from .industry import industry_label
        rows = ''.join(
            f'<tr><td class="n">{int(r.rank)}</td><td><a href="#ind-{_e(r.industry)}">{_e(r.industry)}</a></td>'
            f'<td>{industry_label(r.score)}</td><td class="n">{int(r.n)}</td><td class="n">{r.rs:.0f}</td>'
            f'<td class="n">{r.above20 * 100:.0f}%</td><td class="n">{r.bull * 100:.0f}%</td>'
            f'<td class="n">{_signed(round(r.r5 * 100, 1), "%")}</td><td class="n">{_signed(round(r.r20 * 100, 1), "%")}</td>'
            f'<td class="n">{_signed(round(r.chip5))}</td></tr>' for r in ind.itertuples())
        detail = ''
        for r in ind.itertuples():
            mem = stocks[stocks['industry'] == r.industry].sort_values('rs', ascending=False, na_position='last')
            lis = ''.join(
                f'<tr><td><a href="stocks/{_e(m.code)}.html">{_e(names.get(m.code, m.code))}（{_e(m.code)}）</a></td>'
                f'<td class="n">{m.close:g}</td><td class="n">{"—" if pd.isna(m.rs) else f"{m.rs:.0f}"}</td>'
                f'<td>{"站上" if m.above20 else "跌破"}</td><td class="n">{_signed(round(m.r20 * 100, 1), "%")}</td>'
                f'<td class="n">{_signed(round(m.chip5))}</td></tr>' for m in mem.head(30).itertuples())
            detail += (f'<details id="ind-{_e(r.industry)}"><summary><b>{int(r.rank)}. {_e(r.industry)}</b>（{int(r.n)} 檔，'
                       f'依 RS 排序前 30 檔）</summary><div class="wrap"><table><tr><th>股票</th><th>收盤</th><th>RS</th>'
                       f'<th>月線</th><th>20 日</th><th>法人 5 日(張)</th></tr>{lis}</table></div></details>')
        body = f"""<p class="muted"><a href="index.html">← 回總覽</a></p>
{search_html('')}
<h1>產業強弱排行</h1>
<p class="muted">資料截至 {data_date} · 依證交所、櫃買中心產業分類 · 只算 3 檔以上的產業</p>
<div class="verdict">最強：{"、".join(_e(x) for x in ind['industry'].head(3))}；最弱：{"、".join(_e(x) for x in ind['industry'].tail(3)[::-1])}。
強勢產業裡的強勢股，是順勢操作最常見的選股方向；弱勢產業裡的股票，就算個股型態好看，也比較容易被拖累。</div>
<div class="wrap"><table><tr><th>排名</th><th>產業</th><th>強弱</th><th>檔數</th><th>平均 RS</th><th>站上月線</th><th>四線多排</th>
<th>5 日漲跌</th><th>20 日漲跌</th><th>法人 5 日(張)</th></tr>{rows}</table></div>
<p class="muted">強弱分數＝平均 RS、站上月線比例、20 日漲跌三項排名的平均。漲跌為產業內中位數。點產業名稱看成分股。</p>
{heat}
<h2>各產業成分股</h2>{detail}"""
    (DOCS / 'industry.html').write_text(_page('產業強弱排行', body), encoding='utf-8')
