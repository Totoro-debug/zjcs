"""Shared exact prefab/resource binding for native home entities."""
import hashlib
import zlib
from collections import Counter
from pathlib import Path

from home_native_assets import write_staged_assets
from official_apk import ROOT
from prepare_current_partner_native import documents, identity, pointer
from prepare_partner_card_native import guid, sha, script_id


def restore_original_empty_values(source, native, address=''):
    """Restore only proven empty values lost by YAML parsing; Unity reads literal 'null' as a string."""
    restored = []
    if isinstance(source, dict) and isinstance(native, dict):
        for key in source.keys() & native.keys():
            current = address + '/' + str(key)
            if native[key] is None and source[key] in ('', [], {}):
                native[key] = source[key]
                restored.append(current)
            else:
                restored.extend(restore_original_empty_values(source[key], native[key], current))
    elif isinstance(source, list) and isinstance(native, list) and len(source) == len(native):
        for index, (original, converted) in enumerate(zip(source, native)):
            current = address+'/'+str(index)
            if converted is None and original in ('', [], {}):
                native[index] = original
                restored.append(current)
            else:
                restored.extend(restore_original_empty_values(original, converted, current))
    return restored


def restore_root_animation_curve_paths(binding, owner, native):
    """Recover empty authoring paths only when original player bindings prove the same root/property/script."""
    source = binding.recovery.fields(owner)
    bindings = source['m_ClipBindingConstant']['genericBindings']
    restored = []
    for group, is_pointer in (('m_FloatCurves', 0), ('m_PPtrCurves', 1)):
        for index, curve in enumerate(native[group]):
            if curve['path'] is not None:
                continue
            script = curve.get('script', {})
            script_object = (getattr(binding,'prefab_reference_objects',{}).get((script.get('guid'),script.get('fileID')))
                or binding.objects.get(script.get('guid'))) if script.get('fileID') else None
            if script.get('fileID') and script_object is None:
                raise ValueError('Resolve original root animation curve script before restoring its path')
            script_key = identity(script_object) if script_object is not None else None
            def same_script(row):
                original=pointer(row['script'],owner) if row['script']['m_PathID'] else None
                if (identity(original) if original is not None else None)==script_key:return True
                if original is not None and script_object is not None and original.type.name==script_object.type.name=='MonoScript':
                    left,right=original.read(check_read=False),script_object.read(check_read=False)
                    if any(getattr(left,key)!=getattr(right,key) for key in ('m_ClassName','m_Namespace','m_AssemblyName')):return False
                return original is not None and script_object is not None and hasattr(binding,'same_original_reference') and binding.same_original_reference(original,script_object)
            matches = [row for row in bindings if row['path'] == 0
                and row['attribute'] == zlib.crc32(curve['attribute'].encode('utf8'))
                and row['typeID'] == curve['classID'] and row['isPPtrCurve'] == is_pointer
                and same_script(row)]
            if len(matches) != 1:
                raise ValueError('Original player binding does not uniquely prove an empty root animation path: '+str(source.get('m_Name'))+' / '+str(curve['attribute']))
            curve['path'] = ''
            restored.append('/'+group+'/'+str(index)+'/path')
    return restored


def register_script(binding, full_name, path):
    namespace, _, name = full_name.rpartition('.')
    pointer = dict(fileID=11500000, guid=guid(Path(str(path) + '.meta')), type=3)
    binding.scripts[full_name] = pointer
    binding.class_ids[script_id(namespace, name)] = pointer
    binding.script_guids.add(pointer['guid'])
    binding.script_sources[full_name] = dict(path=path.relative_to(ROOT).as_posix(), pointer=pointer,
        sha256=sha(path.read_bytes()), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()))


def namespace_loaded(binding, result, scope):
    if result['guid'].startswith('0000000000000000') or result['guid'] in binding.script_guids:
        return result
    old = result['guid']; token = hashlib.md5((scope + ':' + old).encode()).hexdigest()
    result['guid'] = token
    binding.queue = [(path, token if key == old else key, value) for path, key, value in binding.queue]
    for proof in binding.proof.values():
        if proof.get('guid') == old:
            proof['guid'] = token
    binding.script_guids.add(token)
    return result


def load_text(binding, source_guid, obj):
    value = obj.read(); raw = value.m_Script.encode('utf8', 'surrogateescape')
    name = value.m_Name
    if any(char in name for char in '/\\:*?"<>|') or not name:
        raise ValueError('Preserve the exact original TextAsset name with an explicit safe importer: ' + name)
    key = identity(obj)
    # .bytes strips only its own extension, retaining the source .skel/.atlas
    # name used by the actual Spine binary/text parser selection.
    target = Path('Text') / sha(key.encode())[:16] / (name + '.bytes')
    token = hashlib.md5(('zjcs:home-native-text:' + source_guid).encode()).hexdigest()
    pointer = dict(fileID=4900000, guid=token, type=3)
    binding.redirects[source_guid] = pointer; binding.queue.append((target, token, raw))
    binding.proof[key] = dict(source=binding.recovery.apk.provenance(obj), type='TextAsset',
        original_sha256=sha(obj.get_raw_data()), bytes_sha256=sha(raw), original_name=name,
        output=target.as_posix(), guid=token)
    return pointer


def load_mesh(binding, source_guid, obj):
    from native_spine_assets import NativeSpineBinding
    path, raw = NativeSpineBinding.checked_native(binding, source_guid, obj)
    data, = documents(raw.decode('utf8')).values(); native = data['Mesh']; source = binding.recovery.fields(obj)
    vertex = source['m_VertexData']; actual = native['m_VertexData']
    if (bytes.fromhex(native['m_IndexBuffer']) != bytes(source['m_IndexBuffer'])
        or actual['m_VertexCount'] != vertex['m_VertexCount'] or actual['m_Channels'] != vertex['m_Channels']
        or actual['m_DataSize'] != len(vertex['m_DataSize']) or bytes.fromhex(actual['_typelessdata']) != bytes(vertex['m_DataSize'])
        or native['m_IndexFormat'] != source['m_IndexFormat'] or native['m_MeshCompression'] != source['m_MeshCompression']):
        raise ValueError('Original native home mesh geometry differs')
    def external(value):
        if isinstance(value, dict):
            return bool(value.get('guid')) or any(external(item) for item in value.values())
        return isinstance(value, list) and any(external(item) for item in value)
    if external(data):
        raise ValueError('Bind native home mesh external references before preserving its payload')
    target = path.relative_to(binding.native)
    token = hashlib.md5(('zjcs:partner-current:' + source_guid).encode()).hexdigest()
    result = dict(fileID=4300000, guid=token, type=2)
    binding.redirects[source_guid] = result
    # The verified exporter preserves Unity's special hex and empty-buffer
    # scalars. A generic YAML round trip changes their native interpretation.
    binding.queue.append((target, token, raw))
    binding.proof[identity(obj)] = dict(source=binding.recovery.apk.provenance(obj), type='Mesh',
        original_sha256=sha(obj.get_raw_data()), native_path=path.relative_to(ROOT).as_posix(),
        output=target.as_posix(), guid=token, payload_sha256=sha(raw), geometry=dict(
            vertices=vertex['m_VertexCount'], vertex_bytes=len(vertex['m_DataSize']),
            vertex_sha256=sha(bytes(vertex['m_DataSize'])), index_sha256=sha(bytes(source['m_IndexBuffer']))))
    return result


def load_controller(binding, source_guid, obj):
    from partner_gift_animator_binding import verify_controller
    native = binding.native_path(source_guid, obj); raw = native.read_bytes()
    key = native.relative_to(binding.cache / binding.recovery.export_name).as_posix()
    if sha(raw) != binding.checked[key] or sha(Path(str(native) + '.meta').read_bytes()) != binding.checked[key + '.meta']:
        raise ValueError('Native home animator payload differs from selected conversion')
    binding.inputs[native.relative_to(ROOT).as_posix()] = sha(raw)
    binding.inputs[native.relative_to(ROOT).as_posix() + '.meta'] = sha(Path(str(native) + '.meta').read_bytes())
    docs = documents(raw.decode('utf8')); root, = [key for key, value in docs.items() if 'AnimatorController' in value]
    source = binding.recovery.fields(obj)
    machines = source['m_Controller']['m_StateMachineArray']
    if len(machines) == 1 and not machines[0]['data']['m_StateConstantArray']:
        visited = verify_empty_controller(source, docs, root)
    else:
        visited = verify_controller(binding, obj, docs, root)
    target = Path('Controllers') / (sha(identity(obj).encode())[:16] + '.controller')
    token = hashlib.md5(('zjcs:home-native-controller:' + source_guid).encode()).hexdigest()
    pointer = dict(fileID=root, guid=token, type=2)
    binding.redirects[source_guid] = pointer; binding.queue.append((target, token, docs))
    binding.proof[identity(obj)] = dict(source=binding.recovery.apk.provenance(obj),
        original_sha256=sha(obj.get_raw_data()), output=target.as_posix(), guid=token,
        verified_runtime_subassets=visited)
    return pointer


def verify_empty_controller(source, docs, root):
    """Prove original empty Spine authoring controllers, including entry/exit sentinels."""
    controller = docs[root]['AnimatorController']; constants = source['m_Controller']
    if len(constants['m_LayerArray']) != 1 or len(controller['m_AnimatorLayers']) != 1:
        raise ValueError('Review non-flat empty original home controller')
    layer = controller['m_AnimatorLayers'][0]; native_id = layer['m_StateMachine']['fileID']
    actual = docs[native_id]['AnimatorStateMachine']; original = constants['m_StateMachineArray'][0]['data']
    source_layer = constants['m_LayerArray'][0]['data']; names = dict(source['m_TOS'])
    selectors = original['m_SelectorStateConstantArray']
    expected_selectors = [dict(data=dict(m_TransitionConstantArray=[dict(data=dict(m_Destination=destination,
        m_ConditionConstantArray=[]))], m_FullPathID=source_layer['m_Binding'], m_IsEntry=entry))
        for destination, entry in ((4294967295, True), (30000, False))]
    if (source['m_Name'] != controller['m_Name'] or layer['m_Name'] != names[source_layer['m_Binding']]
        or actual['m_Name'] != layer['m_Name'] or selectors != expected_selectors or original['m_DefaultState'] != 0
        or original['m_StateConstantArray'] or original['m_AnyStateTransitionConstantArray']
        or original['m_SynchronizedLayerCount'] != 1 or source['m_AnimationClips'] or source['m_StateMachineBehaviours']
        or source['m_StateMachineBehaviourVectorDescription'] != dict(m_StateMachineBehaviourRanges=[], m_StateMachineBehaviourIndices=[])
        or constants['m_Values']['data']['m_ValueArray'] or any(constants['m_DefaultValues']['data'].values())
        or controller['m_AnimatorParameters'] or layer['m_Motions'] or layer['m_Behaviours'] or layer['m_Mask']['fileID']
        or source_layer['m_StateMachineIndex'] != 0 or source_layer['m_StateMachineSynchronizedLayerIndex'] != 0
        or layer['m_SyncedLayerIndex'] != -1 or source_layer['m_SkeletonMask']['data']['m_Data']
        or source_layer['m_BodyMask'] != dict(word0=4294967295, word1=4294967295, word2=524287)
        or any(source_layer[key] != layer[target] for key, target in (
            ('(int&)m_LayerBlendingMode', 'm_BlendingMode'), ('m_DefaultWeight', 'm_DefaultWeight'),
            ('m_IKPass', 'm_IKPass'), ('m_SyncedLayerAffectsTiming', 'm_SyncedLayerAffectsTiming')))
        or actual['m_DefaultState']['fileID'] or any(actual[key] for key in ('m_ChildStates', 'm_ChildStateMachines',
            'm_AnyStateTransitions', 'm_EntryTransitions', 'm_StateMachineTransitions', 'm_StateMachineBehaviours'))
        or set(docs) != {root, native_id}):
        raise ValueError('Original empty home controller conversion differs')
    return {root: 'controller', native_id: 'empty-state-machine'}


def bind_prefab(binding, bundle, relative, name, scope, *, source_root=None, native_root_id=None, prepare_component=None, external_asset_types=(), register_root=False):
    if (source_root is None) != (native_root_id is None):
        raise ValueError('Subtree binding needs both original and native root identities')
    if source_root is None:
        root, = [pointer.deref() for path, pointer in binding.recovery.apk.container(bundle)
            if path.casefold() == ('Assets/' + relative).casefold() and pointer.deref().type.name == 'GameObject']
    else:
        root = source_root
    native = documents((binding.native / relative).read_text('utf8'))
    roots = []
    for key, value in native.items():
        game_object = value.get('GameObject')
        if game_object is None or game_object.get('m_Name') != root.read().m_Name:
            continue
        component = native[game_object['m_Component'][0]['component']['fileID']]
        transform = component.get('Transform') or component.get('RectTransform')
        if transform is None:
            raise ValueError('Original native root has no Transform or RectTransform: ' + relative)
        if ((native_root_id is None and transform['m_Father']['fileID'] == 0)
                or (native_root_id is not None and key == native_root_id)):
            roots.append(key)
    native_root, = roots
    binding.recovery.recover(name, binding.work / 'recovered', bundle=bundle,
        native_relative=relative, source_root=root, native_root_id=native_root)
    binding.recovery.finalize(); _, _, panel, _ = binding.recovery.outputs[-1]
    pointer = dict(fileID=panel['root'], guid=hashlib.md5((scope + ':prefab:' + identity(root)).encode()).hexdigest(), type=3)
    if register_root:
        # External prefabs may refer back to a component in the owning prefab.
        # Register every original object before traversing those dependencies.
        if root.read(check_read=False).m_Component[0].component.deref().read(check_read=False).m_Father.path_id:
            raise ValueError('Only a complete original prefab can register its native file identity')
        source_guid = guid(Path(str(binding.native / relative) + '.meta'))
        binding.redirects[source_guid] = pointer
        binding.script_guids.add(pointer['guid'])
        for key, file_id in panel['objectMap'].items():
            mapped = dict(fileID=file_id, guid=pointer['guid'], type=3)
            binding.original_refs[key] = mapped
            if hasattr(binding, 'prefab_object_pointers'):
                binding.prefab_object_pointers[key] = mapped
        if hasattr(binding, 'prefab_references'):
            binding.prefab_references[source_guid] = pointer['guid']
    if any(value['type'] not in ('MonoBehaviour', *external_asset_types) for value in panel['unresolved'].values()):
        raise ValueError('Resolve additional original native entity references: ' + name)
    for key, external_pointer in panel['external'].items():
        binding.objects[external_pointer['guid']] = binding.original(key)
    for key, file_id in panel['objectMap'].items():
        owner = binding.original(key)
        binding.learn(binding.recovery.fields(owner), next(iter(panel['documents'][file_id].values())), owner)
    for script in panel['scripts']:
        full_name = '.'.join(filter(None, [script['namespace'], script['type']]))
        if full_name not in binding.scripts:
            raise ValueError('Migrate the actual native entity component: ' + full_name)
        panel['documents'][script['nativeFileID']]['MonoBehaviour']['m_Script'] = binding.scripts[full_name]
        if prepare_component is not None:
            prepare_component(binding, script, panel['documents'][script['nativeFileID']]['MonoBehaviour'])
    queued_tokens = {token for _, token, _ in binding.queue}
    for path, (token, raw) in getattr(binding, 'audio_outputs', {}).items():
        if token not in queued_tokens:
            binding.queue.append((path, token, raw))
            queued_tokens.add(token)
    resolved = binding.replace(panel['documents']); index = 0
    while index < len(binding.queue):
        _, _, data = binding.queue[index]
        if isinstance(data, dict):
            updated = binding.replace(data); data.clear(); data.update(updated)
        index += 1
    binding.queue.append((Path(name + '.prefab'), pointer['guid'], resolved))
    staged = binding.work / 'assets'; outputs = write_staged_assets(binding.queue, staged)
    return outputs, staged, pointer, dict(root=identity(root), objects=panel['objectMap'], scripts=panel['scripts'],
        class_counts=dict(Counter(binding.original(key).type.name for key in panel['objectMap'])),
        resolved_graph_references=panel['unresolved'])
