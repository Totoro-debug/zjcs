"""Migrate complete original treasure summary and piece-list controllers."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT, OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelUI'
RECEIPT = ROOT / 'assets/reference/treasure-panel-controls-source-manifest.json'
TEMPLATE = ROOT / 'scripts/templates/treasure_panel/ITreasurePanelServices.cs'
SET_TEMPLATE = ROOT / 'scripts/templates/treasure_panel/ITreasureSetServices.cs'
NAMES = ('ITreasureTab', 'TreasureRow', 'TreasurePieceTab', 'TreasurePieceTabItem', 'TreasureSuitTab',
    'ItemIconTreasurePiecePanel', 'TreasureSortGroup', 'TreasureSortGroupItem', 'TreasureMultiLayerItem', 'TreasureSet')
REFERENCES = ['Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI',
    'Zjcs.Official.TreasureUI', 'Zjcs.Official.TreasureIconUI',
    'Zjcs.Official.TreasurePromoteUI', 'Zjcs.Official.TreasureDetailUI',
    'Zjcs.Official.ItemFilterListUI', 'Zjcs.Official.PartnersUI', 'Zjcs.Official.TreasureCultivation',
    'Zjcs.Official.World.NativeLabelUI', 'Zjcs.Official.HomeTipDots', 'Zjcs.Official.BattleSkillPlayables',
    'Zjcs.Official.TreasureSlotsUI', 'UniTask', 'Unity.ugui']


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def adapt(name, text):
    if name == 'TreasureSet':
        text = 'using Zjcs.Official.ItemFilterListUI;\n' + text
        text = text.replace('MeManager.MainPlayer.OnTreasureRefresh', 'Services.Icons.OnTreasureRefresh')
        text = text.replace('MeManager.MainPlayer.GetItemById(', 'Services.Icons.GetItemById(')
        text = text.replace('Formula.GetPieceIdByTreasureId(', 'Services.GetPieceIdByTreasureId(')
        text = text.replace('Formula.GetTreasureIdByPieceId(', 'Services.GetTreasureIdByPieceId(')
        text = text.replace('Parsers.Instance.ItemInfoParser.Get(classId).ItemType == ItemType.TreasurePiece', 'Services.IsTreasurePiece(classId)')
        for method in ('CanActivateTreasure', 'CanMergeTreasure'):
            text = re.sub(r'TreasureHelper\.' + method + r'\((\w+), MeManager.MainPlayer\)', r'Services.' + method + r'(\1)', text)
        text = re.sub(r'ServiceProxyBase<PlayerServiceProxyImpl>\.Instance\.OperPlayerTreasureActivate\(new PlayerTreasureActivateRequest\s*\{\s*Index = itemData.ItemIndex\s*\}\);',
            'Services.ActivateTreasure(id);', text)
        text = re.sub(r'ServiceProxyBase<PlayerServiceProxyImpl>\.Instance\.OperPlayerTreasureMerge\(new PlayerTreasureMergeRequest\s*\{\s*TreasureId = treasureIdByPieceId\s*\}\);',
            'Services.MergeTreasure(treasureIdByPieceId);', text)
        text = text.replace('go.GetComponent<TreasurePieceDialog>().ShowBtns();', 'Services.ShowPieceDialogButtons(go);')
        text = text.replace(': BaseMultiLayerItemSet', ': BaseMultiLayerItemSet, ITreasureSetActor', 1)
        position = text.index('\n{', text.index('class ')) + 2
        text = text[:position] + '''
    private ITreasureSetServices services;
    private ITreasureSetServices Services => services ?? throw new System.InvalidOperationException("Bind original treasure set services before activation.");
    public void ConfigureSet(ITreasureSetServices value) => services = value ?? throw new System.ArgumentNullException(nameof(value));
''' + text[position:]
    text = re.sub(r'^using Common;\s*$', '', text, flags=re.M)
    text = text.replace('internal class', 'public class')
    text = text.replace('MultiLanguageText', 'WorldMultiLanguageText')
    text = text.replace('PlayerItemDataWrap', 'IProfessionItemData')
    text = text.replace('MeManager.MainPlayer.GetItemById(', 'Services.Icons.GetItemById(')
    text = text.replace('MeManager.MainPlayer != null', 'Services.Icons.PlayerAvailable')
    text = text.replace('MeManager.MainPlayer.', 'Services.')
    text = text.replace('UIUtils.Instantiate(', 'Services.InstantiateItem(')
    text = text.replace('Object.op_Implicit((Object)(object)QualityImg)', '(bool)QualityImg')
    text = text.replace(': BaseSortGroup<', ': Zjcs.Official.PartnersUI.BaseSortGroup<')
    text = text.replace(': BaseSortGroupItem<', ': Zjcs.Official.PartnersUI.BaseSortGroupItem<')
    text = text.replace(': BaseMultiLayerItem', ': Zjcs.Official.ItemFilterListUI.BaseMultiLayerItem')
    if name in ('ITreasureTab', 'TreasureRow', 'TreasurePieceTabItem'):
        base = 'UIBase' if name == 'TreasurePieceTabItem' else 'MonoBehaviour'
        text = text.replace(': ' + base, ': ' + base + ', ITreasurePanelActor', 1)
        position = text.index('\n{', text.index('class ')) + 2
        visibility = 'protected' if name == 'ITreasureTab' else 'private'
        text = text[:position] + '''
    private ITreasurePanelServices services;
    VISIBILITY ITreasurePanelServices Services => services ?? throw new System.InvalidOperationException("Bind original treasure panel services before activation.");
    public void Configure(ITreasurePanelServices value) => services = value ?? throw new System.ArgumentNullException(nameof(value));
'''.replace('VISIBILITY', visibility) + text[position:]
    if any(value in text for value in ('MeManager.', 'UIUtils.', 'using Common;')):
        raise ValueError('Unbound original treasure list dependency: ' + name)
    return ('// Original treasure list controller; explicit local player and factory ports.\n'
        'using Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\n'
        'using Zjcs.Official.TreasureUI;\nusing Zjcs.Official.TreasurePromoteUI;\n'
        'using Zjcs.Official.TreasureDetailUI;\n'
        'namespace Zjcs.Official.TreasurePanelUI\n{\n' + text + '\n}\n').encode()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    proof = source.prepared_path / 'code-manifest.json'
    decompiled = source.prepared_path / 'client-decompilation-manifest.json'
    decoded = json.loads(proof.read_bytes())
    archive = json.loads(decompiled.read_bytes())
    if decoded['manifest'] != source.version or archive['manifest'] != source.version:
        raise ValueError('Original treasure panel source identity differs')
    archived = {row['path']: row['sha256'] for project in archive['projects'] for row in project['files']}
    inputs = [proof, decompiled, TEMPLATE, SET_TEMPLATE, Path(__file__)]
    for name in ('Assembly-CSharp.dll', 'Console.dll'):
        path = code / 'managed/decoded' / name
        if sha(path.read_bytes()) != decoded['assemblies'][name]['decoded_sha256']:
            raise ValueError('Original treasure panel assembly differs: ' + name)
        inputs.append(path)
    outputs = {}
    for name, relative in [(name, 'client-source/' + name + '.cs') for name in NAMES] + [
            ('TreasureSortType', 'client-source/TreasureSortType.cs')] + [
            (name, 'common-source/Common/' + name + '.cs') for name in ('TreasureRowData', 'TreasureTabCatalog')]:
        path = code / relative
        if sha(path.read_bytes()) != archived[path.relative_to(ROOT).as_posix()]:
            raise ValueError('Original decompiled treasure panel source changed: ' + name)
        inputs.append(path)
        text = path.read_text('utf-8-sig')
        raw = adapt(name, text) if name in NAMES or name == 'TreasureSortType' else text.replace(
            'namespace Common;', 'namespace Zjcs.Official.TreasurePanelUI\n{').encode() + b'\n}\n'
        outputs[DEST / (name + '.cs')] = raw
    outputs[DEST / TEMPLATE.name] = TEMPLATE.read_bytes()
    outputs[DEST / SET_TEMPLATE.name] = SET_TEMPLATE.read_bytes()
    assembly = DEST / 'Zjcs.Official.TreasurePanelUI.asmdef'
    outputs[assembly] = (json.dumps(dict(name='Zjcs.Official.TreasurePanelUI', references=REFERENCES), indent=2) + '\n').encode()
    for path in list(outputs):
        token = hashlib.md5(('zjcs:treasure-panel:' + path.name).encode()).hexdigest()
        importer = 'MonoImporter' if path.suffix == '.cs' else 'AssemblyDefinitionImporter'
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\n' + importer + ':\n  externalObjects: {}\n').encode()
    outputs[Path(str(DEST) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:treasure-panel:folder').hexdigest() +
        '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    record = dict(manifest=source.version, inputs={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in inputs},
        outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
        adaptations=['Preserve complete summary/piece-list and row bodies, serialized fields, list aliasing, icon setup order, pool lifetime and player event cleanup.',
            'Reuse original shared loop scroll, title, icon, detail and promotion controls through explicit local player/factory ports.'])
    outputs[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    prior = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if path.is_file() and path.read_bytes() == raw:
            continue
        if check:
            raise ValueError('Treasure panel output differs: ' + str(path))
        if path != RECEIPT and path.exists() and sha(path.read_bytes()) != prior.get('outputs', {}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another treasure panel edit: ' + str(path))
    if not check:
        stage = ROOT / 'output/validation' / ('treasure-panel-write-' + uuid.uuid4().hex)
        stage.mkdir(parents=True)
        (stage / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))), 'utf8')
        payload = stage / 'assets'
        payload.mkdir()
        for path, raw in outputs.items():
            if path == RECEIPT or not path.is_relative_to(DEST):
                continue
            target = payload / path.relative_to(DEST)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        if not DEST.exists():
            payload.rename(DEST)
        else:
            for path, raw in outputs.items():
                if path.is_relative_to(DEST) and (not path.exists() or path.read_bytes() != raw):
                    (payload / path.relative_to(DEST)).replace(path)
        for path in (Path(str(DEST) + '.meta'), RECEIPT):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(outputs[path])
    print('Verified original treasure summary/piece controllers and decompiled source identities', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
