"""Record consumed original window-wait rules and their explicit window-manager ports."""
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource


def record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    paths = [code / name for name in (
        'client-source/StoryUtils.cs', 'client-source/WaitAllNoTipWindowClosedNode.cs',
        'client-source/AllNoTipWinClosedConditionNode.cs', 'client-source/ConditionNode.cs',
        'client-source/ClientRunNode.cs', 'framework-firstpass-source/WindowManager.cs',
        'framework-firstpass-source/Framework.UI/WindowContainer.cs', 'framework-firstpass-source/WindowType.cs')]
    verified = source.verify_code_files(paths)
    output = ROOT / 'assets/reference/official-map/story-window-waits-source-manifest.json'
    runtime = ROOT / 'unity/Assets/Game/Runtime/Offline/StoryUI'
    output.write_bytes((json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[record(path) for path in paths],
        outputs=[record(runtime / name) for name in ('StoryWindowWait.cs', 'StoryWindowWait.cs.meta', 'Zjcs.Offline.StoryUI.asmdef')],
        tools=[record(Path(__file__).resolve())],
        operation='Translate the consumed StoryUtils predicate, full WaitAllNoTipWindowClosedNode async control flow and complete AllNoTipWinClosedConditionNode event lifecycle. Preserve original UniTask.Yield timing, immediate no-reset branch, change-only mask writes, cancellation finally, synchronous condition notifications and explicit OnEnd removal. WindowType.Panel=1, Dialog=2, Tip=3. The host must supply real WindowManager operation state and WindowContainer membership; migration of this adapter does not complete that host integration.'), ensure_ascii=False, indent=2) + '\n').encode('utf8'))


if __name__ == '__main__':
    build()
