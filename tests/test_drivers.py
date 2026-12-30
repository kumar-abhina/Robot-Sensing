"""Runs the three sensor drivers on example sentences, without ROS or a sensor.

rospy and the serial port are replaced by small stand-ins. The messages have exactly the
fields of the .msg files, so writing a field that does not exist fails, as it does in ROS.

Run from the top folder: python -m unittest discover tests   (needs numpy and utm)
"""
import re
import runpy
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import numpy  # noqa: F401  (loaded once here, not again for every driver)
import utm  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
GPS = ROOT / 'gps-driver/gps_driver'
RTK = ROOT / 'rtk-gnss-driver/gnss_driver'
IMU = ROOT / 'imu-driver-noise-analysis/imu_driver'
LAB4 = ROOT / 'gps-imu-dead-reckoning/lab4_driver'


def message_class(path):
    names = [line.split()[1] for line in path.read_text().splitlines() if line.strip()]

    class Message:
        __slots__ = names

        def __init__(self):
            for name in names:
                setattr(self, name, types.SimpleNamespace(stamp=types.SimpleNamespace()))
    return Message


def launch_params(package):
    """Private parameters that the package's launch file sets."""
    return {p.get('name') for p in ET.parse(package / 'launch/driver.launch').iter('param')}


def run(package, message_name, sentences, **params):
    """Starts driver.py as a program and returns the messages it publishes."""
    published, lines, services = [], [s.encode() + b'\r\n' for s in sentences], {}
    started = []

    def get_param(name):
        assert started, 'parameter read before init_node'
        assert name.startswith('~') and name[1:] in launch_params(package), f'{name} is not set by the launch file'
        return params[name[1:]]

    rospy = types.ModuleType('rospy')
    rospy.init_node = lambda *a, **k: started.append(True)
    rospy.get_param = get_param
    rospy.is_shutdown = lambda: not lines
    rospy.ROSInterruptException = type('ROSInterruptException', (Exception,), {})
    rospy.Publisher = lambda *a, **k: types.SimpleNamespace(publish=published.append)
    rospy.Rate = lambda hz: types.SimpleNamespace(sleep=lambda: None)
    rospy.Service = lambda name, kind, handler: services.update({name: handler})
    rospy.wait_for_service = lambda name: None
    rospy.ServiceProxy = lambda name, kind: lambda yaw, pitch, roll: types.SimpleNamespace(
        **dict(zip('xyzw', services[name](types.SimpleNamespace(yaw=yaw, pitch=pitch, roll=roll)))))
    rospy.get_rostime = lambda: types.SimpleNamespace(secs=1, nsecs=2)
    rospy.loginfo = rospy.logwarn = lambda *a: None

    serial = types.ModuleType('serial')
    serial.SerialException = OSError
    serial.Serial = lambda *a, **k: types.SimpleNamespace(
        readline=lambda: lines.pop(0) if lines else b'', write=lambda data: None, flush=lambda: None)
    rospy.spin = lambda: None

    msg = types.ModuleType(package.name + '.msg')
    setattr(msg, message_name, message_class(package / f'msg/{message_name}.msg'))
    srv = types.ModuleType(package.name + '.srv')
    srv.convert_to_quaternion = object
    std = types.ModuleType('std_msgs.msg')
    std.String = std.Char = std.Float64 = std.Int16 = std.Header = object
    modules = {'rospy': rospy, 'serial': serial, package.name: types.ModuleType(package.name),
               package.name + '.msg': msg, package.name + '.srv': srv,
               'std_msgs': types.ModuleType('std_msgs'), 'std_msgs.msg': std}
    with mock.patch.dict(sys.modules, modules), mock.patch('builtins.print'):
        runpy.run_path(str(package / 'python/driver.py'), run_name='__main__')
    return published


# The position of the first reading in rtk-gnss-driver/data/stat_open_10_min
POSITION = '4220.29176,N,07105.18558,W'


class RtkDriver(unittest.TestCase):
    def run_driver(self, *sentences):
        return run(RTK, 'gps_msg', sentences, port_number='test')

    def test_values(self):
        m, = self.run_driver(f'$GNGGA,193321.25,{POSITION},4,19,0.70,38.5,M,-33.0,M,1.0,0000*5A')
        self.assertAlmostEqual(m.Latitude, 42.338196, 6)
        self.assertAlmostEqual(m.Longitude, -71.08642633, 6)
        self.assertAlmostEqual(m.UTM_easting, 328121.51, 1)
        self.assertAlmostEqual(m.UTM_northing, 4689435.06, 1)
        self.assertEqual((m.fix_quality, m.HDOP, m.Altitude, m.Zone, m.Letter), (4, 0.7, 38.5, 19, 'T'))
        self.assertEqual((m.Header.stamp.secs, m.Header.stamp.nsecs), (70401, 250000000))
        self.assertEqual(m.UTC, '193321.25')

    def test_east_and_south_signs(self):
        m, = self.run_driver('$GNGGA,000000.00,3000.0,S,15030.0,E,1,9,1.0,5.0,M,0,M,,*00')
        self.assertEqual((m.Latitude, m.Longitude), (-30.0, 150.5))

    def test_skips_what_it_cannot_use(self):
        self.assertEqual(self.run_driver('$GNRMC,1,2', '', '$GNGGA,193321.00,,,,,0,0,,,M,,M,,*5A',
                                         f'$GNGGA,193321.00,{POSITION},4,19,x,38.5,M,,M,,*5A'), [])


class GpsDriver(unittest.TestCase):
    def test_values(self):
        m, = run(GPS, 'gps_msg', [f'$GPGGA,193321.000,{POSITION},1,08,1.3,38.5,M,-33.0,M,,0000*5A'],
                 port='test', baud=4800)
        self.assertAlmostEqual(m.UTM_easting, 328121.51, 1)
        self.assertAlmostEqual(m.UTM_northing, 4689435.06, 1)
        self.assertEqual((m.HDOP, m.Altitude, m.Header.stamp.secs), (1.3, 38.5, 70401))


class ImuDriver(unittest.TestCase):
    def test_values(self):
        reply = '$VNWRG,75,2,20,15,0009,000C,0014*XX'
        m, = run(IMU, 'Vectornav', [reply, '$VNYMR,+090.000,+000.000,+000.000,+0.1,+0.2,+0.3,'
                                    '+01.0,+02.0,-09.8,+0.01,+0.02,-0.03*64'], port='test')
        self.assertAlmostEqual(m.imu.z, 0.5 ** 0.5)
        self.assertAlmostEqual(m.imu.w, 0.5 ** 0.5)
        self.assertEqual((m.mag_field.y, m.linear_acceleration.z, m.angular_velocity.z), (0.2, -9.8, -0.03))


class DeadReckoningLaunch(unittest.TestCase):
    def test_each_driver_gets_its_own_port(self):
        root = ET.parse(LAB4 / 'launch/driver.launch').getroot()
        defaults = {a.get('name'): a.get('default') for a in root.findall('arg')}
        ports = [defaults[re.fullmatch(r'\$\(arg (\w+)\)', i.find('arg').get('value')).group(1)]
                 for i in root.findall('include')]
        self.assertEqual(len(set(ports)), 2)


if __name__ == '__main__':
    unittest.main()
