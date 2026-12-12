"""Overlay current daily challenge result prefabs into an isolated committed Unity snapshot."""
from official_source import current_version
import argparse,hashlib,json
from pathlib import Path
from official_apk import ROOT
def sha(raw):return hashlib.sha256(raw).hexdigest()
def prepare(work, include_workspace_equipment_icon=False, include_pet_skill_override=False):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve();marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'));assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    snapshot=json.loads((work/'committed-source-snapshot.json').read_text(encoding='utf8'));plan=json.loads((work/'daily-result-plan.json').read_text(encoding='utf8'));assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    project=work/'source/unity';assert not (project/'Temp/UnityLockfile').exists();changes={}
    for item in plan['items']:
        relative=Path(item['output']['path']).relative_to('unity');target=project/relative;before=target.read_bytes();candidate=(work/(item['name']+'-candidate.prefab')).read_bytes()
        assert item['output']['previous_sha256'] in (sha(before),sha(before.replace(b'\n',b'\r\n'))) and sha(candidate)==item['output']['sha256']
        meta=Path(str(target)+'.meta').read_bytes();assert item['output']['meta_sha256'] in (sha(meta),sha(meta.replace(b'\n',b'\r\n')))
        target.write_bytes(candidate);changes[item['output']['path']]=dict(before=sha(before),after=sha(candidate))
    # The stock acceptance uses the real battle and in-process raycast input.
    # PlayUnfocused requires explicitly sizing the Game View render buffer.
    file=project/'Assets/Game/Editor/Skills/SkillPlayModeAcceptance.cs';original=file.read_bytes();text=original.decode('utf-8-sig').replace('\r\n','\n')
    anchor='|| !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_SKILLS_ACQUIRED_ACTIVE")))'
    assert text.count(anchor)==2;text=text.replace(anchor,'|| !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_SKILLS_ACQUIRED_ACTIVE"))\n                || Environment.GetEnvironmentVariable("ZJCS_BATTLE_RESULT_REPORTS") == "1")')
    file.write_text(text,encoding='utf8',newline='\n');changes['unity/Assets/Game/Editor/Skills/SkillPlayModeAcceptance.cs']=dict(before=sha(original),after=sha(file.read_bytes()),reason='Set PlayUnfocused and initialize the isolated render buffer without activating the game view.')
    if include_workspace_equipment_icon:
        # Some committed baselines reference this type before its defining file
        # is committed. Copy only this unrelated compilation dependency into the
        # isolated project and record its exact bytes, never into the worktree.
        relative='unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs'
        for path in (relative,relative+'.meta'):
            source=ROOT/path;target=work/'source'/path;assert not target.exists()
            raw=source.read_bytes();target.write_bytes(raw);assert source.read_bytes()==raw
            changes[path]=dict(before=None,after=sha(raw),reason='Test-only compilation dependency copied from the shared workspace; unrelated to daily challenge result behavior.')
    if include_pet_skill_override:
        for path in ('unity/Assets/Game/Editor/Skills/OfficialSkillAssetTools.cs',
                     'unity/Assets/Game/Editor/Zjcs.Editor.asmdef',
                     'unity/Assets/Official/PetSkillUI/source-manifest.json'):
            source=ROOT/path;target=work/'source'/path;before=target.read_bytes();raw=source.read_bytes()
            target.write_bytes(raw);assert source.read_bytes()==raw
            changes[path]=dict(before=sha(before),after=sha(raw),reason='Validate historical pet-skill payloads against their authenticated current PNG replacements.')
    record=dict(snapshot_commit=snapshot['commit'],snapshot_receipt_sha256=sha((work/'committed-source-snapshot.json').read_bytes()),plan_sha256=sha((work/'daily-result-plan.json').read_bytes()),changes=changes,
        test='Existing HomeBattleHostPlayModeAcceptance activity result reports on the real local runners; entry selection is bypassed by the existing direct test mode.',
        environment=['ZJCS_SKILLS_AUTORUN=1','ZJCS_BATTLE_INPUT_AUTOMATION=1','ZJCS_BATTLE_HOSTS_ACCEPTANCE=1','ZJCS_BATTLE_RESULT_REPORTS=1','ZJCS_RESULT_ACTIONS_DIRECT=1'])
    (work/'daily-result-overlay.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n');print('Prepared isolated current daily result prefabs and background game view.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--include-workspace-equipment-icon',action='store_true');parser.add_argument('--include-pet-skill-override',action='store_true');args=parser.parse_args();prepare(args.work,args.include_workspace_equipment_icon,args.include_pet_skill_override)
