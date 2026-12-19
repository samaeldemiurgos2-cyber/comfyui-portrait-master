"""Portrait Master 4: one serializable editor state, one renderer for preview and execution."""

import json
import random
import sys


SECTIONS = {
    'identity': 'gender age nationality_1 nationality_2 nationality_mix androgynous ordinary_face ugly',
    'face': 'face_shape face_shape_weight facial_expression facial_expression_weight facial_asymmetry '
            'cheekbones cheekbones_weight jawline jawline_weight nose_shape nose_size neck',
    'proportions': 'face_symmetry face_symmetry_weight face_proportions face_proportions_weight '
                   'face_balance face_balance_weight face_harmony face_harmony_weight',
    'eyes': 'eyes_color eyes_shape eyebrows_color eyebrows_shape eyebrows_thickness eyebrows_weight '
            'eyes_details iris_details circular_iris circular_pupil',
    'hair': 'hair_style hair_color hair_length disheveled beard beard_color',
    'skin': 'skin_tone skin_texture skin_shine natural_skin bare_face washed_face dried_face skin_details '
            'skin_pores dimples wrinkles freckles moles skin_imperfections skin_acne tanned_skin',
    'makeup': 'lips_color lips_shape makeup makeup_style makeup_color eyeshadow eyeshadow_color '
              'eyeliner eyeliner_color mascara mascara_color blush blush_color lipstick lipstick_color '
              'lip_gloss lip_gloss_color',
    'body': 'body_type body_type_weight breast_size breast_size_weight butt_size butt_size_weight '
            'clothes female_lingerie',
    'camera': 'model_pose shot shot_weight camera_angle camera_distance camera_lens',
    'lighting': 'light_type light_direction light_weight background style_1 style_1_weight style_2 '
                'style_2_weight photorealism_improvement',
    'front': 'gender age nationality body_type eyes_color hair_style hair_color hair_length beard '
             'beard_color eyebrows_color eyebrows_shape nose_shape face_symmetry',
    'text': 'style add_extra_instructions prompt_start prompt_additional prompt_end negative_prompt',
}
SECTIONS = {name: keys.split() for name, keys in SECTIONS.items()}
FIELDS = {}
RANDOM = 'random 🎲'
MAX_SEED = 2**53 - 1


def build_catalog(classes):
    """Read the original menus, bounds and steps without modifying the 3.x nodes."""
    inputs = {}
    for cls in classes:
        inputs.update(cls.INPUT_TYPES()['required'])
    for keys in SECTIONS.values():
        for key in keys:
            if key not in inputs:
                if key not in ('prompt_start', 'prompt_additional', 'prompt_end', 'negative_prompt'):
                    raise KeyError(key)
                FIELDS[key] = {'type': 'STRING', 'default': ''}
                continue
            kind, options = inputs[key]
            if isinstance(kind, list):
                FIELDS[key] = {'type': 'list', 'choices': kind, 'default': options['default']}
            else:
                FIELDS[key] = {'type': kind, **options}
    # Empty configurations must not inject unsolicited photographic tags.
    FIELDS['photorealism_improvement']['default'] = False


def resolve(config, seed):
    data = json.loads(config)
    if not isinstance(data, dict) or data.get('version', 4) != 4:
        raise ValueError('Expected Portrait Master 4 settings')
    values = data.get('values', {})
    disabled = data.get('disabled', [])
    front = data.get('front', False)
    if not isinstance(values, dict) or values.keys() - FIELDS.keys():
        raise ValueError('Unknown portrait field or invalid values')
    if not isinstance(disabled, list) or any(not isinstance(s, str) or s not in SECTIONS for s in disabled):
        raise ValueError('Invalid disabled sections')
    if not isinstance(front, bool) or type(seed) is not int or not 0 <= seed <= MAX_SEED:
        raise ValueError('Invalid front mode or seed')
    result = {}
    for key, field in FIELDS.items():
        value = values.get(key, field['default'])
        kind = field['type']
        if kind == 'list':
            if value not in field['choices']:
                raise ValueError(f'Invalid choice for {key}')
            if value == RANDOM:
                # One independent stream per field: changing hair must not reroll eyes.
                choices = field['choices'][2:]
                value = random.Random(f'{seed}:{key}').choice(choices) if choices else '-'
            if value == '-':
                value = ''
        elif kind == 'FLOAT':
            if type(value) not in (int, float) or not field['min'] <= value <= field['max']:
                raise ValueError(f'Invalid weight for {key}')
        elif kind == 'BOOLEAN' and not isinstance(value, bool):
            raise ValueError(f'Invalid switch for {key}')
        elif kind == 'STRING' and not isinstance(value, str):
            raise ValueError(f'Invalid text for {key}')
        result[key] = value
    # Front is a shortcut to shared fields, not a second copy of the person.
    for section in disabled:
        if section != 'front':
            for key in SECTIONS[section]:
                result[key] = '' if FIELDS[key]['type'] == 'list' else FIELDS[key]['default']
    return result, front and 'front' not in disabled


STYLES = {
    'descriptive': 'A detailed photograph of', 'cinematic': 'Cinematic photograph of',
    'illustrative': 'An illustration of', 'artistic': 'An artistic portrait of',
    'documentary': 'A documentary photograph of', 'fashion': 'A fashion editorial featuring',
    'portrait': 'A portrait of', 'studio': 'A studio photograph of', 'natural': 'A candid photograph of',
}
SUFFIXES = {
    'face_shape': 'face', 'facial_expression': 'expression', 'cheekbones': 'cheekbones',
    'jawline': 'jawline', 'nose_shape': 'nose', 'nose_size': 'nose', 'neck': 'neck',
    'eyes_color': 'eyes', 'hair_style': 'hairstyle', 'hair_color': 'hair', 'hair_length': 'hair',
    'beard_color': 'beard', 'skin_tone': 'skin tone', 'skin_texture': 'skin texture',
    'skin_shine': 'skin shine', 'makeup_color': 'makeup', 'body_type': 'build',
    'breast_size': 'breasts', 'butt_size': 'butt', 'camera_angle': 'camera angle',
    'camera_distance': 'camera distance', 'camera_lens': 'lens', 'background': 'background',
}
DETAILS = {'skin_details': 'detailed skin', 'skin_acne': 'acne', 'eyes_details': 'detailed eyes',
           'iris_details': 'detailed irises', 'circular_iris': 'circular irises', 'disheveled': 'disheveled hair'}
PRODUCTS = ('eyeshadow', 'eyeliner', 'mascara', 'blush', 'lipstick', 'lip_gloss')


def render(v, front, text_in='', negative_in=''):
    weighted, plain = [], []

    def add(text, weight=1):
        if not text or not weight or text in plain:
            return
        plain.append(text)
        weighted.append(text if weight == 1 else f'({text}:{round(weight, 2)})')

    def choice(key, weight=None):
        if not v[key]:
            return
        suffix = SUFFIXES.get(key, key.replace('_', ' ') if key.startswith('face_') else '')
        add(f'{v[key]} {suffix}'.strip().lower(), v.get(key + '_weight', 1) if weight is None else weight)

    if front:
        add('front view portrait')
    else:
        choice('shot')
    first = v['nationality'] if front and v['nationality'] else v['nationality_1']
    second = '' if front and v['nationality'] else v['nationality_2']
    origin = first or second
    mixed = first and second
    if mixed:
        origin = f"[{first}:{second}:{round(v['nationality_mix'], 2)}]"
    age = f"{v['age']}-year-old" if v['age'] else ''
    gender = v['gender'].lower()
    subject = ' '.join(filter(None, [age, origin, gender]))
    if subject:
        weighted.append(subject)
    if mixed:
        origin = f'{first} and {second}'
    person = ' '.join(filter(None, [age, origin, gender or 'person']))
    if front:
        add('symmetrical face')
        add('neutral expression')
        add('white background')
        add('soft diffused lighting')

    for section in ('identity', 'face', 'proportions', 'eyes', 'hair', 'skin', 'makeup', 'body', 'camera', 'lighting'):
        for key in SECTIONS[section]:
            if key in ('gender', 'age', 'shot', 'nationality_1', 'nationality_2', 'nationality_mix') or key.endswith('_weight'):
                continue
            if front and key in ('facial_expression', 'facial_asymmetry', 'face_symmetry', 'model_pose',
                                  'camera_angle', 'camera_distance', 'background', 'light_type', 'light_direction'):
                continue
            if key.startswith('eyebrows_'):
                if key == 'eyebrows_color':
                    brows = ' '.join(v['eyebrows_' + part] for part in ('thickness', 'shape', 'color') if v['eyebrows_' + part])
                    if brows:
                        add(brows.lower() + ' eyebrows', v['eyebrows_weight'])
            elif key in PRODUCTS:
                if v[key]:
                    add((v[key + '_color'] + ' ' + key.replace('_', ' ')).strip().lower())
            elif key.endswith('_color') and key[:-6] in PRODUCTS:
                continue
            elif key == 'photorealism_improvement':
                if v[key]:
                    add('professional photo, balanced photo, balanced exposure', 1.2)
            elif FIELDS[key]['type'] == 'FLOAT':
                add(DETAILS.get(key, key.replace('_', ' ')), v[key])
            elif key in ('light_type', 'light_direction'):
                choice(key, v['light_weight'])
            else:
                choice(key)

    narrative = ''
    if (subject or plain) and v['style']:
        article = 'an' if person.lower().startswith(('a', 'e', 'i', 'o', 'u', '18-', '8')) else 'a'
        narrative = f"{STYLES[v['style']]} {article} {person}"
        if plain:
            narrative += ', ' + ', '.join(plain)
        narrative += '.'
        if v['add_extra_instructions']:
            narrative += ' High resolution, dynamic lighting, intricate details.'
    elif subject or plain:
        narrative = ', '.join([person, *plain])

    def combine(*parts):
        return ', '.join(part.strip() for part in parts if part and part.strip())

    prefix = combine(text_in, v['prompt_start'])
    suffix = combine(v['prompt_additional'], v['prompt_end'])
    return (combine(prefix, *weighted, suffix), ' '.join(filter(None, [prefix, narrative, suffix])),
            combine(negative_in, v['negative_prompt']))


class PortraitMasterV4:
    CATEGORY = 'AI WizArt/Portrait Master'
    FUNCTION = 'compose'
    RETURN_TYPES = ('STRING', 'STRING', 'STRING')
    RETURN_NAMES = ('weighted', 'natural', 'negative')

    @classmethod
    def INPUT_TYPES(cls):
        return {
            'required': {
                'config': ('STRING', {'default': '{}', 'dynamicPrompts': False}),
                'seed': ('INT', {'default': 0, 'min': 0, 'max': MAX_SEED, 'control_after_generate': False}),
            },
            'optional': {
                'text_in': ('STRING', {'forceInput': True}),
                'negative_in': ('STRING', {'forceInput': True}),
            },
        }

    def compose(self, config, seed, text_in='', negative_in=''):
        values, front = resolve(config, seed)
        return render(values, front, text_in, negative_in)


def register_routes():
    # Keep importing the package outside ComfyUI possible for scripts and tests.
    server = getattr(sys.modules.get('server'), 'PromptServer', None)
    if server is None or not getattr(server, 'instance', None):
        return
    from aiohttp import web

    @server.instance.routes.get('/portrait-master/v4/catalog')
    async def catalog(request):
        return web.json_response({'sections': SECTIONS, 'fields': FIELDS, 'random': RANDOM})

    @server.instance.routes.post('/portrait-master/v4/preview')
    async def preview(request):
        try:
            body = await request.json()
            if not isinstance(body, dict) or not isinstance(body.get('config'), str):
                raise ValueError('Missing config')
            outputs = PortraitMasterV4().compose(body['config'], body.get('seed', 0))
        except (ValueError, TypeError, RecursionError):
            raise web.HTTPBadRequest(text='Invalid portrait settings')
        return web.json_response(dict(zip(PortraitMasterV4.RETURN_NAMES, outputs)))
