"""Phase 1 leakage and consistency tests."""

import sys
import unittest
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR / "src"))

from verify_phase1_data import verify


class PhaseOneDataTests(unittest.TestCase):
    def test_canonical_data_and_group_split(self) -> None:
        result = verify()
        self.assertEqual(result["processed_rows"], 17645)
        self.assertEqual(result["normalized_text_cross_partition_overlap"], 0)
        self.assertEqual(result["conflicting_label_groups"], 0)
        self.assertAlmostEqual(result["split_fractions"]["train"], 0.70, delta=0.02)
        self.assertAlmostEqual(result["split_fractions"]["validation"], 0.15, delta=0.02)
        self.assertAlmostEqual(result["split_fractions"]["test"], 0.15, delta=0.02)


if __name__ == "__main__":
    unittest.main()
