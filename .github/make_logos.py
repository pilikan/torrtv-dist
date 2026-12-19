#!/usr/bin/env python3
"""Builds the channel logos of the app's TV screen: {normalised channel name: https logo URL}.

Many playlists give no tvg-logo (or an http one, which the app cannot load), so the app looks a channel up by its name
here. Sources: the iptv-org database (channels of the former USSR whole; others only when a built-in playlist has a
channel of that name) and the https logos of the built-in playlists themselves. `norm` must match `logoKey` in
web/tv.js.
"""
import argparse
import json
import re
import sys
import urllib.request

API = 'https://raw.githubusercontent.com/iptv-org/api/gh-pages/'
# The built-in playlists of web/tv.js (BUILTIN): their names are what the app looks up most.
PLAYLISTS = [
    'https://tva.in.ua/iptv/s/avto.m3u',
    'https://raw.githubusercontent.com/slava-67/TV/IPTV/avto.m3u',
    'https://raw.githubusercontent.com/slava-67/TV/IPTV/avto-full.m3u',
    'http://shirtv.uz/playlists/VIP-Lime_.m3u',
    'https://m3u.su/rusm',
    'https://raw.githubusercontent.com/iptv-org/iptv/gh-pages/languages/rus.m3u',
]
CIS = {'RU', 'UA', 'BY', 'KZ', 'UZ', 'KG', 'TJ', 'TM', 'AM', 'AZ', 'GE', 'MD', 'LV', 'LT', 'EE'}
STOP = {'uhd', 'fhd', 'hd', 'sd', '4k', 'orig', 'original', 'hevc', '50fps', 'int', 'international'}


def norm(name):
    """"Первый канал HD (1080p) +2" → "первыйканал": no brackets, quality words, time shifts or punctuation."""
    s = name.lower().replace('ё', 'е')
    s = re.sub(r'\s*[(\[][^)\]]*[)\]]', ' ', s)
    s = re.sub(r'\s\+\d+\s*$', ' ', s)   # a time shift at the end, not the "+1" of "1+1"
    return ''.join(w for w in re.split(r'[\W_]+', s) if w and w not in STOP)


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={'User-Agent': 'VLC/3.0.20 LibVLC/3.0.20'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    own, wanted = {}, set()   # logos of the playlists; every channel name they have
    for url in PLAYLISTS:
        try:
            text = get(url)
        except Exception as e:   # a playlist host that is down must not stop the rest
            print('skip %s: %s' % (url, e), file=sys.stderr)
            continue
        for line in text.splitlines():
            if not line.startswith('#EXTINF'):
                continue
            k = norm(line.rsplit(',', 1)[-1])
            if not k:
                continue
            wanted.add(k)
            m = re.search(r'tvg-logo="(https://[^"]+)"', line)
            if m:
                own.setdefault(k, m.group(1))

    channels = json.loads(get(API + 'channels.json', 120))
    best = {}   # channel id -> its widest https logo of the channel itself (not of one feed)
    for l in json.loads(get(API + 'logos.json', 120)):
        if l.get('feed') or not str(l.get('url', '')).startswith('https://'):
            continue
        b = best.get(l['channel'])
        if not b or (l.get('width') or 0) > (b.get('width') or 0):
            best[l['channel']] = l
    out = {}
    for c in channels:
        logo = best.get(c['id'])
        if not logo or c.get('closed'):
            continue
        cis = c.get('country') in CIS
        for n in [c['name']] + c.get('alt_names', []):
            k = norm(n)
            if k and (cis or k in wanted) and (k not in out or cis):
                out[k] = logo['url']
    for k, v in own.items():
        out.setdefault(k, v)
    if len(out) < 1000:   # a broken source must not replace a good map
        sys.exit('too few logos: %d' % len(out))
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('%d logos (%d from playlists)' % (len(out), len(own)))


if __name__ == '__main__':
    main()
