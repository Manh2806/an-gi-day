"""Excel -> app/data.json. Edit the Excel file, run this, then publish the app folder."""
import datetime
import json
from openpyxl import load_workbook

wb = load_workbook('QuanAn_TikTok_Favorites.xlsx')
items = []
for r in wb['Tất cả quán'].iter_rows(min_row=2, values_only=True):
    _, dish, name, addr, area, price, _, link, note, tags = r[:10]
    # edits made in the per-category sheets are not read, only this master sheet
    if not name:
        continue
    items.append({
        'name': name, 'dish': dish or '', 'area': area or 'Chưa rõ',
        'addr': '' if addr in (None, 'Chưa rõ') else addr,
        'price': '' if price in (None, 'Không ghi') else price,
        'link': link or '', 'note': note if note and note.startswith('Google') else '',
        'tags': [t for t in (tags or '').split('|') if t],
    })
data = {'updated': datetime.date.today().strftime('%d/%m/%Y'), 'items': items}
with open('app/data.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
print(len(items), 'quán -> app/data.json')
