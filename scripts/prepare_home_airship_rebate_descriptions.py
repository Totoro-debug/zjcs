"""Recover the original airship recharge-rebate description from its native text binding."""
import argparse
import hashlib
import json

from official_apk import Apk, ROOT
from current_component_schemas import CurrentSchemas
from prepare_map16_story_source import decode_localization
from UnityPy.classes import PPtr


BUNDLE = 'defaultpackage_assets_prefabs_ui_pay_topuprebate.bundle'
ADDRESS = 'Assets/Prefabs/UI/Pay/TopUpRebate/TopUpRebatePanel.prefab'
DOCUMENT = 'docs/settings/commerce/commerce.md'
RECEIPT = 'assets/reference/home-airship-rebate-descriptions-source-manifest.json'
START = '<!-- OFFICIAL_REBATE_DESCRIPTION_START -->'
END = '<!-- OFFICIAL_REBATE_DESCRIPTION_END -->'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def recover():
    with Apk.current() as apk:
        schemas = CurrentSchemas()
        roots = [pointer.deref() for path, pointer in apk.container(BUNDLE) if path == ADDRESS]
        if len(roots) != 1:
            raise ValueError('Resolve the original recharge-rebate panel')
        components = [row.component.deref() for row in roots[0].read().m_Component]
        controllers = [obj for obj in components if obj.type.name == 'MonoBehaviour'
                       and obj.read(check_read=False).m_Script.read().m_ClassName == 'TopUpRebatePanel']
        if len(controllers) != 1:
            raise ValueError('Resolve the original recharge-rebate controller')
        controller = controllers[0]
        fields = schemas.read(controller)
        text = PPtr(**fields['mRuleText'], assetsfile=controller.assets_file).deref()
        key = schemas.read(text)['myKey']
        if key != 'pay_top_up_rebate_write_to_player':
            raise ValueError('Review the original recharge-rebate description binding')
        values, localization = decode_localization(apk, {key}, {key})
        original = values[key]
        paths = [apk.source.prepared_path / 'official-code/client-source' / name for name in (
            'TopUpRebatePanel.cs', 'PayRebateTakePanel.cs', 'PayRebateConfirmTakeDialog.cs')]
        code = apk.source.verify_code_files(paths)
        inputs = {path: sha((ROOT / path).read_bytes()) for path in (
            'scripts/prepare_home_airship_rebate_descriptions.py', 'scripts/current_component_schemas.py',
            'scripts/prepare_map16_story_source.py')}
        proof = dict(manifest=apk.version, inputs=inputs, verified_code_inputs=code,
                     localization_sources=localization, schemas=schemas.records,
                     controller=dict(apk.provenance(controller), payload_sha256=sha(controller.get_raw_data())),
                     text_binding=dict(apk.provenance(text), payload_sha256=sha(text.get_raw_data()), field='mRuleText'),
                     description=dict(document=DOCUMENT, key=key, text_sha256=sha(original.encode('utf8'))),
                     scope='Original native text binding and verbatim description only; single-player rules remain separate.')
        return original, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    original, proof = recover()
    block = START + '\n' + '\n'.join('> ' + line if line else '>' for line in original.split('\n')) + '\n' + END
    path = ROOT / DOCUMENT
    content = path.read_text(encoding='utf8')
    if START in content or END in content:
        if content.count(START) != 1 or content.count(END) != 1 or content.index(START) >= content.index(END):
            raise ValueError('Review the existing original-description section')
        before, tail = content.split(START)
        _, after = tail.split(END)
        expected = before + block + after
    else:
        anchor = '单机版从接入后成功提交的本地模拟现金订单累计充值统计'
        if content.count(anchor) != 1:
            raise ValueError('Review the recharge-rebate document section')
        expected = content.replace(anchor, '### 原始说明\n\n' + block + '\n\n### 单机适配\n\n' + anchor)
    if args.verify:
        if content != expected:
            raise ValueError('The documented description differs from the original native text')
        prior = json.loads((ROOT / RECEIPT).read_bytes())
        if prior != proof:
            raise ValueError('The recorded description source differs')
        print('Verified the exact original recharge-rebate description and its native binding.')
        return
    path.write_text(expected, encoding='utf8', newline='\n')
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed the original recharge-rebate description; single-player decisions preserved.')


if __name__ == '__main__':
    main()
