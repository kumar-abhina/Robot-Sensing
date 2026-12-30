"""Checks which positions the map script draws."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'animations'))
import draw_path  # noqa: E402


class DrawPath(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'gps.csv'
            file.write_text(text)
            return draw_path.read_path(file)

    def test_skips_bad_and_repeated_positions(self):
        rows = '42.1,-71.1\n42.1,-71.1\n0,0\n,\n95,-71\n42.2,-71.2\n'
        self.assertEqual(self.read('Latitude,Longitude\n' + rows), [[42.1, -71.1], [42.2, -71.2]])

    def test_missing_columns(self):
        with self.assertRaises(ValueError):
            self.read('x,y\n1,2\n')


if __name__ == '__main__':
    unittest.main()
