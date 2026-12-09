"""Bind the shared story tab and bottom-bar queries to the selected client code."""
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource


def build():
    source = OfficialSource()
    paths = [source.prepared_path / 'official-code/client-source' / name for name in (
        'IsUITabItemStateNode.cs', 'TabItemActiveConditionNode.cs',
        'PublicBottomBarActiveConditionNode.cs')]
    verified = source.verify_code_files(paths)
    bindings = []
    folder = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/'
    for name, begin, end in (
        ('OfficialMainlineMapRuntime.StoryUI.cs', '        private bool IsStoryTabInState(', '        private StoryUiModule StoryUi'),
        ('OfficialMainlineMapRuntime.StoryValues.cs', '                case "PublicBottomBarActiveConditionNode":', '                case "FunctionLimitConditionNode":'),
        ('OfficialMainlineMapRuntime.StoryValues.cs', '                case "TabItemActiveConditionNode":', '                case "WaitWindowOpenConditionNode":'),
    ):
        text = (ROOT / folder / name).read_text(encoding='utf8')
        start = text.index(begin)
        body = text[start:text.index(end, start)].rstrip() + '\n'
        bindings.append(dict(path=folder + name, begin=begin.strip(), end=end.strip(),
                             sha256=hashlib.sha256(body.encode()).hexdigest()))
    output = ROOT / 'assets/reference/official-map/story-ui-queries-source-manifest.json'
    output.write_text(json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[dict(path=p.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
        bindings=bindings,
        scope='Shared condition value queries only: use the original story registration manager and native TabItem.isOn; missing tabs return false for either desired state. The condition resolves its connected key and state inputs; the query node uses its serialized fields. PublicBottomBarActive reads the native singleton and IsShow. Condition event subscriptions, scene dispatch and complete island Home guide playback remain separate migrations.'), ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    build()
