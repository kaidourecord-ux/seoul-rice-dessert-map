import json, re
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly

m = json.load(open('_map_sk2.json', encoding='utf-8'))
p = m['proj']

fig, ax = plt.subplots(figsize=(6, 7.6), dpi=110)
for feat in m['paths']:
    for seg in feat['d'].split('M'):
        seg = seg.strip()
        if not seg:
            continue
        seg = seg.rstrip('Z')
        pts = []
        for pair in seg.split(' '):
            x, y = pair.split(',')
            pts.append((float(x), -float(y)))
        if len(pts) > 2:
            ax.add_patch(MPoly(pts, closed=True, facecolor='#f3ecdf', edgecolor='#8a7c66', linewidth=0.7))

for t, x, y in m['labels']:
    ax.text(x, -y, t, fontsize=9, color='#766a5d', ha='center', va='center')

places = json.load(open('places.json', encoding='utf-8'))['places']
COL = {'서울': '#556b48', '경기·인천': '#b96e3c', '부산·경남': '#c0392b',
       '대구·경북': '#8e44ad', '대전·충청': '#2c7fb8', '광주·전라': '#d68910', '강원·제주': '#16a085'}
for s in places:
    x = p['padX'] + (s['lng'] - p['minLng']) * p['kx']
    y = p['padY'] + (p['maxLat'] - s['lat']) * p['ky']
    ax.plot(x, -y, 'o', ms=4, color=COL.get(s['area'], '#333'))
    if s['area'] != '서울':
        ax.text(x + 2.5, -y + 1.5, s['name'].split(' ')[0], fontsize=5.5, color='#333')

ax.set_xlim(0, 600)
ax.set_ylim(-760, 0)
ax.set_aspect('equal')
ax.axis('off')
plt.tight_layout(pad=0.2)
plt.savefig('shots/map-preview.png', facecolor='#faf6ee')
print('ok')
