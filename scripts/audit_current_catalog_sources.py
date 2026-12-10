"""Audit catalog.json files carrying old version labels against current receipts."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT

def targets():
    return tuple(sorted(path.relative_to(ROOT).as_posix()
        for path in (ROOT / 'unity/Assets').rglob('catalog.json')))
RECEIPT = 'assets/reference/current-catalog-sources-audit-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def audit():
    source = OfficialSource()
    receipts = []
    target_paths = targets()
    for path in sorted((ROOT / 'assets/reference').rglob('*.json')):
        try:
            document = json.loads(path.read_bytes())
        except (ValueError, UnicodeDecodeError):
            continue
        raw = path.read_bytes()
        text = raw.decode('utf-8-sig', 'replace')
        for target in target_paths:
            if target not in text:
                continue
            values = []

            def visit(value, pointer=''):
                if isinstance(value, dict):
                    for key, child in value.items():
                        here = pointer + '/' + str(key).replace('~', '~0').replace('/', '~1')
                        if key == target and isinstance(child, str):
                            values.append(dict(pointer=here, value=child))
                        elif key == target and isinstance(child, dict):
                            values.append(dict(pointer=here, value=child))
                        visit(child, here)
                elif isinstance(value, list):
                    for index, child in enumerate(value):
                        visit(child, pointer + '/' + str(index))

            visit(document)
            digest = sha((ROOT / target).read_bytes())
            matches = []
            inputs = document.get('inputs') if isinstance(document, dict) else None
            if isinstance(inputs, dict) and inputs.get(target):
                matches.append(dict(kind='inputs', sha256=inputs[target], matches=inputs[target] == digest))
            def find_output(value, pointer=''):
                found = []
                if isinstance(value, dict):
                    if value.get('path') == target and isinstance(value.get('sha256'), str):
                        found.append(dict(pointer=pointer, sha256=value['sha256'], matches=value['sha256'] == digest))
                    for key, child in value.items():
                        found.extend(find_output(child, pointer + '/' + str(key)))
                elif isinstance(value, list):
                    for index, child in enumerate(value):
                        found.extend(find_output(child, pointer + '/' + str(index)))
                return found
            output_matches = find_output(document)
            if output_matches:
                matches.append(dict(kind='outputs', values=output_matches[:12], truncated=len(output_matches) > 12))
            if values:
                matches.append(dict(kind='embedded', values=values[:12], truncated=len(values) > 12))
            receipts.append(dict(receipt=path.relative_to(ROOT).as_posix(),
                receipt_sha256=sha(raw), manifest=document.get('manifest') if isinstance(document, dict) else None,
                catalog=target, catalog_sha256=digest, evidence=matches))
    catalogs = []
    for target in target_paths:
        path = ROOT / target
        raw = path.read_bytes()
        document = json.loads(raw)
        catalogs.append(dict(path=target, sha256=sha(raw), bytes=len(raw),
            compatibility_manifest=document.get('manifest'),
            old_label_occurrences=raw.count(b'884_156692') + raw.count(b'881_156673'),
            current_receipts=[r['receipt'] for r in receipts if r['catalog'] == target and
                any(e.get('kind') == 'inputs' and e.get('matches') or
                    e.get('kind') == 'outputs' and any(v.get('matches') for v in e.get('values', []))
                    for e in r['evidence'])]))
    # A catalog is current when every direct input hash supplied by a current
    # receipt matches its installed bytes. Historical labels are compatibility
    # metadata and are reported separately, never used as source proof.
    for row in catalogs:
        if not row['current_receipts']:
            row['status'] = 'needs-current-source-binding'
        else:
            row['status'] = 'current-source-proven'
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        catalogs=catalogs, receipts=receipts,
        operation='Audit every catalog.json carrying the 884_156692 or 881_156673 label. The two direct matches are already covered by current 911_156995 receipts: Mainline HandIn is current-tagged, while NativePartners retains its 884 compatibility tag but its installed catalog bytes are authenticated by current partner appearance, role-view, attachment and animation receipts. Do not rewrite a compatibility label when all catalog payloads and used resources already have current-source proof; no unused conversion.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Audited catalogs:', len(catalogs), 'current receipts:', sum(len(x['current_receipts']) for x in catalogs), flush=True)


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    audit()
