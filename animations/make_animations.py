"""Makes the animations in docs/ from the recordings: python animations/make_animations.py [walk] [imu] [drive]

The street map comes from OpenStreetMap; the few tiles it needs are kept in animations/tiles.
"""
import contextlib
import io
import json
import math
import os
import sys
import urllib.request
import warnings
from pathlib import Path

import matplotlib
matplotlib.use('agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TILES = Path(__file__).resolve().parent / 'tiles'
DOCS = ROOT / 'docs'
GPS, IMU = '#d1500a', '#1f5fb4'
FPS = 12


# ---- map ----

def to_pixels(lat, lon, zoom):
    """Web Mercator: position on the world map in pixels."""
    size = 256 * 2 ** zoom
    lat = np.radians(lat)
    return (np.asarray(lon) + 180) / 360 * size, (1 - np.arcsinh(np.tan(lat)) / np.pi) / 2 * size


def tile(zoom, x, y):
    path = TILES / f'{zoom}_{x}_{y}.png'
    if not path.exists():
        TILES.mkdir(exist_ok=True)
        request = urllib.request.Request(f'https://tile.openstreetmap.org/{zoom}/{x}/{y}.png',
                                         headers={'User-Agent': 'gps-animation-script/1.0'})
        path.write_bytes(urllib.request.urlopen(request, timeout=20).read())
    return Image.open(path).convert('RGB')


def draw_map(ax, tracks, margin=0.12, max_tiles=16):
    """Draws the streets around all (lat, lon) tracks and returns the zoom of the pixel positions."""
    lat = np.concatenate([t[0] for t in tracks])
    lon = np.concatenate([t[1] for t in tracks])
    for zoom in range(19, 0, -1):
        px, py = to_pixels(lat, lon, zoom)
        half = max(np.ptp(px), np.ptp(py)) * (0.5 + margin)
        cx, cy = (px.min() + px.max()) / 2, (py.min() + py.max()) / 2
        x0, x1, y0, y1 = (int(v // 256) for v in (cx - half, cx + half, cy - half, cy + half))
        if (x1 - x0 + 1) * (y1 - y0 + 1) <= max_tiles:
            break
    image = Image.new('RGB', ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            image.paste(tile(zoom, x, y), ((x - x0) * 256, (y - y0) * 256))
    gray = np.asarray(image.convert('L'), float)
    ax.imshow(110 + gray * 145 / 255, cmap='gray', vmin=0, vmax=255,
              extent=(x0 * 256, (x1 + 1) * 256, (y1 + 1) * 256, y0 * 256))
    ax.set(xlim=(cx - half, cx + half), ylim=(cy + half, cy - half), xticks=[], yticks=[])
    ax.text(0.995, 0.005, '© OpenStreetMap contributors', transform=ax.transAxes, fontsize=6.5,
            ha='right', va='bottom', color='#444')
    # scale bar
    metres = 156543.03392 * math.cos(math.radians(lat.mean())) / 2 ** zoom
    length = next(l for l in (1000, 500, 200, 100, 50, 20, 10, 5) if l / metres < half * 0.6)
    x, y = cx - half * 0.93, cy + half * 0.92
    ax.plot([x, x + length / metres], [y, y], color='#222', lw=2.5, solid_capstyle='butt')
    ax.text(x, y - half * 0.025, f'{length} m', fontsize=8, color='#222')
    return zoom


# ---- saving ----

def save(name, figure, update, frames):
    """Draws every frame and writes docs/<name>.gif; the last frame stays for two seconds."""
    images = []
    for k in range(frames):
        update(k)
        figure.canvas.draw()
        images.append(Image.fromarray(np.asarray(figure.canvas.buffer_rgba())[..., :3].copy()))
    palette = images[-1].quantize(96)
    images = [i.quantize(palette=palette, dither=Image.Dither.NONE) for i in images]
    duration = [round(1000 / FPS)] * (frames - 1) + [2000]
    images[0].save(DOCS / f'{name}.gif', save_all=True, append_images=images[1:], duration=duration,
                   loop=0, optimize=True)
    plt.close(figure)
    print(f'{name}.gif: {frames} frames, {(DOCS / f"{name}.gif").stat().st_size / 1e6:.1f} MB')


def seconds(table):
    t = table['Header.stamp.secs'] if 'Header.stamp.secs' in table else table['gps_header.stamp.secs']
    return (t - t.iloc[0]).to_numpy(float)


# ---- the animations ----

def walk(frames=110):
    """The two GPS walks, in the open and near buildings."""
    figure, axes = plt.subplots(1, 2, figsize=(9, 5), dpi=100)
    figure.subplots_adjust(0.01, 0.01, 0.99, 0.87, 0.03)
    parts = []
    for ax, (title, file) in zip(axes, (('Open', 'walking_data/gps.csv'),
                                        ('Near buildings', 'Moving_occluded/gps_moving.csv'))):
        table = pd.read_csv(ROOT / 'gps-driver/data' / file)
        table.columns = [c.replace('latitude', 'Latitude').replace('longitude', 'Longitude') for c in table.columns]
        lat, lon, t = table['Latitude'].to_numpy(), table['Longitude'].to_numpy(), seconds(table)
        x, y = to_pixels(lat, lon, draw_map(ax, [(lat, lon)]))
        line, = ax.plot([], [], color=GPS, lw=2.5)
        dot, = ax.plot([], [], 'o', color=GPS, ms=9, mec='white', mew=1.5)
        parts.append((ax, title, t, x, y, line, dot))

    def update(k):
        for ax, title, t, x, y, line, dot in parts:
            now = t[-1] * k / (frames - 1)
            n = np.searchsorted(t, now, side='right')
            line.set_data(x[:n], y[:n])
            dot.set_data(x[n - 1:n], y[n - 1:n])
            ax.set_title(f'{title}, {int(now // 60)}:{int(now % 60):02d}', fontsize=11)
    figure.suptitle('Walking with the GPS receiver', fontsize=13, weight='bold')
    save('gps-walk', figure, update, frames)


def imu():
    """The orientation, rotation rate and acceleration of the IMU while it is moved by hand."""
    table = pd.read_csv(ROOT / 'imu-driver-noise-analysis/data/imu_mov-imu.csv')
    t = (table['.Header.stamp.secs'] + table['.Header.stamp.nsecs'] * 1e-9).to_numpy()
    t = t - t[0]
    x, y, z, w = (table[f'.IMU.orientation.{a}'].to_numpy() for a in 'xyzw')
    # rotation from the sensor's axes to north, east, down
    turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
    corners = np.array([[a, b, c] for a in (-1, 1) for b in (-.7, .7) for c in (-.18, .18)])
    sides = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
    colours = ['#9db7d9', IMU, '#7f9fc9', '#7f9fc9', '#e3ebf5', '#b9cbe3']

    figure = plt.figure(figsize=(9, 4.4), dpi=100)
    box = figure.add_axes([0, 0, 0.44, 0.88], projection='3d')
    gyro, accel = figure.add_axes([0.53, 0.54, 0.45, 0.32]), figure.add_axes([0.53, 0.12, 0.45, 0.32])
    lines = []
    for ax, name, title in ((gyro, 'angular_velocity', 'Rotation rate (rad/s)'),
                            (accel, 'linear_acceleration', 'Acceleration (m/s²)')):
        values = table[[f'.IMU.{name}.{a}' for a in 'xyz']].to_numpy()
        ax.set_title(title, fontsize=10, loc='left')
        ax.set(xlim=(0, t[-1]), ylim=(values.min() * 1.08, values.max() * 1.08))
        ax.grid(alpha=0.3)
        ax.spines[['top', 'right']].set_visible(False)
        for k, colour in enumerate((IMU, GPS, '#3c8d40')):
            lines.append((ax.plot([], [], color=colour, lw=1.4, label='xyz'[k])[0], values[:, k]))
        ax.legend(loc='lower right', bbox_to_anchor=(1, 0.97), ncol=3, fontsize=8, frameon=False)
    accel.set_xlabel('Time (s)')
    frames = int(t[-1] * FPS / 2)  # twice the real speed

    def update(k):
        n = min(np.searchsorted(t, t[-1] * k / (frames - 1)), len(t) - 1)
        box.clear()
        ned = corners @ turn[:, :, n].T
        points = np.column_stack([ned[:, 1], ned[:, 0], -ned[:, 2]])  # east, north, up
        box.add_collection3d(Poly3DCollection([points[list(s)] for s in sides], facecolors=colours,
                                              edgecolors='#1c3a63', linewidths=0.8))
        box.set(xlim=(-1, 1), ylim=(-1, 1), zlim=(-1, 1), box_aspect=(1, 1, 1))
        box.set_axis_off()
        box.view_init(22, -60)
        box.set_title(f'{t[n]:.0f} s', fontsize=11, y=0.97)
        for line, values in lines:
            line.set_data(t[:n + 1], values[:n + 1])
    figure.suptitle('Turning the IMU by hand (2× speed)', fontsize=13, weight='bold')
    save('imu-motion', figure, update, frames)


def dead_reckoning():
    """The path that the notebook computes from the IMU, so the animation always shows its result."""
    folder = ROOT / 'gps-imu-dead-reckoning/analysis'
    cells = json.loads((folder / 'LAB_4.ipynb').read_text(encoding='utf-8'))['cells']
    names, here = {}, os.getcwd()
    os.chdir(folder)
    try:
        with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
            warnings.simplefilter('ignore')
            for cell in cells:
                if cell['cell_type'] == 'code' and 'error' not in names:
                    exec(''.join(cell['source']), names)
                    plt.close('all')
    finally:
        os.chdir(here)
    return names


def drive(frames=150):
    """The drive: the path from GPS and the path from the IMU alone."""
    n = dead_reckoning()
    t = n['time_imu'] - n['time_imu'][0]
    table = n['df_gps']
    lat = np.interp(n['time_imu'], table['Time'], table['Latitude'])
    lon = np.interp(n['time_imu'], table['Time'], table['Longitude'])
    # metres east and north to degrees: fitted on the GPS track itself
    ones = np.ones_like(t)
    fit = np.linalg.lstsq(np.column_stack([n['gps_x'], n['gps_y'], ones]), np.column_stack([lat, lon]), rcond=None)[0]
    imu_lat, imu_lon = (np.column_stack([n['Xe'], n['Xn'], ones]) @ fit).T

    figure, ax = plt.subplots(figsize=(6.4, 6.9), dpi=100)
    figure.subplots_adjust(0.01, 0.01, 0.99, 0.91)
    zoom = draw_map(ax, [(lat, lon), (imu_lat, imu_lon)], margin=0.06)
    parts = []
    for a, b, colour, name in ((lat, lon, GPS, 'GPS'), (imu_lat, imu_lon, IMU, 'IMU only')):
        x, y = to_pixels(a, b, zoom)
        parts.append((x, y, ax.plot([], [], color=colour, lw=2.8, label=name)[0],
                      ax.plot([], [], 'o', color=colour, ms=9, mec='white', mew=1.5)[0]))
    ax.legend(loc='upper left', fontsize=10, framealpha=0.95)

    def update(k):
        i = int((len(t) - 1) * k / (frames - 1))
        for x, y, line, dot in parts:
            line.set_data(x[:i + 1:10], y[:i + 1:10])
            dot.set_data([x[i]], [y[i]])
        ax.set_title(f'{int(t[i] // 60)}:{int(t[i] % 60):02d}   gap {n["error"][i]:.0f} m', fontsize=11)
    figure.suptitle('Dead reckoning through Boston', fontsize=13, weight='bold')
    save('drive', figure, update, frames)


if __name__ == '__main__':
    chosen = sys.argv[1:] or ['walk', 'imu', 'drive']
    for name in chosen:
        {'walk': walk, 'imu': imu, 'drive': drive}[name]()
