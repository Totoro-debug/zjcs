"""Port the selected current official skill/damage EC presentation classes."""
import hashlib
import json
from pathlib import Path
import re

from official_source import OfficialSource, ROOT
from prepare_battle_scene_appearance_runtime import meta, write_changed


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def replace(text, before, after):
    assert text.count(before) == 1, ('Current client boundary changed', before)
    return text.replace(before, after)


def auxiliary_views(code, folder):
    records = []
    for name in ('IPlayableOverrideHost', 'SkillPlayableOverrideHost', 'ECPlayableOverrideView',
                 'ECFightHitChainedView', 'ApplyOnStopClearTrail'):
        original = code / 'client-source' / (name + '.cs')
        text = original.read_text('utf-8-sig').replace('using Common;\n', '').replace('using GameFramework;\n', '')
        if name == 'IPlayableOverrideHost':
            text = replace(text, 'EcEntity GetSourceEntity(EcEntity host);',
                           'MyEntity GetSourceEntity(ECViewEntityData host, IFightSkillViewServices services);')
        elif name == 'SkillPlayableOverrideHost':
            text = replace(text, 'EcEntity GetSourceEntity(EcEntity host)',
                           'MyEntity GetSourceEntity(ECViewEntityData host, IFightSkillViewServices services)')
            text = replace(text, 'host.Container.GetEntity(component.SrcEntityId)',
                           'services.GetEntity(component.SrcEntityId)')
        elif name == 'ECPlayableOverrideView':
            text = replace(text, 'ECPlayableOverrideView : ECViewBase',
                           'ECPlayableOverrideView : BattlePlayableOverrideView')
            text = text.replace('[SubclassSelector]\n\t', '')
            text = text.replace('EcEntity', 'ECViewEntityData')
            text = replace(text, 'public GameObject Resolve(', 'public override GameObject Resolve(')
            text = replace(text, 'mHost.GetSourceEntity(hostEntity)', 'mHost.GetSourceEntity(hostEntity, ViewServices)')
            text = replace(text, 'ECViewEntityData sourceEntity =', 'MyEntity sourceEntity =')
            text = replace(text, 'private int GetStatusStack(ECViewEntityData source)',
                           'private int GetStatusStack(MyEntity source)')
            text = replace(text, 'FightStatusAgentComponent component = source.GetComponent<FightStatusAgentComponent>();',
                           'FightHitSourceStatusAgent component = StatusServices.GetSourceStatusAgent(source);')
            text = text.replace('KeyValuePair<ECViewEntityDataIdentifier, FightStatusComponent>',
                                'KeyValuePair<EcEntityIdentifier, FightHitSourceStatus>')
            text = text.replace('FightStatusComponent value', 'FightHitSourceStatus value')
            text = replace(text, '\tprivate MyEntity mRoot;',
                           '\tpublic IFightSkillViewServices ViewServices { get; set; }\n'
                           '\tpublic IFightPlayableOverrideStatusServices StatusServices { get; set; }\n\n'
                           '\tprivate MyEntity mRoot;')
        elif name == 'ECFightHitChainedView':
            text = replace(text, 'GridGroundComponent component = mHitEntity.myContainer.MyRootEntity.Entity.GetComponent<GridGroundComponent>();',
                           'IFightHitViewServices component = ViewServices;')
            text = replace(text, 'mHitEntity.myContainer.ToWorldPos(', 'ViewServices.ToWorldPos(')
            text = text.replace('BattleFormula.Instance.', 'FightHitViewFormula.')
        start = text.index('public ')
        # Keep the host's original Serializable attribute inside the namespace.
        if '[Serializable]\n' in text[:start]:
            start = text.index('[Serializable]\n')
        body = text[start:]
        if name in ('ECPlayableOverrideView', 'ECFightHitChainedView'):
            body = '[System.Serializable]\n' + body
        imports = ('// Current official managed view; see current-battle-ec-views source receipt.\n'
                   'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\n'
                   'using Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.StoryPlayables;\n'
                   'using Zjcs.Official.StoryFollowBone;\n'
                   'using Zjcs.Official.World.NativeTerrain.Common;\n')
        target = folder / (name + '.cs')
        write_changed(target, re.sub(r'(?m)[ \t]+$', '', imports + text[:start] + 'namespace Zjcs.Official.BattleSkillPlayables\n{\n' + body + '\n}\n'))
        meta(target)
        records.append(dict(original=identity(original), runtime=identity(target), metadata=identity(Path(str(target) + '.meta'))))
    return records


def supporter_views(code):
    from prepare_unity_story_playable_runtime import logging_adapter
    records = []
    namespace = 'Zjcs.Official.EntityViewPlayables'
    folder = ROOT / 'unity/Assets/Game/Runtime/Official/EntityViewPlayables'
    for name in ('ECPlayableSupporterView', 'IECPlayableSupporter',
                 'ECPlayableBaseHandler', 'ECPlayableBaseHandlerData'):
        original = code / 'client-source' / (name + '.cs')
        text = original.read_text('utf-8-sig')
        text = re.sub(r'(?m)^using (?:Common|GameFramework|Framework(?:\.[\w.]+)?);\n', '', text)
        text = re.sub(r'(?m)^\s*\[Inject\]\n', '\n', text)
        text = text.replace('private IMyPlayableManager MyPlayableManager { get; set; }',
                            'public IMyPlayableManager MyPlayableManager { get; set; }')
        text = text.replace('private IServiceProvider ServiceProvider { get; set; }',
                            'public IServiceProvider ServiceProvider { get; set; }')
        text = text.replace('EcEntity EcEntity', 'ECViewEntityData EcEntity')
        text, _ = logging_adapter(text)
        text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
        declaration = re.search(r'(?m)^(?:\[Serializable\]|public (?:abstract )?(?:class|interface))', text)
        assert declaration, name
        body = text[declaration.start():]
        if name == 'ECPlayableSupporterView':
            body = '[System.Serializable]\n' + body
        imports = ('// Current official entity playable support; see current-battle-ec-views receipt.\n'
                   'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\n'
                   'using Zjcs.Official.StoryPlayables;\nusing Zjcs.Official.StorySourceFade;\n'
                   'using Zjcs.Official.StoryPlayableManager;\n')
        target = folder / original.name
        write_changed(target, imports + text[:declaration.start()] + 'namespace ' + namespace + '\n{\n' + body + '\n}\n')
        metadata = Path(str(target) + '.meta')
        metadata.write_bytes(metadata.read_bytes().replace(b'\r\n', b'\n'))
        records.append(dict(original=identity(original), runtime=identity(target), metadata=identity(metadata)))
    return records


def shared_stop_base(code):
    original = code / 'game-framework-source/GameFramework/ApplyOnStop.cs'
    runtime = ROOT / 'unity/Assets/Game/Runtime/Official/StoryFollowBone/ApplyOnStop.cs'

    def class_body(path):
        text = path.read_text('utf-8-sig')
        start = text.index('public class ApplyOnStop')
        opening = text.index('{', start)
        end, depth = opening + 1, 1
        while depth:
            depth += (text[end] == '{') - (text[end] == '}')
            end += 1
        return re.sub(r'\s+', ' ', text[start:end]).strip()

    assert class_body(original) == class_body(runtime), 'Review the shared official playable-stop lifecycle'
    return dict(original=identity(original), runtime=identity(runtime),
                class_body_sha256=hashlib.sha256(class_body(original).encode('utf-8')).hexdigest())


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    proof = json.loads((code.parent / 'code-manifest.json').read_bytes())
    assembly = code / 'managed/decoded/Assembly-CSharp.dll'
    assert identity(assembly)['sha256'] == proof['assemblies'][assembly.name]['decoded_sha256']
    folder = ROOT / 'unity/Assets/Game/Runtime/Official/BattleSkillPlayables'
    records = []
    for name in ('ECFightSkillView', 'ECFightDamageView', 'ECFightHitView'):
        original = code / 'client-source' / (name + '.cs')
        text = original.read_text(encoding='utf-8-sig')
        text = re.sub(r'(?m)^using (?:Common|Framework.DependencyInjection|GameFramework);\n', '', text)
        text = replace(text, '[Inject]\n\tprivate IMyPlayableManager MyPlayableManager { get; set; }',
                       'public IMyPlayableManager MyPlayableManager { get; set; }\n'
                       '\tpublic IFightSkillViewServices ViewServices { get; set; }')
        text = text.replace('ECPlayableOverrideView', 'BattlePlayableOverrideView')
        text = text.replace('mSkillRoot.myContainer.GetEntity(', 'ViewServices.GetEntity(')
        text = text.replace('myContainer.GetEntity(', 'ViewServices.GetEntity(')
        if name != 'ECFightHitView':
            root_field = 'mSkillRoot' if name == 'ECFightSkillView' else 'mDamageEntity'
            text = replace(text, root_field + '.GetECView<BattlePlayableOverrideView>()',
                           'CurrentFightViewLookup.GetOverride(' + root_field + ')')
        if name == 'ECFightSkillView':
            text = replace(text, 'mInterruptSubscription = mSkillComponent.OnInterruped.Subscribe(OnSkillInterrupted);',
                           'mSkillComponent.OnInterruped += OnSkillInterrupted;\n'
                           '\t\t\t\tmInterruptSubscription = new CurrentFightViewSubscription(() => mSkillComponent.OnInterruped -= OnSkillInterrupted);')
            text = replace(text, 'GridTransformComponent component = GetComponent<GridTransformComponent>();',
                           'ECGridTransformData component = GetComponent<ECGridTransformData>();')
            text = replace(text, 'GridGroundComponent component = mSkillRoot.myContainer.MyRootEntity.Entity.GetComponent<GridGroundComponent>();',
                           'IFightSkillViewServices component = ViewServices;')
        elif name == 'ECFightDamageView':
            text = replace(text, 'public EcEntity Entity => mEntity;', 'public ECViewEntityData Entity => mEntity;')
            text = replace(text, '((Component)entity).GetComponent<MyFightRoleFight>().FireDamageEvent(this);',
                           'var carrier = mDamageEntity.GetComponent<MyFightDamage>();\n'
                           '\t\tcarrier.myShowZeroDamage = mShowZeroDamage; carrier.myHideDamage = mHideDamage;\n'
                           '\t\tcarrier.myCommonPlayable = mCommonPlayable; carrier.myDamagePlayable = mDamagePlayable;\n'
                           '\t\tcarrier.myBlockPlayable = mBlockPlayable; carrier.myCritPlayable = mCritPlayable;\n'
                           '\t\tcarrier.myTriggerStatusPlayable = mTriggerStatusPlayable;\n'
                           '\t\t((Component)entity).GetComponent<MyFightRoleFight>().FireDamageEvent(carrier);')
            text = replace(text, 'FightSkillComponent skill = mDamageComponent.Skill;',
                           'MyEntity skillEntity = ViewServices.GetEntity(mDamageComponent.SkillId);\n'
                           '\t\tFightSkillComponent skill = skillEntity ? skillEntity.GetComponent<MyFightSkill>()?.Component : null;')
            text = replace(text, '((Component)entity2).GetComponent<MyFightRoleFight>().FireHitEvent(this);',
                           '((Component)entity2).GetComponent<MyFightRoleFight>().FireHitEvent(carrier);')
        else:
            text = text.replace('IFightSkillViewServices ViewServices', 'IFightHitViewServices ViewServices')
            text = text.replace('IFightHitDelayInfoProvider', 'IFightHitViewBinding')
            text = text.replace('IBattleFormulaHandler.SkillHitBaseDelayInfoProvider', 'FightHitViewFormula.SkillHitBaseDelayInfoProvider')
            text = text.replace('BattleFormula.Instance.', 'FightHitViewFormula.')
            text = text.replace('GridGroundComponent gridGround = mGridTransform.GridGround;',
                                'IFightSkillViewServices gridGround = ViewServices;')
            text = replace(text, 'mHitComponent.GridTransform.GridGround.GridToPos(grid)', 'ViewServices.GridToPos(grid)')
            text = replace(text, 'skillEntity.GetECView<ECFightSkillView>()', 'CurrentFightViewLookup.Get<ECFightSkillView>(skillEntity)')
            text = replace(text, 'mDelayInfoProvider?.GetDelayInfoProvider()', 'mDelayInfoProvider?.GetCurrentDelayInfoProvider()')
            text = replace(text, '\t\t\t\tmDelayCoroutine = StartCoroutine(DelayPlay());',
                           '\t\t\t\tmDelayInfoProvider?.GetCurrentDelayInfoProvider();\n\t\t\t\tmDelayCoroutine = StartCoroutine(DelayPlay());')
            text = replace(text, '\t\t\tmDelayCoroutine = 0L;\n\t\t\tDoAfterDelay();',
                           '\t\t\tmDelayCoroutine = 0L;\n'
                           '\t\t\tif (ViewServices is IFightHitViewArrivalDeferrer deferrer\n'
                           '\t\t\t\t&& deferrer.DeferHitView(mHitComponent.SkillId, mHitComponent.Entity.Id, DoAfterDelay)) yield break;\n'
                           '\t\t\tDoAfterDelay();')
            text = replace(text, '\t\tif ((Object)(object)mScopePlayable != (Object)null)\n\t\t{\n\t\t\tmScopeCoroutine',
                           '\t\t(ViewServices as IFightHitViewArrivalObserver)?.HitViewArrived(\n'
                           '\t\t\tmHitComponent.SkillId, mHitComponent.Entity.Id, mHitComponent.GridTransform.Pos, -1);\n'
                           '\t\tif ((Object)(object)mScopePlayable != (Object)null)\n\t\t{\n\t\t\tmScopeCoroutine')
            text = replace(text, '\t\tfloat num = 0f;', '\t\tfloat num = 0f;\n\t\tint scopeIndex = 0;')
            text = replace(text, '\t\t\tMyPlayableManager.Play(mScopePlayable, val, val);',
                           '\t\t\t(ViewServices as IFightHitScopeOriginObserver)?.HitScopeCreated(mHitComponent.Entity.Id, val);\n'
                           '\t\t\tMyPlayableManager.Play(mScopePlayable, val, val);\n'
                           '\t\t\t(ViewServices as IFightHitViewArrivalObserver)?.HitViewArrived(\n'
                           '\t\t\t\tmHitComponent.SkillId, mHitComponent.Entity.Id, grid, scopeIndex++);')
        start = text.index('public class ' + name)
        text = (text[:start] + 'namespace Zjcs.Official.BattleSkillPlayables\n{\n[System.Serializable]\n'
                + text[start:] + '\n}\n')
        imports = ('// Current official EC view; explicit entity/DI boundaries are recorded in its source receipt.\n'
                   'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityViews;\n'
                   'using Zjcs.Official.EntityLifecycle;\nusing Zjcs.Official.EntityTransformViews;\n'
                   'using Zjcs.Official.StoryPlayables;\nusing Zjcs.Official.StoryPlayableManager;\n'
                   'using Zjcs.Official.World.NativeTerrain.Common;\n')
        target = folder / (name + '.cs')
        write_changed(target, re.sub(r'(?m)[ \t]+$', '', imports + text))
        meta(target)
        records.append(dict(original=identity(original), runtime=identity(target), metadata=identity(Path(str(target) + '.meta'))))
    records.extend(auxiliary_views(code, folder))
    records.extend(supporter_views(code))
    receipt = ROOT / 'assets/reference/battle-animation/current-battle-ec-views-source-manifest.json'
    result = dict(manifest=source.version, assembly=identity(assembly), sources=records,
                  shared_stop_base=shared_stop_base(code),
                  boundaries=[identity(folder / (name + '.cs')) for name in
                              ('CurrentFightViewLookup', 'FightHitViewBindings', 'MyFightSkill', 'MyFightHitBase', 'MyFightDamage')]
                             + [identity(ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat' / (name + '.cs')) for name in
                                ('OfficialBattleCurrentViewBinding', 'OfficialBattleSkillEntityPlayback',
                                 'OfficialBattleHitEntityPlayback', 'OfficialBattleDamageEntityPlayback')],
                  generator=identity(Path(__file__)),
                  adaptation='Retain the complete current official EC view branches and order. Inject the existing entity/grid/playable ports; '
                             'adapt interruption subscription symmetrically and forward damage notifications through the existing typed event carrier. '
                             'Only explicitly restored current serialized EC views select this path; unknown managed view types remain rejected.')
    write_changed(receipt, json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print('Current official skill, hit and damage EC views migrated.')


def record_validation(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert (work / '.zjcs-validation.json').is_file()
    receipt = ROOT / 'assets/reference/battle-animation/current-battle-ec-views-source-manifest.json'
    proof = json.loads(receipt.read_bytes())
    assert proof['generator'] == identity(Path(__file__))
    for row in proof['sources']:
        runtime = ROOT / row['runtime']['path']
        staged = work / 'unity-project' / runtime.relative_to(ROOT / 'unity')
        normalize = lambda path: re.sub(r'(?m)[ \t]+$', '', path.read_text('utf-8-sig'))
        assert normalize(staged) == normalize(runtime), ('Tested view differs', runtime)
    results = {}
    for name, count in [('playable-override-result.json', 14), ('chained-hit-view-result.json', 9)]:
        result = json.loads((work / name).read_bytes())
        assert result == dict(passed=True, checks=count), name
        results[name.removesuffix('-result.json')] = result
    fixtures = []
    for source_name, compiled_name in [('current_playable_override_validation.cs', 'CurrentPlayableOverrideValidation.cs'),
                                       ('current_chained_hit_view_validation.cs', 'CurrentChainedHitViewValidation.cs')]:
        source = ROOT / 'scripts/fixtures' / source_name
        assert source.read_bytes() == (work / 'unity-project/Assets/Editor' / compiled_name).read_bytes()
        fixtures.append(identity(source))
    version = (work / 'unity-project/ProjectSettings/ProjectVersion.txt').read_text('utf-8-sig')
    proof['validation'] = dict(unity_version=re.search(r'(?m)^m_EditorVersion: (.+)$', version)[1],
        compiled_source_normalization='UTF-8, LF, ignore trailing line whitespace',
        fixtures=fixtures, results=results,
        scope='Actual Unity view classes and TrailRenderer API; injected shared state/grid/playback boundaries. '
              'Checks cover status-stack selection/fallbacks, chained anchor coordinates/mirroring/parameters/release, '
              'and original inactive-trail clearing, fade ordering and cached traversal. Native prefab imports are verified with their owning resources.')
    write_changed(receipt, json.dumps(proof, ensure_ascii=False, indent=2) + '\n')
    print('Recorded actual Unity view branch checks: 23')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record-validation', type=Path)
    args = parser.parse_args()
    if args.record_validation:
        record_validation(args.record_validation)
    else:
        build()
