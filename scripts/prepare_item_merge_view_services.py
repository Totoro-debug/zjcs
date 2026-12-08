"""Verify current merge condition inputs and explicit native-page service owners."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_pet_item_detail_native import enum_names
from prepare_pet_score_chest_preview import original_method

RECEIPT = ROOT / 'assets/reference/item-merge-view-services-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    contracts = {
        'common-source/Common/FunctionLimitInfoParser.cs': ['public FunctionLimitInfo Get(', 'public bool IsLimit(Player player, FunctionType'],
        'common-source/Common/LanguageUtils.cs': ['public static TextKeyArgWrap GetConditionTextWrap(',
            'public static TextKeyArgWrap GetLimitTextWrap(', 'public static string GetMapNameKey('],
        'client-source/ClientCompositeOrCondition.cs': ['public bool TryGetLimitDescribable('],
    }
    inputs = source.verify_code_files([code / path for path in contracts] + [code / 'common-source/Common/FunctionType.cs'])
    methods = {path: {signature: hashlib.sha256(original_method((code / path).read_text('utf-8-sig'), signature).encode()).hexdigest()
                     for signature in signatures} for path, signatures in contracts.items()}
    payloads = [ROOT / 'unity/Assets/Official/Home/home-rules-current.json',
                ROOT / 'unity/Assets/Game/Resources/ItemMerge/item-merge-rules.json']
    proof_paths = [ROOT / 'assets/reference/home-rules-current-source-manifest.json',
                   ROOT / 'assets/reference/item-merge-rules-source-manifest.json']
    for payload, proof_path in zip(payloads, proof_paths):
        proof = json.loads(proof_path.read_bytes())
        outputs = proof.get('installed_outputs', proof.get('outputs'))
        if proof['manifest'] != source.version or outputs[payload.relative_to(ROOT).as_posix()] != sha(payload):
            raise ValueError('Current merge condition source differs: ' + str(payload))
        inputs.update({path.relative_to(ROOT).as_posix(): sha(path) for path in (payload, proof_path)})
    for name in ('workbench-item-details', 'workbench-map-sources'):
        payload = ROOT / ('unity/Assets/Game/Resources/Treasure/' + name + '.json')
        proof_path = ROOT / ('assets/reference/' + name + '-source-manifest.json')
        proof = json.loads(proof_path.read_bytes())
        if proof['manifest'] != source.version or proof['outputs'][payload.relative_to(ROOT).as_posix()] != sha(payload):
            raise ValueError('Current merge component source query differs: ' + name)
        inputs.update({path.relative_to(ROOT).as_posix(): sha(path) for path in (payload, proof_path)})
    tables = json.loads(payloads[0].read_bytes())['tables']
    recipes = json.loads(payloads[1].read_bytes())['Recipes']
    products = {row['ProductId'] for row in recipes}
    function = next(value for value, name in enum_names(code / 'common-source/Common/FunctionType.cs').items() if name == 'ItemMerge')
    rows = {row['ClassId']: row['Condition'] for row in tables['conditions']}
    limits = [row for row in tables['function_limit'] if row['Type'] == function and row['Key0'] in products | {0}]
    kinds = set()
    def visit(node, visiting=frozenset()):
        kind = node['_type']; kinds.add(kind)
        if kind not in {'LevelCondition', 'MapUnlockCondition', 'SubRankCondition', 'HasItemTypeCondition', 'CompositeOrCondition'}:
            raise ValueError('Migrate the original client limit description before extending merge inputs: ' + kind)
        if kind == 'CompositeOrCondition':
            for key in node['Ids']:
                if key in visiting:
                    raise ValueError('Cyclic original merge condition')
                visit(rows[key], visiting | {key})
    for row in limits:
        visit(row['Condition'])
    paths = [Path(__file__), ROOT / 'scripts/test_item_merge_shared.ps1', ROOT / 'scripts/fixtures/item_merge_shared_validation.cs',
        ROOT / 'scripts/test_treasure_detail_native.ps1', ROOT / 'scripts/fixtures/treasure_detail_native_validation.cs',
        ROOT / 'scripts/fixtures/home_item_merge_native_validation.cs']
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    paths.extend(path for path in (runtime / 'Offline/ItemMergeUI').iterdir() if path.is_file())
    for name in ('Offline/HomeUI/OfflineHomeFunctionLimits.cs', 'Official/ProfessionUI/ProfessionAwardManager.cs',
                 'Offline/ProfessionUI/OfflineNativeUseItemBindings.cs', 'Offline/ProfessionUI/OfflineNativeInventoryView.cs',
                 'Presentation/Home/HomeFeatureRuntime.ItemMerge.cs'):
        paths.extend((runtime / name, runtime / (name + '.meta')))
    paths.append(runtime / 'Presentation/Home/Zjcs.Presentation.Home.asmdef')
    paths.append(runtime / 'Presentation/Home/OfflineHomeBedAwards.cs')
    paths.append(runtime / 'Offline/ProfessionUI/OfflineSceneItemIconContext.cs')
    record = dict(manifest=source.version, inputs=inputs, methods=methods,
        runtime_bindings={path.relative_to(ROOT).as_posix(): sha(path) for path in paths},
        function_type=function, products=sorted(products), limit_rows=limits, condition_types=sorted(kinds),
        adaptations=['The shared current home predicates read the same durable player and explicit candidate snapshot.',
            'Original CompositeOr client descriptions inspect only the first child and retain unsupported empty text diagnostics.',
            'Native item wrappers share the owning role inventory; cached counts only produce ordered post-commit notifications and never create another save.',
            'Local direct merge commits precede inventory notifications and original award presentation; UI completion is dispatched asynchronously.',
            'The original page is injected before activation inside its parent; the complete furnace parent and remaining pages have separate owners.'])
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Current native merge service receipt differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified native merge service inputs:', len(products), 'products;', len(limits), 'limit rows;', sorted(kinds))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
