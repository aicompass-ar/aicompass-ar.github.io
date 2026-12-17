#!/usr/bin/env python3
"""Derive the scraper's channel list from the app's own station list.

Reads .epg/stations.json (the file the app ships) and the public guide index,
and writes a channels.xml covering every TV station the app has for which a
guide source exists. Sites that refuse automated access are skipped rather
than worked around.
"""
import json, sys, urllib.request
from xml.sax.saxutils import escape

# Sites that answer reliably for us, best first. sat.tv is deliberately absent:
# it returns 403/429 to automated requests and we do not try to get past that.
PREFERRED = ['elcinema.com', 'osn.com', 'epg.iptvx.one', 'tv.sfr.fr',
             'chaines-tv.orange.fr', 'shahid.mbc.net', 'rotana.net']
SKIP = {'sat.tv'}
GUIDES_URL = 'https://iptv-org.github.io/api/guides.json'


def main(stations_path, out_path):
    stations = json.load(open(stations_path, encoding='utf-8'))['stations']
    with urllib.request.urlopen(GUIDES_URL, timeout=120) as r:
        guides = json.load(r)

    by_channel = {}
    for g in guides:
        ch = g.get('channel') or ''
        if not ch or g.get('site') in SKIP:
            continue
        by_channel.setdefault(ch, []).append(g)

    def rank(g):
        site = g.get('site')
        return PREFERRED.index(site) if site in PREFERRED else len(PREFERRED)

    rows, covered, missing = [], 0, 0
    for s in stations:
        sid = s.get('id') or ''
        if s.get('t') != 'tv' or not sid.startswith('t:'):
            continue
        bare = sid[2:]
        options = by_channel.get(bare)
        if not options:
            missing += 1
            continue
        g = sorted(options, key=rank)[0]
        covered += 1
        rows.append('  <channel site="%s" site_id="%s" lang="%s" xmltv_id="%s">%s</channel>' % (
            escape(g['site']), escape(str(g['site_id'])), escape(g.get('lang') or 'ar'),
            escape(bare), escape(g.get('site_name') or bare)))

    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<channels>\n')
        f.write('\n'.join(rows))
        f.write('\n</channels>\n')
    print('stations: %d TV with a guide source, %d without' % (covered, missing))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
