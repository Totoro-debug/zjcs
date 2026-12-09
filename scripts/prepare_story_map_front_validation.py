"""Add the map foreground wait probe to an owned actual island entry fixture."""
import argparse
from pathlib import Path
import shutil
import subprocess
from official_source import ROOT


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    escaped = project.as_posix().replace("'", "''")
    running = subprocess.run(['pwsh', '-NoProfile', '-Command',
        "@(Get-CimInstance Win32_Process -Filter \"Name='Unity.exe'\" | Where-Object { "
        "$_.CommandLine -and $_.CommandLine.Replace('\\', '/').Contains('" + escaped + "') }).Count"],
        check=True, capture_output=True, text=True,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if running.stdout.strip() != '0':
        raise ValueError('Stop the selected validation project before updating its fixture')
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    target = folder / 'OpeningIslandEntryValidation.cs'
    source = (ROOT / 'scripts/fixtures/opening_island_entry_validation.cs').read_text('utf8')
    begin = 'runtime.Begin(10, slot, saves, canvas.transform, model, name, null);'
    ready = 'yield return null; yield return null;\n                deadline = Time.realtimeSinceStartup + 10;'
    if source.count(begin) != 1 or source.count(ready) != 1:
        raise ValueError('Review changed island entry fixture before injecting foreground probe')
    source = source.replace(begin, begin + '\n                var mapFrontWait = StoryMapFrontRuntimeValidation.Begin(runtime);')
    source = source.replace(ready, 'yield return null; yield return null;\n                '
        'StoryMapFrontRuntimeValidation.Ready(runtime, mapFrontWait);\n                deadline = Time.realtimeSinceStartup + 10;')
    target.write_text(source, 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/story_map_front_runtime_validation.cs', folder / 'StoryMapFrontRuntimeValidation.cs')
    for relative in (
        'Assets/Game/Runtime/Offline/Story/StoryMapFrontWait.cs',
        'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryMapFront.cs',
        'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryAdapter.cs',
    ):
        for suffix in ('', '.meta'):
            shutil.copy2(str(ROOT / 'unity' / relative) + suffix, str(project / relative) + suffix)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
