import tempfile
import unittest
from pathlib import Path

from vice.system_intelligence import _volume_key


class StorageVolumeIdentityTests(unittest.TestCase):
    def test_paths_on_same_filesystem_share_volume_key(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            nested = root / "nested"
            nested.mkdir()
            self.assertEqual(_volume_key(root), _volume_key(nested))


if __name__ == "__main__":
    unittest.main()
