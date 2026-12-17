#!/usr/bin/env python3
"""Turn an iptv-org XMLTV file into the small epg.json the app reads.
Only channels present in stations.json are kept; window is now-1h .. now+36h."""
import json, re, sys, time, os, datetime

def parse_dt(s):
    # 20261217190000 +0000
    m = re.match(r'(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})\s*([+-]\d{4})?', s.strip())
    if not m: return None
    y, mo, d, h, mi, se = (int(x) for x in m.groups()[:6])
    off = m.group(7) or '+0000'
    sign = 1 if off[0] == '+' else -1
    delta = datetime.timedelta(hours=int(off[1:3]), minutes=int(off[3:5])) * sign
    dt = datetime.datetime(y, mo, d, h, mi, se, tzinfo=datetime.timezone.utc) - delta
    return int(dt.timestamp() * 1000)

PLACEHOLDERS = ('غير متاح', 'not available', 'no schedule', 'لا يوجد جدول', 'بدون جدول', 'guide tv', 'pas disp', 'guide tv n')
import re as _re

def is_placeholder(t):
    low = t.strip().lower()
    if any(p in low for p in PLACEHOLDERS):
        return True
    if _re.fullmatch(r'\d{2}[-/]\d{2}[-/]\d{4}', low):
        return True
    return False

def is_ar(t):
    return any('\u0600' <= ch <= '\u06FF' for ch in t)

def main(xml_path, stations_path, out_path):
    stations = json.load(open(stations_path))['stations']
    ids = set()
    for s in stations:
        if s['t'] == 'tv' and s.get('id', '').startswith('t:'):
            ids.add(s['id'][2:])
    x = open(xml_path, encoding='utf-8', errors='ignore').read()
    now = int(time.time() * 1000)
    lo, hi = now - 3600000, now + 36 * 3600000
    out = {}
    for m in re.finditer(r'<programme start="([^"]+)" stop="([^"]+)" channel="([^"]+)"[^>]*>(.*?)</programme>', x, re.S):
        start, stop, ch, body = m.groups()
        base = ch.split('@')[0]
        if base not in ids: continue
        s, e = parse_dt(start), parse_dt(stop)
        if not s or not e or e < lo or s > hi: continue
        t = re.search(r'<title[^>]*>(.*?)</title>', body, re.S)
        c = re.search(r'<category[^>]*>(.*?)</category>', body, re.S)
        title = (t.group(1) if t else '').strip()
        if not title: continue
        title = re.sub(r'<!\[CDATA\[|\]\]>', '', title).strip()
        cat = (c.group(1) if c else '').strip()
        if is_placeholder(title):
            continue
        out.setdefault(base, []).append({'s': s, 'e': e, 't': title[:120], 'c': cat[:40]})
    for k in out:
        # the same programme arrives twice (ar and en listings); keep one, Arabic first
        best = {}
        for p in out[k]:
            key = (p['s'], p['e'])
            if key not in best or (is_ar(p['t']) and not is_ar(best[key]['t'])):
                best[key] = p
        out[k] = sorted(best.values(), key=lambda p: p['s'])[:200]
    payload = {'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               'channels': out}
    data = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    open(out_path, 'w', encoding='utf-8').write(data)
    print(f'channels {len(out)} programmes {sum(len(v) for v in out.values())} bytes {len(data)}')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
