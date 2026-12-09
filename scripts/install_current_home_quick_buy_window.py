"""Install the current existing quick-buy window after isolated native validation."""
import argparse,json,re,subprocess,zipfile
from pathlib import Path
from official_source import OfficialSource,ROOT
from inventory_resource_source_versions import sha

RECEIPT='assets/reference/current-home-quick-buy-window-source-manifest.json'

def install(work):
    assert work.parent==ROOT/'output/validation' and not (ROOT/RECEIPT).exists()
    source=OfficialSource()
    window=json.loads((work/'home-quick-buy-window-plan.json').read_bytes())
    data=json.loads((work/'home-quick-buy-data-plan.json').read_bytes())
    validation=json.loads((work/'home-quick-buy-validation-inputs.json').read_bytes())
    assert window['manifest']==data['manifest']==source.version
    assert window['apk_sha256']==data['apk_sha256']==source.apk_sha256
    assert validation['plan_sha256']==sha((work/'home-quick-buy-window-plan.json').read_bytes())
    assert validation['data_plan_sha256']==sha((work/'home-quick-buy-data-plan.json').read_bytes())
    assert json.loads((work/'home-quick-buy-unity-exit.json').read_text('utf-8-sig'))['exit_code']==0
    log=(work/'home-quick-buy-unity.log').read_bytes()
    assert b'CURRENT_HOME_QUICK_BUY_PASSED' in log and not re.search(rb'error CS\d+|Exception:|AssertionException',log)
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for plan in (window,data):
        for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    for path,digest in validation['owned_inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    outputs=window['outputs']+data['outputs'];assert len({row['path'] for row in outputs})==len(outputs)
    for row in outputs:
        path=row['path'];assert path not in dirty,path
        assert sha((ROOT/row['staged']).read_bytes())==row['sha256'],path
        target=ROOT/path
        assert (sha(target.read_bytes()) if target.exists() else None)==row['previous_sha256'],path
        if row.get('meta_sha256'):assert sha((ROOT/(path+'.meta')).read_bytes())==row['meta_sha256']
    backup=work/'home-quick-buy-installed-preimages.zip'
    with zipfile.ZipFile(backup,'x',zipfile.ZIP_DEFLATED) as archive:
        for row in outputs:
            path=row['path']
            if (ROOT/path).is_file():archive.write(ROOT/path,path)
            if row.get('meta_sha256'):archive.write(ROOT/(path+'.meta'),path+'.meta')
    with zipfile.ZipFile(backup) as archive:
        assert archive.testzip() is None
        for row in outputs:
            if row['previous_sha256'] is not None:assert sha(archive.read(row['path']))==row['previous_sha256']
    for row in outputs:
        target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']).read_bytes())
    window['outputs']=outputs;window['inputs'].update(data['inputs']);window['selected_data']={key:value for key,value in data.items() if key not in {'inputs','outputs','installed'}}
    window['runtime_outputs']=[dict(path=path,sha256=digest) for path,digest in sorted(validation['owned_inputs'].items())]
    window['validation']=dict(input_sha256=sha((work/'home-quick-buy-validation-inputs.json').read_bytes()),log_sha256=sha(log),result='CURRENT_HOME_QUICK_BUY_PASSED',format_changed=True,scope='Current native popup hierarchy and required item Sprite/texture import; existing money purchase, locked group, wish/shared counters and receipt replay, threshold unlock, enhanced selection and purchase, combined daily cap, reset with sticky unlock, disk-failure rollback/retry, disk restore, disabled region and subscription/pool release. Rendered frames inspected before installation.')
    window['installed']=True
    window['operation']='Replace only the installed 884 quick-buy window using all current native hierarchy and serialized field differences. Preserve local object IDs, GUIDs, original compatible adapters and unchanged resources. Share the migrated official item options, price/count/group branches and atomic local purchase counters with the existing wish entry; retain established receipt IDs. Only the two selectable item icons and their exact source dependencies are added.'
    window['generator']=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes()))
    (ROOT/RECEIPT).write_bytes((json.dumps(window,ensure_ascii=False,indent=2)+'\n').encode())
    print('Installed current quick-buy window and required dependencies:',len(outputs),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);install(p.parse_args().work.resolve())
