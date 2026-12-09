"""Verify original cooking page contracts and explicit local service owners."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method

RECEIPT = ROOT / 'assets/reference/cooking-view-services-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    signatures = {
        'client-source/CookingPanel.cs': ['public void RefreshContent()', 'private void OnBtnClick()',
            'private bool HandleReward(', 'protected override void OnDisable()', 'private void PopupItemDetailDialogCallBack('],
        'client-source/CookingNewMarkManager.cs': ['private void PlayerUpdateHandler()',
            'private void MainPlayer_OnItemCountUpdate(', 'void ICookingNewMarkManager.RemoveNewMark(',
            'bool ICookingNewMarkManager.IsNew('],
        'common-source/ItemComparerBase.cs': ['public virtual int DefaultComparer(PlayerItemDataWrap',
            'protected int Comparer(PlayerItemDataWrap'],
        'common-source/Common/CookingInfo.cs': ['public bool CanMake(Player player)', 'public bool CanMake()'],
        'client-source/ItemUseEffect.cs': ['public virtual bool IsCanUse(', 'public virtual string GetUseBtnTextKey()'],
        'client-source/ItemUseEffectCookingFormula.cs': ['public override void UseItemImpl('],
    }
    inputs = source.verify_code_files([code / path for path in signatures])
    methods = {path: {signature: hashlib.sha256(original_method((code / path).read_text('utf-8-sig'), signature).encode()).hexdigest()
        for signature in wanted} for path, wanted in signatures.items()}
    for name in ('cooking-query-rules', 'cooking-ui-controls', 'item-merge-ui-controls', 'item-merge-view-services',
                 'cooking-effect-rules', 'current-cooking-effect-data', 'cooking-detail-data', 'cooking-formula-sources', 'cooking-item-sources', 'nation-shop-source-rules', 'home-award-panel-current'):
        proof = ROOT / ('assets/reference/' + name + '-source-manifest.json')
        if json.loads(proof.read_bytes())['manifest'] != source.version:
            raise ValueError('Bind the pinned cooking dependency: ' + name)
        inputs[proof.relative_to(ROOT).as_posix()] = sha(proof)
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    paths = [Path(__file__), ROOT / 'scripts/test_cooking_ui_controls.ps1',
        ROOT / 'scripts/fixtures/cooking_ui_controls_validation.cs', ROOT / 'scripts/fixtures/cooking_view_services_validation.cs',
        ROOT / 'scripts/test_cooking_detail_native.ps1', ROOT / 'scripts/prepare_cooking_detail_native_validation.py',
        ROOT / 'scripts/fixtures/cooking_detail_native_validation.cs', ROOT / 'scripts/fixtures/cooking_formula_native_validation.cs',
        ROOT / 'scripts/fixtures/cooking_award_native_services.cs']
    paths.extend(path for path in (runtime / 'Offline/CookingUI').iterdir() if path.is_file())
    for name in ('Offline/ProfessionUI/OfflineNativeInventoryView.cs', 'Offline/ProfessionUI/OfflineSceneItemIconContext.cs', 'Offline/ProfessionUI/OfflineInactiveUiFactory.cs',
                 'Offline/Cooking/OfflineCookingService.cs',
                 'Presentation/Home/OfflineCookingAwardPresenter.cs', 'Presentation/Home/OfflineHomeAwardPanel.cs',
                 'Presentation/Home/OfflineHomeAwardPanelServices.cs', 'Presentation/Home/OfflineHomeNativeLanguage.cs',
                 'Presentation/Home/Zjcs.Presentation.Home.asmdef'):
        paths.extend((runtime / name, runtime / (name + '.meta')))
    record = dict(manifest=source.version, inputs=inputs, methods=methods,
        runtime_bindings={path.relative_to(ROOT).as_posix(): sha(path) for path in paths},
        adaptations=[
            'The role owns actual inventory wrappers and transient new marks across native page service lifetimes; it must also own formula learning from other windows.',
            'CookingPanel uses the original default record comparer, with type, record quality and record ID descending.',
            'Original recipe CanMake checks the Always condition and material capacity; unlock qualification remains a separate query.',
            'Original cooking descriptions share the current effect data, skill-property calculator and permanent-property formula; the role supplies scope qualification.',
            'Cooking receipts reuse the original shared AwardPanel, item reveal sequence and close guard; opening/closing presentation never reapplies the saved reward.',
            'Committed local cooking updates original material IDs then output before source-specific award presentation and asynchronous request completion.',
            'Native page and detail scopes share inactive clone injection, preserving requested local/world transforms and binding pooled rows before Awake; the application supplies actual item detail, description, sound and window owners.',
            'Original formula popups retain per-window inactive binding scopes through native hide completion; the page requests ShowUseBtn only after original detail initialization.',
            'Original formula-use content commits learning on the existing role, publishes inventory/new-mark updates, then completes asynchronously before broadcasting the learned cooking name; native content owns its shared award subscription.'
        ], scope='Native cooking service and inactive page binding modules; full native page interaction and the complete furnace building remain separate.')
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Cooking view service provenance differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified original cooking view contracts:', sum(map(len, methods.values())), 'methods;', len(paths), 'local owner files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
