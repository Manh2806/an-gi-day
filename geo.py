"""Rough position of a saved place, worked out from its address with OpenStreetMap streets and house numbers.

`python geo.py` downloads them once into geo-streets.json; `python geo.py check` measures the error.
export.py calls locate(); without the download it simply adds no positions.
"""
import json
import math
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'geo-streets.json'
PLACES = HERE / 'geo-places.json'  # known places with true positions, local only
QUERY = ('[out:json][timeout:240];area["ISO3166-2"="VN-HN"]->.a;'
         'way["highway"]["name"](area.a);out tags center;'
         'nwr["addr:housenumber"]["addr:street"](area.a);out tags center;')


def refresh():
    req = urllib.request.Request('https://overpass-api.de/api/interpreter',
                                 urllib.parse.urlencode({'data': QUERY}).encode(),
                                 {'User-Agent': 'an-gi-day-app/1.0'})
    with urllib.request.urlopen(req, timeout=300) as r:
        elements = json.load(r)['elements']
    ways, houses = [], []
    for e in elements:
        t, at = e['tags'], e.get('center', e)
        p = [round(at['lat'], 6), round(at['lon'], 6)]
        if t.get('addr:housenumber') and t.get('addr:street'):
            houses.append([t['addr:housenumber'], t['addr:street'], *p])
        elif t.get('highway'):
            ways.append([t['name'], *p])
    if len(ways) < 5000:
        raise RuntimeError(f'OpenStreetMap chỉ trả về {len(ways)} đoạn đường, giữ bản cũ')
    CACHE.write_text(json.dumps({'ways': ways, 'houses': houses}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return len(ways), len(houses)


def norm(text):
    text = unicodedata.normalize('NFC', text.lower())
    text = re.sub(r'[.]', ' ', text)
    text = re.sub(r'^\s*(phố|đường|p |đ |ph )\s*', '', ' '.join(text.split()))
    return re.sub(r'\bng\b', 'ngõ', text)


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111.2, (a[1] - b[1]) * 103.8)


def number(text):
    m = re.match(r'\s*(\d+)', text)
    return int(m[1]) if m else None


class Index:
    def __init__(self, skip=None):
        data = json.loads(CACHE.read_text(encoding='utf-8'))
        places = json.loads(PLACES.read_text(encoding='utf-8'))['items']
        self.ways, self.houses, self.areas, self.places = {}, {}, {}, {}
        for name, lat, lon in data['ways']:
            self.ways.setdefault(norm(name), []).append((lat, lon))
        for n, street, lat, lon in data['houses']:
            if number(n) is not None:
                self.houses.setdefault(norm(street), []).append((number(n), lat, lon))
        by_area = {}
        for x in places:
            if x['ll'] == skip:
                continue
            p = tuple(map(float, x['ll'].split(',')))
            by_area.setdefault(x['area'], []).append(p)
            self.places.setdefault((norm(x['name']), x['area']), []).append(p)
            m = re.match(r'(\d+)\w?\s+(.+)', x['addr'])
            if m:
                self.houses.setdefault(norm(m[2]), []).append((int(m[1]), *p))
        for area, pts in by_area.items():
            if area != 'Chưa rõ':
                self.areas[area] = (median(p[0] for p in pts), median(p[1] for p in pts))
        self.names = sorted(set(self.ways) | set(self.houses), key=lambda n: (-len(n), n))

    def near(self, points, area):
        """Keeps the points that lie where the area is; streets of the same name exist in other districts."""
        c = self.areas.get(area)
        if not c or not points:
            return points
        d = [(km(p[-2:], c), p) for p in points]
        best = min(x for x, _ in d)
        return [p for x, p in d if x < best + 2.5] if best < 7 else []

    def on_street(self, street, n, area):
        pts = self.near(self.houses.get(street, []), area) if street in self.houses else []
        if n is not None and pts:
            cost = lambda h: abs(h[0] - n) + (1 if h[0] % 2 != n % 2 else 0)
            h = min(pts, key=cost)
            if cost(h) <= 40:
                return h[1], h[2]
        line = self.near(self.ways.get(street, []), area) if street in self.ways else []
        if line:
            centre = (median(p[0] for p in line), median(p[1] for p in line))
            # without a number, the middle of a long street says little
            if max(km(p, centre) for p in line) < 1.2:
                return centre
        return None

    def segment(self, text, area):
        text = norm(re.sub(r'^\s*số\s+', '', text.strip(), flags=re.I))
        alley = re.search(r'(?:ngõ|ngách|hẻm)\s+(\d+)\w?\s+(?:(?:phố|đường)\s+)?(\D.*)$', text)
        if alley:
            street = norm(alley[2])
            whole = self.ways.get(f'ngõ {alley[1]} {street}')
            if whole:
                pts = self.near(whole, area)
                if pts:
                    return median(p[0] for p in pts), median(p[1] for p in pts)
            found = self.on_street(street, int(alley[1]), area)  # the alley leaves the street at that number
            if found:
                return found
        m = re.match(r'(?:[a-z]?\d+[a-z]?\s*[-/]\s*)*(\d+)[a-zđ]?\s+(?:(?:phố|đường)\s+)?(\D.*)$', text)
        if m:
            found = self.on_street(norm(m[2]), int(m[1]), area)
            if found:
                return found
        found = self.on_street(text, None, area)
        if found:
            return found
        for name in self.names:  # a street named somewhere inside a longer description
            if len(name) >= 7 and name in text and re.search(rf'(?<!\w){re.escape(name)}(?!\w)', text):
                before = re.search(rf'(\d+)\w?\s+(?:(?:phố|đường)\s+)?{re.escape(name)}', text)
                return self.on_street(name, int(before[1]) if before else None, area)
        return None

    def locate(self, name, addr, area):
        same = self.places.get((norm(name), area))
        if same and len(same) == 1:
            return same[0]
        for part in re.split(r'[,;()]| - ', addr or ''):
            if part.strip():
                found = self.segment(part, area)
                if found:
                    return found
        return None


_index = None


def locate(name, addr, area):
    """'lat,lon' or ''."""
    global _index
    if not CACHE.exists() or not PLACES.exists():
        return ''
    _index = _index or Index()
    p = _index.locate(name, addr, area)
    return f'{p[0]:.5f},{p[1]:.5f}' if p else ''


def check(step=7):
    """Places from the map have a true position: hide it, work it out from the address, compare."""
    places = [x for x in json.loads(PLACES.read_text(encoding='utf-8'))['items'] if re.match(r'\d', x['addr'])]
    errors, missed = [], 0
    for x in places[::step]:
        true = tuple(map(float, x['ll'].split(',')))
        index = Index(skip=x['ll'])
        for street in index.houses:  # the download may hold this very building: hide all that is within 40 m
            index.houses[street] = [h for h in index.houses[street] if km(h[1:], true) > 0.04]
        p = index.locate('', x['addr'], x['area'])
        if p:
            errors.append(km(p, true))
        else:
            missed += 1
    errors.sort()
    print(len(errors) + missed, 'thử,', missed, 'không tìm được; sai số (km) giữa',
          round(median(errors), 3), '| 80%', round(errors[int(len(errors) * .8)], 3), '| 95%', round(errors[int(len(errors) * .95)], 3))


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        check()
    else:
        print('tải', refresh(), '(đoạn đường, số nhà)')
