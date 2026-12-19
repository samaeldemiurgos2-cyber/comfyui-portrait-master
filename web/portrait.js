import { app } from '../../scripts/app.js';
import { api } from '../../scripts/api.js';

const TYPE = 'PortraitMasterV4';
const ROOT = '/portrait-master/v4';
const LANG_KEY = 'portrait-master.language';
const PRESET_KEY = 'portrait-master.presets.v4';
const asset = path => new URL(path, import.meta.url);
const widget = (node, name) => node.widgets?.find(w => w.name === name);
const defaults = { version: 4, values: {}, disabled: [], front: false };
const builtins = {
    blank: defaults,
    studio: { ...defaults, values: {
        gender: 'Woman', age: '34', eyes_color: 'Green', hair_color: 'Chestnut',
        facial_expression: 'Calm', natural_skin: 1, shot: 'Head and shoulders portrait',
        camera_lens: '85mm', light_type: 'Soft Light', light_direction: 'Light from top-left',
        light_weight: 1.15, background: 'gray', photorealism_improvement: true,
    } },
    frontal: { ...defaults, front: true, values: { age: '34', gender: 'Woman', eyes_color: 'Green' } },
};

let language = navigator.language.startsWith('it') ? 'it' : 'en';
try {
    const saved = localStorage.getItem(LANG_KEY);
    if (['en', 'it'].includes(saved)) language = saved;
} catch { /* Browser storage can be disabled. */ }

async function json(response) {
    if (!response.ok) throw new Error(`Portrait Master: HTTP ${response.status}`);
    return response.json();
}

const dictionaries = Promise.all(['en', 'it', 'it-options'].map(id =>
    fetch(asset(`i18n/${id}.json`)).then(json)
)).then(([en, it, options]) => ({ en, it, options }));
let catalog, editor;

function localize(node, ui) {
    const button = widget(node, 'portrait_editor');
    if (button) button.label = ui.open;
    const seed = widget(node, 'seed');
    if (seed) seed.label = ui.seed;
    for (const port of [...node.inputs, ...node.outputs]) {
        if (Object.hasOwn(ui, port.name)) port.label = ui[port.name];
    }
    node.setDirtyCanvas(true, true);
}

function element(tag, text, attrs = {}) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    Object.assign(el, attrs);
    return el;
}

const lightPositions = {
    'top-left': '22% 22%', top: '50% 8%', 'top-right': '78% 22%', left: '10% 50%',
    right: '90% 50%', bottom: '50% 92%', 'bottom-right': '78% 78%',
    'bottom-left': '22% 78%', front: '50% 50%', rear: '-25% 100%',
};

function openEditor(node, dict, { sections, fields, random }) {
    editor?.close();
    const config = widget(node, 'config');
    const seed = widget(node, 'seed');
    const host = element('div', undefined, { id: 'portrait-master-editor' });
    const root = host.attachShadow({ mode: 'open' });
    root.innerHTML = `
        <header><h2></h2><select id="language"><option value="en">English</option><option value="it">Italiano</option></select>
            <button id="presets"></button><button id="close">×</button></header>
        <div class="bank" hidden>
            <div class="bar"><select id="saved"></select><button id="load"></button><button id="delete"></button></div>
            <div class="bar"><input id="name" maxlength="80"><button id="save"></button></div>
            <small role="status" id="status"></small>
        </div>
        <div class="tools"><div class="bar"><input id="query" type="search">
            <label><span id="seedLabel"></span><input type="number" id="seed" min="0" max="9007199254740991"></label>
            <button id="next">+1</button></div><select id="jump"></select></div>
        <div class="workspace"><nav></nav><main></main></div>
        <footer><div class="bar"><b></b><select id="format"></select><button id="copy"></button></div>
            <p id="result" aria-live="polite"></p><small id="upstream"></small></footer>`;
    root.prepend(element('link', undefined, { rel: 'stylesheet', href: asset('editor.css').href }));
    const $ = selector => root.querySelector(selector);
    const linked = key => node.inputs.some(input => input.name === key && input.link != null);
    let state, section = 'identity', format = 'weighted', message = '', timer, requestId = 0;
    let t = dict[language];
    const names = Object.keys(sections);
    const presets = new Map();
    try {
        for (const [name, value] of JSON.parse(localStorage.getItem(PRESET_KEY) || '[]')) presets.set(name, value);
    } catch { message = 'storage'; }

    function close() {
        clearInterval(sync);
        clearTimeout(timer);
        requestId++;
        host.remove();
        editor = null;
    }
    function readConfig() {
        try {
            const data = JSON.parse(config.value);
            if (!data || Array.isArray(data) || typeof data !== 'object' || (data.version && data.version !== 4)) throw Error();
            state = { ...defaults, ...data, values: { ...data.values }, disabled: [...(data.disabled || [])] };
            if (message === 'invalid') message = '';
        } catch {
            state = structuredClone(defaults);
            message = 'invalid';
            $('.bank').hidden = false;
        }
    }
    let previousConfig = config.value, previousSeed = seed.value;
    // Undo, workflow changes and editing the seed on the canvas can happen while open.
    const sync = setInterval(() => {
        if (!node.graph || node.graph.getNodeById(node.id) !== node) return close();
        if (config.value !== previousConfig) {
            previousConfig = config.value;
            readConfig();
            draw();
        }
        if (seed.value !== previousSeed) {
            previousSeed = seed.value;
            $('#seed').value = previousSeed;
            preview();
        }
    }, 350);

    function commit(nextSeed = seed.value) {
        const graph = node.graph;
        if (!graph) return close();
        graph.beforeChange?.(node);
        previousConfig = config.value = JSON.stringify(state);
        previousSeed = seed.value = nextSeed;
        $('#seed').value = nextSeed;
        graph.afterChange?.(node);
        node.setDirtyCanvas(true, true);
        preview();
    }

    function preview() {
        const id = ++requestId;
        clearTimeout(timer);
        $('#result').textContent = '…';
        $('#copy').disabled = true;
        $('#copy').textContent = t.ui.copy;
        $('#upstream').hidden = !node.inputs.some(input => input.link != null);
        timer = setTimeout(async () => {
            try {
                const result = await api.fetchApi(`${ROOT}/preview`, {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ config: config.value, seed: seed.value }),
                }).then(json);
                if (id !== requestId) return;
                $('#result').textContent = result[format] || t.ui.emptyPrompt;
                $('#copy').disabled = !result[format];
            } catch {
                if (id === requestId) $('#result').textContent = t.ui.previewError;
            }
        }, 120);
    }

    function isEnabled(name) {
        return name === 'front' ? state.front : !state.disabled.includes(name);
    }
    function choose(name) {
        section = name;
        $('#query').value = '';
        drawFields();
    }
    function optionText(key, value) {
        if (value === '-') return `— ${t.ui.exclude}`;
        if (value === random) return `${t.ui.random} 🎲`;
        if (key === 'style') return t.styles[value] ?? value;
        return language === 'it' ? dict.options[value] ?? value : value;
    }
    function row(key) {
        const field = fields[key];
        const value = state.values[key] ?? field.default;
        const line = element('div', undefined, { className: 'row' });
        const label = element('label', t.fields[key] ?? key, { htmlFor: `pm-${key}`, title: key });
        const control = element('div', undefined, { className: 'control' });
        let input, output, sphere;
        if (field.type === 'list') {
            input = element('select');
            for (const item of field.choices) input.add(new Option(optionText(key, item), item));
            input.value = value;
            if (key === 'light_direction') {
                sphere = element('span', undefined, { className: 'sphere' });
                label.prepend(sphere);
            }
        } else if (field.type === 'FLOAT') {
            input = element('input', undefined, { type: 'range', min: field.min, max: field.max, step: field.step, value });
            output = element('output');
            control.append(output);
        } else if (field.type === 'BOOLEAN') {
            input = element('input', undefined, { type: 'checkbox', checked: value });
        } else {
            input = element('textarea', undefined, { rows: 2, value });
        }
        input.id = label.htmlFor;
        control.prepend(input);
        line.append(label, control);
        function decorate(current) {
            if (sphere) sphere.style.setProperty('--pos', lightPositions[current.replace('Light from ', '')] || '50% 50%');
            if (output) output.textContent = current.toFixed(2);
            line.classList.toggle('changed', current !== field.default);
        }
        decorate(value);
        input.oninput = () => {
            const next = field.type === 'FLOAT' ? input.valueAsNumber : field.type === 'BOOLEAN' ? input.checked : input.value;
            if (next === field.default) delete state.values[key];
            else state.values[key] = next;
            decorate(next);
            if (key === 'negative_prompt') format = 'negative';
            else if (key === 'style' || key === 'add_extra_instructions') format = 'natural';
            $('#format').value = format;
            commit();
        };
        return line;
    }

    function drawFields() {
        const query = $('#query').value.trim().toLowerCase();
        const keys = query ? Object.keys(fields).filter(key => {
            const values = fields[key].choices || [];
            return [key, key.replaceAll('_', ' '), t.fields[key], ...values, ...values.map(x => optionText(key, x))]
                .some(value => value?.toLowerCase().includes(query));
        }) : sections[section];
        $('nav').replaceChildren();
        $('#jump').replaceChildren();
        for (const name of names) {
            const caption = t.sections[name];
            const button = element('button', caption, { onclick: () => choose(name) });
            button.setAttribute('aria-current', String(name === section && !query));
            button.classList.toggle('off', !isEnabled(name));
            button.append(element('small', sections[name].length));
            $('nav').append(button);
            $('#jump').add(new Option(caption, name));
        }
        if (query) $('#jump').add(new Option(t.ui.results, ''));
        $('#jump').value = query ? '' : section;
        const heading = element('div', undefined, { className: 'bar' });
        heading.append(element('h3', query ? `${t.ui.results} · ${keys.length}` : t.sections[section]));
        if (!query) {
            const check = element('input', undefined, { type: 'checkbox', checked: isEnabled(section) });
            const label = element('label', t.ui.enabled);
            label.prepend(check);
            heading.append(label);
            check.onchange = () => {
                if (section === 'front') state.front = check.checked;
                else state.disabled = check.checked ? state.disabled.filter(s => s !== section) : [...state.disabled, section];
                commit();
                drawFields();
            };
            heading.append(element('button', t.ui.reset, { onclick() {
                for (const key of keys) delete state.values[key];
                commit();
                drawFields();
            } }));
        }
        const main = $('main');
        main.replaceChildren(heading);
        const hint = !isEnabled(section) && section !== 'front' ? t.ui.paused : t.hints[section];
        if (!query && hint) main.append(element('p', hint, { className: 'hint' }));
        if (!keys.length) main.append(element('p', t.ui.empty, { className: 'hint' }));
        for (const key of keys) main.append(row(key));
        main.scrollTop = 0;
    }

    function listPresets(selected = 'studio') {
        const menu = $('#saved');
        menu.replaceChildren();
        for (const key of Object.keys(builtins)) menu.add(new Option(t.ui[key], key));
        for (const name of presets.keys()) menu.add(new Option(name, `user:${name}`));
        menu.value = selected;
        $('#delete').disabled = !menu.value.startsWith('user:');
    }
    function savePresets(selected) {
        try {
            localStorage.setItem(PRESET_KEY, JSON.stringify([...presets]));
            message = 'saved';
        } catch { message = 'storage'; }
        $('#status').textContent = t.ui[message];
        listPresets(selected);
    }
    $('#saved').onchange = e => { $('#delete').disabled = !e.target.value.startsWith('user:'); };
    $('#save').onclick = () => {
        const name = $('#name').value.trim();
        if (!name) return $('#name').focus();
        if (presets.has(name) && !confirm(t.ui.confirm)) return;
        presets.set(name, { config: structuredClone(state), seed: seed.value });
        savePresets(`user:${name}`);
    };
    $('#delete').onclick = () => {
        if (!confirm(t.ui.confirmDelete)) return;
        presets.delete($('#saved').value.slice(5));
        savePresets();
    };
    $('#load').onclick = () => {
        const key = $('#saved').value;
        const saved = key.startsWith('user:') ? presets.get(key.slice(5)) : null;
        state = structuredClone(saved?.config ?? builtins[key]);
        message = '';
        $('#status').textContent = '';
        commit(saved?.seed ?? seed.value);
        drawFields();
    };
    $('#presets').onclick = () => {
        $('.bank').hidden = !$('.bank').hidden;
        $('#presets').classList.toggle('active', !$('.bank').hidden);
    };
    $('#copy').onclick = async () => {
        try {
            await navigator.clipboard.writeText($('#result').textContent);
            $('#copy').textContent = t.ui.copied;
        } catch { $('#copy').title = t.ui.copyFail; }
    };
    $('#language').onchange = e => {
        language = e.target.value;
        try { localStorage.setItem(LANG_KEY, language); } catch { /* Session only. */ }
        t = dict[language];
        for (const item of node.graph._nodes || [node]) {
            if (item.comfyClass === TYPE) localize(item, t.ui);
        }
        draw();
    };
    $('#query').oninput = drawFields;
    $('#jump').onchange = e => choose(e.target.value);
    $('#format').onchange = e => { format = e.target.value; preview(); };
    $('#seed').onchange = e => commit(Math.min(Number.MAX_SAFE_INTEGER, Math.max(0, Math.trunc(e.target.valueAsNumber || 0))));
    $('#next').onclick = () => commit(seed.value >= Number.MAX_SAFE_INTEGER ? 0 : seed.value + 1);
    $('#close').onclick = close;
    host.onkeydown = e => {
        e.stopPropagation();
        if (e.key === 'Escape') close();
    };
    function draw() {
        host.lang = language;
        $('h2').textContent = `${t.ui.editor} · #${node.id}`;
        $('#language').value = language;
        for (const id of ['language', 'close', 'next']) {
            const el = $('#' + id);
            el.title = t.ui[id];
            el.setAttribute('aria-label', el.title);
        }
        for (const id of ['presets', 'load', 'save', 'delete', 'upstream']) $('#' + id).textContent = t.ui[id];
        $('#jump').setAttribute('aria-label', t.ui.section);
        $('#saved').setAttribute('aria-label', t.ui.choose);
        $('#status').textContent = t.ui[message] || '';
        $('#query').placeholder = t.ui.search;
        $('#name').placeholder = t.ui.name;
        $('#seed').value = seed.value;
        $('#next').disabled = $('#seed').disabled = linked('seed');
        $('#seedLabel').textContent = t.ui.seed;
        $('footer b').textContent = t.ui.preview;
        $('#format').setAttribute('aria-label', t.ui.preview);
        $('#format').replaceChildren(...['weighted', 'natural', 'negative'].map(k => new Option(t.ui[k], k)));
        $('#format').value = format;
        listPresets($('#saved').value || 'studio');
        drawFields();
        preview();
    }
    readConfig();
    draw();
    document.body.append(host);
    editor = { node, close };
}

app.registerExtension({
    name: 'AIWizArt.PortraitMasterV4',
    nodeCreated(node) {
        if (node.comfyClass !== TYPE) return;
        const config = widget(node, 'config');
        // Keep the real STRING widget in place for workflow and API serialization.
        config.type = 'hidden';
        config.computeSize = () => [0, -4];
        node.addWidget('button', 'portrait_editor', null, async () => {
            if (editor?.node === node) return editor.close();
            try {
                catalog ??= await api.fetchApi(`${ROOT}/catalog`).then(json);
                openEditor(node, await dictionaries, catalog);
            } catch (error) {
                console.error(error);
                alert((await dictionaries)[language].ui.failed);
            }
        }, { serialize: false });
        node.setSize([Math.max(node.size[0], 310), node.computeSize()[1]]);
        dictionaries.then(dict => localize(node, dict[language].ui));
    },
});
