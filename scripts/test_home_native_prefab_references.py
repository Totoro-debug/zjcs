"""Regression: root m_Enabled curves distinguish original Button and NoDrawingRayCast scripts."""
from official_source import current_version
from types import SimpleNamespace
import zlib

from official_apk import Apk,canonical_bundle_name
from home_native_prefab import restore_root_animation_curve_paths


def main():
    with Apk(reuse_current_cache=True) as apk:
        assert apk.version==current_version()
        cab='cab-d6ceaa1943d569c2c6051701baec36b6'
        apk.load(canonical_bundle_name(apk.cabs[cab],apk.index));asset=apk.env.get_cab(cab)
        no_draw,button=(asset.objects[key] for key in (3342380008012313180,-4448497653027179337))
        assert no_draw.read(check_read=False).m_ClassName=='NoDrawingRayCast'
        assert button.read(check_read=False).m_ClassName=='Button'
        bindings=[dict(path=0,attribute=zlib.crc32(b'm_Enabled'),typeID=114,isPPtrCurve=0,
            script=dict(m_FileID=0,m_PathID=obj.path_id)) for obj in (no_draw,button)]
        owner=SimpleNamespace(assets_file=asset)
        source=dict(m_Name='Original root enabled binding regression',m_ClipBindingConstant=dict(genericBindings=bindings))
        def unexpected(left,right):raise AssertionError('Different script classes are candidates, not duplicate assets.')
        binding=SimpleNamespace(objects={'button':button},recovery=SimpleNamespace(fields=lambda _:source),same_original_reference=unexpected)
        native=dict(m_FloatCurves=[dict(path=None,attribute='m_Enabled',classID=114,script=dict(fileID=11500000,guid='button'))],m_PPtrCurves=[])
        assert restore_root_animation_curve_paths(binding,owner,native)==['/m_FloatCurves/0/path']
        assert native['m_FloatCurves'][0]['path']==''
        assert restore_root_animation_curve_paths(binding,owner,native)==[]
        image=asset.objects[350208831926335389]
        assert image.read(check_read=False).m_ClassName=='Image'
        binding.objects={'ui-dll':image}
        binding.prefab_reference_objects={('ui-dll',1392445389):button,('ui-dll',-765806418):image}
        native['m_FloatCurves'][0].update(path=None,script=dict(fileID=1392445389,guid='ui-dll'))
        assert restore_root_animation_curve_paths(binding,owner,native)==['/m_FloatCurves/0/path']
        print('Original Button/NoDrawingRayCast root-curve reference regression passed.')


if __name__=='__main__':main()
