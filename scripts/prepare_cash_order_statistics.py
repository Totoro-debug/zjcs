"""Verify selected native CNY prices for the local cash-order ledger."""
import argparse
import hashlib
import json
from pathlib import Path
from official_source import OfficialSource, ROOT
from official_apk import Apk
from official_tables import Constructors

RECEIPT = ROOT/'assets/reference/cash-order-statistics-source-manifest.json'


def build():
    source = OfficialSource()
    code = source.prepared_path/'official-code'
    paths = [code/'common-source/Common'/name for name in (
        'MoneyCostInfo.cs','MoneyCostInfoParser.cs','ECurrencyType.cs',
        'PayRebateUtils.cs','TopUpRebateSetting.cs')]
    with Apk.current() as apk:
        obj = apk.asset('config_luban','/money_cost.g.bytes')
        raw = obj.read().m_Script.encode('utf8','surrogateescape')
        constructors = Constructors(code)
        rows = constructors.table(raw,'TbMoneyCostInfo')
        selected = []
        for row in rows:
            cost, points, vouchers = row['CurrencyCost'][0],row['StartValueGet'][0],row['VoucherValue'][0]
            if cost < 0 or cost != int(cost) or points != cost or vouchers != cost:
                raise ValueError('Review changed native CNY price/point units: '+str(row['Id']))
            selected.append(dict(id=row['Id'],currencyCost=cost,startValue=points,voucherCost=vouchers))
        catalog = ROOT/'unity/Assets/Game/Resources/Commerce/commerce-runtime.json'
        legacy = json.loads(catalog.read_bytes())
        native = {row['id']:row for row in selected}
        for row in legacy['moneyCosts']:
            if row['id'] not in native or any(row[key] != native[row['id']][key] for key in ('currencyCost','startValue','voucherCost')):
                raise ValueError('The legacy commerce price differs from the current native CNY cost: '+str(row['id']))
        for name,text in constructors.sources.items():
            if not text: continue
            path = code/'common-source/Common'/(name+'.cs')
            if not path.exists(): path = code/'common-source/Common.LubanGen'/(name+'.cs')
            if path.is_file(): paths.append(path)
        proof = source.verify_code_files(sorted(set(paths)))
        configuration = dict(source=apk.provenance(obj),payload_sha256=hashlib.sha256(raw).hexdigest(),constructor='TbMoneyCostInfo')
    outputs = {}
    for name in ('unity/Assets/Game/Runtime/Offline/Commerce/OfflineCommerceTransaction.cs',
                 'unity/Assets/Game/Runtime/Offline/Commerce/OfflineCommerceSession.cs',
                 'unity/Assets/Game/Runtime/Offline/Commerce/OfflineCashRebateRules.cs',
                 'unity/Assets/Game/Runtime/Presentation/Commerce/CommerceFeatureRuntime.cs',
                 'unity/Assets/Game/Runtime/Offline/Progression/OfflineMainlineProgressSession.Ownership.cs',
                 'unity/Assets/Game/Runtime/Offline/Progression/OfflineMainlineProgressSession.Ownership.cs.meta',
                 'scripts/fixtures/cash_order_statistics_validation.cs',
                 'scripts/fixtures/cash_order_transaction_checks.cs',
                 'scripts/test_cash_order_statistics.ps1'):
        outputs[name] = hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    rebate_path=ROOT/'assets/reference/pay-rebate-calculator-source-manifest.json'
    rebate=json.loads(rebate_path.read_bytes())
    if rebate['manifest'] != source.version:
        raise ValueError('Use the selected native cumulative rebate awards')
    for relative,digest in rebate['outputs'].items():
        if hashlib.sha256((ROOT/relative).read_bytes()).hexdigest() != digest:
            raise ValueError('The selected native rebate module changed: '+relative)
    return dict(manifest=source.version,verified_code_inputs=proof,configuration=configuration,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        existing_catalog=dict(path=catalog.relative_to(ROOT).as_posix(),manifest=legacy['manifest'],sha256=hashlib.sha256(catalog.read_bytes()).hexdigest()),
        verified_current_cny_prices=selected,outputs=outputs,
        cumulative_rebate_source=dict(path=rebate_path.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(rebate_path.read_bytes()).hexdigest()),
        adaptations=['User-confirmed local statistics count only successful simulated cash orders after integration, including voucher purchases.',
            'CNY cash prices are verified against the selected native point units; 星眷 and legacy PaidOrders are not used to reconstruct historical cash.',
            'New statistics are saved with the commerce inventory transaction; voucher consumption preserves the separate original 星眷 behavior.',
            'User-confirmed subsequent cash orders may claim cumulative voucher differences. Native extra-item entitlements use independent persisted cumulative records so appearances are not issued again.',
            'Inventory and the complete rebate record commit atomically after comparing against the latest durable record. Ordinary purchases preserve other sessions\' latest rebate records; missing legacy item records mean none claimed.',
            'Confirmation reloads the complete durable commerce ledger and rejects obsolete offers. The profile transaction rejects conflicting purchase records; rebate and inventory-only writes preserve the latest purchase counters, claims and 星眷. Clock/mirror refresh never adds the already saved cash increment again.',
            'The commerce UI observes the complete state so an activation without inventory changes also refreshes its visible offer state. Zero-valued counter entries remain distinct from missing entries because periodic-card viewed status uses record presence.',
            'Native city features may bind the same actual profile owner after checking canonical save root and slot. A failed profile read or ownership check preserves the previous complete runtime context; successful purchases immediately update the selected owner\'s inventory snapshot.'],
        scope='Cash statistics and atomic local cumulative rebate claims, including native extra items. Original rebate windows and the complete building flow require separate acceptance.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    proof = build()
    if args.verify:
        if json.loads(RECEIPT.read_bytes()) != proof: raise ValueError('The cash-order statistics receipt differs')
    else: RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Verified current native CNY price bridge and local cash-order statistics bindings.')
