"""Stage the existing battle scene bindings from the pinned current source."""
from official_source import current_version
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

from official_apk import ROOT


GENERATOR = ROOT / 'scripts/prepare_battle_scene_bindings.py'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    folder = work / 'current-battle-scene-bindings'
    assert not folder.exists()
    folder.mkdir()
    source = GENERATOR.read_text(encoding='utf8')
    before = ' apk=Apk();schemas=ScriptSchemas();inputs=[]'
    after = " apk=Apk.current();schemas=ScriptSchemas(code_root=apk.source.prepared_path/'official-code');inputs=[]"
    assert source.count(before) == 1
    source = source.replace(before, after)
    if not shutil.which('dotnet'):
        runtime = Path('D:/Tool/Unity/Editor/Data/NetCoreRuntime')
        assert (runtime / 'dotnet.exe').is_file()
        os.environ['PATH'] = str(runtime) + os.pathsep + os.environ.get('PATH', '')
    namespace = {'__file__': str(GENERATOR), '__name__': 'current_battle_scene_stage'}
    exec(compile(source, str(GENERATOR), 'exec'), namespace)
    namespace['OUTPUT'] = folder / 'battle-scene-bindings.json'
    namespace['RECEIPT'] = folder / 'layout-source-manifest.json'
    namespace['build']()
    proof_path = namespace['RECEIPT']
    proof = json.loads(proof_path.read_bytes())
    assert proof['manifest'] == current_version()
    proof['stage_tool_sha256'] = sha(Path(__file__))
    proof['generator_sha256'] = sha(GENERATOR)
    proof_path.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    stage(parser.parse_args().workspace)
