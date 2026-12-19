# ComfyUI Portrait Master 4.0

Build a portrait prompt in one ComfyUI node. Open the editor to change the subject, pose, lighting and style, then connect the text output you need. Portrait Master does not generate images or require a model, an LLM, an external service or additional Python packages.

![Portrait Master 4.0 running in ComfyUI. The Light & style section and live preview are open; the Weighted output is connected to Preview as Text.](screenshot/portrait-master-4.0.png)

**Existing workflows:** The six [3.6.0 modular nodes](PORTRAIT_MASTER_3.6.0.md) and the [2.9.2 legacy node](PORTRAIT_MASTER_2.9.2.md) are still registered under their original names. Updating does not replace or convert them. To use the new editor, add **Portrait Master 4.0**.

## Installation

- **ComfyUI Manager:** search for `comfyui-portrait-master` by `florestefano1975` and install or update it. Check that the installed version is 4.0.0 or newer.
- **Manual installation:** from your `ComfyUI/custom_nodes` directory, run `git clone https://github.com/florestefano1975/comfyui-portrait-master`. To update an existing checkout, run `git pull` in that checkout after backing up local changes.

Restart ComfyUI and refresh the browser. The editor ships with the node; no frontend build is needed. Use a current ComfyUI frontend with JavaScript extensions enabled. Tested with ComfyUI 0.49.0 and frontend 1.62.3, with both the classic canvas and Nodes 2.0.

## Make a first portrait

1. Search for **Portrait Master 4.0** or open **AI WizArt → Portrait Master** in the node menu.
2. Click **Open portrait editor**. Use the language selector at the top to switch between **English** and **Italian**. This changes labels, options and help, not the prompt language or saved values. The browser remembers the setting.
3. Open **Presets**, choose **Studio portrait**, and click **Load**. New nodes otherwise start empty.
4. In **Light & style**, adjust the light direction and weight. The sphere illustrates the direction, not the generated image. The live preview updates without queuing a workflow.
5. Connect **Weighted** to **Preview as Text** to inspect the result, or to the text input of a suitable text encoder such as **CLIP Text Encode**. Convert the encoder's text widget to an input if needed. Run the workflow.

Edits apply immediately. Close the panel with **×**, **Esc** while editing, or the node button. Save the workflow to keep the settings and seed. Each node instance has its own configuration; the editor title shows its node ID.

## Inputs and outputs

| Input | Type | Use |
| --- | --- | --- |
| `text_in` | STRING, optional | Prepend text from another node to both positive outputs. |
| `negative_in` | STRING, optional | Prepend text to the negative output. |
| `seed` | INT | Controls random menu choices independently of the image sampler. |
| `config` | STRING | JSON settings managed by the editor. Hidden on the canvas; available in API workflows. |

| Output | Type | Use |
| --- | --- | --- |
| `weighted` | STRING | Tags with explicit weights for encoders that support them. |
| `natural` | STRING | An English description using the selected narrative style without automatically generated weight syntax. |
| `negative` | STRING | Connected negative input plus the negative text from the editor. Empty if neither is set. |

The preview selector only changes what you see and copy. All three outputs are always available. The preview uses the local editor values; upstream text and externally linked seed values are resolved when the workflow runs. Your free text is not translated or stripped of its own prompt syntax.

## Editor reference

Search by translated label, field identifier (for example `iris_details`) or menu option (for example `85mm`). Clear the search or choose a section to return. On narrow screens, the section list becomes a dropdown. A green dot marks a value that differs from its default.

| Section | Controls |
| --- | --- |
| Identity | Gender, age, two nationalities, mix and appearance traits |
| Face | Face shape, expression, asymmetry, cheekbones, jawline, nose and neck |
| Proportions | Symmetry, proportions, balance, harmony and their weights |
| Eyes & brows | Eye shape and color, brows, iris and pupil detail |
| Hair & beard | Hairstyle, color, length, disheveled hair and beard |
| Skin | Skin tone, texture, shine, pores, freckles, wrinkles and other details |
| Lips & makeup | Lip features, two makeup styles and six individually enabled products with colors |
| Body & clothing | Build, proportions and clothing |
| Pose & camera | Pose, framing, camera angle, distance and lens |
| Light & style | Light type and direction, background, two weighted styles and photorealism |
| Front view | Shared subject controls and an optional frontal portrait profile |
| Text & format | Narrative style, extra instructions, opening, additional, closing and negative text |

- **Enabled** includes a section in the prompt. Disable it to omit its contribution while keeping its values. **Reset** restores that section's fields to defaults, including any shared fields.
- **Front view** starts off. When enabled, it uses a frontal, symmetrical, neutral portrait with a white background and soft lighting instead of conflicting expression, symmetry, pose, framing, angle, distance, background and light settings. Its own nationality overrides the identity mix if specified. The other 13 fields are shared, not copies.
- **Exclude** omits an option. A weight of zero omits the corresponding term. Light type and direction share a weight. A makeup color is used only when its product is enabled.
- **Random** selects a value from the field's list. With the same seed, settings and lists, choices repeat. Press **+1** to try another seed. Changing one field does not reroll unrelated fields. This controls prompt text, not facial identity across generated images.
- **Nationality mixing** uses `[first:second:mix]` in the weighted output when both are selected. Use a compatible parser such as [ComfyUI Prompt Control](https://github.com/asagi4/comfyui-prompt-control) for that syntax. Natural language names both without the syntax.

## Presets and portability

The built-in presets are **Empty portrait**, **Studio portrait** and **Front view**. To save a custom preset, enter a name and click **Save**. Select a saved preset and click **Load** to restore its fields, enabled sections, frontal profile and seed. Built-in presets leave the seed unchanged. **Delete** removes a custom preset after confirmation.

Custom presets and the language preference use local storage in the current browser profile and ComfyUI origin. Clearing site data removes them. A saved workflow embeds the node settings, not a reference to a preset. To move a portrait to another machine, share the workflow. The older nodes continue to use their own preset files.

## Translation files

The interface dictionaries are UTF-8 JSON files. Edit the **values**, keeping the keys and structure stable:

- [English](web/i18n/en.json) and [Italian](web/i18n/it.json): `ui`, `sections`, `hints`, `fields` and `styles`.
- [Italian option labels](web/i18n/it-options.json): maps the exact English strings in [lists/](lists/) to Italian. English uses the original list entries. Unmapped choices fall back to their original text.

For example, to rename the editor button, change `ui.open` in each language file. For a new menu option, add the canonical English value to the appropriate list and its matching key to the Italian option dictionary. Restart ComfyUI after list changes and hard-refresh the browser after translation changes.

## API and verification

The ComfyUI class identifier is `PortraitMasterV4`. For API workflows, pass `seed` and a JSON-encoded **string** as `config`. An empty object (`"{}"`) is valid. The decoded settings have this form:

```json
{
  "version": 4,
  "values": {"gender": "Woman", "age": "34", "eyes_color": "Green", "light_type": "Soft Light", "light_weight": 1.15},
  "disabled": ["skin"],
  "front": false
}
```

Use `GET /api/portrait-master/v4/catalog` on your ComfyUI server for the field identifiers, canonical choices, defaults and section keys. `POST /api/portrait-master/v4/preview` accepts a JSON body with the same `config` string and numeric `seed`. It uses the same renderer as the node without executing the graph.

Run `python -m unittest discover -s tests -v` from the repository root to check the renderer, field coverage, legacy registrations and translation keys.

## Troubleshooting

- **Only the older nodes appear:** check the installed version and restart the server. Avoid installing two copies of the package.
- **A raw configuration field appears instead of the editor button:** enable the frontend extension, update the ComfyUI frontend and hard-refresh the browser.
- **An option is missing or invalid:** verify the original English spelling and capitalization in the list files. Restore a built-in preset if needed.
- **A setting seems to have no effect:** check the section switch, weights, individual makeup switches and Front view. Use Preview as Text to see the final result with connected inputs.

[Changelog](CHANGELOG.md) · [License](LICENSE) · [3.6.0 guide](PORTRAIT_MASTER_3.6.0.md) · [2.9.2 guide](PORTRAIT_MASTER_2.9.2.md)

Created by [AI Wiz Art](https://ai-wiz.art) (Stefano Flore) · [Support the project](https://ko-fi.com/stefanoflore75)
