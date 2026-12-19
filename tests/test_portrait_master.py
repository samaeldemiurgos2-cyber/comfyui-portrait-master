import importlib.util
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('portrait_master_test', ROOT / '__init__.py')
assert spec is not None and spec.loader is not None
pm = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pm
spec.loader.exec_module(pm)


class PortraitMasterTests(unittest.TestCase):
    def render(self, values, seed=42, **options):
        config = json.dumps({'values': values, **options})
        return pm.NODE_CLASS_MAPPINGS['PortraitMasterV4']().compose(config, seed)

    def test_old_nodes_and_new_outputs(self):
        self.assertEqual(pm.NODE_CLASS_MAPPINGS['PortraitMaster'].RETURN_NAMES, ('positive', 'negative'))
        for suffix in ('BaseCharacter', 'SkinDetails', 'StylePose', 'Makeup', 'PromptStyler', 'FaceGenerator'):
            key = 'PortraitMaster' + suffix
            self.assertIs(pm.NODE_CLASS_MAPPINGS[key], getattr(pm, key))
            self.assertEqual(pm.NODE_CLASS_MAPPINGS[key].RETURN_NAMES, ('text_out',))
        node = pm.NODE_CLASS_MAPPINGS['PortraitMasterV4']
        self.assertEqual(node.RETURN_NAMES, ('weighted', 'natural', 'negative'))
        self.assertEqual(node().compose('{}', 0, 'CaseSensitive', 'Blur'), ('CaseSensitive', 'CaseSensitive', 'Blur'))

    def test_catalog_and_translations(self):
        fields = pm.v4.FIELDS
        controls = {'text_in', 'seed', 'active', 'load_preset', 'save_preset', 'save_preset_as'}
        expected = {'prompt_start', 'prompt_additional', 'prompt_end', 'negative_prompt'}
        for name, cls in pm.NODE_CLASS_MAPPINGS.items():
            if name not in ('PortraitMasterV4', 'PortraitMaster'):
                expected.update(set(cls.INPUT_TYPES()['required']) - controls)
        self.assertEqual(set(fields), expected)
        self.assertEqual(set(sum(pm.v4.SECTIONS.values(), [])), expected)
        path = ROOT / 'web' / 'i18n'
        en, it = [json.loads((path / (lang + '.json')).read_text('utf8')) for lang in ('en', 'it')]
        for key in en:
            self.assertEqual(set(en[key]), set(it[key]))
        self.assertEqual(set(en['fields']), expected)
        self.assertEqual(set(en['sections']), set(pm.v4.SECTIONS))
        translations = json.loads((path / 'it-options.json').read_text('utf8'))
        self.assertFalse(set(sum(pm.lists.values(), [])) - translations.keys())

    def test_random_and_makeup(self):
        before = random.getstate()
        cfg = {'hair_style': pm.rand_opt, 'lipstick': True, 'lipstick_color': 'Burgundy'}
        prompt = self.render(cfg)
        self.assertEqual(prompt, self.render(cfg))
        self.assertNotEqual(prompt, self.render(cfg, seed=12345))
        self.assertEqual(before, random.getstate())
        self.assertIn('burgundy lipstick', prompt[0])
        self.assertNotIn('lipstick', self.render({'lipstick_color': 'Burgundy'})[0])

    def test_weights_and_prose(self):
        w, p, n = self.render({'gender': 'Woman', 'age': '34', 'eyes_color': 'Green', 'style': 'cinematic',
                               'light_type': 'Soft Light', 'light_weight': 1.25, 'negative_prompt': 'blur',
                               'eyebrows_color': 'black', 'photorealism_improvement': True})
        self.assertEqual(w.count('black'), 1)
        self.assertIn('(soft light:1.25)', w)
        self.assertIn('Cinematic', p)
        self.assertIn('34-year-old woman', p)
        self.assertNotIn(':1.', p)
        self.assertEqual(n, 'blur')
        self.assertEqual(self.render({'light_type': 'Soft Light', 'light_weight': 0})[0], '')

    def test_sections_and_face(self):
        cfg = {'gender': 'Man', 'skin_pores': 1, 'freckles': 1, 'prompt_end': 'Film'}
        w = self.render(cfg, disabled=['skin'], front=True)[0]
        self.assertIn('front view', w)
        self.assertNotIn('pores', w)
        self.assertNotIn('freckles', w)
        self.assertTrue(w.endswith('Film'))
        self.assertEqual(self.render({'gender': 'Man'}, disabled=['identity'])[0], '')

    def test_option_lists_are_unique(self):
        for path in sorted((ROOT / 'lists').glob('*_list.txt')):
            with self.subTest(path=path.name):
                values = path.read_text(encoding='utf-8-sig').splitlines()
                normalized = [' '.join(value.casefold().split()) for value in values]
                self.assertNotIn('', normalized)
                self.assertEqual(normalized, list(dict.fromkeys(normalized)))

    def test_localized_menu_labels_are_unique(self):
        path = ROOT / 'web' / 'i18n'
        italian = json.loads((path / 'it-options.json').read_text('utf8'))
        for lang in ('en', 'it'):
            translations = json.loads((path / f'{lang}.json').read_text('utf8'))
            labels = dict(italian) if lang == 'it' else {}
            labels['-'] = '— ' + translations['ui']['exclude']
            labels[pm.rand_opt] = translations['ui']['random'] + ' 🎲'
            for key, field in pm.v4.FIELDS.items():
                if field['type'] != 'list':
                    continue
                with self.subTest(lang=lang, field=key):
                    mapping = translations['styles'] if key == 'style' else labels
                    options = [mapping.get(x, x) for x in field['choices']]
                    normalized = [' '.join(x.casefold().split()) for x in options]
                    self.assertEqual(len(normalized), len(set(normalized)))

    def test_all_menu_options_are_preserved(self):
        for name, cls in pm.NODE_CLASS_MAPPINGS.items():
            if name in ('PortraitMaster', 'PortraitMasterV4'):
                continue
            for key, spec in cls.INPUT_TYPES()['required'].items():
                if isinstance(spec[0], list) and key != 'load_preset':
                    self.assertEqual(spec[0], pm.v4.FIELDS[key]['choices'], key)

    def test_mixing_and_external_text(self):
        first, second = pm.lists['nationality'][:2]
        config = json.dumps({'values': {'nationality_1': first, 'nationality_2': second,
                                        'nationality_mix': 0.35, 'negative_prompt': 'noise'}})
        w, p, n = pm.NODE_CLASS_MAPPINGS['PortraitMasterV4']().compose(config, 0, 'Film', 'Blur')
        self.assertIn(f'[{first}:{second}:0.35]', w)
        self.assertIn(f'{first} and {second}', p)
        self.assertTrue(w.startswith('Film') and p.startswith('Film'))
        self.assertEqual(n, 'Blur, noise')

    def test_unrelated_random_field_keeps_its_choice(self):
        eyes = self.render({'eyes_color': pm.rand_opt})[0]
        self.assertIn(eyes, self.render({'eyes_color': pm.rand_opt, 'gender': pm.rand_opt})[0])

    def test_invalid_config(self):
        for args in ({'age': 'unknown'}, {'skin_pores': 8}, {'skin_acne': True}, {'lipstick': 'yes'}):
            with self.assertRaises(ValueError):
                self.render(args)
        for config in ('[]', 'bad', '{"version":99}', '{"values":[]}'):
            with self.assertRaises(ValueError):
                pm.NODE_CLASS_MAPPINGS['PortraitMasterV4']().compose(config, 0)
