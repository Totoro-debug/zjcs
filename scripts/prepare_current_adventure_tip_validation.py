"""Stage the existing adventure tooltip and its dependencies in an owned Unity project."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_apk import ROOT
from prepare_focused_home_currency_unity import GUID
from stage_current_adventure_tip_prefab import HISTORY, TARGET

FIXTURE = 'scripts/fixtures/partner_adventure_tip_render_validation.cs'
HOST = 'scripts/fixtures/partner_panel_host_validation.cs'
CATALOG = 'Assets/Game/Resources/Partners/PartnerNativeDetailPresentationAssets.asset'
FONT = 'Assets/Official/Skills/NativeText/FZY4K.ttf'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert (project/'ProjectSettings/ProjectVersion.txt').is_file()
    assert not (project/'Temp/UnityLockfile').exists()
    plan_path=work/'adventure-tip-plan.json';plan=json.loads(plan_path.read_bytes())
    candidate=work/'adventure-tip-candidate.prefab'
    assert plan['format_changed'] and not plan['installed'] and sha(candidate)==plan['output']['sha256']
    assert plan['output']['path']==TARGET and sha(ROOT/TARGET)==plan['output']['previous_sha256']
    for path,digest in plan['inputs'].items():assert sha(ROOT/path)==digest,path
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    tracked=set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0'))
    def committed(relative):
        path='unity/'+relative
        assert path in tracked,('Untracked validation dependency',path)
        if path in dirty:
            return subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
        return (ROOT/'unity'/relative).read_bytes()
    mapping={}
    with (work/'current-guid-index.txt').open(encoding='utf-8-sig') as stream:
        for line in stream:
            path,guid=line.rstrip('\r\n').rsplit(':guid: ',1)
            mapping.setdefault(guid,[]).append(path[:-5].replace('\\','/'))
    queue=deque([CATALOG]);visited=set();copied={};missing_scripts=[]
    while queue:
        relative=queue.popleft().replace('\\','/')
        if relative in visited:continue
        visited.add(relative)
        source=ROOT/'unity'/relative
        assert source.is_file(),relative
        repository='unity/'+relative
        target=project/relative
        source_raw=committed(relative)
        if relative.endswith(('.cs','.asmdef','.asmref')):
            if not target.is_file():missing_scripts.append(relative)
            else:assert target.read_bytes().replace(b'\r\n',b'\n')==source_raw.replace(b'\r\n',b'\n'),('Runtime code changed',relative)
            continue
        raw=candidate.read_bytes() if repository==TARGET else source_raw
        if repository==TARGET:assert sha(source)==plan['output']['previous_sha256']
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists() or target.read_bytes()!=raw:target.write_bytes(raw)
        meta=Path(str(source)+'.meta')
        if meta.is_file():Path(str(target)+'.meta').write_bytes(committed(relative+'.meta'))
        copied[repository]=hashlib.sha256(raw).hexdigest()
        for guid in set(GUID.findall(raw)):
            key=guid.decode();options=mapping.get(key,[])
            if not options:continue
            present=[p for p in options if (project/p).is_file()]
            if present:chosen=present[0]
            elif len(options)==1:chosen=options[0]
            else:
                hashes={hashlib.sha256(committed(p)).hexdigest() for p in options if (ROOT/'unity'/p).is_file() and 'unity/'+p in tracked}
                assert len(hashes)==1,('Ambiguous resource GUID',key,options)
                chosen=sorted(options)[0]
            queue.append(chosen)
        if source.suffix.lower() in ('.shader','.cginc','.hlsl'):
            for include in re.findall(rb'(?m)^\s*#\s*(?:include|include_with_pragmas)\s*["<]([^">]+)[">]',raw):
                name=include.decode();item=(ROOT/'unity'/name if name.startswith('Assets/') else source.parent/name).resolve()
                if item.is_file() and item.is_relative_to(ROOT/'unity/Assets'):queue.append(item.relative_to(ROOT/'unity').as_posix())
    assert not missing_scripts,('Missing required runtime scripts',missing_scripts[:20])
    assert TARGET in copied and copied[TARGET]==plan['output']['sha256']
    root=project/'Assets/Editor/PartnerAdventureTipValidation';root.mkdir(parents=True,exist_ok=True)
    (root/'PartnerAdventureTipRenderValidation.cs').write_text((ROOT/FIXTURE).read_text(encoding='utf8'),encoding='utf8',newline='\n')
    host=(ROOT/HOST).read_text('utf8');start=host.index('    static void SetGameViewSize(');brace=host.index('{',start);depth=1;end=brace+1
    while depth:
        depth+=(host[end]=='{')-(host[end]=='}');end+=1
    helper='using System;\nusing System.Reflection;\nusing UnityEditor;\nusing UnityEngine;\npublic static class PartnerPanelHostValidation\n{\n'+host[start:end]+'\n}\n'
    (root/'PartnerPanelHostValidation.cs').write_text(helper,encoding='utf8',newline='\n')
    refs=['Zjcs.Offline.PartnersUI','Zjcs.Official.PartnersUI','Zjcs.Official.PartnerDetailUI','Zjcs.Official.WorldUI','Zjcs.Official.ProfessionUI',
        'Unity.TextMeshPro','Unity.Newtonsoft.Json','Unity.ugui','Unity.RenderPipelines.Core.Runtime','Unity.RenderPipelines.Universal.Runtime']
    (root/'PartnerAdventureTipValidation.asmdef').write_text(json.dumps(dict(name='PartnerAdventureTipValidation',references=refs,includePlatforms=['Editor']),indent=2)+'\n',encoding='utf8',newline='\n')
    assert 'unity/'+FONT not in dirty and (ROOT/'unity'/FONT).is_file()
    font=project/'Assets/Editor/FZY4K.ttf'
    if font.exists():assert sha(font)==sha(ROOT/'unity'/FONT)
    else:shutil.copy2(ROOT/'unity'/FONT,font)
    receipt=dict(project=str(project),plan_sha256=sha(plan_path),fixture_sha256=sha(ROOT/FIXTURE),
        staged_fixture_sha256=sha(root/'PartnerAdventureTipRenderValidation.cs'),host_sha256=sha(ROOT/HOST),
        generated_helper_sha256=sha(root/'PartnerPanelHostValidation.cs'),font_sha256=sha(font),copied=copied,
        scope='Original tooltip, packaged sprites and text, screen-edge placement, simulated pointer closure and resource lifetime')
    (work/'adventure-tip-validation-inputs.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared current adventure-tip validation:',len(copied),'assets',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work)
