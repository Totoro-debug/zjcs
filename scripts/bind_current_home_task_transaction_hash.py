"""Synchronize the home task projection with the current transaction catalog."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT

TRANSACTIONS = 'unity/Assets/Game/Resources/Official/Progression/mainline-tasks.json'
DATA = 'unity/Assets/Game/Resources/Home/home-mainline-task-data.json'
HASH = 'unity/Assets/Game/Resources/Home/home-mainline-task-data-hash.json'
TASK_PROOF = 'assets/reference/current-mainline-task-data-source-manifest.json'
HOME_PROOF = 'assets/reference/current-home-mainline-task-ui-configuration-source-manifest.json'
RECEIPT = 'assets/reference/current-home-mainline-task-transaction-binding-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    transactions, data, hash_raw = read(TRANSACTIONS), read(DATA), read(HASH)
    for path in (TRANSACTIONS, DATA, HASH):
        read(path + '.meta')
    task_proof, home_proof = json.loads(read(TASK_PROOF)), json.loads(read(HOME_PROOF))
    assert task_proof['manifest'] == home_proof['manifest'] == current_version()
    task, = [row for row in task_proof['outputs'] if row['path'] == TRANSACTIONS]
    assert task['sha256'] == sha(transactions)
    for path, raw in ((DATA, data), (HASH, hash_raw)):
        row, = [value for value in home_proof['outputs'] if value['path'] == path]
        assert row['sha256'] == sha(raw) and row['meta_sha256'] == inputs[path + '.meta']
    home, manifest = json.loads(data), json.loads(hash_raw)
    assert home['manifest'] == manifest['manifest'] == current_version()
    assert home['transactionCatalogSha256'] == task['previous_sha256']
    assert manifest['output_sha256'] == sha(data)
    assert data.count(task['previous_sha256'].encode()) == 1
    new_data = data.replace(task['previous_sha256'].encode(), task['sha256'].encode())
    assert hash_raw.count(manifest['output_sha256'].encode()) == 1
    new_hash = hash_raw.replace(manifest['output_sha256'].encode(), sha(new_data).encode())
    read('scripts/bind_current_home_task_transaction_hash.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    outputs = [dict(path=path, previous_sha256=sha(before), sha256=sha(after), meta_sha256=inputs[path + '.meta'])
               for path, before, after in ((DATA, data, new_data), (HASH, hash_raw, new_hash))]
    proof = dict(format=1, manifest=current_version(), inputs=inputs, outputs=outputs, format_changed=False,
        operation='Update only the existing home task transaction-catalog hash and its payload hash after the transaction projection was bound to identical current source values. Preserve original task data and Unity metadata.')
    (ROOT / DATA).write_bytes(new_data)
    (ROOT / HASH).write_bytes(new_hash)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Bound home task data to the current transaction catalog')


if __name__ == '__main__':
    main()
