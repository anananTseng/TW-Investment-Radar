import json
import urllib.request
import datetime
import pathlib

# TWSE listed-stock daily closing data; source schema validated at runtime.
URL = 'https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL'

def num(value):
    try:
        return float(str(value).replace(',', '').replace('+', ''))
    except (ValueError, TypeError):
        return None

with urllib.request.urlopen(URL, timeout=45) as response:
    raw = json.load(response)

rows = []
for item in raw:
    code = item.get('Code', '')
    price = num(item.get('ClosingPrice'))
    delta = num(item.get('Change'))
    if not (len(code) == 4 and code.isdigit() and price and price > 0):
        continue
    rows.append({
        'code': code,
        'name': item.get('Name', ''),
        'price': price,
        'change': round(delta / (price - delta) * 100, 2) if delta is not None and price - delta > 0 else None,
        'volume': num(item.get('TradeVolume')),
    })

if not rows:
    raise RuntimeError('No usable rows; previous data preserved')

now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
result = {
    'date': '擷取時間 ' + now.isoformat(timespec='minutes'),
    'source': 'TWSE 上市日行情（交易日期未驗證）',
    'rows': rows,
}
pathlib.Path('data.json').write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
