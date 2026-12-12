"""Decode the current creation widget layouts and their complete scalar curves."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

from official_apk import Apk, ROOT
from official_source import OfficialSource
from current_component_schemas import CurrentSchemas
from official_animation import mecanim_tracks
from prepare_official_panels import PanelExporter, unique_sibling_paths
from prepare_character_creation_group_icons import text_meta


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def image_alias_hash(receipt):
    aliases = [(row['key'], row['native']['identity'], row['native']['sha256'], row['path']) for row in receipt['sprites']]
    return sha(json.dumps(aliases, sort_keys=True, separators=(',', ':')).encode())


class CurrentCreationLayouts(PanelExporter):
    def __init__(self, apk):
        # The historical shared constructor intentionally rejects newer profiles.
        self.apk = apk
        self.schemas = self.ui_schemas = CurrentSchemas()
        for key in ('records', 'inputs', 'unsupported', 'material_inputs', 'layout_inputs',
                    'language_sources', '_sprites', '_mono_names'):
            setattr(self, key, {})
        self.resources = self.records
        self.source_records = self.inputs
        self._language = self._guid_paths = None
        self._guid_sprites = {}
        self.aliases = {}
        self.properties, self.material_properties, self.property_sources = set(), set(), {}
        self.components = {}

    def read_component(self, obj):
        key = obj.assets_file.name+':'+str(obj.path_id)
        if key not in self.components:
            name, _, _ = self.mono(obj)
            self.components[key] = name.rsplit('.', 1)[-1], self.schemas.read(obj)
        return self.components[key]

    def collect_property_sources(self, root):
        def walk(obj):
            go = obj.read()
            for pointer in go.m_Component:
                part = pointer.component.deref()
                if part.type.name == 'MonoBehaviour':
                    kind, fields = self.read_component(part)
                    for name, value in fields.items():
                        if isinstance(value, (int, float)):
                            self.properties.add(name)
                            self.property_sources.setdefault(name, []).append(dict(type=kind, source=self.input(part)))
                if part.type.name == 'MeshRenderer':
                    for pointer in part.read().m_Materials:
                        if not pointer.path_id:
                            continue
                        material = pointer.deref()
                        fields = material.read_typetree()
                        for name, _ in fields['m_SavedProperties']['m_Floats']:
                            self.material_properties.add(name)
                            self.property_sources.setdefault('material.'+name, []).append(dict(source=self.input(material)))
            for pointer in self._transform_component(obj).read().m_Children:
                walk(pointer.read().m_GameObject.deref())
        walk(root)
        hashes = {}
        for name in self.properties:
            code = zlib.crc32(name.encode())
            if code in hashes and hashes[code] != name:
                raise ValueError('Original scalar property hash collision')
            hashes[code] = name

    def sprite(self, pointer):
        obj = pointer.deref() if hasattr(pointer, 'deref') else pointer
        identity = obj.assets_file.name+':'+str(obj.path_id)
        if identity not in self.aliases:
            raise ValueError('Migrate the newly referenced original Sprite first: '+identity)
        value = obj.read()
        self.input(obj)
        return dict(file=self.aliases[identity], name=value.m_Name,
                    width=value.m_Rect.width, height=value.m_Rect.height,
                    border=[getattr(value.m_Border, axis) for axis in 'xyzw'], ppu=value.m_PixelsToUnits,
                    pivot=[value.m_Pivot.x*value.m_Rect.width, value.m_Pivot.y*value.m_Rect.height])

    def _component_data(self, obj):
        if obj.type.name != 'MonoBehaviour':
            return super()._component_data(obj)
        kind, original = self.read_component(obj)
        fields = dict(original)
        self.input(obj)
        # TMP serializes both its inherited Graphic colour and its text colour.
        if kind in ('TextMeshProUGUI', 'TextMeshPro'):
            fields.pop('m_Color', None)
        mapped = 'Image' if kind in ('MirrorImage', 'SlicedFilledImage') else 'GridLayoutGroup' if kind == 'LoopScrollGridLayoutGroup' else kind
        return mapped, fields, obj.get_raw_data()

    def clip(self, obj, path, tree=None):
        self.input(obj)
        result = super().clip(obj, path, tree)
        if result['unconverted_bindings']:
            tracks, duration, loop, unknown = mecanim_tracks(
                obj, tree, property_names=self.properties, scalar_material_property_names=self.material_properties)
            result.update(tracks=tracks, duration=duration, loop=loop, unconverted_bindings=unknown)
        if result['unconverted_bindings']:
            raise ValueError('Unresolved original creation curve: '+repr(result['unconverted_bindings']))
        return result

    def ui_node(self, obj, path=''):
        self.input(obj)
        transform = self._transform_component(obj)
        self.input(transform)
        node = super().ui_node(obj, path)
        parts = [pointer.component.deref() for pointer in obj.read().m_Component]
        node['scripts'] = [self.read_component(part)[0] for part in parts if part.type.name == 'MonoBehaviour']
        if 'RawImage' in node['scripts'] and not any(kind in node['scripts'] for kind in ('Image', 'MirrorImage', 'SlicedFilledImage')):
            node.pop('image', None)
        node['transform_type'] = transform.type.name
        node['local_position'] = [getattr(transform.read().m_LocalPosition, axis) for axis in 'xyz']
        for pointer in obj.read().m_Component:
            part = pointer.component.deref()
            if part.type.name != 'MonoBehaviour':
                continue
            kind, fields = self.read_component(part)
            if kind == 'AspectRatioFitter':
                node['aspect_fitter'] = dict(mode=fields['m_AspectMode'], ratio=fields['m_AspectRatio'])
            elif kind == 'SafeArea':
                node['safe_area'] = [fields['PaddingTop'], fields['PaddingBottom']]
                node['safe_area_disable_top'] = bool(fields['DisableTopAdapt'])
                node['safe_area_disable_bottom'] = bool(fields['DisableBottomAdapt'])
            elif kind == 'ScrollRect':
                node['scroll'] = dict(horizontal=bool(fields['m_Horizontal']), vertical=bool(fields['m_Vertical']),
                                      sensitivity=fields['m_ScrollSensitivity'])
            elif kind == 'MirrorImage':
                node['image']['mirror'] = fields['m_mirrorType']
            elif kind == 'Mask':
                node['mask'] = True
                node['show_mask_graphic'] = bool(fields['m_ShowMaskGraphic'])
            elif kind == 'Toggle':
                node['toggle'] = True
            elif kind == 'LoopScrollGridLayoutGroup':
                node['grid'].update(flexible=bool(fields['mFlexible']),
                                    min_spacing=[fields['mMinSpacing'][axis] for axis in 'xy'],
                                    min_count=fields['mMinConstraintCount'], max_count=fields['mMaxConstraintCount'])
        return node


def decode(project):
    source = OfficialSource()
    destination = source.prepared_path/'character-creation/layouts'
    destination.mkdir(parents=True, exist_ok=True)
    result, consumed = {}, []
    with Apk.current() as apk:
        exporter = CurrentCreationLayouts(apk)
        for family, specs in [
            ('RuntimeUI', [('creation_root', 'prefabs_ui_createplayer', 'CreatePlayerPanel'),
                           ('diy_root', 'prefabs_ui_createplayer', 'CreatePlayerPanelDIYContent'),
                           ('confirm_root', 'prefabs_ui_confirmdialog', 'ConfirmDialog')]),
            ('TrialUI', [('creation_root', 'prefabs_ui_item', 'ItemIconAppendAppearance')])
        ]:
            path = project/'Assets/Official/CharacterCreation'/family/'native-sprites-source-manifest.json'
            receipt = json.loads(path.read_bytes())
            if receipt['manifest'] != source.version:
                raise ValueError('Migrate current image dependencies first: '+family)
            consumed.append(dict(path=path.relative_to(project).as_posix(), alias_sha256=image_alias_hash(receipt)))
            exporter.aliases = {row['native']['identity']: row['key'] for row in receipt['sprites']}
            roots = [(key, apk.asset(bundle, '/'+name+'.prefab')) for key, bundle, name in specs]
            for _, obj in roots:
                exporter.collect_property_sources(obj)
            panels = {}
            for key, obj in roots:
                root = exporter.ui_node(obj)
                unique_sibling_paths(root)
                panels[key] = dict(source=apk.provenance(obj), root=root)
                print('Decoded current creation layout:', root['name'], flush=True)
            result[family] = panels
        raw = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode('utf8')
        (destination/'layouts.json').write_bytes(raw)
        def count(node):
            return 1+sum(count(child) for child in node['children'])
        receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, completed=True,
                       scope='Original creation and trial widget hierarchy, typed fields and complete decoded curves; runtime binding and audio lifecycle are separate.',
                       nodes={family: sum(count(p['root']) for p in panels.values()) for family, panels in result.items()},
                       objects=exporter.inputs, property_sources=exporter.property_sources,
                       image_dependencies=consumed, layouts_sha256=sha(raw), generator_sha256=sha(Path(__file__).read_bytes()),
                       supporting_scripts={name: sha((ROOT/'scripts'/name).read_bytes()) for name in (
                           'prepare_official_city.py', 'prepare_official_panels.py', 'official_animation.py', 'current_component_schemas.py')})
        (destination/'source-manifest.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', 'utf8')
        print('Decoded current creation layouts:', receipt['nodes'], 'objects:', len(exporter.inputs), flush=True)


def install(project):
    source = OfficialSource()
    cache = source.prepared_path/'character-creation/layouts'
    origin_path = cache/'source-manifest.json'
    origin = json.loads(origin_path.read_bytes())
    raw = (cache/'layouts.json').read_bytes()
    if not origin['completed'] or origin['manifest'] != source.version or origin['layouts_sha256'] != sha(raw):
        raise ValueError('Current creation layout decoding is incomplete or changed')
    if origin['generator_sha256'] != sha(Path(__file__).read_bytes()):
        raise ValueError('Decode current layouts with the installed generator first')
    for dependency in origin['image_dependencies']:
        receipt = json.loads((project/dependency['path']).read_bytes())
        if image_alias_hash(receipt) != dependency['alias_sha256']:
            raise ValueError('Current image bindings changed after layout decoding')
    data = json.loads(raw)
    for family, name in [('RuntimeUI', 'runtime-ui.json'), ('TrialUI', 'trial-ui.json')]:
        relative = Path('Assets/Official/CharacterCreation')/family
        path = project/relative/name
        previous = path.read_bytes()
        layout = json.loads(previous)
        old = {node['path']: index for index, node in enumerate(layout['nodes'])}
        current = {}
        def walk(node):
            current[node['path']] = node
            for child in node['children']:
                walk(child)
        for panel in data[family].values():
            walk(panel['root'])
        if old.keys()-current.keys():
            raise ValueError('Review removed current creation widgets: '+repr(old.keys()-current.keys()))
        deferred = sorted(current.keys()-old.keys())
        allowed = {'/CreatePlayerPanel/Music', '/ConfirmDialog/SFX'} if family == 'RuntimeUI' else set()
        if set(deferred) != allowed:
            raise ValueError('Review newly added current creation widgets: '+repr(deferred))
        nodes = []
        for before in layout['nodes']:
            node = dict(current[before['path']])
            children = node.pop('children')
            node['child_ids'] = [old[child['path']] for child in children if child['path'] in old]
            for field in ('image', 'text', 'layout_element', 'layout', 'grid', 'aspect_fitter', 'size_fitter', 'scroll', 'safe_area'):
                node['has_'+field] = field in node
            node['has_canvas_group'] = 'alpha' in node
            node['alpha'] = node.get('alpha', 1)
            if family == 'TrialUI':
                for animation in node.get('animations', []):
                    for track in animation['tracks']:
                        track['keys'] = [dict(zip(('time', 'value', 'in_tangent', 'out_tangent'), key)) for key in track['keys']]
            nodes.append(node)
        proof_relative = relative/'current-layout-source-manifest.json'
        layout.update(manifest=source.version, nodes=nodes, layout_source_manifest=proof_relative.as_posix())
        path.write_text(json.dumps(layout, ensure_ascii=False, indent=2)+'\n', 'utf8')
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                     scope='Current existing UGUI widget layouts and image bindings. Full animation curves are archived; performance playback assets and audio retain separate provenance.',
                     decoded_source=dict(path=origin_path.relative_to(ROOT).as_posix(), sha256=sha(origin_path.read_bytes())),
                     decoded_layouts_sha256=sha(raw), generator_sha256=sha(Path(__file__).read_bytes()),
                     roots=[panel['source'] for panel in data[family].values()],
                     original_safe_area_source=dict(path=(source.prepared_path/'official-code/framework-firstpass-source/SafeArea.cs').relative_to(ROOT).as_posix(),
                                                    sha256=sha((source.prepared_path/'official-code/framework-firstpass-source/SafeArea.cs').read_bytes())),
                     widgets=len(nodes), deferred_audio_nodes=deferred, previous_layout_sha256=sha(previous),
                     outputs=[dict(path=(Path('unity')/relative/name).as_posix(), sha256=sha(path.read_bytes()))])
        (project/proof_relative).write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf8')
        meta = project/Path(str(proof_relative)+'.meta')
        if not meta.exists():
            meta.write_bytes(text_meta(proof_relative.as_posix()))
        image_path = project/relative/'native-sprites-source-manifest.json'
        image_receipt = json.loads(image_path.read_bytes())
        target = (Path('unity')/relative/name).as_posix()
        records = [row for row in image_receipt['outputs'] if row['path'] == target]
        if len(records) != 1:
            raise ValueError('Current image receipt has no unique layout output')
        records[0]['sha256'] = sha(path.read_bytes())
        image_receipt['subsequent_layout_source'] = proof_relative.as_posix()
        image_path.write_text(json.dumps(image_receipt, ensure_ascii=False, indent=2)+'\n', 'utf8')
        print('Installed current creation widget layout:', family, len(nodes), 'audio nodes reserved:', deferred, flush=True)


def record_installed(project):
    def record(relative):
        path = project/relative
        return dict(path=(Path('unity')/relative).as_posix(), sha256=sha(path.read_bytes()))
    for family, name in [('RuntimeUI', 'runtime-ui.json'), ('TrialUI', 'trial-ui.json')]:
        folder = Path('Assets/Official/CharacterCreation')/family
        path = project/folder/'current-layout-source-manifest.json'
        proof = json.loads(path.read_bytes())
        for row in proof['outputs']:
            if sha((project/Path(row['path']).relative_to('unity')).read_bytes()) != row['sha256']:
                raise ValueError('Installed current widget layout changed: '+row['path'])
        layout = json.loads((project/folder/name).read_bytes())
        if family == 'RuntimeUI':
            prefabs = [folder/(name+'.prefab') for name in ('CreatePlayerPanel', 'CreatePlayerPanelDIYContent', 'ConfirmDialog')]
        else:
            prefabs = [Path('Assets/Game/Resources/CharacterCreation/Trial')/('Item'+str(row['id'])+'.prefab') for row in layout['trial_items']]
        proof['binding_outputs'] = [record(Path(str(p)+suffix)) for p in prefabs for suffix in ('', '.meta')]
        proof['binding_code'] = [record(Path('Assets/Game')/name) for name in (
            'Editor/CharacterCreation/CharacterCreationUiTools.cs',
            'Editor/CharacterCreation/Zjcs.Editor.CharacterCreation.asmdef',
            'Runtime/Official/HomeScreenUI/SafeArea.cs',
            'Runtime/Official/HomeScreenUI/ScreenMetrics.cs',
            'Runtime/Official/HomeScreenUI/ScreenWidthAdapterUtils.cs',
            'Runtime/Official/HomeScreenUI/CanvasWidthAdjuster.cs',
            'Runtime/Official/WorldUI/LoopScroll/LoopScrollGridLayoutGroup.cs')]
        path.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf8')
        print('Verified current widget prefab bindings:', family, len(prefabs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=ROOT/'unity')
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--record-installed', action='store_true')
    args = parser.parse_args()
    (record_installed if args.record_installed else install if args.install else decode)(args.project.resolve())
