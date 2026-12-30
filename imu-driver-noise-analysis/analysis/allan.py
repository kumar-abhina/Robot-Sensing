"""Allan deviation of a resting IMU, shared by lab3_analyisis.py (gyro) and acceleration_analysis.py.

Reads LocationC/vectornav.csv, the five hour recording, if it is there. It is not in this
repository, so otherwise the five minute recording Abhinav is used. That one is long enough
for the random walk (N), but not for the slow drift (B and K).
"""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RATE = 40  # samples per second
HERE = Path(__file__).resolve().parent
LONG = HERE / 'LocationC/vectornav.csv'
SHORT = HERE.parent / 'data/Abhinav/imu.csv.gz'
LONG_ENOUGH = 3600  # seconds, for B and K
SCF_B = np.sqrt(2 * np.log(2) / np.pi)


def load(path, sensor):
    """Three columns, x y z, of 'gyro' (rad/s) or 'accel' (m/s^2)."""
    table = pd.read_csv(path)
    if 'data' not in table:  # published by imu_driver
        name = {'gyro': 'angular_velocity', 'accel': 'linear_acceleration'}[sensor]
        return table[[f'{name}.{axis}' for axis in 'xyz']].to_numpy()
    first = {'gyro': 10, 'accel': 7}[sensor]  # raw $VNYMR sentences
    rows = [str(line).split('*')[0].split(',') for line in table['data']]
    values = pd.DataFrame([row[first:first + 3] for row in rows if len(row) >= 13])
    return values.apply(pd.to_numeric, errors='coerce').dropna().to_numpy()  # drops damaged lines


def allan_deviation(rate_data, rate=RATE):
    """Averaging times 1, 2, 4, 10, 20, 40, ... samples, and the Allan deviation at each."""
    angle = np.insert(np.cumsum(rate_data - np.mean(rate_data)), 0, 0) / rate
    taus, deviations = [], []
    for m in (k * 10 ** e for e in range(12) for k in (1, 2, 4)):
        steps = np.diff(angle[::m], 2)
        if len(steps) < 2:
            break
        taus.append(m / rate)
        deviations.append(np.sqrt(np.mean(steps ** 2) / 2) / taus[-1])
    return np.array(taus), np.array(deviations)


def noise_value(tau, deviation, slope, at):
    """Fits a line of this slope where the curve is closest to it, and reads it at tau = at."""
    slopes = np.diff(np.log10(deviation)) / np.diff(np.log10(tau))
    i = np.argmin(abs(slopes - slope))
    return deviation[i] * (at / tau[i]) ** slope, tau[i]


def analyse(sensor, path):
    data = load(path, sensor)
    title = sensor.capitalize()
    print(f'{path.name}: {len(data)} samples, {len(data) / RATE / 60:.0f} minutes')
    curves = [allan_deviation(data[:, k]) for k in range(3)]

    plt.figure(figsize=(10, 5))
    for axis, (tau, deviation) in zip('xyz', curves):
        plt.loglog(tau, deviation, label=f'{title}_{axis}')
    finish(f'Allan Deviation ({title})')

    walk = 'Angle Random walk' if sensor == 'gyro' else 'Velocity Random walk'
    noises = [('N', walk, -0.5, 1)]
    if len(data) / RATE >= LONG_ENOUGH:
        noises += [('K', 'Rate Random walk', 0.5, 3), ('B', 'Bias Instability', 0, None)]
    else:
        print('Too short for K (rate random walk) and B (bias instability).')

    result = {}
    for letter, name, slope, at in noises:
        plt.figure(figsize=(10, 5))
        for axis, (tau, deviation) in zip('xyz', curves):
            value, where = noise_value(tau, deviation, slope, at or 1)
            line, = plt.loglog(tau, deviation, label=rf'$\sigma_{axis}$')
            plt.loglog(tau, value * (tau / (at or 1)) ** slope, '--', color=line.get_color(),
                       label=rf'$\sigma_{{{letter},{axis}}}$')
            plt.loglog(at or where, value, 'o', color=line.get_color(), label=f'${letter}_{axis}$')
            result[letter + axis] = value / SCF_B if letter == 'B' else value
            print(f'{name}({letter}) of {axis}_axis = {result[letter + axis]}')
        finish(f'Allan Deviation with {name} ({title})')

    plt.figure(figsize=(10, 5))
    for k, axis in enumerate('xyz'):
        plt.plot(np.arange(len(data)) / RATE, data[:, k], label=f'{title}_{axis}')
    plt.xlabel('Time (s)')
    plt.ylabel('rad/s' if sensor == 'gyro' else 'm/s²')
    plt.title(f'{title} vs Time')
    plt.legend()
    plt.show()
    return result


def finish(title):
    plt.xlabel(r'$\tau$ (s)')
    plt.ylabel(r'$\sigma(\tau)$')
    plt.title(title)
    plt.grid(True, which='both')
    plt.legend()
    plt.show()


def main(sensor):
    parser = argparse.ArgumentParser(description=f'Noise of a resting IMU ({sensor})')
    parser.add_argument('recording', nargs='?', type=Path, default=LONG if LONG.exists() else SHORT)
    return analyse(sensor, parser.parse_args().recording)
