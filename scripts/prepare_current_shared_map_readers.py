"""Compile the existing local map-reader bridge against current original IL."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from prepare_mainline_shared_map_configuration import static_map_messages
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_dungeon_source_assemblies import managed_format


SOURCE = 'unity/Assets/Game/Runtime/Official/World/SelectedMapConfiguration/SelectedMapConfiguration.cs'
PAYLOAD = 'unity/Assets/Official/World/Shared/SharedMapConfiguration/Resources/MainlineSharedWorld/MapConfiguration/selected-readers.bytes'


def prepare(work):
    assert work.is_dir() and work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    original_paths = [code / 'common-source' / (name + '.cs') for name in
        ('MsgMapEntityAdd', 'MsgMapEntityRemove', 'MsgMapRegionStatusUpdate')]
    original_paths += [code / 'common-source/Common' / (name + '.cs') for name in
        ('MapWorldInfo', 'EntityExtendParameterInfo', 'TbMapWorldInfo', 'TbEntityExtendParameterInfo',
         'MapWorldInfoParser', 'EntityExtendParameterInfoParser')]
    inputs = source.verify_code_files(original_paths)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    for path in (SOURCE, PAYLOAD, SOURCE + '.meta', PAYLOAD + '.meta'):
        assert path not in dirty, ('Concurrent map-reader edit', path)
    # The current original constructors already consume the fields that the old
    # bridge appended to its historical Console base. Keep the installed bridge
    # type names and delegate the complete records to their current originals.
    text = '''#if ZJCS_SELECTED_MAP_CONFIGURATION
using System.Collections.Generic;
using Common;
using Luban;
namespace Zjcs.Mainline.SelectedConfiguration {
public sealed class SelectedMapWorldInfo : MapWorldInfo {
 public SelectedMapWorldInfo(ByteBuf buf) : base(buf) { }
 public SelectedMapWorldInfo(ByteBuf buf, Dictionary<int,List<int>>[] rewards, HashSet<int>[] treasures) : base(buf,rewards,treasures) { }
}
public sealed class SelectedEntityExtendParameterInfo : EntityExtendParameterInfo {
 public SelectedEntityExtendParameterInfo(ByteBuf buf) : base(buf) { }
}
public sealed class SelectedMapWorldInfoParser : MapWorldInfoParser { }
public sealed class SelectedEntityExtendParameterInfoParser : EntityExtendParameterInfoParser { }
public class SelectedTbMapWorldInfo : TbMapWorldInfo {
 public SelectedTbMapWorldInfo(ByteBuf buf) : base(buf) { }
}
public class SelectedTbEntityExtendParameterInfo : TbEntityExtendParameterInfo {
 public SelectedTbEntityExtendParameterInfo(ByteBuf buf) : base(buf) { }
}
'''
    text += static_map_messages(code) + '\n}\n#endif\n'
    target_source = work / 'staged' / SOURCE
    target_source.parent.mkdir(parents=True, exist_ok=True)
    old_source = (ROOT / SOURCE).read_bytes()
    payload = text.encode()
    if b'\r\n' in old_source:
        payload = payload.replace(b'\n', b'\r\n')
    target_source.write_bytes(payload)
    unity = Path('D:/Tool/Unity/Editor/Data')
    references = [unity / 'MonoBleedingEdge/lib/mono/4.8-api' / name for name in
        ('mscorlib.dll', 'System.dll', 'System.Core.dll', 'Facades/netstandard.dll')]
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    references += [managed / 'Console.dll', managed / 'Luban.dll', ROOT / 'unity/Library/ScriptAssemblies/Config.dll']
    code_manifest = json.loads((source.prepared_path / 'code-manifest.json').read_bytes())
    for path in references:
        raw = path.read_bytes()
        if path.parent == managed:
            assert sha(raw) == code_manifest['assemblies'][path.name]['decoded_sha256']
        key = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
        inputs[key] = sha(raw)
    compiled = work / 'Zjcs.Mainline.SelectedConfiguration.dll'
    response = work / 'compile-readers.rsp'
    response.write_text('\n'.join(['-nostdlib', '-target:library', '-langversion:latest', '-deterministic', '-optimize',
        '-define:ZJCS_SELECTED_MAP_CONFIGURATION', '-out:"' + str(compiled) + '"',
        *('-r:"' + str(path) + '"' for path in references), '"' + str(target_source) + '"']), encoding='utf8')
    dotnet, compiler = unity / 'NetCoreRuntime/dotnet.exe', unity / 'DotNetSdkRoslyn/csc.dll'
    result = subprocess.run([str(dotnet), str(compiler), '-noconfig', '@' + str(response)],
        capture_output=True, check=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    (work / 'compile-readers.stdout.log').write_bytes(result.stdout)
    (work / 'compile-readers.stderr.log').write_bytes(result.stderr)
    assert result.returncode == 0, ('Review current reader ABI compilation', result.stdout.decode('utf8', 'replace'))
    compiled_raw = compiled.read_bytes()
    old_payload = (ROOT / PAYLOAD).read_bytes()
    assert managed_format(old_payload) == managed_format(compiled_raw)
    target = work / 'staged' / PAYLOAD
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(compiled_raw)
    outputs = []
    for path, before, after in ((SOURCE, old_source, payload), (PAYLOAD, old_payload, compiled_raw)):
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after),
            meta_sha256=sha((ROOT / (path + '.meta')).read_bytes())))
    inputs['scripts/prepare_current_shared_map_readers.py'] = sha(Path(__file__).read_bytes())
    inputs['scripts/prepare_mainline_shared_map_configuration.py'] = sha((ROOT / 'scripts/prepare_mainline_shared_map_configuration.py').read_bytes())
    for path, digest in inputs.items():
        candidate = Path(path) if Path(path).is_absolute() else ROOT / path
        assert sha(candidate.read_bytes()) == digest, path
    (work / 'shared-readers-plan.json').write_bytes(encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, compiler=dict(path=compiler.as_posix(), sha256=sha(compiler.read_bytes())),
        operation='Preparation only. Preserve the installed bridge type names and original current static entity/status handlers, reusing the established network-entry/logging-only adaptation. Current complete native table parsers/constructors replace historical appended-field reads. No runtime installation or changed-format validation claim.')))
    print('Compiled current map reader bridge; staged source and existing assembly payload', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
