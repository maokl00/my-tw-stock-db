"""讀 us_peers.csv：每檔台股（或每個產業）對應哪些美股。"""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

US_NAMES = {
    '^SOX': '費城半導體指數', '^IXIC': '那斯達克指數', '^GSPC': '標普500指數', 'NVDA': '輝達', 'AMD': '超微',
    'AVGO': '博通', 'MU': '美光', 'TSM': '台積電ADR', 'ASML': '艾司摩爾', 'AMKR': 'Amkor（封測）',
    'ASX': '日月光ADR', 'WDC': '威騰電子', 'SNDK': 'SanDisk', 'QCOM': '高通', 'ARM': '安謀', 'AAPL': '蘋果',
    'DELL': '戴爾', 'SMCI': '美超微', 'HPE': '慧與', 'LITE': 'Lumentum', 'COHR': 'Coherent', 'CSCO': '思科',
    'ANET': 'Arista', 'APH': '安費諾', 'TEL': '泰科電子', 'AVT': '安富利', 'ARW': '艾睿', 'MSFT': '微軟',
    'ORCL': '甲骨文', 'AMZN': '亞馬遜', 'GOOGL': 'Google', 'ZIM': '以星航運', 'MATX': 'Matson',
    'XLV': '醫療類股ETF', 'XLF': '金融類股ETF', 'NUE': '紐柯鋼鐵', 'STLD': 'Steel Dynamics', 'DOW': '陶氏化學',
    'LYB': '利安德巴塞爾', 'TSLA': '特斯拉', 'GM': '通用汽車', 'CAT': '開拓重工', 'ETN': '伊頓', 'VRT': 'Vertiv',
    'FSLR': 'First Solar', 'ENPH': 'Enphase', 'WOLF': 'Wolfspeed',
}


def load_map():
    p = ROOT / 'us_peers.csv'
    m = {}
    if not p.exists():
        return m
    for line in p.read_text(encoding='utf-8').splitlines()[1:]:
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.split(',')
        if len(parts) >= 2 and parts[1].strip():
            m[parts[0].strip()] = parts[1].split()
    return m


def peers_for(code, industry, m=None):
    m = load_map() if m is None else m
    return m.get(code) or m.get(industry or '') or ['^GSPC', '^IXIC']


def all_symbols():
    syms = {'^GSPC', '^IXIC', '^SOX'}
    for v in load_map().values():
        syms.update(v)
    return sorted(syms)
