# Robot Sensing and Navigation

Lab work by Abhinav Kumar for EECE 5554, Robotics Sensing and Navigation (Northeastern University, spring 2023): ROS drivers for GPS and IMU sensors, and the analysis of the data they record.

| Folder | Was | What it does |
|---|---|---|
| [ros-basics](ros-basics) | LAB0 | A first ROS publisher and subscriber |
| [gps-driver](gps-driver) | LAB1 | A GPS driver, and how far its readings spread when standing and walking |
| [rtk-gnss-driver](rtk-gnss-driver) | LAB2 | The same with RTK corrections from a base station |
| [imu-driver-noise-analysis](imu-driver-noise-analysis) | LAB3 | A VectorNav IMU driver, and its noise (Allan deviation) |
| [gps-imu-dead-reckoning](gps-imu-dead-reckoning) | LAB4 | GPS and IMU fusion: the path of a car |
| [panorama-stitching](panorama-stitching) | LAB5 | Camera calibration and photo panoramas in MATLAB |

## GPS and IMU dead reckoning

A car drives through Boston with a GPS and an IMU. The [notebook](gps-imu-dead-reckoning/analysis/LAB_4.ipynb) calibrates the compass, combines it with the gyro to get the heading, and integrates the acceleration to get the speed and the path.

Metal and magnets in the car shift and stretch the compass readings (blue). An ellipse fit moves them back to a circle around zero (red):

![Compass readings before and after calibration](docs/compass-calibration.png)

The gyro is smooth but slowly drifts, and the compass is noisy but does not drift. A complementary filter takes the fast changes from the gyro and the slow ones from the compass:

![Heading from the compass and from the gyro](docs/heading.png)

The path from the IMU (blue) next to the GPS path (orange). The start direction comes from GPS, over the first 40 seconds of driving:

![IMU path and GPS path](docs/dead-reckoning.png)

| | IMU | GPS |
|---|---|---|
| Distance driven | 3,342 m | 3,267 m |
| Gap between the two paths | 152 m median, 253 m at most, 108 m at the end | |

The same drive on the street map, with GPS in orange and the IMU in blue:

![Animation of the drive on a street map](docs/drive.gif)

The total distance is close, but single stretches are too long or too short, because small errors in the acceleration add up when it is integrated. The filter's cutoff (0.0005 Hz) was chosen by comparing with GPS on this same drive.

The notebook was corrected in December 2026: the compass had the opposite sign to the gyro, heading and speed were 25 seconds apart, the path formula was wrong, and the GPS distance was counted at half its length. The correction for the car's pitch now removes gravity: while the car stands still, 0.01 m/s² of false acceleration is left, before it was 0.60 m/s². The [2023 report](gps-imu-dead-reckoning/analysis/_Lab-4%20Report.pdf) still shows the old results.

## GPS walks

Two walks with the GPS receiver, in the open and near buildings:

![Animation of two GPS walks on a street map](docs/gps-walk.gif)

## IMU

The IMU turned by hand, with the box drawn from the orientation it reports:

![Animation of the IMU's orientation, rotation rate and acceleration](docs/imu-motion.gif)

## RTK GNSS

Two walks around a rectangle, in the open (left) and next to a building (right):

![RTK tracks of two walks](docs/rtk-walks.png)

## Panoramas

![Panorama of a mural](panorama-stitching/Output/Mural_15%20Paneroma.png)

## Run it

**Analysis**, with Python 3.10:

```
pip install -r requirements.txt
cd gps-imu-dead-reckoning/analysis
jupyter notebook LAB_4.ipynb
```

**Drivers**, with ROS Noetic: copy `gps-driver/gps_driver`, `rtk-gnss-driver/gnss_driver`, `imu-driver-noise-analysis/imu_driver` and `gps-imu-dead-reckoning/lab4_driver` into the `src` folder of a catkin workspace, run `pip install pyserial utm` and then `catkin_make`. `lab4_driver` starts the GPS and the IMU driver:

```
roslaunch lab4_driver driver.launch gps_port:=/dev/ttyUSB0 imu_port:=/dev/ttyUSB1
```

**Animations**: `python animations/make_animations.py`. The street map is © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.

**Map**: download [docs/map.html](docs/map.html) and open it in a browser to see the drive and the walks on a street or satellite map. For your own table with latitude and longitude columns: `python animations/draw_path.py map.html "My path=gps.csv"`.

**Tests** of the drivers and the noise analysis, without ROS or a sensor:

```
python -m unittest discover tests
```

## Known gaps

- The drivers were corrected in December 2026 and tested with example sentences only, not yet in ROS with the sensors.
- `rtk-gnss-driver`: the recording `stat_occ.bag` is missing; its table is there.
- `imu-driver-noise-analysis`: the five hour recording `LocationC.bag` is missing. Without it, the two Allan deviation scripts use the short recording `Abhinav`, which is only long enough for the random walk.
- `gps-imu-dead-reckoning`: the last notebook cell, the IMU offset, is unfinished.
- `panorama-stitching`: the scripts need MATLAB's Computer Vision Toolbox and the course's `harris.m`, which is not included.

## Credits

- The driving data and the drivers used for the dead reckoning lab came from Yash Mewada, as its [report](gps-imu-dead-reckoning/analysis/_Lab-4%20Report.pdf) says.
- `gps_driver` names "abinav_95" as its maintainer.
- The panorama scripts are based on MathWorks' example *Feature Based Panoramic Image Stitching*.
