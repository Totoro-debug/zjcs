"""Keep historical templates and partial component work out of full-asset coverage."""
import json
from pathlib import Path
import unittest

from inventory_resource_source_versions import records


class ParticleSourceCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads((Path(__file__).resolve().parents[1] /
            'assets/reference/official-map/current-map13-ui-particles-source-manifest.json').read_bytes())
        cls.paths = {r[0] for r in records(cls.receipt)}

    def test_retired_template_does_not_certify_a_current_asset(self):
        template = self.receipt['historical_mesh_template']['path']
        self.assertNotIn(template, self.paths)
        self.assertIn('unity/Assets/Official/World/Map/13/UIParticles/bindings.json', self.paths)

    def test_particle_components_do_not_certify_the_entire_ui(self):
        panels = {r['installed_path'] for r in self.receipt['component_installations']}
        self.assertTrue(panels)
        self.assertFalse(panels & self.paths)


if __name__ == '__main__':
    unittest.main()
