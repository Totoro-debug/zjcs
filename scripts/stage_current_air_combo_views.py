"""Stage only the two already-installed airborne status views from the pinned source."""
import argparse
import hashlib
import json
from pathlib import Path

import stage_current_first_promotion_status_views as status_views
from official_apk import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    status_views.HISTORY = 'assets/reference/battle-animation/air-combo-assets-source-manifest.json'
    work = args.work.resolve()
    status_views.stage(work, {24269, 24270})
    generated = work / 'current-first-promotion-status-view-plan.json'
    plan = json.loads(generated.read_bytes())
    assert {row['id'] for row in plan['outputs']} == {24269, 24270} and not plan['pending']
    tool = Path(__file__).resolve()
    plan['inputs'][tool.relative_to(ROOT).as_posix()] = hashlib.sha256(tool.read_bytes()).hexdigest()
    plan['operation'] = ('Stage the two installed airborne status prefabs from the pinned current native '
        'hierarchies, preserving existing resource paths, identifiers and dependency aliases. Their added '
        'managed status views require actual battle, rendering and save-recovery validation before installation.')
    (work / 'current-air-combo-view-plan.json').write_bytes(status_views.encode(plan))
    generated.unlink()


if __name__ == '__main__':
    main()
