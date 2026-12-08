"""Stage the existing profession status view from the pinned current source."""
import argparse
import hashlib
import json
from pathlib import Path

import stage_current_first_promotion_status_views as status_views
from official_apk import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    work = parser.parse_args().work.resolve()
    status_views.HISTORY = 'assets/reference/battle-animation/profession-status-assets-source-manifest.json'
    status_views.stage(work, {24378})
    generated = work / 'current-first-promotion-status-view-plan.json'
    plan = json.loads(generated.read_bytes())
    assert [row['id'] for row in plan['outputs']] == [24378] and not plan['pending']
    tool = Path(__file__).resolve()
    plan['inputs'][tool.relative_to(ROOT).as_posix()] = hashlib.sha256(tool.read_bytes()).hexdigest()
    plan['operation'] = ('Stage the installed profession status prefab from the pinned current native '
        'hierarchy, preserving its existing resource path, identifiers and dependency aliases. Its added '
        'managed status view requires actual battle, rendering and save-recovery validation before installation.')
    (work / 'current-profession-status-view-plan.json').write_bytes(status_views.encode(plan))
    generated.unlink()


if __name__ == '__main__':
    main()
