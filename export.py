"""Excel + anh-cua-toi/ -> app/data.json + photos/. Reads only the 'Tất cả quán' sheet."""
import datetime
import hashlib
import json
import re
from pathlib import Path

from openpyxl import load_workbook
from PIL import Image, ImageOps

from geo import locate

HERE = Path(__file__).resolve().parent
BOOK = HERE / 'QuanAn_TikTok_Favorites.xlsx'
SHOTS = HERE / 'anh-cua-toi'   # 12.jpg, 12-2.jpg ... : photos of the place whose STT is 12
PHOTOS = HERE / 'photos'
DATA = HERE / 'app' / 'data.json'


def stars(v):
    try:
        n = float(str(v).replace(',', '.'))
    except ValueError:
        return None
    return round(n * 2) / 2 if 1 <= n <= 5 else None


def publish_photos():
    """Re-encode each photo: smaller, and without the GPS position phones embed."""
    PHOTOS.mkdir(exist_ok=True)
    found, keep = {}, set()
    for f in sorted(SHOTS.iterdir()):
        m = re.fullmatch(r'(\d+)(?:[-_ ].*)?', f.stem)
        if not m or f.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
            continue
        name = f'{m[1]}-{hashlib.sha1(f.read_bytes()).hexdigest()[:10]}.jpg'
        if not (PHOTOS / name).exists():
            with Image.open(f) as im:
                im = ImageOps.exif_transpose(im).convert('RGB')
                im.thumbnail((1200, 1200))
                clean = Image.new('RGB', im.size)
                clean.paste(im)
                clean.save(PHOTOS / name, quality=80, optimize=True)
        found.setdefault(int(m[1]), []).append('photos/' + name)
        keep.add(name)
    for f in PHOTOS.glob('*.jpg'):
        if f.name not in keep:
            f.unlink()
    return found


def main():
    ws = load_workbook(BOOK)['Tất cả quán']
    head = {c.value: i for i, c in enumerate(ws[1])}
    photos = publish_photos()
    items = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        def get(col):
            i = head.get(col)
            return '' if i is None or r[i] is None else str(r[i]).strip()
        if not get('Tên quán'):
            continue
        addr, price, note = get('Địa chỉ'), get('Giá'), get('Nguồn địa chỉ')
        x = {
            'name': get('Tên quán'), 'dish': get('Món'), 'area': get('Khu vực') or 'Chưa rõ',
            'addr': '' if addr == 'Chưa rõ' else addr,
            'price': '' if price == 'Không ghi' else price,
            'link': get('Link video'), 'note': note if note.startswith('Google') else '',
            'tags': [t for t in get('Nhãn món').split('|') if t],
        }
        if get('Bình luận TikTok'):
            x['cmt'] = get('Bình luận TikTok')
        if get('Mức giá'):
            x['tier'] = get('Mức giá')
        s, review = stars(get('Sao của tôi')), get('Nhận xét của tôi')
        stt = get('STT').split('.')[0]
        mine = photos.get(int(stt), []) if stt.isdigit() else []
        pos = locate(x['name'], x['addr'], x['area'])
        if pos:
            x['pos'] = pos
        if s:
            x['stars'] = s
        if review:
            x['review'] = review
        if mine:
            x['photos'] = mine
        items.append(x)
    old = json.loads(DATA.read_text(encoding='utf-8')) if DATA.exists() else {'items': []}
    if len(items) < len(old['items']) * 0.7:
        raise SystemExit(f'Chỉ còn {len(items)} quán (trước đó {len(old["items"])}), không cập nhật để tránh mất dữ liệu.')
    if items != old['items']:
        data = {'updated': datetime.date.today().strftime('%d/%m/%Y'), 'items': items}
        DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    print(len(items), 'quán,', sum('stars' in x for x in items), 'đã chấm sao,', sum(map(len, photos.values())), 'ảnh')


if __name__ == '__main__':
    main()
