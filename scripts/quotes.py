#!/usr/bin/env python3
"""Descarga las cotizaciones de TODO el catálogo de index.html (así no revela qué tiene nadie).
Escribe q/<símbolo>.json con precios en euros. Si un valor falla, se conserva el fichero anterior."""
import concurrent.futures, datetime, json, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'q'


def chart(symbol, rng, interval):
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/%s?range=%s&interval=%s'
           % (urllib.parse.quote(symbol), rng, interval))
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)['chart']['result'][0]
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def bars(result):
    """(fecha local de la bolsa, cierre); la sesión en curso lleva el precio del momento"""
    meta, offset = result['meta'], result['meta'].get('gmtoffset', 0)
    day = lambda t: datetime.datetime.fromtimestamp(t + offset, datetime.timezone.utc).date().isoformat()
    out = {day(t): c for t, c in zip(result.get('timestamp', []), result['indicators']['quote'][0]['close']) if c}
    return out


def history(symbol):
    """cierres por fecha: diarios el último año, semanales hasta 5 y mensuales desde el origen"""
    result = chart(symbol, '1y', '1d')
    out = bars(result)
    for span, step in (('5y', '1wk'), ('max', '1mo')):
        first = min(out, default='9999')
        for day, close in bars(chart(symbol, span, step)).items():
            # la barra viene fechada al empezar: se mueve a su último día (viernes o fin de mes)
            date = datetime.date.fromisoformat(day)
            if step == '1wk':
                date += datetime.timedelta(days=4 - date.weekday())
            else:
                date = (date.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
            if date.isoformat() < first:
                out[date.isoformat()] = close
    return result, out


rates = {}


def rate(currency):
    """unidades de la divisa por 1 euro, por fecha"""
    if currency not in rates:
        rates[currency] = sorted(history('EUR%s=X' % currency)[1].items())
    return rates[currency]


def rate_on(currency, date):
    last = None
    for d, v in rate(currency):
        if d > date:
            break
        last = v
    return last or rate(currency)[0][1]


def quote(symbol):
    result, full = history(symbol)
    currency, scale = result['meta']['currency'], 1.0
    if currency in ('GBp', 'GBX'):
        currency, scale = 'GBP', 0.01
    closes = {d: v * scale for d, v in full.items()}
    if not closes:
        raise ValueError('sin datos')
    euros = {d: round(v if currency == 'EUR' else v / rate_on(currency, d), 4) for d, v in sorted(closes.items())
             if currency == 'EUR' or d >= rate(currency)[0][0]}  # sin cambio de divisa no hay euros
    date = max(euros)
    out = {'date': date, 'price': euros[date], 'hist': euros}
    if currency == 'USD':
        out['usd'] = round(closes[date], 4)
        out['fx'] = round(rate_on('USD', date), 4)
        out['usdHist'] = {d: round(v, 4) for d, v in sorted(closes.items())}
        intra = chart(symbol, '1d', '5m')
        points = [(t, c) for t, c in zip(intra.get('timestamp', []), intra['indicators']['quote'][0]['close']) if c]
        if points:
            out['day'] = {
                't': [datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') for t, _ in points],
                'v': [round(c, 4) for _, c in points],
                'prev': round(intra['meta'].get('chartPreviousClose', points[0][1]), 4),
            }
    return out


def symbols():
    page = (ROOT / 'index.html').read_text(encoding='utf-8')
    block = re.search(r'const CAT=\[(.*?)\];', page, re.S).group(1)
    found = re.findall(r'\["[^"]+","[^"]+","([A-Za-z0-9.^=-]+)","(?:us|eu)"', block)
    return sorted(set(found))


def main():
    OUT.mkdir(exist_ok=True)
    wanted, failed = symbols(), []

    def save(symbol):
        try:
            (OUT / (symbol + '.json')).write_text(json.dumps(quote(symbol), separators=(',', ':')), encoding='utf-8')
        except Exception as error:
            failed.append('%s (%s)' % (symbol, type(error).__name__))

    # varios a la vez (pocos, para que el origen no corte)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(save, wanted))
    print('%d símbolos, %d fallos: %s' % (len(wanted), len(failed), ', '.join(failed)))
    sys.exit(1 if not wanted or len(failed) > len(wanted) / 2 else 0)


if __name__ == '__main__':
    main()
