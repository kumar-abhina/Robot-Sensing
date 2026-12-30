#!/usr/bin/env python3
"""Reads $GNGGA sentences from an RTK GNSS receiver and publishes them on /gps."""

import rospy
import serial
import utm

from gnss_driver.msg import gps_msg


def to_degrees(value, hemisphere):
    """NMEA writes ddmm.mmmm or dddmm.mmmm: whole degrees, then minutes."""
    value = float(value)
    degrees = value // 100 + (value % 100) / 60
    return -degrees if hemisphere in ('S', 'W') else degrees


def parse_gga(line):
    """Values of a $GNGGA sentence, or None for other sentences and for those without a position."""
    fields = line.strip().split(',')
    if fields[0] != '$GNGGA' or len(fields) < 10 or '' in fields[1:10]:
        return None
    clock = fields[1]  # hhmmss.ss
    latitude = to_degrees(fields[2], fields[3])
    longitude = to_degrees(fields[4], fields[5])
    easting, northing, zone, letter = utm.from_latlon(latitude, longitude)
    return {
        'secs': int(clock[:2]) * 3600 + int(clock[2:4]) * 60 + int(clock[4:6]),
        'nsecs': int(round(float('0' + clock[6:]) * 1e9)),
        'UTC': clock,
        'Latitude': latitude,
        'Longitude': longitude,
        'fix_quality': int(fields[6]),
        'HDOP': float(fields[8]),
        'Altitude': float(fields[9]),
        'UTM_easting': easting,
        'UTM_northing': northing,
        'Zone': zone,
        'Letter': letter,
    }


def to_message(values):
    message = gps_msg()
    message.Header.frame_id = 'GPS1_Frame'
    message.Header.stamp.secs = values['secs']
    message.Header.stamp.nsecs = values['nsecs']
    for name in ('UTC', 'Latitude', 'Longitude', 'fix_quality', 'HDOP', 'Altitude',
                 'UTM_easting', 'UTM_northing', 'Zone', 'Letter'):
        setattr(message, name, values[name])
    return message


def main():
    rospy.init_node('gnss_driver')
    receiver = serial.Serial(port=rospy.get_param('~port_number'), baudrate=4800, timeout=5)
    publisher = rospy.Publisher('gps', gps_msg, queue_size=10)
    while not rospy.is_shutdown():
        line = receiver.readline().decode('utf-8', errors='replace')
        try:
            values = parse_gga(line)
        except ValueError:
            rospy.logwarn('Damaged sentence: %s', line.strip())
            continue
        if values:
            rospy.loginfo(values)
            publisher.publish(to_message(values))


if __name__ == '__main__':
    try:
        main()
    except rospy.ROSInterruptException:
        pass
