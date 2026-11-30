"""Compare current native selector methods against their explicit dependency adapters."""
import hashlib
import re
from pathlib import Path
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from verify_current_npc_skill_grid import declaration


def methods(text):
    result = {}
    pattern = r'(?m)^\s*(?:public|private|protected)(?:\s+override)?\s+[\w<>, ().]+?\s+(\w+)\([^;\n]*\)\s*\n\s*\{'
    for match in re.finditer(pattern, text):
        start = text.index('{', match.start())
        depth, end = 1, start + 1
        while depth:
            depth += (text[end] == '{') - (text[end] == '}')
            end += 1
        name = match[1]
        if name in result:
            raise ValueError('Review overloaded native methods: ' + name)
        body = re.sub(r'//[^\n]*', '', text[start:end])
        result[name] = re.sub(r'\s+', '', body)
    return result


def verify(base):
    source = OfficialSource()
    client = source.prepared_path / 'official-code/client-source'
    comparisons = []
    for name in ('NpcAdventureSelectNpcDialog', 'NpcAdventureSelectNpcItem', 'SkillPanelMismatchRedDotItem'):
        original = client / (name + '.cs')
        source.verify_code_files([original])
        text = original.read_text('utf-8-sig')
        adapted = base / (name + '.cs')
        actual = methods(adapted.read_text('utf-8-sig'))
        exceptions = set()
        if name == 'NpcAdventureSelectNpcDialog':
            text = text.replace('mInviteInfo.MaxPlayer', 'mMaximumPlayers').replace(
                'mInviteInfo = Parsers.Instance.PlayerRobotInviteParser.Get(RobotInvitePlayType.NpcAdventure);',
                'mMaximumPlayers = Bindings.MaximumPlayers;').replace(
                '(playerBriefInfo.TargetData as NpcTargetData).NpcClassId', 'playerBriefInfo.NpcClassId').replace(
                '((Component)transform).GetComponent<NpcAdventureSelectNpcItem>().Init(index, flag, playerBriefInfo, mSelectction);',
                'var item = ((Component)transform).GetComponent<NpcAdventureSelectNpcItem>();\nitem.Bind(Bindings);\nitem.Init(index, flag, playerBriefInfo, mSelectction);').replace(
                'WindowManager.Instance.Close(((Component)this).gameObject);',
                'Bindings.Close(((Component)this).gameObject);')
            exceptions.add('OnClickConfirmBtn')
            required = 'Bindings.CommitAssistSelection(mSelectedNpcIds,()=>{mConfirmAction?.Invoke(mSelectedNpcIds);CloseWindow();});'
            if actual['OnClickConfirmBtn'] != '{' + required + '}':
                raise ValueError('Retain save-success, native callback and close order')
        elif name == 'NpcAdventureSelectNpcItem':
            replacements = {
                '(mBriefInfo.TargetData as NpcTargetData).NpcClassId': 'mBriefInfo.NpcClassId',
                'Parsers.Instance.NpcInfoParser.Get(npcClassId)': 'Bindings.NpcInfo(npcClassId)',
                'Disposable.AddTo<AssetOperationHandle<Sprite>>': 'Disposable.AddTo<INpcSelectionSpriteLease>',
                'ResourceLoader.LoadSprite(': 'Bindings.LoadSprite(',
                'ResourceLoader.LoadAssetByGuid<Sprite>(': 'Bindings.LoadSpriteByGuid(',
                'PlayerNpcDataWrap byNpcClassId = MeManager.MainPlayer.NpcManager.GetByNpcClassId(npcClassId);': 'OwnedSelectionNpc byNpcClassId = Bindings.OwnedNpc(npcClassId);',
                '!MeManager.MainPlayer.IsFunctionLimit(FunctionType.PinNpc)': 'Bindings.CanPinNpc',
                'Settings.Value.GetProfessionData(mNpcInfo.TravelProfession).IconSpriteProxy.AssetGuid': 'Bindings.ProfessionIconGuid(mNpcInfo.TravelProfession)',
                'Parsers.GameSettings.DefaultSkillPlanOfInfoPanel': 'Bindings.DefaultSkillPlanOfInfoPanel',
                'Formula.Instance.CalcPlayerSkillSlotsCount(': 'Bindings.SlotsCount(',
                'BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_npc_adventure_npc_count_max_limit_tip"));': 'Bindings.SystemMessage("ui_npc_adventure_npc_count_max_limit_tip");',
            }
            for before, after in replacements.items():
                if before not in text:
                    raise ValueError('Review changed current item dependency: ' + before)
                text = text.replace(before, after)
        else:
            for before, after in {
                'MeManager.MainPlayer': 'Services.Player',
                'Parsers.GameSettings.SkillPlanMaxCount': 'Services.SkillPlanMaxCount',
                'Parsers.Instance.ProfessionBaseInfoParser.IsSkillAvailableForProfession(': 'Services.IsSkillAvailableForProfession(',
            }.items():
                text = text.replace(before, after)
        expected = methods(text)
        if set(actual) != set(expected) | ({'Bind'} if name != 'SkillPanelMismatchRedDotItem' else set()):
            raise ValueError('Retain every native selector method: ' + name)
        for method, body in expected.items():
            if method not in exceptions and actual[method] != body:
                raise ValueError('Retain native selector method body: ' + name + '.' + method)
        comparisons.append(dict(original=identity(original), port=identity(adapted),
            methods={method: hashlib.sha256(body.encode()).hexdigest() for method, body in expected.items()},
            request_adapter_methods=sorted(exceptions)))
    for name in ('Profession', 'EquipPos'):
        original = source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        source.verify_code_files([original])
        if declaration(original.read_text('utf-8-sig'), name) != declaration((base / (name + '.cs')).read_text('utf-8-sig'), name):
            raise ValueError('Retain current enum declaration: ' + name)
    return dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator=identity(Path(__file__).resolve()), controllers=comparisons,
        services=identity(base / 'NpcSelectionServices.cs'))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    verify(parser.parse_args().base.resolve())
    print('Verified complete current selector method coverage and explicit dependency substitutions.')
