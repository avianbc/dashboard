import json
from pathlib import Path
import tempfile
import unittest

from extract_data import get_polar_sessions


class PolarCards(unittest.TestCase):
    def test_each_metric_counts_only_its_measured_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = [(100, 'PT10M', 0), (160, 'PT20M', None), (None, 'PT10M', 50), (190, 'PT0S', None)]
            for i, (hr, duration, kcal) in enumerate(rows):
                path = Path(folder, f'training-session-{i}.json')
                path.write_text(json.dumps(dict(startTime=f'2026-01-0{i+1}T12:00',
                                                averageHeartRate=hr, duration=duration, kiloCalories=kcal)))
            _, s, _, _ = get_polar_sessions(folder)
            self.assertEqual((s['calorieSessions'], s['totalCalories'], s['avgCaloriesPerSession']), (2, 50, 25))
            self.assertEqual((s['hrSessions'], s['overallAvgHr']), (2, 140))

    def test_empty_dataset_has_no_measurements(self):
        with tempfile.TemporaryDirectory() as folder:
            _, s, _, _ = get_polar_sessions(folder)
            self.assertEqual((s['calorieSessions'], s['hrSessions']), (0, 0))


if __name__ == '__main__':
    unittest.main()
