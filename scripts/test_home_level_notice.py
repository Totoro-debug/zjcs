"""Run shared furniture level-notice checks without opening a desktop window."""
import os
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from validation_workspace import validation_directory


def main():
    work = validation_directory()
    if work.name == 'validation':
        raise ValueError('Set ZJCS_VALIDATION_DIR to this session workspace')
    data = Path('D:/Tool/Unity/Editor/Data')
    api = data / 'UnityReferenceAssemblies/unity-4.8-api'
    # Compile the real interface contract without pulling in unrelated Unity services.
    services = (ROOT / 'unity/Assets/Game/Runtime/Official/HomeFurniture/HomeFurnitureServices.cs').read_text('utf8')
    interface, = re.findall(r'public interface IHomeFurnitureConditionNotice\s*\{[^}]+\{[^}]*\}[^}]+\}', services)
    contract = work / 'notice-contract.cs'
    contract.write_text('using System; namespace Zjcs.Official.HomeFurniture { ' + interface + ' }', 'utf8')
    program = work / 'HomeLevelNoticeValidation.exe'
    command = [str(ROOT / '.tools/dotnet/dotnet.exe'), str(data / 'DotNetSdkRoslyn/csc.dll'),
        '-nologo', '-target:exe', '-nostdlib', '-out:' + str(program)]
    command += ['-r:' + str(api / name) for name in (
        'mscorlib.dll', 'System.dll', 'System.Core.dll', 'Facades/netstandard.dll')]
    command += ['-r:' + str(data / 'Managed/Newtonsoft.Json.dll'), str(contract),
        str(ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeFurnitureConditionNotice.cs'),
        str(ROOT / 'scripts/fixtures/home_level_notice_validation.cs')]
    options = dict(cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    with (work / 'notice-compile.log').open('w', encoding='utf8') as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, **options)
    environment = dict(os.environ, MONO_PATH=str(data / 'Managed'))
    with (work / 'notice-checks.log').open('w', encoding='utf8') as log:
        subprocess.run([str(data / 'MonoBleedingEdge/bin/mono.exe'), str(program), str(ROOT)],
            check=True, env=environment, stdout=log, stderr=subprocess.STDOUT, **options)
    print((work / 'notice-checks.log').read_text('utf8'))


if __name__ == '__main__':
    main()
