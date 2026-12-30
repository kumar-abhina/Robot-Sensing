"""Draws GPS paths on a street or satellite map that you can zoom and move.

python animations/draw_path.py path.html "Drive=gps.csv.gz" "Walk=walk.csv"

Each table needs a latitude and a longitude column in degrees. The page needs internet for the map.
"""
import json
import sys
from pathlib import Path

import pandas as pd

COLOURS = ['#d1500a', '#1f5fb4', '#7b3fa0', '#0b7a5c', '#b0245a']

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>GPS paths</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
 integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
 integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
<style>html, body, #map { height: 100%; margin: 0 } button { font: 14px sans-serif; padding: 4px 8px; cursor: pointer }
.buttons { display: flex; flex-direction: column; gap: 4px }</style>
</head><body><div id="map"></div><script>
const paths = __PATHS__;
const esri = name => L.tileLayer(
  `https://server.arcgisonline.com/ArcGIS/rest/services/${name}/MapServer/tile/{z}/{y}/{x}`,
  {maxNativeZoom: 18, maxZoom: 21, attribution: 'Map &copy; Esri and its data providers'});
const street = esri('World_Street_Map');
const map = L.map('map', {layers: [street]});
L.control.scale().addTo(map);
const list = L.control.layers({Street: street, Satellite: esri('World_Imagery')}, {}, {collapsed: false}).addTo(map);
const buttons = L.DomUtil.create('div', 'buttons');
L.DomEvent.disableClickPropagation(buttons);
const corner = L.control({position: 'bottomright'});
corner.onAdd = () => buttons;
corner.addTo(map);
for (const {name, colour, points} of paths) {
  const dot = (point, fill, text) => L.circleMarker(point,
    {radius: 7, color: colour, weight: 3, fillColor: fill, fillOpacity: 1}).bindTooltip(`${name}: ${text}`);
  const layer = L.featureGroup([
    L.polyline(points, {color: 'white', weight: 8, opacity: 0.9}),
    L.polyline(points, {color: colour, weight: 4}).bindTooltip(name, {sticky: true}),
    dot(points[0], 'white', 'start'), dot(points[points.length - 1], colour, 'end')]).addTo(map);
  list.addOverlay(layer, `<span style="color:${colour}">&#9632;</span> ${name}`);
  const button = L.DomUtil.create('button', '', buttons);
  button.textContent = `Go to ${name}`;
  button.onclick = () => map.fitBounds(layer.getBounds(), {padding: [40, 40]});
}
map.fitBounds(L.latLngBounds(paths[0].points), {padding: [40, 40]});
</script></body></html>
"""


def read_path(file):
    """Returns [[lat, lon], ...] without empty, zero or repeated positions."""
    table = pd.read_csv(file)
    names = {c.lower().split('.')[-1]: c for c in table.columns}
    if 'latitude' not in names or 'longitude' not in names:
        raise ValueError(f'{file}: no latitude and longitude columns')
    points = table[[names['latitude'], names['longitude']]].astype(float).dropna()
    points.columns = ['lat', 'lon']
    points = points[points['lat'].between(-90, 90) & points['lon'].between(-180, 180) & (points != 0).all(axis=1)]
    points = points[(points != points.shift()).any(axis=1)]
    if points.empty:
        raise ValueError(f'{file}: no positions')
    return points.round(7).values.tolist()


def write_map(output, files):
    paths = [{'name': name, 'colour': COLOURS[i % len(COLOURS)], 'points': read_path(file)}
             for i, (name, file) in enumerate(files)]
    Path(output).write_text(PAGE.replace('__PATHS__', json.dumps(paths).replace('<', '\\u003c')), encoding='utf-8')
    return paths


if __name__ == '__main__':
    if len(sys.argv) < 3 or not all('=' in a for a in sys.argv[2:]):
        sys.exit(__doc__)
    for path in write_map(sys.argv[1], [a.split('=', 1) for a in sys.argv[2:]]):
        print(f"{path['name']}: {len(path['points'])} positions, starts at {path['points'][0]}")
