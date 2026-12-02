"""Port the original treasure fragment dialog with explicit existing player services."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_partner_input_dialog import metadata
from prepare_pet_score_chest_preview import original_method
from prepare_treasure_detail_controls import HEADER, adapt

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePromoteUI/TreasurePieceDialog.cs'
RECEIPT = ROOT / 'assets/reference/treasure-piece-controls-source-manifest.json'


def build():
    source = OfficialSource(); original = source.prepared_path / 'official-code/client-source/TreasurePieceDialog.cs'
    inputs = source.verify_code_files([original]); text = adapt(original.read_text('utf-8-sig'))
    declaration = 'public class TreasurePieceDialog : UIBase, IItemDetailDialog\n{'
    text = text.replace(declaration, declaration + '''
    private ITreasureDetailServices Services;
    private ITreasurePieceDialogServices Pieces;
    public void Configure(ITreasureDetailServices services, ITreasurePieceDialogServices pieces)
    {
        Services=services??throw new ArgumentNullException(nameof(services));
        Pieces=pieces??throw new ArgumentNullException(nameof(pieces));
        mTreasureProps.Configure(services);
    }
''')
    for old, new in (
        ('private ItemInfo mItemInfo;', 'private IProfessionItemInfo mItemInfo;'),
        ('private ITreasurePropProvider mPropProvider;', 'private ITreasurePropProvider mPropProvider;'),
        ('MeManager.MainPlayer.OnItemCountUpdate', 'Services.Icons.OnItemCountUpdate'),
        ('MeManager.MainPlayer != null', 'Services?.Icons?.PlayerAvailable == true'),
        ('Parsers.Instance.ItemInfoParser.Get(itemId)', 'Pieces.GetItemInfo(itemId)'),
        ('Formula.GetTreasureIdByPieceId(', 'Pieces.GetTreasureIdByPieceId('),
        ('Parsers.Instance.TreasureInfoParser.Get(', 'Services.GetTreasure('),
        ('new TreasureDummyPropProvider(Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId))',
         'new TreasureDummyPropProvider(Services.Tables,Services.Player,Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId))'),
        ('MeManager.MainPlayer.GetItemById(', 'Services.GetItemById('),
        ('MeManager.MainPlayer.GetItemAmount(', 'Services.GetItemAmount('),
        ('TreasureCalcPropData.CreateCalcPropDataByFinalLevelAndBaseLevel(finalLevel, mPropProvider.BaseLevel())',
         'TreasureCalcPropData.CreateCalcPropDataByFinalLevelAndBaseLevel(Services.Tables,finalLevel,mPropProvider.BaseLevel())'),
        ('self.GetElementPropInfo(MeManager.MainPlayer,', 'Services.Properties.GetElementPropInfo(self,Services.Player,'),
        ('ElementPropItem.Init(elementPropInfo.Item1,', 'ElementPropItem.Init((ProfessionPropertyType)elementPropInfo.Item1,'),
        ('TreasureUpgradeInfo treasureUpgradeInfo = Parsers.Instance.TreasureUpgradeInfoParser.Get(treasureInfo.ItemInfo.Quality, 0);',
         'TreasurePieceMergeRule treasureUpgradeInfo = Pieces.GetMergeRule(Services.GetQuality(treasureInfo.ClassId));'),
        ('MathUtils.Clamp(', 'Mathf.Clamp('), ('Parsers.GameSettings.MoneyId', 'Pieces.MoneyId'),
        ('Services.GetItemById(treasureInfo.ClassId).GetItemParamTreasure().Star', 'Services.GetState(Services.GetItemById(treasureInfo.ClassId)).Star'),
        ('itemById.GetItemParamTreasure().Star', 'Services.GetState(itemById).Star'),
        ('Parsers.Instance.TreasureUpgradeInfoParser.GetStarUpPiece(', 'Pieces.GetStarUpPiece('),
        ('treasureInfo.StarMax', 'Pieces.GetMaxStar(treasureInfo.ClassId)'),
        ('BroadcastManager.ShowErrText(1109, null, false)', 'Services.ShowError(1109)'),
        ('AwardSourceData sourceData', 'object sourceData')):
        if old not in text: raise ValueError('Review original fragment dialog binding: ' + old)
        text = text.replace(old, new)
    for signature, replacement in (
        ('private void OnActivateBtnClicked()', '''private void OnActivateBtnClicked()
    {
        int treasureIdByPieceId=Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId);
        Pieces.MergeTreasure(treasureIdByPieceId,()=>Services.Close(gameObject));
    }'''),
        ('private void OnTrainBtnClicked()', '''private void OnTrainBtnClicked()
    {
        int treasureIdByPieceId=Pieces.GetTreasureIdByPieceId(mItemInfo.ClassId);
        IProfessionItemData treasureItem=Services.GetItemById(treasureIdByPieceId);
        if(treasureItem==null){Services.ShowError(1109);return;}
        Services.PopupPromote(this,treasureItem,null);
    }''')):
        text = text.replace(original_method(text, signature), replacement)
    start = text.index('\n\t\tGLoggerErrorInterpolatedStringHandler message')
    end = text.index('\n\t}', start)
    text = text[:start] + '\n\t\tUnityEngine.Debug.LogError("Unhandled original treasure piece state: "+currentStatus);' + text[end:]
    if any(word in text for word in ('Parsers.', 'MeManager.', 'ServiceProxy', 'WindowManager.', 'GetItemParamTreasure')):
        raise ValueError('Unbound original fragment dialog dependency')
    ports = '''
public sealed class TreasurePieceMergeRule
{
    public long PieceCount;
    public Dictionary<int,long> Materials;
}
public interface ITreasurePieceDialogServices : ITreasurePieceServices
{
    IProfessionItemInfo GetItemInfo(int id);
    TreasurePieceMergeRule GetMergeRule(Quality quality);
    int GetMaxStar(int id);
    long GetStarUpPiece(int id,int star);
    int MoneyId {get;}
    void MergeTreasure(int id,Action complete);
}
'''
    header=HEADER.replace('namespace Zjcs.Official.TreasureDetailUI {',
        'namespace Zjcs.Official.TreasurePromoteUI {\nusing Zjcs.Official.TreasureDetailUI;')
    header=header.replace('using Zjcs.Official.HomePlayerInfoUI;\n','').replace(
        'using IntroductionPopBtn=Zjcs.Official.HomePlayerInfoUI.HomeIntroductionPopBtn;\n','')
    raw = (header + ports + text + '\n}\n').encode()
    metadata(DEST)
    for path in (Path(__file__), ROOT / 'scripts/prepare_treasure_detail_controls.py',
                 ROOT / 'scripts/prepare_pet_score_chest_preview.py'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    outputs = {DEST.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest(),
               DEST.relative_to(ROOT).as_posix() + '.meta': hashlib.sha256(Path(str(DEST) + '.meta').read_bytes()).hexdigest()}
    receipt = (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        scope='Original fragment dialog initialization, dummy property preview, merge/rank/max/hidden states, progress bars, currency display, inventory subscription and native button order. Parser/player access uses existing local projections; merge and training requests use explicit durable transaction/window owners. Diagnostics are adapted.'), ensure_ascii=False, indent=2) + '\n').encode()
    return raw, receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--check', action='store_true'); args = parser.parse_args()
    raw, receipt = build()
    for path, value in ((DEST, raw), (RECEIPT, receipt)):
        if args.check:
            if path.read_bytes() != value: raise ValueError('Original fragment dialog port changed: ' + str(path))
        else: path.write_bytes(value)
    print('TREASURE_PIECE_CONTROLS_VERIFIED')
