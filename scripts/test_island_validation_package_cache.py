"""A fresh island validation project resolves only its locked registry packages."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_opening_island_entry_validation as staging
from validation_workspace import validation_root


class PackageCacheTests(unittest.TestCase):
    def test_exact_locked_registry_version_and_project_cache_priority(self):
        with tempfile.TemporaryDirectory(prefix='map10-package-', dir=validation_root()) as temp:
            root = Path(temp)
            project = root / 'project'
            (project / 'Packages').mkdir(parents=True)
            (project / 'Packages/packages-lock.json').write_text(json.dumps({'dependencies': {
                'com.example.registry': {'source': 'registry', 'version': '1.2.3'},
                'com.example.embedded': {'source': 'embedded', 'version': 'file:com.example.embedded'},
            }}))
            cache = root / 'unity/Library/PackageCache'
            exact = cache / 'com.example.registry@1.2.3'
            exact.mkdir(parents=True)
            (cache / 'com.example.registry@9.9.9').mkdir()
            with patch.object(staging, 'ROOT', root):
                self.assertEqual(list(staging.resolved_package_caches(project)), [exact])
                local = project / 'Library/PackageCache/com.example.registry@1.2.3'
                local.mkdir(parents=True)
                self.assertEqual(list(staging.resolved_package_caches(project)), [local])
                local.rmdir()
                exact.rmdir()
                self.assertEqual(list(staging.resolved_package_caches(project)), [])


if __name__ == '__main__':
    unittest.main()
