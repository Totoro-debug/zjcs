"""Compile the real production HUD with Unity's own isolated response file."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_884_home_currency_validation import CATALOG, HUD


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace_once(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after)


def compile_hud(work, snapshot, editor):
    work, snapshot = work.resolve(), snapshot.resolve()
    assert work.parent == snapshot.parent == (ROOT / 'output/validation').resolve()
    source = snapshot / 'source/unity'
    overlay = json.loads((work / 'home-currency-code-overlay.json').read_bytes())
    focused = json.loads((work / 'focused-currency-overlay.json').read_bytes())
    candidate = work / 'candidate-code' / HUD
    assert sha(candidate) == overlay['outputs'][HUD]['sha256']
    assert sha(source / Path(HUD).relative_to('unity')) == overlay['outputs'][HUD]['before']
    assert sha(work / 'focused-unity' / Path(CATALOG).relative_to('unity')) == overlay['outputs'][CATALOG]['sha256']
    refs = list((work / 'focused-unity/Library/Bee/artifacts').glob('*.dag/Zjcs.Offline.HomeUI.ref.dll'))
    assert len(refs) == 1, refs
    reference = refs[0].resolve()
    rsp_files = list((source / 'Library/Bee/artifacts').glob('*.dag/Zjcs.Presentation.Home.rsp'))
    assert len(rsp_files) == 1, rsp_files
    rsp = rsp_files[0]
    text = rsp.read_text('utf8')
    original_output = next(line for line in text.splitlines() if line.startswith('-out:'))
    original_refout = next(line for line in text.splitlines() if line.startswith('-refout:'))
    original_reference = next(line for line in text.splitlines() if line.startswith('-r:') and line.endswith('/Zjcs.Offline.HomeUI.ref.dll"'))
    old_source = '"Assets/Game/Runtime/Presentation/Home/HomeHudView.NativeCurrency.cs"'
    out = work / 'hud-compile'
    assert not out.exists()
    out.mkdir()
    text = replace_once(text, original_output, '-out:"' + (out / 'Zjcs.Presentation.Home.dll').as_posix() + '"')
    text = replace_once(text, original_refout, '-refout:"' + (out / 'Zjcs.Presentation.Home.ref.dll').as_posix() + '"')
    text = replace_once(text, original_reference, '-r:"' + reference.as_posix() + '"')
    text = replace_once(text, old_source, '"' + candidate.as_posix() + '"')
    staged_rsp = out / 'unity-hud.rsp'
    staged_rsp.write_text(text, encoding='utf8', newline='\n')
    ref_hash = sha(reference)
    command = [str(ROOT / '.tools/dotnet/dotnet.exe'), str(editor.parent / 'Data/DotNetSdkRoslyn/csc.dll'), '@' + str(staged_rsp)]
    options = dict(cwd=source, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    with (out / 'compile.log').open('w', encoding='utf8') as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, **options)
    assert sha(reference) == ref_hash and sha(candidate) == overlay['outputs'][HUD]['sha256']
    receipt = dict(focused_overlay_sha256=sha(work / 'focused-currency-overlay.json'),
        unity_response_sha256=sha(rsp), response_sha256=sha(staged_rsp), home_ui_reference_sha256=ref_hash,
        candidate_sha256=sha(candidate), output_sha256=sha(out / 'Zjcs.Presentation.Home.dll'),
        snapshot_commit=json.loads((snapshot / 'committed-source-snapshot.json').read_bytes())['commit'],
        result='Unity Roslyn production HUD compilation passed')
    (out / 'result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf8')
    print(receipt['result'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    parser.add_argument('--editor', type=Path, default=Path('D:/Tool/Unity/Editor/Unity.exe'))
    args = parser.parse_args()
    compile_hud(args.work, args.snapshot, args.editor)
