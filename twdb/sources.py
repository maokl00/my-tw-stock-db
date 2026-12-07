"""從證交所（TWSE）與櫃買中心（TPEx）抓每日公開資料。

全部是官方免費公開資料，不需要任何金鑰。
每個函式回傳 list[dict]，欄位名稱已統一成英文：

- 行情：date, code, name, market, open, high, low, close, volume（股）
- 法人：date, code, foreign, trust, dealer, total（股，正數為買超）
- 指數：date, code, close

非交易日（假日、颱風假）回傳空 list。
"""

import csv
import datetime as dt
import io
import re
import time

import requests
import urllib3

STOCK_CODE = re.compile(r'^[1-9]\d{3}$')   # 一般股票：四碼、不是 0 開頭（排除 ETF、權證）
ETF_CODE = re.compile(r'^00\d{2,4}[A-Z]?$')  # ETF，例如 0050、00878

HEADERS = {'User-Agent': 'Mozilla/5.0 (my-tw-stock-db; personal research)'}
TIMEOUT = 60
PAUSE = 3.5  # 證交所約每 5 秒 3 次就會擋，每次請求間隔 3.5 秒


class FetchError(Exception):
    pass


def _session():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


SESSION = _session()


def _get(url, params=None, as_text=False, verify=True):
    last = None
    for attempt in range(4):
        try:
            r = SESSION.get(url, params=params, timeout=TIMEOUT, verify=verify)
            r.raise_for_status()
            time.sleep(PAUSE)
            if as_text:
                r.encoding = 'utf-8-sig' if r.encoding in (None, 'ISO-8859-1') else r.encoding
                return r.content.decode('utf-8-sig', errors='replace')
            return r.json()
        except requests.exceptions.SSLError as e:
            # 櫃買中心的憑證鏈在部分新版 Python 會被嚴格檢查擋下；只對 tpex 退回不驗證
            last = e
            if 'tpex.org.tw' in url and verify:
                urllib3.disable_warnings()
                verify = False
                continue
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(5 * (attempt + 1))
    raise FetchError(f'{url} 抓取失敗：{last}')


def num(s):
    """'1,234.50' → 1234.5；'--'、'' → None。"""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = re.sub(r'<[^>]+>', '', str(s)).replace(',', '').replace('+', '').strip()
    if s in ('', '--', '---', 'X', '-'):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _find_col(fields, *keywords, exclude=()):
    """在欄位名稱裡找同時包含所有 keywords 的那一欄，回傳 index。"""
    for i, f in enumerate(fields):
        f = re.sub(r'<[^>]+>', '', f)
        if all(k in f for k in keywords) and not any(x in f for x in exclude):
            return i
    return None


def _find_start(fields, *prefixes):
    """找欄位名稱以某個前綴開頭的那一欄（依 prefixes 順序優先）。"""
    clean = [re.sub(r'<[^>]+>', '', f).strip() for f in fields]
    for p in prefixes:
        for i, f in enumerate(clean):
            if f.startswith(p):
                return i
    return None


def _tables(js):
    """證交所 JSON 有兩種格式：新版 tables=[{fields, data}]，舊版 fields1/data1…；統一成 list。"""
    out = []
    for t in js.get('tables') or []:
        if t.get('fields') and t.get('data'):
            out.append((t.get('title', ''), t['fields'], t['data']))
    if not out:
        for k in list(js.keys()):
            m = re.match(r'^fields(\d*)$', k)
            if m:
                d = js.get('data' + m.group(1))
                if d:
                    out.append((js.get('subtitle' + m.group(1), ''), js[k], d))
    return out


def _ymd(date):
    return date.strftime('%Y%m%d')


def _roc(date):
    return f'{date.year - 1911}/{date.month:02d}/{date.day:02d}'


# ---------- 上市（證交所） ----------

def twse_prices_and_index(date):
    """上市股票（含 ETF）每日行情，以及加權指數收盤。回傳 (prices, index_rows)。"""
    js = _get('https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX',
              {'date': _ymd(date), 'type': 'ALLBUT0999', 'response': 'json'})
    if js.get('stat') != 'OK':
        return [], []
    prices, index_rows = [], []
    for title, fields, data in _tables(js):
        ic, ix = _find_col(fields, '證券代號'), _find_col(fields, '收盤價')
        if ic is not None and ix is not None:
            iname = _find_col(fields, '證券名稱')
            io_, ih, il = _find_col(fields, '開盤價'), _find_col(fields, '最高價'), _find_col(fields, '最低價')
            iv = _find_col(fields, '成交股數')
            for row in data:
                code = str(row[ic]).strip()
                if not (STOCK_CODE.match(code) or ETF_CODE.match(code)):
                    continue
                c = num(row[ix])
                if c is None:  # 當天沒成交
                    continue
                prices.append({'date': date.isoformat(), 'code': code, 'name': str(row[iname]).strip(),
                               'market': 'TWSE', 'open': num(row[io_]), 'high': num(row[ih]),
                               'low': num(row[il]), 'close': c, 'volume': int(num(row[iv]) or 0)})
        ii, iclose = _find_col(fields, '指數'), _find_col(fields, '收盤指數')
        if ii is not None and iclose is not None:
            for row in data:
                if str(row[ii]).strip() == '發行量加權股價指數':
                    index_rows.append({'date': date.isoformat(), 'code': 'TAIEX', 'close': num(row[iclose])})
    return prices, index_rows


def twse_institutional(date):
    """上市三大法人買賣超（股）。"""
    js = _get('https://www.twse.com.tw/rwd/zh/fund/T86',
              {'date': _ymd(date), 'selectType': 'ALLBUT0999', 'response': 'json'})
    if js.get('stat') != 'OK':
        return []
    out = []
    for _, fields, data in _tables(js):
        ic = _find_col(fields, '證券代號')
        ifr = _find_start(fields, '外陸資買賣超股數', '外資買賣超股數', '外資及陸資買賣超股數')
        it = _find_start(fields, '投信買賣超股數')
        idl = _find_start(fields, '自營商買賣超股數')
        itot = _find_start(fields, '三大法人買賣超股數')
        if None in (ic, it, itot):
            continue
        for row in data:
            code = str(row[ic]).strip()
            if not (STOCK_CODE.match(code) or ETF_CODE.match(code)):
                continue
            out.append({'date': date.isoformat(), 'code': code,
                        'foreign': int(num(row[ifr]) or 0) if ifr is not None else None,
                        'trust': int(num(row[it]) or 0),
                        'dealer': int(num(row[idl]) or 0) if idl is not None else None,
                        'total': int(num(row[itot]) or 0)})
    return out


# ---------- 上櫃（櫃買中心） ----------

def _tpex_csv(url, date):
    text = _get(url + f'&d={_roc(date)}', as_text=True)
    lines = text.splitlines()
    # CSV 前面可能有標題列，從含「代號」的那一列開始讀
    start = next((i for i, l in enumerate(lines) if '代號' in l), None)
    if start is None:
        return []
    rows = list(csv.DictReader(io.StringIO('\n'.join(lines[start:]))))
    return [{(k or '').strip(): (v or '').strip() for k, v in r.items()} for r in rows if r.get('代號')]


def _pick(r, *names):
    for n in names:
        if n in r and r[n] != '':
            return r[n]
    return None


def _row_date(r):
    d = _pick(r, '資料日期')
    if not d:
        return None
    d = d.replace('/', '')
    try:
        return dt.date(int(d[:-4]) + 1911, int(d[-4:-2]), int(d[-2:]))
    except ValueError:
        return None


def _digits_date(s):
    """'20251103'、'2025/11/03'、'114/11/03' → date；看不懂回 None。"""
    d = re.sub(r'\D', '', str(s or ''))
    try:
        if len(d) == 8:
            return dt.date(int(d[:4]), int(d[4:6]), int(d[6:]))
        if len(d) == 7:
            return dt.date(int(d[:3]) + 1911, int(d[3:5]), int(d[5:]))
    except ValueError:
        pass
    return None


def tpex_prices_json(date):
    """櫃買中心新版網站的每日行情（可以指定日期，用來補歷史）。"""
    js = _get('https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes',
              {'date': date.strftime('%Y/%m/%d'), 'id': '', 'response': 'json'})
    out = []
    for t in js.get('tables') or []:
        fields = [str(f).strip() for f in t.get('fields') or []]
        got = _digits_date(t.get('date') or js.get('date'))
        if got and got != date:
            continue
        ic, ix = _find_start(fields, '代號'), _find_start(fields, '收盤')
        if ic is None or ix is None:
            continue
        iname, io_ = _find_start(fields, '名稱'), _find_start(fields, '開盤')
        ih, il, iv = _find_start(fields, '最高'), _find_start(fields, '最低'), _find_start(fields, '成交股數')
        for row in t.get('data') or []:
            code = str(row[ic]).strip()
            if not (STOCK_CODE.match(code) or ETF_CODE.match(code)):
                continue
            c = num(row[ix])
            if c is None:
                continue
            out.append({'date': date.isoformat(), 'code': code,
                        'name': str(row[iname]).strip() if iname is not None else '',
                        'market': 'TPEx', 'open': num(row[io_]) if io_ is not None else None,
                        'high': num(row[ih]) if ih is not None else None,
                        'low': num(row[il]) if il is not None else None, 'close': c,
                        'volume': int(num(row[iv]) or 0) if iv is not None else 0})
    return out


def tpex_prices(date):
    """上櫃股票每日行情：先用新版（可指定日期），失敗再用舊版（只有最新一天）。"""
    try:
        out = tpex_prices_json(date)
        if out:
            return out
        print(f'  ? 上櫃新版行情 {date} 沒有資料，改用舊版')
    except FetchError as e:
        print(f'  ? 上櫃新版行情失敗（{e}），改用舊版')
    return tpex_prices_csv(date)


def tpex_prices_csv(date):
    """上櫃股票每日行情（舊版 CSV；只回最新一天，日期不符會回空）。"""
    rows = _tpex_csv('https://www.tpex.org.tw/web/stock/aftertrading/DAILY_CLOSE_quotes/'
                     'stk_quote_result.php?l=zh-tw&o=data', date)
    out = []
    for r in rows:
        rd = _row_date(r)
        if rd and rd != date:  # 櫃買中心沒有那天的資料時會回最新一天，丟掉
            return []
        code = r['代號']
        if not (STOCK_CODE.match(code) or ETF_CODE.match(code)):
            continue
        c = num(_pick(r, '收盤'))
        if c is None:
            continue
        out.append({'date': date.isoformat(), 'code': code, 'name': _pick(r, '名稱') or '',
                    'market': 'TPEx', 'open': num(_pick(r, '開盤')), 'high': num(_pick(r, '最高')),
                    'low': num(_pick(r, '最低')), 'close': c,
                    'volume': int(num(_pick(r, '成交股數')) or 0)})
    return out


def tpex_institutional(date):
    """上櫃三大法人買賣超（股）。"""
    rows = _tpex_csv('https://www.tpex.org.tw/web/stock/3insti/DAILY_TradE/'
                     '3itrade_hedge_result.php?l=zh-tw&se=EW&t=D&o=data', date)
    out = []
    for r in rows:
        rd = _row_date(r)
        if rd and rd != date:
            return []
        code = r['代號']
        if not (STOCK_CODE.match(code) or ETF_CODE.match(code)):
            continue
        f = int(num(_pick(r, '外資及陸資買賣超股數', '外資及陸資(不含外資自營商)-買賣超股數')) or 0)
        t = int(num(_pick(r, '投信買賣超股數', '投信-買賣超股數')) or 0)
        d = int(num(_pick(r, '自營商買賣超股數', '自營商-買賣超股數', '自營商(合計)-買賣超股數')) or 0)
        tot = num(_pick(r, '三大法人買賣超股數', '三大法人買賣超股數合計'))
        out.append({'date': date.isoformat(), 'code': code, 'foreign': f, 'trust': t, 'dealer': d,
                    'total': int(tot) if tot is not None else f + t + d})
    return out


# ---------- 除權息、減資（用來還原股價） ----------

def _action_rows(fields, data, date_kw, prev_kw, ref_kw, kind_kw=None, kind_default=''):
    idate = _find_col(fields, date_kw)
    ic = _find_col(fields, '代號')
    ip, ir = _find_col(fields, prev_kw), _find_col(fields, ref_kw)
    ik = _find_col(fields, kind_kw) if kind_kw else None
    if None in (idate, ic, ip, ir):
        return []
    out = []
    for row in data:
        code = str(row[ic]).strip()
        d = _digits_date(row[idate])
        p, r = num(row[ip]), num(row[ir])
        if not (STOCK_CODE.match(code) or ETF_CODE.match(code)) or not d or not p or not r:
            continue
        out.append({'date': d.isoformat(), 'code': code, 'prev_close': p, 'ref_price': r,
                    'kind': (re.sub(r'<[^>]+>', '', str(row[ik])).strip() if ik is not None else '') or kind_default})
    return out


def twse_ex_rights(start, end):
    """上市除權除息（TWT49U）：除權息前收盤價、除權息參考價。"""
    js = _get('https://www.twse.com.tw/rwd/zh/exRight/TWT49U',
              {'startDate': _ymd(start), 'endDate': _ymd(end), 'response': 'json'})
    if str(js.get('stat', '')).upper() != 'OK':
        return []
    out = []
    for _, fields, data in _tables(js):
        out += _action_rows(fields, data, '資料日期', '除權息前收盤價', '除權息參考價', '權/息', '除權息')
    return out


def twse_capital_reduction(start, end):
    """上市減資恢復買賣（TWTAUU）：停止買賣前收盤價、恢復買賣參考價。"""
    js = _get('https://www.twse.com.tw/rwd/zh/reducation/TWTAUU',
              {'startDate': _ymd(start), 'endDate': _ymd(end), 'response': 'json'})
    if str(js.get('stat', '')).upper() != 'OK':
        return []
    out = []
    for _, fields, data in _tables(js):
        out += _action_rows(fields, data, '恢復買賣日期', '停止買賣前收盤價', '恢復買賣參考價', None, '減資')
    return out


def tpex_ex_rights(start, end):
    """上櫃除權除息（櫃買中心新版網站）。"""
    js = _get('https://www.tpex.org.tw/www/zh-tw/bulletin/exDailyQ',
              {'startDate': start.strftime('%Y/%m/%d'), 'endDate': end.strftime('%Y/%m/%d'), 'response': 'json'})
    out = []
    for t in js.get('tables') or []:
        fields = [str(f).strip() for f in t.get('fields') or []]
        out += _action_rows(fields, t.get('data') or [], '日期', '前收盤', '參考價', '權/息', '除權息')
    return out


# ---------- 產業分類 ----------

INDUSTRY_NAMES = {
    '01': '水泥', '02': '食品', '03': '塑膠', '04': '紡織纖維', '05': '電機機械', '06': '電器電纜',
    '08': '玻璃陶瓷', '09': '造紙', '10': '鋼鐵', '11': '橡膠', '12': '汽車', '14': '建材營造',
    '15': '航運', '16': '觀光餐旅', '17': '金融保險', '18': '貿易百貨', '19': '綜合', '20': '其他',
    '21': '化學', '22': '生技醫療', '23': '油電燃氣', '24': '半導體', '25': '電腦及週邊設備',
    '26': '光電', '27': '通信網路', '28': '電子零組件', '29': '電子通路', '30': '資訊服務',
    '31': '其他電子', '32': '文化創意', '33': '農業科技', '34': '電子商務', '35': '綠能環保',
    '36': '數位雲端', '37': '運動休閒', '38': '居家生活', '80': '管理股票', '91': '存託憑證',
}


def _pick_key(obj, *cands):
    for c in cands:
        if c in obj:
            return obj[c]
    return None


def industries():
    """上市＋上櫃公司的產業別。回傳 [{code, name, market, industry}]。"""
    out = []
    for url, market in (('https://openapi.twse.com.tw/v1/opendata/t187ap03_L', 'TWSE'),
                        ('https://www.tpex.org.tw/openapi/v1/mopsfe_t187ap03_O', 'TPEx')):
        try:
            rows = _get(url)
        except FetchError as e:
            print(f'  ! {market} 產業別：{e}')
            continue
        for r in rows if isinstance(rows, list) else []:
            code = str(_pick_key(r, '公司代號', 'SecuritiesCompanyCode', 'CompanyCode') or '').strip()
            ind = str(_pick_key(r, '產業別', 'SecuritiesIndustryCode', 'IndustryCode') or '').strip()
            name = str(_pick_key(r, '公司簡稱', 'CompanyAbbreviation', 'CompanyName') or '').strip()
            if not STOCK_CODE.match(code):
                continue
            ind = ind.zfill(2) if ind.isdigit() else ind
            shares = next((num(v) for k, v in r.items() if '已發行普通股數' in k or k in ('IssueShares', 'ListedShares')), None)
            out.append({'code': code, 'name': name, 'market': market,
                        'industry': INDUSTRY_NAMES.get(ind, ind or '未分類'), 'shares': shares})
        if isinstance(rows, list) and rows and not any(o['market'] == market for o in out):
            print(f'  ? {market} 產業別格式看不懂，欄位：{list(rows[0].keys())[:12]}')
    return out


# ---------- 美股（Yahoo Finance，失敗改用 Stooq） ----------

def us_history(symbol, years=2):
    """美股或美股指數日 K。回傳 [{date, open, high, low, close, volume}]。"""
    try:
        js = SESSION.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}',
                         params={'range': f'{years}y', 'interval': '1d'}, timeout=TIMEOUT).json()
        res = js['chart']['result'][0]
        q = res['indicators']['quote'][0]
        tz = dt.timezone(dt.timedelta(seconds=res['meta'].get('gmtoffset', -18000)))
        out = []
        for i, ts in enumerate(res['timestamp']):
            c = q['close'][i]
            if c is None:
                continue
            out.append({'date': dt.datetime.fromtimestamp(ts, tz).date().isoformat(), 'open': q['open'][i],
                        'high': q['high'][i], 'low': q['low'][i], 'close': c, 'volume': q['volume'][i] or 0})
        if out:
            return out
    except Exception as e:  # noqa: BLE001
        print(f'  ? Yahoo {symbol} 失敗（{e}），改用 Stooq')
    s = symbol.lower() if symbol.startswith('^') else symbol.lower().replace('.', '-') + '.us'
    try:
        r = SESSION.get('https://stooq.com/q/d/l/', params={'s': s, 'i': 'd'}, timeout=TIMEOUT)
        rows = list(csv.DictReader(io.StringIO(r.text)))
        since = (dt.date.today() - dt.timedelta(days=365 * years)).isoformat()
        return [{'date': x['Date'], 'open': num(x['Open']), 'high': num(x['High']), 'low': num(x['Low']),
                 'close': num(x['Close']), 'volume': num(x.get('Volume')) or 0}
                for x in rows if x.get('Date', '') >= since and num(x.get('Close'))]
    except Exception as e:  # noqa: BLE001
        print(f'  ! 美股 {symbol} 抓不到：{e}')
        return []
