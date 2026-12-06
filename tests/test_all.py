"""離線測試：用假的官方回應測解析，用假股價測指標、判讀與報告。執行：python -m pytest -q"""

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from twdb import indicators, patterns, report, sources, store

D = dt.date(2026, 12, 1)

TWSE_MI_INDEX = {
    'stat': 'OK', 'date': '20261201',
    'tables': [
        {'title': '價格指數(臺灣證券交易所)', 'fields': ['指數', '收盤指數', '漲跌(+/-)', '漲跌點數', '漲跌百分比(%)', '特殊處理註記'],
         'data': [['寶島股價指數', '45,000.00', '+', '1', '0.1', ''], ['發行量加權股價指數', '41,540.04', "<p style ='color:red'>+</p>", '420.49', '1.02', '']]},
        {'title': '每日收盤行情', 'fields': ['證券代號', '證券名稱', '成交股數', '成交筆數', '成交金額', '開盤價', '最高價', '最低價', '收盤價', '漲跌(+/-)', '漲跌價差'],
         'data': [['6239', '力成', '6,871,856', '5,000', '1,500,000,000', '217.00', '229.50', '214.50', '221.00', '+', '4.50'],
                  ['0050', '元大台灣50', '229,219,414', '1', '1', '93.00', '95.00', '92.00', '94.50', '+', '1'],
                  ['030001', '某權證', '1', '1', '1', '1', '1', '1', '1', '+', '0'],
                  ['1234', '沒成交', '0', '0', '0', '--', '--', '--', '--', ' ', '0']]},
    ]}

TWSE_T86 = {'stat': 'OK', 'fields': ['證券代號', '證券名稱', '外陸資買進股數(不含外資自營商)', '外陸資賣出股數(不含外資自營商)',
                                      '外陸資買賣超股數(不含外資自營商)', '外資自營商買進股數', '外資自營商賣出股數', '外資自營商買賣超股數',
                                      '投信買進股數', '投信賣出股數', '投信買賣超股數', '自營商買賣超股數', '自營商買進股數(自行買賣)',
                                      '三大法人買賣超股數'],
            'data': [['6239', '力成', '1', '1', '228,599', '0', '0', '0', '0', '3,000', '-3,000', '121,094', '0', '346,693']]}

TPEX_QUOTES = ('資料日期,代號,名稱,收盤,漲跌,開盤,最高,最低,均價,成交股數\n'
               '1151201,3105,穩懋,537.00,+48.50,490.00,537.00,489.00,520.00,"27,123,000"\n'
               '1151201,70001,某權證,1,0,1,1,1,1,1\n')
TPEX_INSTI = ('資料日期,代號,名稱,外資及陸資買賣超股數,投信買賣超股數,自營商買賣超股數,三大法人買賣超股數\n'
              '1151201,3105,穩懋,"5,430,000","1,871,000",0,"7,301,000"\n')


TPEX_JSON = {'stat': 'ok', 'date': '20261201', 'tables': [{
    'title': '上櫃股票行情', 'date': '20261201',
    'fields': ['代號', '名稱', '收盤 ', '漲跌', '開盤 ', '最高 ', '最低', '均價 ', '成交股數  ', '成交金額(元)'],
    'data': [['3105', '穩懋', '537.00', '+48.50', '490.00', '537.00', '489.00', '520.00', '27,123,000', '1'],
             ['70001', '權證', '1', '0', '1', '1', '1', '1', '1', '1']]}]}


TWT49U = {'stat': 'OK', 'fields': ['資料日期', '股票代號', '股票名稱', '除權息前收盤價', '除權息參考價', '權值+息值', '權/息',
                                    '漲停價格', '跌停價格', '開盤競價基準', '減除股利參考價'],
          'data': [['115年07月16日', '2330', '台積電', '1,200.00', '1,195.00', '5.00', '息', '1', '1', '1', '1'],
                   ['115年07月17日', '00878', '國泰永續高股息', '22.00', '21.60', '0.40', '息', '1', '1', '1', '1']]}
TWTAUU = {'stat': 'OK', 'fields': ['恢復買賣日期', '股票代號', '名稱', '停止買賣前收盤價格', '恢復買賣參考價', '漲停價格'],
          'data': [['115/08/03', '6669', '某公司', '5,500.00', '2,750.00', '1']]}
TPEX_EX = {'tables': [{'fields': ['除權息日期', '代號', '名稱', '除權息前收盤價', '除權息參考價', '權值+息值', '權/息'],
                       'data': [['115/07/20', '3105', '穩懋', '200.00', '198.00', '2.00', '息']]}]}


@pytest.fixture
def fake_net(monkeypatch):
    def fake_get(url, params=None, as_text=False, verify=True):
        if 'TWT49U' in url:
            return TWT49U
        if 'TWTAUU' in url:
            return TWTAUU
        if 'exDailyQ' in url:
            return TPEX_EX
        if 'dailyQuotes' in url:
            return TPEX_JSON if params['date'] == '2026/12/01' else {'stat': 'ok', 'tables': [{'date': '', 'fields': [], 'data': []}]}
        if 'MI_INDEX' in url:
            return TWSE_MI_INDEX
        if 'T86' in url:
            return TWSE_T86
        if 'stk_quote' in url:
            return TPEX_QUOTES
        if '3itrade' in url:
            return TPEX_INSTI
        raise AssertionError(url)
    monkeypatch.setattr(sources, '_get', fake_get)


def test_twse_parse(fake_net):
    prices, idx = sources.twse_prices_and_index(D)
    assert [p['code'] for p in prices] == ['6239', '0050']
    p = prices[0]
    assert (p['open'], p['high'], p['low'], p['close'], p['volume']) == (217, 229.5, 214.5, 221, 6871856)
    assert idx == [{'date': '2026-12-01', 'code': 'TAIEX', 'close': 41540.04}]
    ins = sources.twse_institutional(D)
    assert ins[0] == {'date': '2026-12-01', 'code': '6239', 'foreign': 228599, 'trust': -3000, 'dealer': 121094, 'total': 346693}


def test_tpex_parse(fake_net):
    p = sources.tpex_prices(D)
    assert len(p) == 1 and p[0]['close'] == 537 and p[0]['volume'] == 27123000 and p[0]['market'] == 'TPEx'
    assert sources.tpex_prices(dt.date(2026, 11, 30)) == []  # 新版沒資料、舊版日期不符 → 空
    assert sources.tpex_prices_csv(D)[0]['close'] == 537


def test_tpex_only_backfill(tmp_path, monkeypatch, fake_net):
    import update
    monkeypatch.setattr(store, 'DATA', tmp_path)
    prices, _ = sources.twse_prices_and_index(D)
    store.save('prices', prices)
    assert not store.has_market(D, 'TPEx')
    assert update.update_tpex_only(D).startswith('上櫃行情 1')
    assert store.has_market(D, 'TPEx') and store.has_market(D, 'TWSE')
    assert update.update_tpex_only(D) == 'skip'
    assert update.update_tpex_only(dt.date(2026, 11, 30)) == 'no-data'
    i = sources.tpex_institutional(D)
    assert i[0]['foreign'] == 5430000 and i[0]['trust'] == 1871000


def test_store_roundtrip(tmp_path, monkeypatch, fake_net):
    monkeypatch.setattr(store, 'DATA', tmp_path)
    prices, idx = sources.twse_prices_and_index(D)
    store.save('prices', prices)
    store.save('prices', prices)  # 重複寫不會重複
    store.save('index', idx)
    assert len(store.load('prices')) == 2
    assert store.has_date('prices', D)
    assert store.stock_names()['6239'] == '力成'
    assert (tmp_path / 'prices' / '2026' / '2026-12-01.csv').exists()


def fake_prices(n=300, seed=1):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    dates = pd.bdate_range('2025-09-01', periods=n).strftime('%Y-%m-%d')
    o = c * (1 + rng.normal(0, 0.005, n))
    return pd.DataFrame({'date': dates, 'code': '9999', 'open': o, 'high': np.maximum(o, c) * 1.01,
                         'low': np.minimum(o, c) * 0.99, 'close': c, 'volume': rng.integers(1e6, 5e6, n)})


def test_indicators_and_patterns(tmp_path, monkeypatch):
    df = indicators.add_indicators(fake_prices())
    assert df['kd_k'].between(0, 100).all() if df['kd_k'].notna().all() else df['kd_k'].dropna().between(0, 100).all()
    assert df['rsi6'].dropna().between(0, 100).all()
    a = patterns.analyze(df)
    assert a['verdict'] and len(a['checks']) == 13 and a['levels']
    assert df['adx'].dropna().between(0, 100).all() and df['wk_bull'].notna().any()
    monkeypatch.setattr(report, 'DOCS', tmp_path)
    report.stock_page('9999', '測試股', df, a, None)
    report.index_page([{'code': '9999', 'name': '測試股', 'close': 1.0, 'change_pct': 0.5, 'verdict': 'x',
                        'alignment': '多排', 'score': 3, 'total': 10}], {}, '2026-12-01', None)
    assert '測試股' in (tmp_path / 'stocks' / '9999.html').read_text(encoding='utf-8')
    assert (tmp_path / 'index.html').exists()


def test_rs_and_backtest(tmp_path, monkeypatch):
    from twdb import backtest, features
    frames = []
    for i in range(30):
        f = fake_prices(seed=i)
        f['code'] = str(1101 + i)
        f['volume'] = f['volume'] * 10  # 讓均量超過 1,000 張
        frames.append(f)
    prices = pd.concat(frames, ignore_index=True)
    panel = features.build_panel(prices)
    last = pd.Series({c: df['rs_rating'].iat[-1] for c, df in panel.items()})
    assert last.min() >= 1 and last.max() <= 99
    r = backtest.run(panel)
    assert r and len(r['strategies']) == 5 and r['strategies'][0]['trades'] > 0
    monkeypatch.setattr(report, 'DOCS', tmp_path)
    report.backtest_page(r, {})
    assert '回測報告' in (tmp_path / 'backtest.html').read_text(encoding='utf-8')


def test_corporate_actions_and_adjust(fake_net):
    from twdb.adjust import adjust_prices
    a = sources.twse_ex_rights(dt.date(2026, 7, 1), dt.date(2026, 7, 31))
    assert a[0] == {'date': '2026-07-16', 'code': '2330', 'prev_close': 1200.0, 'ref_price': 1195.0, 'kind': '息'}
    assert sources.twse_capital_reduction(D, D)[0]['ref_price'] == 2750
    assert sources.tpex_ex_rights(D, D)[0]['code'] == '3105'
    prices = pd.DataFrame({'date': ['2026-07-15', '2026-07-16', '2026-07-17'], 'code': '2330',
                           'open': [1200.0, 1195, 1200], 'high': [1200.0, 1200, 1210], 'low': [1190.0, 1190, 1195],
                           'close': [1200.0, 1198, 1205], 'volume': 1})
    adj = adjust_prices(prices, pd.DataFrame(a))
    assert adj['close'].tolist() == pytest.approx([1195.0, 1198, 1205])  # 只有除息日前被調整
    assert adj['raw_close'].iat[0] == 1200


def test_industry_and_us(tmp_path, monkeypatch):
    from twdb import features, industry
    monkeypatch.setattr(store, 'DATA', tmp_path)
    frames = []
    for i in range(12):
        f = fake_prices(seed=i)
        f['code'] = str(2301 + i)
        frames.append(f)
    panel = features.build_panel(pd.concat(frames, ignore_index=True))
    inds = pd.DataFrame({'code': [str(2301 + i) for i in range(12)], 'name': 'x', 'market': 'TWSE',
                         'industry': ['半導體'] * 6 + ['航運'] * 6})
    chip = pd.DataFrame(columns=['date', 'code', 'foreign', 'trust', 'dealer', 'total'])
    last = panel['2301']['date'].iat[-1]
    tbl, stocks = industry.industry_strength(panel, inds, chip, last)
    assert set(tbl['industry']) == {'半導體', '航運'} and list(tbl['rank']) == [1, 2]
    # 美股：讓台股隔天漲跌 = 美股前一天漲跌，連動係數應接近 1
    tw = panel['2301']
    r = tw['close'].pct_change().shift(-1).fillna(0)
    us_close = 100 * (1 + r).cumprod()
    store.save_us('TEST', [{'date': d, 'open': c, 'high': c, 'low': c, 'close': c, 'volume': 0}
                           for d, c in zip(tw['date'], us_close)])
    industry._us.cache_clear(); industry.us_stats.cache_clear()
    assert industry.us_corr(tw, 'TEST') > 0.95
    assert industry.us_stats('TEST')['trend'] in ('多頭', '空頭', '整理')
