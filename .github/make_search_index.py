#!/usr/bin/env python3
"""Builds the search index of the app from HDRezka's sitemap (open, no "I'm not a bot" wall).

One line per title, newest first: "<id> <words of the slug> <year>", e.g. "1043 garri-potter-i-filosofskiy-kamen 2001".
The slug is the Russian title transliterated by the site; the app uses it to correct typos in a query. The first line
is "#<UTC time> <count>": the app compares it to tell a new index from the one it has.
"""
import argparse
import datetime
import gzip
import re
import sys
import time
import urllib.error
import urllib.request

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
TITLE = re.compile(r'<loc>https?://[^/<]+/(?:films|series|cartoons|animation)/[a-z0-9-]+/(\d+)-([a-z0-9-]+?)(?:-((?:19|20)\d\d))?(?:-latest)?\.html</loc>')


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
    for wait in (20, 60, 0):   # the site now and then answers 403 to a runner's address: try again a little later
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            break
        except (urllib.error.URLError, TimeoutError) as e:
            if not wait:
                raise
            print('%s: %s, again in %d s' % (url, e, wait), file=sys.stderr)
            time.sleep(wait)
    if data[:2] == b'\x1f\x8b':   # the site sends gzip even unasked
        data = gzip.decompress(data)
    return data.decode('utf-8', 'replace')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='https://rezka-ua.in')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    root = get(a.site + '/sitemap.xml')
    parts = [p for p in re.findall(r'<loc>([^<]+)</loc>', root) if p.endswith('.xml')]
    seen, rows = set(), []
    for part in parts:
        for id_, slug, year in TITLE.findall(get(part)):
            if id_ in seen:
                continue
            seen.add(id_)
            rows.append((int(id_), slug, year or ''))
    if len(rows) < 50000:   # a broken or walled sitemap must not replace a good index
        sys.exit('too few titles: %d' % len(rows))
    rows.sort(key=lambda r: -r[0])
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('#%s %d\n' % (now, len(rows)))
        for id_, slug, year in rows:
            f.write(('%d %s %s' % (id_, slug, year)).rstrip() + '\n')
    print('%d titles from %d sitemaps' % (len(rows), len(parts)))


if __name__ == '__main__':
    main()
