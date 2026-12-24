"""Hanoi eateries from OpenStreetMap (ODbL, credit required) -> app/osm.json."""
import datetime
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'app' / 'osm.json'
QUERY = ('[out:json][timeout:120];area["ISO3166-2"="VN-HN"]->.a;'
         'nwr["amenity"~"^(restaurant|cafe|fast_food)$"]["name"](area.a);out center tags;')
TYPES = {'restaurant': 'Quán ăn', 'cafe': 'Cafe', 'fast_food': 'Đồ ăn nhanh'}
# The app's own categories and area names, so both sources share one set of filters.
WORDS = {'Phở': r'phở', 'Bún': r'bún', 'Cơm': r'cơm', 'Lẩu': r'lẩu', 'Nướng': r'nướng|bbq', 'Cháo': r'cháo',
         'Xôi': r'xôi', 'Mỳ / Miến': r'mỳ|mì|miến|ramen', 'Ốc / Hải sản': r'ốc|hải sản', 'Đồ chay': r'chay'}
BY_CUISINE = {'korean': 'Đồ Hàn', 'japanese': 'Đồ Nhật', 'sushi': 'Đồ Nhật', 'thai': 'Đồ Thái', 'chinese': 'Đồ Trung',
              'vegetarian': 'Đồ chay', 'pizza': 'Đồ Âu / Pizza', 'seafood': 'Ốc / Hải sản', 'barbecue': 'Nướng'}
RENAME = {'Hoàn Kiếm': 'Hoàn Kiếm / Phố cổ', 'Nam Từ Liêm': 'Nam Từ Liêm / Mỹ Đình', 'Hoài Đức': 'Hoài Đức / Smart City'}


def tags_of(name, cuisine, amenity):
    if amenity == 'cafe':
        return ['Cafe / Đồ uống']
    low = unicodedata.normalize('NFC', name.lower())
    found = [tag for tag, words in WORDS.items() if re.search(rf'\b(?:{words})\b', low)]
    found += [BY_CUISINE[c] for c in cuisine if c in BY_CUISINE]
    return list(dict.fromkeys(found)) or [TYPES[amenity]]
CUISINE = {'vietnamese': 'món Việt', 'coffee_shop': 'cà phê', 'pizza': 'pizza', 'japanese': 'đồ Nhật',
           'korean': 'đồ Hàn', 'chinese': 'đồ Trung', 'thai': 'đồ Thái', 'italian': 'đồ Ý', 'indian': 'đồ Ấn',
           'french': 'đồ Pháp', 'seafood': 'hải sản', 'noodle': 'bún, mỳ, phở', 'burger': 'burger',
           'chicken': 'gà', 'vegetarian': 'đồ chay', 'barbecue': 'đồ nướng', 'bubble_tea': 'trà sữa',
           'ice_cream': 'kem', 'sushi': 'sushi', 'asian': 'món Á', 'western': 'món Âu', 'international': 'món quốc tế'}
AREAS = ['Ba Đình', 'Bắc Từ Liêm', 'Cầu Giấy', 'Hai Bà Trưng', 'Hoàn Kiếm', 'Hà Đông', 'Hoàng Mai',
         'Long Biên', 'Nam Từ Liêm', 'Thanh Xuân', 'Tây Hồ', 'Đống Đa', 'Gia Lâm', 'Đông Anh',
         'Thanh Trì', 'Hoài Đức', 'Sơn Tây', 'Ba Vì', 'Sóc Sơn']


def plain(text):
    text = unicodedata.normalize('NFD', text.lower().replace('đ', 'd'))
    return ''.join(c for c in text if not unicodedata.combining(c))


def area_of(tags):
    for key in ('addr:district', 'addr:subdistrict', 'addr:city', 'addr:full'):
        value = plain(tags.get(key, ''))
        for a in AREAS:
            if plain(a) in value:
                return a
    return 'Chưa rõ'


def build(elements):
    items = []
    for e in elements:
        t = e['tags']
        at = e.get('center', e)
        street = ' '.join(v for v in (t.get('addr:housenumber'), t.get('addr:street')) if v)
        food = [CUISINE[c] for c in t.get('cuisine', '').split(';') if c in CUISINE]
        kind = TYPES[t['amenity']]
        items.append({'name': t['name'].strip(), 'dish': ', '.join([kind, *food]),
                      'area': area_of(t), 'addr': street if t.get('addr:street') else '',
                      'll': f"{at['lat']:.6f},{at['lon']:.6f}", 'tags': tags_of(t['name'], t.get('cuisine', '').split(';'), t['amenity']), 'link': '',
                      'hours': t.get('opening_hours', '')})
    # most places carry no district: borrow it from the closest one that does, within about 700 m
    known = [(*map(float, x['ll'].split(',')), x['area']) for x in items if x['area'] != 'Chưa rõ']
    for x in items:
        if x['area'] == 'Chưa rõ' and known:
            lat, lon = map(float, x['ll'].split(','))
            d, area = min(((lat - a) ** 2 + ((lon - b) * 0.93) ** 2, c) for a, b, c in known)
            if d < 0.0063 ** 2:
                x['area'] = area
    for x in items:
        x['area'] = RENAME.get(x['area'], x['area'])
    # places with an address first, then by name
    return sorted(items, key=lambda x: (not x['addr'], plain(x['name']), x['ll']))


def refresh():
    req = urllib.request.Request('https://overpass-api.de/api/interpreter',
                                 urllib.parse.urlencode({'data': QUERY}).encode(),
                                 {'User-Agent': 'an-gi-day-app/1.0'})
    with urllib.request.urlopen(req, timeout=180) as r:
        items = build(json.load(r)['elements'])
    old = json.loads(OUT.read_text(encoding='utf-8'))['items'] if OUT.exists() else []
    if len(items) < max(500, len(old) * 0.7):
        raise RuntimeError(f'OpenStreetMap chỉ trả về {len(items)} quán, giữ bản cũ')
    if items != old:
        data = {'updated': datetime.date.today().strftime('%d/%m/%Y'), 'items': items}
        OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    return len(items)


if __name__ == '__main__':
    print(refresh(), 'quán')
