"""The previous failing network must make the actual model check fail."""
from contextlib import contextmanager
import fcntl
import subprocess
import unittest

from design.spec.cells._builder import ROOT
from design.spec.cells.sweep_precision_vendor import CACHE, model, verdict


@contextmanager
def exclusive_model_run():
    # DS-399 (4). Old: no lock; this module is discovered under design/spec and design/spec/cells, and two concurrent
    # runs collided on the fixed ROOT/.spiceinit and deck paths (empty stdout, rc 1). New: one run at a time per
    # worktree. Reason: remove the nondeterminism without changing the model, the deck or the asserted result.
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(CACHE / "test-sweep-precision-vendor.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


class PrecisionVendorSweepGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with exclusive_model_run():
            model()

    def test_original_network_returns_nonzero_for_supported_failure(self):
        with exclusive_model_run():
            result = subprocess.run(
                ["python3", "-m", "design.spec.cells.sweep_precision_vendor", "--fixture-original", "--offline"],
                cwd=ROOT, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("0/1 pass; 1 fail", result.stdout, result.stderr)

    def test_unrounded_thresholds_are_strict(self):
        case = {"overshoot_percent": 10.00001, "positive_error_mV": 0,
                "negative_error_mV": 0, "positive_late_ripple_mV": 0,
                "negative_late_ripple_mV": 0}
        self.assertEqual(verdict(case), ["overshoot > 10%"])


if __name__ == "__main__":
    unittest.main()
