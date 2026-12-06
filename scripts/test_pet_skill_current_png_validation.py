"""Run the real pet-skill file validator against old, replaced and corrupted files."""
import json
from pathlib import Path
import re
import subprocess
import sys

from test_profession_achievements import managed
from validation_workspace import temporary_validation_directory

ROOT = Path(__file__).resolve().parents[1]


def method(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 1
    for index in range(opening + 1, len(source)):
        if source[index] == '{': depth += 1
        if source[index] == '}': depth -= 1
        if depth == 0: return source[start:index + 1]
    raise ValueError('Unclosed validator method: ' + signature)


def main():
    source = (ROOT/'unity/Assets/Game/Editor/Skills/OfficialSkillAssetTools.cs').read_text(encoding='utf8')
    fixture = (ROOT/'scripts/fixtures/pet_skill_current_png_validation.cs').read_text(encoding='utf8')
    fixture = fixture.replace('/* ACTUAL_VALIDATE_SOURCE_FILES */', method(source, 'private static void ValidateSourceFiles('))
    fixture = fixture.replace('/* ACTUAL_HASH */', method(source, 'private static string Hash('))
    editor = Path('D:/Tool/Unity/Editor/Data')
    dotnet = editor/'NetCoreRuntime/dotnet.exe'
    runtimes = subprocess.check_output([str(dotnet), '--list-runtimes'], text=True)
    versions = re.findall(r'^Microsoft.NETCore.App (\S+) \[(.*?)\]$', runtimes, re.M)
    version, parent = max(versions, key=lambda pair: tuple(map(int, pair[0].split('.'))))
    runtime = Path(parent)/version
    with temporary_validation_directory('pet-skill-png-check-') as temporary:
        work = Path(temporary)
        harness = work/'PetSkillCurrentPngValidation.cs'; harness.write_text(fixture, encoding='utf8')
        output = work/'PetSkillCurrentPngValidation.dll'
        args = [str(dotnet), str(editor/'DotNetSdkRoslyn/csc.dll'), '/nologo', '/noconfig', '/nostdlib+', '/target:exe', '/out:' + str(output)]
        args.extend('/r:' + str(path) for path in sorted(runtime.glob('*.dll')) if managed(path))
        subprocess.run(args + [str(harness)], cwd=ROOT, check=True)
        output.with_suffix('.runtimeconfig.json').write_text(json.dumps({'runtimeOptions': {
            'tfm': 'net' + version.split('.')[0] + '.0',
            'framework': {'name': 'Microsoft.NETCore.App', 'version': version}}}), encoding='utf8')
        subprocess.run([str(dotnet), str(output), str(work)], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
