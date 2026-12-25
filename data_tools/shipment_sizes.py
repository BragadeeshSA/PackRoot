"""Second summary of the "Distribution Path Dataset": how many packs of a product travel TOGETHER at each step.

How to use (same as the first script)
  1. Put this file in the same folder as the ZIP file.
  2. In a command window in that folder type:   python shipment_sizes.py
  3. Attach the new file shipment_summary.json to the chat.

Packs with the same product, sender, receiver and date are counted as one shipment. The files are read twice, so this takes
longer than the first script. It can be stopped and started again. No identifiers are written to the result.
"""
import sys, os, io, json, zipfile, glob, time
from collections import Counter, defaultdict
from multiprocessing import Pool

SIZES = [2, 5, 10, 20, 24, 25, 30, 40, 48, 50, 100, 200]             # carton sizes to test
EDGES = [1, 2, 3, 5, 10, 20, 24, 30, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 100000]


def lines(path, name):
    with zipfile.ZipFile(path) as z, z.open(name) as f:
        for l in io.BufferedReader(f, 1 << 20):
            if l.strip():
                r = json.loads(l)
                yield r['path'], r['dates'], r['quantity']


def one(job):
    path, name = job
    out = dict(name=name, paths=0)
    try:
        ship = defaultdict(float)
        for p, d, q in lines(path, name):                             # first reading: size of every shipment
            for i in range(len(d)):
                ship[hash((p[i], p[i + 1], d[i]))] += q
        hist, cartons, loose = Counter(), [0] * len(SIZES), [0.0] * len(SIZES)
        for s in ship.values():
            b = 0
            for e in EDGES:
                if s >= e:
                    b += 1
            hist[b] += 1
            for j, k in enumerate(SIZES):
                n = int(s // k)
                cartons[j] += n
                loose[j] += s - n * k
        units, closed, sizes, last = Counter(), defaultdict(lambda: [0.0] * len(SIZES)), Counter(), Counter()
        for p, d, q in lines(path, name):                             # second reading: how far a closed carton can travel
            n = len(d)
            out['paths'] += 1
            share = [1.0] * len(SIZES)
            for i in range(n):
                s = ship[hash((p[i], p[i + 1], d[i]))]
                key = '%d|%d' % (n, i + 1)                            # number of shipments of the path, position of this one
                units[key] += q
                c = closed[key]
                for j, k in enumerate(SIZES):
                    x = (s // k) * k / s if s > 0 else 0.0            # share of the shipment that fills whole cartons
                    if x < share[j]:
                        share[j] = x
                    c[j] += q * share[j]
                b = 0
                for e in EDGES:
                    if s >= e:
                        b += 1
                sizes['%s|%d' % (key, b)] += q                        # packs by size of the shipment they travel in
        out.update(shipments=len(ship), shipment_sizes=hist, cartons=cartons, loose=[round(x, 3) for x in loose], units=units,
                   closed={k: [round(x, 3) for x in v] for k, v in closed.items()}, units_by_shipment_size=sizes)
    except Exception as e:
        out['error'] = '%s: %s' % (type(e).__name__, str(e)[:120])
    return out


def check(z):
    """The whole ZIP must lie on this computer. A cloud folder (iCloud, OneDrive) may keep only a placeholder of a large file."""
    help_ = ('The ZIP file cannot be read completely. It is probably stored in iCloud and not on this Mac.\n'
             'Copy it to a folder outside iCloud, for example Downloads, and run the script there.')
    try:
        st = os.stat(z)
        if hasattr(st, 'st_blocks') and st.st_blocks * 512 < st.st_size * 0.9:
            sys.exit(help_ + '\n(On this computer: %.2f GB of %.2f GB.)' % (st.st_blocks * 512 / 1e9, st.st_size / 1e9))
        zipfile.ZipFile(z).close()
    except (OSError, zipfile.BadZipFile) as e:
        sys.exit(help_ + '\n(%s: %s)' % (type(e).__name__, e))


def main():
    z = sys.argv[1] if len(sys.argv) > 1 else None
    if z is None:
        found = sorted(glob.glob('*.zip'), key=os.path.getsize)
        if not found:
            sys.exit('No ZIP file was found in this folder.')
        z = found[-1]
    check(z)
    info = [i for i in zipfile.ZipFile(z).infolist() if not i.is_dir() and '.json' in i.filename.lower() and '__MACOSX' not in i.filename]
    print('%s: %d product files' % (z, len(info)))
    part, done = 'shipment_summary.partial', {}
    if os.path.exists(part):
        for l in open(part, encoding='utf8'):
            try:
                r = json.loads(l)
                if 'error' not in r:
                    done[r['name']] = r
            except ValueError:
                pass
        print('%d files were finished earlier' % len(done))
    todo = sorted((i for i in info if i.filename not in done), key=lambda i: -i.file_size)
    size = {i.filename: i.file_size for i in todo}
    total, got, t0, last = sum(size.values()) or 1, 0, time.time(), 0
    cores = max(1, (os.cpu_count() or 2) - 1)
    big = [i.filename for i in todo if i.file_size > 3e8]             # large files need much memory: at most two at a time
    small = [i.filename for i in todo if i.file_size <= 3e8]
    with open(part, 'a', encoding='utf8') as f:
        f.write('\n')
        for names, workers in ((big, min(2, cores)), (small, cores)):
            if not names:
                continue
            with Pool(workers, maxtasksperchild=50) as pool:
                for r in pool.imap_unordered(one, [(z, n) for n in names]):
                    done[r['name']] = r
                    f.write(json.dumps(r) + '\n')
                    f.flush()
                    got += size[r['name']]
                    if time.time() - last > 10:
                        last = time.time()
                        print('  %5.1f%% done, about %.0f minutes left' % (100 * got / total, (last - t0) / 60 * (total - got) / max(got, 1)), flush=True)
    res = sorted(done.values(), key=lambda r: r['name'])
    json.dump(dict(sizes=SIZES, edges=EDGES, products=res), open('shipment_summary.json', 'w', encoding='utf8'), separators=(',', ':'))
    bad = [r for r in res if 'error' in r]
    print('Finished. Paths read: %d. Files with an error: %d%s' % (sum(r['paths'] for r in res), len(bad), ' - first: ' + bad[0]['error'] if bad else ''))
    print('Please attach shipment_summary.json (%.1f MB) to the chat.' % (os.path.getsize('shipment_summary.json') / 1e6))


if __name__ == '__main__':
    main()
