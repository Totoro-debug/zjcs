"""Prove raw native object differences are typed external-reference table indices only."""
from copy import deepcopy
import hashlib
import re
import struct

from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader

from bind_current_map14_environment_prefabs import pointers


def compare(before, after, *, relocated_reference=None):
    assert before.type == after.type and before.assets_file.version == after.assets_file.version
    assert before.type.name != 'MonoBehaviour', 'Managed field layouts require their original descriptors'
    original, current = before.get_raw_data(), after.get_raw_data()
    before_fields = before.read_typetree(check_read=True)
    after_fields = after.read_typetree(check_read=True)
    old_refs = dict(pointers(before_fields))
    new_refs = dict(pointers(after_fields))
    assert old_refs.keys() == new_refs.keys()
    old_external = [x.path for x in before.assets_file.externals]
    new_external = [x.path for x in after.assets_file.externals]
    changes, replacements, relocated = [], {}, []
    for field, value in new_refs.items():
        previous = old_refs[field]
        assert previous['m_PathID'] == value['m_PathID'], ('Native pointer target ID changed', field)
        old_id, new_id = previous['m_FileID'], value['m_FileID']
        assert bool(old_id) == bool(new_id), ('Local/external pointer kind changed', field)
        if old_id:
            if old_external[old_id - 1] != new_external[new_id - 1]:
                assert relocated_reference is not None, ('Native pointer target CAB changed', field)
                relocated.append(dict(field=field, proof=relocated_reference(before, after, field, previous, value)))
        if old_id == new_id:
            continue
        before_bytes = struct.pack('<iq', old_id, previous['m_PathID'])
        after_bytes = struct.pack('<iq', new_id, value['m_PathID'])
        assert after_bytes not in replacements or replacements[after_bytes] == before_bytes
        replacements[after_bytes] = before_bytes
        changes.append(dict(field=field, historical_file_id=old_id, current_file_id=new_id,
                            path_id=str(value['m_PathID']), cab=new_external[new_id - 1]))
    restored = re.sub(b'|'.join(re.escape(key) for key in replacements),
                      lambda match: replacements[match[0]], current) if replacements else current
    assert restored == original, 'Native bytes differ beyond typed reference indices'
    expected = deepcopy(after_fields)
    for field, value in pointers(expected):
        value['m_FileID'] = old_refs[field]['m_FileID']
    decoded = TypeTreeHelper.read_typetree(after._get_typetree_node(),
        EndianBinaryReader(restored, endian=after.reader.endian), as_dict=True,
        assetsfile=after.assets_file, byte_size=len(restored), check_read=True)
    assert decoded == expected, 'Reference normalization changed other typed fields'
    return dict(historical_sha256=hashlib.sha256(original).hexdigest(),
                current_sha256=hashlib.sha256(current).hexdigest(),
                restored_historical_sha256=hashlib.sha256(restored).hexdigest(), changes=changes,
                relocated_references=relocated)
