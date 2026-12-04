"""Port the current original client NPC removal handler without rewriting async flow."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_story_playable_requests import method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/StoryNpcRequests'
RECEIPT = ROOT / 'assets/reference/official-map/current-story-npc-removal-source-manifest.json'


def build():
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source/StoryEntityPlayRemovePlayableHandler.cs'
    text = original.read_text('utf-8-sig')
    consumed = source.verify_code_files([original])
    # Preserve the decompiler's complete original async state machines, including
    # parallel removal, the ten-second timeout, and stop/unload/remove ordering.
    text = re.sub(r'^using (?:Framework(?:\.[\w.]+)?|GameFramework);\n', '', text, flags=re.M)
    text = text.replace('\t[Inject]\n', '')
    text = text.replace('private IStoryHandleProxy StoryHandleProxy', 'public IStoryHandleProxy StoryHandleProxy')
    text = text.replace('private IMapRootManagerProxy MapRootManagerProxy', 'public IStoryNpcMapRoot MapRootManagerProxy')
    text = text.replace('private Awaiter ', 'private UniTask.Awaiter ').replace('Awaiter val', 'UniTask.Awaiter val')
    text = text.replace('AwaitUnsafeOnCompleted<Awaiter,', 'AwaitUnsafeOnCompleted<UniTask.Awaiter,')
    body = method(text, 'private void RemoveEntity(MyEntity entity)')
    diagnostic = body.index('\n\t\t\tGLoggerDebugInterpolatedStringHandler')
    clean_body = body[:diagnostic] + '\n\t\t}\n\t}'
    text = text.replace(body, clean_body)
    text = text.replace('public class StoryEntityPlayRemovePlayableHandler',
        'namespace Zjcs.Official.StoryNpcRequests\n{\npublic class StoryEntityPlayRemovePlayableHandler')
    text = ('// Original current client handler; see current-story-npc-removal source receipt.\n'
        'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityLifecycle;\n'
        'using Zjcs.Official.StoryPlayables;\nusing Zjcs.Official.StoryPlayableRequests;\n' + text + '\n}\n')
    if any(token in text for token in ('GLogger', '[Inject]', 'IMapRootManagerProxy', 'AwaitUnsafeOnCompleted<Awaiter,')):
        raise ValueError('Unbound original NPC removal dependency')
    contract = '''using Zjcs.Official.EntityContainers;
namespace Zjcs.Official.StoryNpcRequests
{
    public interface IStoryNpcMapRoot { MyContainer MyContainer { get; } }
}
'''
    definition = dict(name='Zjcs.Official.StoryNpcRequests', autoReferenced=False, references=[
        'Zjcs.Official.EntityContainers', 'Zjcs.Official.EntityLifecycle',
        'Zjcs.Official.EntityViews', 'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.StoryPlayableRequests', 'UniTask'])
    files = {'StoryEntityPlayRemovePlayableHandler.cs': text.encode(),
        'IStoryNpcMapRoot.cs': contract.encode(),
        'Zjcs.Official.StoryNpcRequests.asmdef': (json.dumps(definition, indent=2) + '\n').encode()}
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    outputs = {}
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    DEST.mkdir(exist_ok=True)
    for name, raw in files.items():
        path = DEST / name
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve modified NPC request source: ' + str(path))
        path.write_bytes(raw)
        metadata = Path(str(path) + '.meta')
        if not metadata.exists():
            importer = 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
            metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:story-npc-requests:' + name).encode()).hexdigest()
                + '\n' + importer + ':\n  externalObjects: {}\n', 'utf8', newline='\n')
        for item in (path, metadata): outputs[item.relative_to(ROOT).as_posix()] = sha(item.read_bytes())
    folder_meta = Path(str(DEST) + '.meta')
    if not folder_meta.exists():
        folder_meta.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:story-npc-requests:folder').hexdigest()
            + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    outputs[folder_meta.relative_to(ROOT).as_posix()] = sha(folder_meta.read_bytes())
    consumed[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    proof = dict(manifest=source.version, inputs=consumed, outputs=outputs,
        adaptations=['Explicit map container and original playable service injection',
            'Existing original MyEntity/container/playable ports and unambiguous UniTask awaiter names',
            'Remove only the diagnostic block after entity removal'],
        scope='Original skip, parallel playback wait, timeout and source-container removal body. '
            'Formal island NPC/container/view and full graph integration remain required.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Ported current original NPC removal handler', flush=True)


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    build()
