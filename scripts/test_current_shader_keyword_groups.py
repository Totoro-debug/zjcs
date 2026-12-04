"""Guard exclusive-domain conversion against missing or invented GPU programs."""
from pathlib import Path
import re
import unittest

from current_shader_keyword_groups import normalize_exclusive_groups


def shader(choices, scopes=('multi_compile_local', 'multi_compile_local')):
    declarations = ''.join('#pragma ' + scope + ' __ ' + name + '\n'
                           for scope, name in zip(scopes, ('A', 'B')))
    branches = ''
    for index, choice in enumerate(choices):
        condition = ' && '.join(('' if name in choice else '!') + 'defined(' + name + ')'
                                for name in ('A', 'B'))
        branches += ('#if ' if index == 0 else '#elif ') + condition + '\nvoid program' + str(index) + '() {}\n'
    return ('CGPROGRAM\n' + declarations + branches + '#endif\nENDCG\n').encode()


class KeywordGroupTests(unittest.TestCase):
    def test_complete_domain_preserves_program_bytes_and_order(self):
        raw = shader([('B',), ('A',)])
        payload, groups = normalize_exclusive_groups(raw)
        self.assertEqual(groups[0]['keywords'], ['B', 'A'])
        self.assertIn(b'#pragma multi_compile_local B A\n', payload)
        self.assertEqual(re.sub(rb'(?m)^#pragma[^\n]*\n', b'', raw),
                         re.sub(rb'(?m)^#pragma[^\n]*\n', b'', payload))
        self.assertEqual(normalize_exclusive_groups(payload), (payload, []))

    def test_all_boolean_cases_remain_independent(self):
        raw = shader([(), ('A',), ('B',), ('A', 'B')])
        self.assertEqual(normalize_exclusive_groups(raw), (raw, []))

    def test_partial_or_duplicate_domain_does_not_invent_a_program(self):
        for choices in ([('A',)], [('A',), ('A',)], [(), ('A',)], [('A', 'B')]):
            raw = shader(choices)
            self.assertEqual(normalize_exclusive_groups(raw), (raw, []))

    def test_mixed_scope_is_preserved(self):
        raw = shader([('A',), ('B',)], ('multi_compile', 'multi_compile_local'))
        self.assertEqual(normalize_exclusive_groups(raw), (raw, []))

    def test_unknown_branch_and_unbounded_fallback_are_preserved(self):
        raw = shader([('A',), ('B',)])
        for candidate in (raw.replace(b'#elif', b'#else\n#if'),
                          raw.replace(b'!defined(B)', b'PLATFORM_TEST')):
            self.assertEqual(normalize_exclusive_groups(candidate), (candidate, []))

    def test_line_endings_and_hlsl_container(self):
        raw = shader([('A',), ('B',)]).replace(b'CGPROGRAM', b'HLSLPROGRAM').replace(b'ENDCG', b'ENDHLSL')
        payload, groups = normalize_exclusive_groups(raw.replace(b'\n', b'\r\n'))
        self.assertEqual(groups[0]['dialect'], 'HLSLPROGRAM')
        self.assertNotIn(b'\n', payload.replace(b'\r\n', b''))
        self.assertTrue(payload.endswith(b'ENDHLSL\r\n'))

    def test_native_skybox_keeps_all_three_original_bodies(self):
        root = Path(__file__).resolve().parents[1]
        raw = (root / 'unity/Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/SkyboxProcedural_776bbedf.shader').read_bytes()
        declarations = rb'(?m)^#pragma multi_compile[^\r\n]*\r?\n'
        # Expand the installed group to verify both pre- and post-migration input.
        raw = re.sub(rb'(?m)^#pragma multi_compile_local (_SUNDISK_[^\r\n]+)\r?\n',
                     lambda match: b''.join(b'#pragma multi_compile_local __ ' + name + b'\n'
                                           for name in match[1].split()), raw)
        payload, groups = normalize_exclusive_groups(raw)
        self.assertEqual(set(groups[0]['keywords']),
                         {'_SUNDISK_NONE', '_SUNDISK_SIMPLE', '_SUNDISK_HIGH_QUALITY'})
        self.assertEqual(re.sub(declarations, b'', raw), re.sub(declarations, b'', payload))


if __name__ == '__main__':
    unittest.main()
