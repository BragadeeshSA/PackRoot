"""Collects the packaging text of the WHO prequalified vaccines for a research paper (one reading, slow and polite).

How to use:  python who_packaging.py        then attach the new file who_packaging.json to the chat.
It opens the public product list and then each product page once, with a pause of 2 seconds between pages (about 288 pages).
It can be stopped and started again. Only Python 3.8 or later and an internet connection are needed.
"""
import sys, os, re, json, ssl, time, datetime, urllib.request, urllib.error
from html.parser import HTMLParser

BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://extranet.who.int'
PAUSE = 2.0 if len(sys.argv) < 3 else float(sys.argv[2])
OUT = 'who_packaging.json'


class Text(HTMLParser):
    BLOCK = {'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'br', 'dt', 'dd', 'td', 'th', 'section', 'article', 'span'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.t, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'nav', 'footer'):
            self.skip += 1
        elif tag in self.BLOCK:
            self.t.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'nav', 'footer') and self.skip:
            self.skip -= 1
        elif tag in self.BLOCK:
            self.t.append('\n')

    def handle_data(self, d):
        if not self.skip:
            self.t.append(d)


def text(html):
    p = Text()
    p.feed(html)
    return [re.sub(r'\s+', ' ', x).strip() for x in ''.join(p.t).split('\n') if x.strip()]


def context():
    """Python from python.org on a Mac has no certificate list of its own; the list of the system is used then. Checking stays on."""
    c = ssl.create_default_context()
    if not c.cert_store_stats().get('x509_ca') and os.path.exists('/etc/ssl/cert.pem'):
        c = ssl.create_default_context(cafile='/etc/ssl/cert.pem')
    return c


CTX = context()


def get(url):
    for k in range(4):
        try:
            r = urllib.request.Request(url, headers={'User-Agent': 'Academic research script (one reading of packaging data)'})
            with urllib.request.urlopen(r, timeout=60, context=CTX) as f:
                return f.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                sys.exit('The site refused the request (code %d). Please stop here and tell Claude.' % e.code)
            if e.code == 404:
                return None
        except Exception as e:
            print('  waiting, connection problem:', getattr(e, 'reason', None) or repr(e), flush=True)
        time.sleep(5 * (k + 1))
    sys.exit('The page could not be opened: %s\nPlease send the lines above to Claude.' % url)


def main():
    data = json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else dict(read_on=str(datetime.date.today()), total=None, links=[], pages={})
    if not data['links']:
        links, n = [], 0
        while n < 30:
            h = get('%s/prequal/vaccines/prequalified-vaccines?page=%d' % (BASE, n))
            new = [x for x in dict.fromkeys(re.findall(r'href="(?:https?://[^/"]+)?(/prequal/vaccines/p/[^"#?]+)"', h or '')) if x not in links]
            m = re.search(r'of\s+(\d+)', re.sub(r'<[^>]+>', ' ', h[h.find('Displaying'):][:200])) if h and 'Displaying' in h else None
            if m:
                data['total'] = int(m.group(1))
            if not new:
                break
            links += new
            n += 1
            print('list page %d: %d products so far' % (n, len(links)), flush=True)
            time.sleep(PAUSE)
        data['links'] = links
        json.dump(data, open(OUT, 'w', encoding='utf8'), ensure_ascii=False)
    for i, l in enumerate(data['links']):
        if l in data['pages']:
            continue
        h = get(BASE + l)
        data['pages'][l] = text(h) if h else None
        json.dump(data, open(OUT, 'w', encoding='utf8'), ensure_ascii=False)
        if (i + 1) % 10 == 0:
            print('  %d of %d pages' % (i + 1, len(data['links'])), flush=True)
        time.sleep(PAUSE)
    ok = sum(1 for v in data['pages'].values() if v)
    pk = sum(1 for v in data['pages'].values() if v and any('ertiary' in x for x in v))
    print('Finished. Listed by WHO: %s. Pages read: %d. Pages with tertiary packaging: %d.' % (data['total'], ok, pk))
    print('Please attach %s to the chat.' % OUT)


if __name__ == '__main__':
    main()
