"""Match existing entity texture identities and verify deduplicated current payloads."""
from official_source import current_version
import collections,json
from pathlib import Path
from official_apk import ROOT


def match(work):
    work=Path(work).resolve()
    assert work.parent==ROOT/'output/validation' and not work.is_symlink() and not work.is_junction()
    marker=json.loads((work/'.zjcs-validation.json').read_bytes())
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT

    bank=json.loads((ROOT/'.tools/source-packages/current/native-conversion/all-assets/windows-textures/source-manifest.json').read_bytes())
    available={row['source']['cab'].lower()+':'+row['source']['path_id']:row for row in bank['textures']}
    results={};targets={};aliases={};conflicts=[]
    for number in (13,14):
        current=json.loads((work/f'current-map{number}-material-objects.json').read_bytes())
        old=json.loads((ROOT/f'assets/reference/official-map/map{number}-native-entity-textures-source-manifest.json').read_bytes())
        candidates=collections.defaultdict(list)
        for key,entry in current['dependencies'].items():
            if entry['type'] in ('Texture2D','Cubemap'):candidates[(entry['source']['path_id'],entry['name'])].append(key)
        mapped={};missing=[];ambiguous=[];uncached=[]
        for row in old['textures']:
            matches=candidates[(row['path_id'],row['name'])]
            preferred=[key for key in matches if current['dependencies'][key]['source'].get('manifest')==current_version()]
            if preferred:matches=preferred
            if len(matches)!=1:
                (ambiguous if matches else missing).append(dict(path=row['path'],name=row['name'],old_pid=row['path_id'],matches=matches));continue
            key=matches[0]
            mapped[row['path']]=key
            if row['path'] in targets and targets[row['path']]!=key:
                first=targets[row['path']]
                if first in available and key in available and available[first]['outputs'][0]['sha256']==available[key]['outputs'][0]['sha256']:
                    aliases.setdefault(row['path'],[first]).append(key)
                else:conflicts.append(dict(path=row['path'],first=first,second=key))
            else:targets[row['path']]=key
            if key not in available:uncached.append(dict(path=row['path'],object=key,name=row['name']))
        results[str(number)]=dict(mapped=mapped,missing=missing,ambiguous=ambiguous,uncached=uncached)
        print('Texture map',number,'mapped',len(mapped),'missing',len(missing),'ambiguous',len(ambiguous),'uncached',len(uncached),flush=True)
        print('Missing',missing[:3],'Ambiguous',ambiguous[:2],'Uncached',uncached[:2],flush=True)
    print('Unique targets',len(targets),'aliases',len(aliases),'conflicts',len(conflicts),flush=True)
    (work/'current-entity-texture-mapping.json').write_text(json.dumps(dict(maps=results,targets=targets,aliases=aliases,conflicts=conflicts),indent=2),encoding='utf8')


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    match(parser.parse_args().work)
