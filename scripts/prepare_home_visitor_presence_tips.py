"""Port the original visitor-presence graph condition using the common tip graph."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_visitor_views import replace

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeVisitorPresenceTips'
RECEIPT = ROOT / 'assets/reference/home-visitor-presence-tips-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original visitor-presence source')
    code = source.prepared_path / 'official-code'
    original = code / 'client-source/TipDotHomeHasNpcConditionNode.cs'
    blessing_original = code / 'client-source/TipDotHomeHasBlessingCardItemConditionNode.cs'
    inputs = source.verify_code_files([original, code / 'client-source/TipDotConditionNodeBase.cs',
        code / 'client-source/TipDotNodeBase.cs', code / 'common-source/Common/NpcType.cs', blessing_original,
        code / 'common-source/Common/ServerFunctionType.cs', code / 'common-source/Common/ActivityType.cs'])
    text = re.sub(r'(?m)^using [^\n]+;\n|^\[MenuPath\([^\n]+\)\]\n', '', original.read_text('utf-8-sig'))
    text = replace(text, ', IFillable<TipDotNodeBase>', '')
    text = replace(text, 'public class TipDotHomeHasNpcConditionNode', '[Serializable]\npublic class TipDotHomeHasNpcConditionNode')
    text = replace(text, '\n{', '\n{\n    public IHomeVisitorPresenceTipServices Services { get; set; }')
    text = replace(text, 'HomeNpcDataManager.Instance', 'Services', 7)
    text = replace(text, 'HomeNpcDataBase', 'IHomeVisitorPresenceNpc', 2)
    text = replace(text, 'CloneableHelper.ThrowException(source == null, GetType().Name);',
        'throw new ArgumentException(GetType().Name, nameof(source));')
    text = replace(text, 'tipDotHomeHasNpcConditionNode.Fill(this);',
        'tipDotHomeHasNpcConditionNode.Fill(this);\n        tipDotHomeHasNpcConditionNode.Services = Services;')
    blessing = re.sub(r'(?m)^using [^\n]+;\n|^\[MenuPath\([^\n]+\)\]\n', '', blessing_original.read_text('utf-8-sig'))
    blessing = replace(blessing, ', IFillable<TipDotNodeBase>', '')
    blessing = replace(blessing, 'public class TipDotHomeHasBlessingCardItemConditionNode',
        '[Serializable]\npublic class TipDotHomeHasBlessingCardItemConditionNode')
    blessing = replace(blessing, '\n{', '\n{\n    public IHomeVisitorBlessingTipServices Services { get; set; }')
    for old, new in (('MeManager.MainPlayer', 'Services.MainPlayer'),
        ('ServerInfoManager.Instance', 'Services.ServerInfo'), ('ActivityDataManager.Instance', 'Services.Activities')):
        blessing = replace(blessing, old, new, blessing.count(old))
    blessing = replace(blessing, 'Player mainPlayer', 'IHomeVisitorBlessingTipPlayer mainPlayer')
    blessing = replace(blessing, 'mainPlayer.RelationshipData.GetRelationsCountByType(RelationType.Friend)',
        'mainPlayer.RelationshipData.FriendCount')
    blessing = replace(blessing, 'Parsers.Instance.HomeVisitBlessingCardInfoParser.GetAllCardItemIds()', 'Services.GetAllCardItemIds()')
    for old, new in (('PlayerItemDataWrap wrap', 'object wrap'), ('AwardSourceData data', 'object data'),
        ('HashSet<FunctionsDisabledKeyBase> set', 'object set'), ('RelationData obj', 'object obj')):
        blessing = replace(blessing, old, new)
    blessing = replace(blessing, 'ActivityData data', 'IHomeVisitorTipActivityData data')
    blessing = replace(blessing, 'new Action<ActivityData>', 'new Action<IHomeVisitorTipActivityData>', 4)
    blessing = replace(blessing, 'CloneableHelper.ThrowException(source == null, GetType().Name);',
        'throw new ArgumentException(GetType().Name, nameof(source));')
    blessing = replace(blessing, 'tipDotHomeHasBlessingCardItemConditionNode.Fill(this);',
        'tipDotHomeHasBlessingCardItemConditionNode.Fill(this);\n        tipDotHomeHasBlessingCardItemConditionNode.Services = Services;')
    if any(token in text + blessing for token in ('MeManager.', 'ServerInfoManager.', 'ActivityDataManager.', 'Parsers.', 'CloneableHelper.')):
        raise ValueError('Resolve the original visitor tip owner boundary')
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another visitor-presence edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-visitor-presence-tips:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for original_path, lowered in ((original, text), (blessing_original, blessing)):
        target = DEST / original_path.name
        write(target, ('// Selected original visitor tip condition; explicit local data owners.\n'
            'using System;\nusing Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.HomeSceneUiControls;\n'
            'using ServerFunctionType=Zjcs.Official.HomeVisitorPresenceTips.VisitorTipFunctionType;\n'
            'using ActivityType=Zjcs.Official.HomeVisitorPresenceTips.VisitorTipActivityType;\n'
            'namespace Zjcs.Official.HomeVisitorPresenceTips\n{\n' + lowered.strip() + '\n}\n').encode())
        meta(target)
    template = ROOT / 'scripts/templates/home_visitor_presence_tips/HomeVisitorPresenceTipServices.cs'
    for enum_name, member, expected in (('ServerFunctionType', 'HomeVisit', 118),
        ('ServerFunctionType', 'HomeBless', 119), ('ActivityType', 'ActivityHomeVisit', 38)):
        raw = (code / 'common-source/Common' / (enum_name + '.cs')).read_text('utf-8-sig')
        match = re.search(r'(?m)^\s*' + member + r'\s*=\s*(-?\d+)\s*[,\n]', raw)
        if not match or int(match[1]) != expected:
            raise ValueError('Recheck the selected original visitor tip enum: ' + enum_name + '.' + member)
    target = DEST / template.name
    write(target, template.read_bytes()); meta(target)
    target = DEST / 'Zjcs.Official.HomeVisitorPresenceTips.asmdef'
    write(target, (json.dumps(dict(name='Zjcs.Official.HomeVisitorPresenceTips', references=[
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.HomeSceneUiControls']), indent=2) + '\n').encode())
    meta(target)
    for path in (Path(__file__), template, ROOT / 'scripts/prepare_home_visitor_views.py',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeSceneUiControls/NpcType.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/TipDotConditionNodeBase.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / p for p in ('scripts/fixtures/home_visitor_presence_tips_validation.cs',
        'scripts/test_home_visitor_presence_tips.ps1', 'scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1', 'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1')]
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original NPC count guard, list order, AwardRetrieve exclusion, blessing-card gates, short-circuit order and every dirty event are retained.',
            'Only consumed function/activity enum identities cross the boundary, with their selected original numeric values; unused event payloads remain opaque.',
            'The common graph and NPC enum are reused. Global NPC data access becomes an explicit owner, retained by cloned nodes.'],
        scope='Original visitor-presence condition. Native graph ownership and complete scene behavior remain separate.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original visitor-presence condition:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
