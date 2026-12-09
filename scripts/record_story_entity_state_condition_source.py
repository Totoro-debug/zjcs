"""Record the fixed-source entity-state condition and its map adapter."""
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource


def main():
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source/WaitMapEntityInStateConditionNode.cs'
    source.verify_code_files([original])

    def record(path):
        return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    runtime = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryEntityState.cs'
    proof = dict(manifest=source.version, inputs=[record(original)],
        outputs=[record(runtime), record(Path(str(runtime) + '.meta'))],
        tools=[record(Path(__file__).resolve())],
        adaptation='GetTargetLoEntityInfo retains invalid-tag and legacy-ID map-zero behavior. '
            'The shared map predicate checks tag map identity and entity presence before comparing the current '
            'stage state, using the existing offline stage-state persistence adapter. '
            'Story scheduling and event delivery remain owned by the shared graph runtime.')
    (ROOT / 'assets/reference/official-map/story-entity-state-condition-source-manifest.json').write_bytes(
        (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf8'))


if __name__ == '__main__':
    main()
