"""Pin the original region-entry predicate and the shared island bindings."""
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource


def main():
    source = OfficialSource()
    inputs = [source.prepared_path / 'official-code' / name for name in (
        'client-source/EnterMapRegionConditionNode.cs',
        'client-source/MapPositionJudgeBaseNode.cs',
        'common-source/Common/MapRegionStatus.cs')]
    source.verify_code_files(inputs)

    def record(path):
        return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    runtime = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline'
    bindings = [runtime / name for name in (
        'OfficialMainlineMapRuntime.StoryRegionEntry.cs',
        'OfficialMainlineMapRuntime.StoryRegionEntry.cs.meta')]
    output = ROOT / 'assets/reference/official-map/story-region-entry-source-manifest.json'
    output.write_bytes((json.dumps(dict(manifest=source.version,
        inputs=[record(path) for path in inputs], outputs=[record(path) for path in bindings],
        tools=[record(Path(__file__).resolve())],
        adaptation='Shared map registration initializes the prior position and resets movement. '
            'Navigation updates retain the previous grid before movement or transfer. '
            'The auto-start query retains map identity, absent-position, wildcard, movement, target-region '
            'and actual region-status checks in original order. Full story playback remains separately verified.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8'))


if __name__ == '__main__':
    main()
