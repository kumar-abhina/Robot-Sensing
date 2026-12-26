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
| Distance driven | 3,764 m | 3,267 m |
| Gap between the two paths | 134 m median, 316 m at most, 154 m at the end | |

The shape of the drive is there, but the scale is off. The IMU overestimates the speed on some stretches, because small errors in the acceleration add up when it is integrated. The filter's cutoff (0.0005 Hz) was chosen by comparing with GPS on this same drive.

The notebook was corrected in December 2026: the compass had the opposite sign to the gyro, heading and speed were 25 seconds apart, the path formula was wrong, and the GPS distance was counted at half its length. The [2023 report](gps-imu-dead-reckoning/analysis/_Lab-4%20Report.pdf) still shows the old results.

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

**Drivers**, with ROS Noetic: copy `gps-driver/gps_driver`, `imu-driver-noise-analysis/imu_driver` and `gps-imu-dead-reckoning/lab4_driver` into the `src` folder of a catkin workspace and run `catkin_make`. `lab4_driver` starts the other two.

## Known gaps

- `rtk-gnss-driver`: the driver writes a field `FIX` that its message does not have, and swaps easting and northing, so it needs a fix before use. The recordings are not affected. The recording `stat_occ.bag` is missing; its table is there. Two notebook cells stop with an error.
- `imu-driver-noise-analysis`: the long recording `LocationC.bag` is missing, so only `quiz_analysis.py` can run.
- `gps-imu-dead-reckoning`: the last notebook cell, the IMU offset, is unfinished.
- `panorama-stitching`: the scripts need MATLAB's Computer Vision Toolbox and the course's `harris.m`, which is not included.

## Credits

- The driving data and the drivers used for the dead reckoning lab came from Yash Mewada, as its [report](gps-imu-dead-reckoning/analysis/_Lab-4%20Report.pdf) says.
- `gps_driver` names "abinav_95" as its maintainer.
- The panorama scripts are based on MathWorks' example *Feature Based Panoramic Image Stitching*.
