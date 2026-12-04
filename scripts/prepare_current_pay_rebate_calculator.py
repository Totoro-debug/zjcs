"""Port the selected native recharge-rebate calculator without changing its arithmetic."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path
from official_source import OfficialSource
from official_apk import ROOT, Apk
from official_tables import Constructors

FOLDER = 'unity/Assets/Game/Runtime/Official/PayRebate'
RECEIPT = 'assets/reference/pay-rebate-calculator-source-manifest.json'


def method(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[opening:end]


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    names = ('client-source/TopUpRebatePanel.cs', 'client-source/TopUpRebateFormulaDialog.cs',
             'common-source/Common/TopUpRebateSetting.cs', 'common-source/Common/ECurrencyType.cs',
             'common-source/Common/PayRebateUtils.cs')
    paths = [code / name for name in names]
    proof = source.verify_code_files(paths)
    texts = [path.read_text('utf8') for path in paths]
    currency = texts[3].split('public enum ECurrencyType', 1)[1].strip()
    if currency != '{\n\tCNY,\n\tUSD,\n\tJPY,\n\tKRW\n}':
        raise ValueError('Review the original payment currency enum')
    if 'public readonly Dictionary<ECurrencyType, int> MinStarValue;' not in texts[2] or 'public readonly int VoucherPercent;' not in texts[2]:
        raise ValueError('Review the original rebate setting types')
    methods = []
    signatures = ('private int GetCurrentVoucher(long starValue)', 'private string GetCurrentVoucherFormulaString(long starValue)')
    for text, signature in zip(texts, signatures):
        body = method(text, signature)
        for binding in ('\n\t\tECurrencyType currencyType = ServerPayCurrency.GetCurrencyType();',
                        '\n\t\tList<TopUpRebateSetting> topUpRebateSetting = Parsers.Instance.GameSettingsParser.Get().TopUpRebateSetting;'):
            if body.count(binding) != 1:
                raise ValueError('Review the original rebate configuration binding')
            body = body.replace(binding, '')
        public = signature.replace('private ', 'public static ').replace('long starValue)',
            'long starValue, ECurrencyType currencyType, IReadOnlyList<TopUpRebateSetting> topUpRebateSetting)')
        methods.append('\t' + public + '\n\t' + body)
    award_signature = 'public static bool TryGetPayRebateAward(ECurrencyType currency, Dictionary<int, long> payData, Dictionary<int, long> refundData, out Dictionary<int, long> awards)'
    award_body = method(texts[4], award_signature)
    bindings = {
        '!TryGetPayRebateStarValue(currency, payData, refundData, out var starValue)': 'starValue <= 0',
        '\n\t\tList<TopUpRebateSetting> topUpRebateSetting = Parsers.GameSettings.TopUpRebateSetting;': '',
        'Parsers.GameSettings.Pay.VoucherId': 'voucherItemId',
        'Parsers.GameSettings.TopUpRebateCharacterAppearanceItemId.Values': 'appearanceItemIds.Values',
    }
    for old, new in bindings.items():
        if award_body.count(old) != 1:
            raise ValueError('Review the original cumulative award binding: '+old)
        award_body = award_body.replace(old, new)
    methods.append('\tpublic static bool TryGetPayRebateAward(long starValue, ECurrencyType currency, '
        'IReadOnlyList<TopUpRebateSetting> topUpRebateSetting, int voucherItemId, '
        'IReadOnlyDictionary<int, int> appearanceItemIds, out Dictionary<int, long> awards)\n\t'+award_body)
    output = ('using System;\nusing System.Collections.Generic;\nusing UnityEngine;\n\n'
        'namespace Zjcs.Official.PayRebate\n{\n'
        '    public enum ECurrencyType ' + currency.replace('\t', '    ').replace('\n', '\n    ') + '\n\n'
        '    public sealed class TopUpRebateSetting\n    {\n'
        '        public readonly Dictionary<ECurrencyType, int> MinStarValue;\n'
        '        public readonly int VoucherPercent;\n'
        '        public TopUpRebateSetting(Dictionary<ECurrencyType, int> minimums, int percent)\n'
        '        { MinStarValue = minimums ?? throw new ArgumentNullException(nameof(minimums)); VoucherPercent = percent; }\n'
        '    }\n\n'
        '    // Native arithmetic and formula formatting; the host supplies selected settings and currency.\n'
        '    public static class TopUpRebateCalculator\n    {\n' + '\n\n'.join(methods) + '\n    }\n}\n').encode('utf8')
    with Apk.current() as apk:
        constructors = Constructors(code)
        table, = [obj for obj in apk.objects('defaultpackage_assets_config_luban.bundle')
                  if obj.type.name == 'TextAsset' and obj.read().m_Name.rsplit('/', 1)[-1] == 'game_settings.g']
        raw = table.read().m_Script.encode('utf8', 'surrogateescape')
        settings = constructors.table(raw, 'TbGameSettings')
        bands = settings['TopUpRebateSetting']
        if not bands or any(set(row['MinStarValue']) != {0,1,2,3} for row in bands):
            raise ValueError('Review the selected rebate currencies and tiers')
        configuration = dict(source=apk.provenance(table), payload_sha256=hashlib.sha256(raw).hexdigest(), constructor='TbGameSettings')
        constructor_paths = []
        for name, text in constructors.sources.items():
            if not text or name in ('Pos2d', 'Vector2', 'Vector3'):
                continue
            path = code / 'common-source/Common' / (name + '.cs')
            if not path.is_file():
                path = code / 'common-source/Common.LubanGen' / (name + '.cs')
            constructor_paths.append(path)
        proof.update(source.verify_code_files(constructor_paths))
        appearance_items = settings['TopUpRebateCharacterAppearanceItemId']
        if not appearance_items or any(not isinstance(value, int) or value <= 0 for value in appearance_items.values()):
            raise ValueError('Review the native rebate appearance item mapping')
        data = (json.dumps(dict(manifest=source.version, bands=bands,
            appearance_items=appearance_items, voucher_item_id=settings['Pay']['VoucherId']),
            ensure_ascii=False, indent=2) + '\n').encode('utf8')
    config_path = 'unity/Assets/Game/Resources/Commerce/pay-rebate-rules-current.json'
    outputs = {config_path: data, FOLDER + '/TopUpRebateCalculator.cs': output,
               FOLDER + '/Zjcs.Official.PayRebate.asmdef': b'{"name":"Zjcs.Official.PayRebate","references":[]}\n'}
    for path in list(outputs):
        importer = ('MonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n' if path.endswith('.cs') else 'TextScriptImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n' if path.endswith('.json') else 'AssemblyDefinitionImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n')
        outputs[path + '.meta'] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-pay-rebate:' + path).hex + '\n' + importer).encode()
    outputs[FOLDER + '.meta'] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-pay-rebate:' + FOLDER).hex + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    receipt = dict(manifest=source.version, verified_code_inputs=proof,
        configuration=configuration,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        outputs={path:hashlib.sha256(raw).hexdigest() for path,raw in outputs.items()},
        adaptations=['Namespace and decoded-setting constructor.', 'Configuration and currency are explicit parameters; native method bodies retain all other statements.',
            'The agreed local cash total supplies starValue instead of server pay/refund dictionaries. Preserve native cumulative voucher and both-sex appearance awards; incremental claiming is a separate transaction.'],
        scope='Original cumulative voucher arithmetic, formula text and cumulative award generation. Durable incremental claims and native windows require separate integration.')
    return outputs, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    for name, raw in outputs.items():
        path = ROOT / name
        if args.verify:
            if not path.is_file() or path.read_bytes() != raw:
                raise ValueError('The native rebate port differs: ' + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    record = ROOT / RECEIPT
    if args.verify:
        if json.loads(record.read_bytes()) != receipt:
            raise ValueError('The native rebate port receipt differs')
    else:
        record.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Verified native cumulative rebate arithmetic and formula formatting.')


if __name__ == '__main__':
    main()
