"""Compile and execute the delegate input/selection owner without opening Unity."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import uuid

from official_apk import ROOT
from validation_workspace import validation_root


def managed(path):
    raw = path.read_bytes()
    pe = struct.unpack_from('<I', raw, 0x3c)[0]
    optional = pe + 24
    offset = 112 if struct.unpack_from('<H', raw, optional)[0] == 0x20b else 96
    return struct.unpack_from('<I', raw, optional + offset + 14 * 8)[0] != 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--editor', type=Path, default=Path('D:/Tool/Unity/Editor'))
    args = parser.parse_args()
    data = args.editor / 'Data'
    dotnet = data / 'NetCoreRuntime/dotnet.exe'
    compiler = data / 'DotNetSdkRoslyn/csc.dll'
    runtime = data / 'NetCoreRuntime/shared/Microsoft.NETCore.App'
    versions = sorted(runtime.iterdir(), key=lambda path: tuple(map(int, path.name.split('.'))))
    selected = versions[-1]
    assembly = args.project / 'Library/PackageCache/com.unity.nuget.newtonsoft-json@3.2.1/Runtime/Newtonsoft.Json.dll'
    if not assembly.is_file():
        raise FileNotFoundError('Select the existing isolated Unity package cache: ' + str(assembly))
    work = validation_root() / ('delegate-runtime-' + uuid.uuid4().hex)
    work.mkdir()
    (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT), ownerPid=os.getpid())))
    output = work / 'DelegateCheck.dll'
    references = [path for path in selected.glob('*.dll') if managed(path)]
    lines = ['-nologo', '-nostdlib+', '-target:exe', '-out:' + str(output)]
    lines.extend('-r:' + str(path) for path in references + [assembly])
    lines.extend(str(ROOT / path) for path in (
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskData.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskDailyRecord.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskConditions.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskRefresh.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskStatus.cs',
        'unity/Assets/Game/Runtime/Offline/Progression/OfflineTaskParameters.cs',
        'scripts/fixtures/home_delegate_task_status_validation.cs',
        'unity/Assets/Game/Runtime/Offline/Progression/OfflineRewardDropPreview.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskRewardPreview.cs',
        'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskRewards.cs',
        'scripts/fixtures/home_delegate_task_reward_snapshot_validation.cs',
        'scripts/fixtures/home_delegate_task_reward_preview_validation.cs',
        'unity/Assets/Game/Runtime/Offline/Progression/OfflineRefreshClock.cs',
        'unity/Assets/Game/Runtime/Offline/Progression/OfflineTransactionRandom.cs',
        'scripts/fixtures/home_delegate_task_refresh_validation.cs',
        'scripts/fixtures/home_delegate_task_data_validation.cs'))
    response = work / 'compile.rsp'
    response.write_text('\n'.join('"' + line + '"' for line in lines) + '\n')
    (work / 'DelegateCheck.runtimeconfig.json').write_text(json.dumps(dict(runtimeOptions=dict(
        tfm='net' + '.'.join(selected.name.split('.')[:2]),
        framework=dict(name='Microsoft.NETCore.App', version=selected.name)))))
    shutil.copyfile(assembly, work / assembly.name)
    options = dict(check=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    with (work / 'compile.log').open('wb') as log:
        subprocess.run([str(dotnet), str(compiler), '@' + str(response)], stdout=log, stderr=subprocess.STDOUT, **options)
    runtime_options = dict(options, check=False)
    result = subprocess.run([str(dotnet), str(output), str(ROOT / 'unity/Assets/Game/Resources/Home/home-delegate-task-data.json')],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **runtime_options)
    (work / 'runtime.log').write_bytes(result.stdout)
    print(result.stdout.decode().strip())
    print(work)
    result.check_returncode()


if __name__ == '__main__':
    main()
