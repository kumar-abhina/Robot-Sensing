"""Checks the Allan deviation on noise whose answer is known."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'imu-driver-noise-analysis/analysis'))
import allan  # noqa: E402


class Allan(unittest.TestCase):
    def test_white_noise(self):
        # white noise of standard deviation s at rate r has a random walk of s / sqrt(r)
        data = np.random.default_rng(0).normal(5, 0.02, 400000)
        value, _ = allan.noise_value(*allan.allan_deviation(data), slope=-0.5, at=1)
        self.assertAlmostEqual(value / (0.02 / 40 ** 0.5), 1, delta=0.05)

    def test_steady_drift(self):
        # a drift of d per second gives d * tau / sqrt(2)
        tau, deviation = allan.allan_deviation(0.3 * np.arange(20000) / 40)
        np.testing.assert_allclose(deviation, 0.3 * tau / 2 ** 0.5, rtol=1e-6)

    def test_reads_raw_sentences_and_drops_damaged_ones(self):
        good = '$VNYMR,1,2,3,4,5,6,+07.0,+08.0,-09.0,+0.1,+0.2,-0.3*5C'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'raw.csv'
            path.write_text('Time,data\n' + ''.join(f'0,"{s}"\n' for s in (
                '$VNWRG,75', good, good.replace('-0.3', '-0.0-0.3'))))
            self.assertEqual(allan.load(path, 'gyro').tolist(), [[0.1, 0.2, -0.3]])
            # only the gyro value is damaged, so both accelerations are good
            self.assertEqual(allan.load(path, 'accel').tolist(), [[7, 8, -9]] * 2)


if __name__ == '__main__':
    unittest.main()
