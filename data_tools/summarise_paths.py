"""Summarises the "Distribution Path Dataset" (Amico, Verginer, Schweitzer 2024) WITHOUT unpacking the ZIP file.

How to use
  1. Put this file in the same folder as the downloaded ZIP file.
  2. Open a command window in that folder and type:   python summarise_paths.py
     (or, if there are several ZIP files:             python summarise_paths.py name_of_file.zip)
  3. Attach the new file paths_summary.json to the chat.

Only Python 3.8 or later is needed, no extra packages. No company or pharmacy identifiers are written to the result.
Work that is finished is kept in paths_summary.partial, so the script can be stopped and started again.
"""
import sys, os, io, json, zipfile, glob, time, random
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Pool

QUANTITY_EDGES = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 100000]
_day = {}


def day(x):
    """Turns a date into a day number. Text dates and time stamps (s, ms, us, ns) are accepted."""
    if x in _day:
        return _day[x]
    if isinstance(x, (int, float)):
        v = float(x)
        if 19000101 <= v <= 21001231:
            r = date(int(v) // 10000, int(v) // 100 % 100, int(v) % 100).toordinal()
        else:
            while abs(v) > 1e11:
                v /= 1000.0
            r = (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=v)).date().toordinal()
    else:
        s = str(x).strip()
        if len(s) >= 10 and s[4] == '-':
            r = date(int(s[:4]), int(s[5:7]), int(s[8:10])).toordinal()
        elif len(s) == 8 and s.isdigit():      # ARCOS writes MMDDYYYY, other sources YYYYMMDD
            r = (date(int(s[:4]), int(s[4:6]), int(s[6:])) if 1990 <= int(s[:4]) <= 2030 else date(int(s[4:]), int(s[:2]), int(s[2:4]))).toordinal()
        else:
            raise ValueError('date not understood: %r' % (x,))
    if len(_day) < 200000:
        _day[x] = r
    return r


def fields(rec):
    """Finds the path, the dates and the quantity in a record, whatever the exact key names are."""
    low = {k.lower(): k for k in rec}
    def pick(words):
        for w in words:
            for l, k in low.items():
                if l == w or l.startswith(w):
                    return k
    p, d, q = pick(['path']), pick(['date', 'time']), pick(['quantity', 'qty', 'amount', 'unit'])
    if not (p and d and q):
        raise ValueError('keys not understood: %s' % list(rec))
    return p, d, q


def shape(v):
    """Describes a value without showing identifiers."""
    if isinstance(v, dict):
        return {k: shape(x) for k, x in v.items()}
    if isinstance(v, list):
        return [shape(x) for x in v[:3]] + (['... %d items' % len(v)] if len(v) > 3 else [])
    return '%s(%d characters)' % (type(v).__name__, len(str(v)))


def one(job):
    path, name = job
    out = dict(name=name, records=0, bad=0, first_error=None)
    steps_qty, gaps, years, reach, sample = Counter(), Counter(), Counter(), Counter(), []
    rnd = random.Random(name)
    keys = None
    try:
        with zipfile.ZipFile(path) as z, z.open(name) as f:
            for line in io.BufferedReader(f, 1 << 20):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    if keys is None:
                        keys = fields(r)
                        out['keys'] = keys
                        out['form'] = shape(r)
                    p, d, q = r[keys[0]], r[keys[1]], r[keys[2]]
                    if not isinstance(d, list):
                        d = [d]
                    q = q[-1] if isinstance(q, list) else q
                    n = len(d)                                   # number of shipments = handovers
                    t = [day(x) for x in d]
                    b = 0
                    for e in QUANTITY_EDGES:
                        if q >= e:
                            b += 1
                    steps_qty['%d|%d|%d' % (len(p), n, b)] += 1
                    reach['%d' % n] += q
                    years[date.fromordinal(t[0]).year] += 1
                    for i in range(1, n):
                        g = t[i] - t[i - 1]
                        gaps['%d|%d' % (i, g if g < 60 else 60 + 30 * ((g - 60) // 30))] += 1
                    out['records'] += 1
                    m = out['records']
                    row = [len(p), n, q, t[0], t[-1] - t[0]]
                    if len(sample) < 20:
                        sample.append(row)
                    else:
                        j = rnd.randrange(m)
                        if j < 20:
                            sample[j] = row
                except Exception as e:
                    out['bad'] += 1
                    if out['first_error'] is None:
                        out['first_error'] = '%s: %s' % (type(e).__name__, str(e)[:80])
    except Exception as e:
        out['file_error'] = '%s: %s' % (type(e).__name__, str(e)[:120])
    out.update(nodes_steps_quantitybin=steps_qty, quantity_by_steps=reach, days_between=gaps, years=years, sample=sample)
    return out


def main():
    z = sys.argv[1] if len(sys.argv) > 1 else None
    if z is None:
        found = sorted(glob.glob('*.zip'), key=os.path.getsize)
        if not found:
            sys.exit('No ZIP file was found in this folder.')
        z = found[-1]
    try:
        info = [i for i in zipfile.ZipFile(z).infolist() if not i.is_dir() and '.json' in i.filename.lower() and '__MACOSX' not in i.filename]
    except zipfile.BadZipFile:
        sys.exit('The ZIP file is not complete or is damaged. Please check whether the download has finished.')
    print('%s: %d product files, %.1f GB when unpacked' % (z, len(info), sum(i.file_size for i in info) / 1e9))
    if not info:
        sys.exit('No product files were found. The first names in the ZIP are: %s' % zipfile.ZipFile(z).namelist()[:5])
    part, done = 'paths_summary.partial', {}
    if os.path.exists(part):
        for l in open(part, encoding='utf8'):
            try:
                r = json.loads(l)
                done[r['name']] = r
            except ValueError:
                pass                                             # last line cut off when the script was stopped
        print('%d files were finished earlier' % len(done))
    todo = sorted((i for i in info if i.filename not in done), key=lambda i: -i.file_size)
    total, got, t0, last = sum(i.file_size for i in todo) or 1, 0, time.time(), 0
    size = {i.filename: i.file_size for i in todo}
    with open(part, 'a', encoding='utf8') as f, Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        f.write('\n')
        for r in pool.imap_unordered(one, [(z, i.filename) for i in todo]):
            done[r['name']] = r
            f.write(json.dumps(r) + '\n')
            f.flush()
            got += size[r['name']]
            if time.time() - last > 10:
                last = time.time()
                print('  %5.1f%% done, about %.0f minutes left' % (100 * got / total, (last - t0) / 60 * (total - got) / got), flush=True)
    res = sorted(done.values(), key=lambda r: r['name'])
    json.dump(dict(zip=os.path.basename(z), quantity_edges=QUANTITY_EDGES, products=res), open('paths_summary.json', 'w', encoding='utf8'), separators=(',', ':'))
    n = Counter()
    for r in res:
        for k, v in r['nodes_steps_quantitybin'].items():
            n[int(k.split('|')[1])] += v
    print('Finished. Paths read: %d, not understood: %d' % (sum(r['records'] for r in res), sum(r['bad'] for r in res)))
    print('Number of shipments per path:', dict(sorted(n.items())))
    print('Please attach paths_summary.json (%.1f MB) to the chat.' % (os.path.getsize('paths_summary.json') / 1e6))


if __name__ == '__main__':
    main()
