"""Select tracked historical Unity resources lacking matching current output proof.

This is a conservative work selection, not proof that every Unity asset has
official provenance. Unversioned records and assets outside recorded outputs
remain separately visible; inputs and historical source hashes never certify
that a resource was replaced.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource

VERSION = re.compile(r'^\d+_\d+$')
SHA = re.compile(r'^[a-f0-9]{64}$')
SKIP = {'inputs','input','source_inputs','native_inputs','converted_inputs','source_proofs',
        'historical','history','original','originals','previous_receipt','previous','preserved',
        'validation','schemas','historical_compatible_schemas','prior_outputs','previous_outputs',
        'retained_previous_outputs','retired_previous_outputs','reused_previous_outputs','previous_output_references',
        'pending','template','templates','references','source'}
EXTENSIONS = {'.asset','.prefab','.png','.jpg','.jpeg','.webp','.tga','.psd','.fbx','.mesh',
    '.mat','.controller','.overridecontroller','.anim','.playable','.spriteatlas','.shader',
    '.shadervariants','.compute','.bytes','.bin','.json','.txt','.xml','.wav','.ogg','.mp3',
    '.bnk','.wem','.mp4','.usm','.dll','.ttf','.otf'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def records(value, version=None, pointer=''):
    """Read path-specific output records; do not turn captured inputs into proof."""
    def escaped(key):return str(key).replace('~','~0').replace('/','~1')
    if isinstance(value,dict):
        for key in ('manifest','source_manifest','source_version','version'):
            candidate = value.get(key)
            if isinstance(candidate,str) and VERSION.fullmatch(candidate):
                version = candidate
                break
        path, digest = value.get('path'), value.get('sha256')
        if isinstance(path,str) and path.startswith('unity/Assets/') and isinstance(digest,str) and SHA.fullmatch(digest):
            yield path, digest, version, pointer, value.get('meta_sha256')
        for key,child in value.items():
            if key in SKIP or key.startswith(('original_', 'historical_')) or key.endswith('_inputs'):
                continue
            here = pointer+'/'+escaped(key)
            # Some importers record installed outputs as {Unity path: SHA256}.
            if isinstance(key,str) and key.startswith('unity/Assets/') and isinstance(child,str) and SHA.fullmatch(child):
                yield key, child, version, here, None
            elif isinstance(child,(dict,list)):
                yield from records(child,version,here)
    elif isinstance(value,list):
        for i,child in enumerate(value):
            yield from records(child,version,pointer+'/'+str(i))


def inventory(work):
    assert work.resolve().is_relative_to((ROOT/'output/validation').resolve())
    version = OfficialSource().version
    head = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    tracked = set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0'))-{''}
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))-{''}
    proofs, older, current, unversioned = {}, defaultdict(list), defaultdict(list), defaultdict(list)
    for name in sorted(p for p in tracked if p.startswith('assets/reference/') and p.endswith('.json')):
        if name in dirty:
            continue
        raw = (ROOT/name).read_bytes()
        try:document = json.loads(raw)
        except (ValueError,UnicodeError):continue
        used = False
        for path,digest,source,pointer,meta in records(document):
            if Path(path).suffix.lower() not in EXTENSIONS:
                continue
            used = True
            row = dict(receipt=name,pointer=pointer,manifest=source,sha256=digest,meta_sha256=meta)
            (current if source==version else older if source else unversioned)[path].append(row)
        if used:proofs[name] = sha(raw)
    covered, remaining, concurrent, missing = [], [], [], []
    for path,historical in sorted(older.items()):
        if path not in tracked or not (ROOT/path).is_file():
            missing.append(dict(path=path,historical=historical));continue
        if path in dirty or path+'.meta' in dirty:
            concurrent.append(dict(path=path,historical=historical));continue
        raw = (ROOT/path).read_bytes();digest = sha(raw)
        # The same-format tools intentionally keep existing CRLF payload bytes.
        digests = {digest,sha(raw.replace(b'\r\n',b'\n'))}
        matching = []
        for row in current.get(path,[]):
            if row['sha256'] not in digests:continue
            if row['meta_sha256']:
                meta = ROOT/(path+'.meta')
                if not meta.exists() or sha(meta.read_bytes())!=row['meta_sha256']:continue
            matching.append(row)
        row = dict(path=path,sha256=digest,historical=historical)
        if matching:
            row['proofs'] = matching;covered.append(row)
        else:
            row['current_output_records'] = current.get(path,[]);remaining.append(row)
    end_head = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    changes = set(subprocess.check_output(['git','diff',head,end_head,'--name-only','-z'],cwd=ROOT).decode().split('\0'))-{''}
    changes.update(set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))-{''})
    changed_receipts = {p for p in changes if p.startswith('assets/reference/') and p.endswith('.json')}
    # Other chats may commit unrelated work while the file hashes are read.
    # Keep the stable selection; never retain coverage from a changed receipt
    # or select a resource whose payload/importer changed during the snapshot.
    def stable(rows):
        kept = []
        for row in rows:
            origins = row['historical']+row.get('proofs',[])+row.get('current_output_records',[])
            if row['path'] in changes or row['path']+'.meta' in changes or any(r['receipt'] in changed_receipts for r in origins):
                row['reason'] = 'Resource, importer or source receipt changed during selection'
                concurrent.append(row)
            else:
                kept.append(row)
        return kept
    covered, remaining, missing = stable(covered), stable(remaining), stable(missing)
    result = dict(manifest=version,started_head=head,head=end_head,generator_sha256=sha(Path(__file__).read_bytes()),
        receipts=proofs,historical_resources=len(older),covered=covered,remaining=remaining,
        concurrent=concurrent,missing=missing,unversioned_records=unversioned,
        remaining_types=dict(Counter(Path(r['path']).suffix.lower() for r in remaining)),
        changed_during_selection=sorted(changes),
        limits=['Historical recorded Unity outputs only; unrecorded assets require a separate provenance audit.',
                'Matching current outputs prove file identity, not successful runtime validation for a changed format.',
                'Dirty receipts, dirty resources and assets no longer tracked are excluded from replacement selection.',
                'New receipts committed during selection are not added to this captured set; rerun before a completion audit.'])
    work.mkdir(parents=True,exist_ok=True)
    (work/'resource-source-selection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf-8')
    print('Historical:',len(older),'current:',len(covered),'remaining:',len(remaining),'concurrent:',len(concurrent),'missing:',len(missing),flush=True)
    print('Remaining types:',result['remaining_types'],flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    inventory(parser.parse_args().work.resolve())
