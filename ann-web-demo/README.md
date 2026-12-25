# Recitation Annotation Studio (`ann-web-demo`)

A browser-only demo for annotating Quranic recitations with `quran-transcript`.
It runs the **real package inside the browser** through Pyodide, using a wheel
built from the current working tree (not from PyPI), so changes in `src/` can
be tested immediately after rebuilding the wheel.

## Quick start

From the repository root:

```bash
python3 -m http.server 8765 --directory ann-web-demo
```

Open <http://127.0.0.1:8765/>. The first load downloads Pyodide and its
packages from the jsDelivr CDN; the rest of the demo uses local files.

To rebuild the dev wheel and serve in one command:

```bash
uv run python ann-web-demo/tools/build_dev_wheel.py --serve
```

## Hugging Face Space

The demo is deployed as a public static Space:

- Space page: <https://huggingface.co/spaces/obadx/ann-web-demo>
- Direct app: <https://obadx-ann-web-demo.static.hf.space>

After rebuilding the dev wheel (or changing runtime files), sync the Space with:

```bash
uv run --with huggingface_hub python ann-web-demo/tools/sync_hf_space.py
```

The script reads `HF_TOKEN` from the environment or the repository-root `.env`,
creates the static Space if needed, and uploads only the runtime files
(including `data/` with the current dev wheel) plus `tools/hf_space_README.md`
as the Space card. It also removes old `data/quran_transcript-*.whl` files from
the Space repo so only the current dev wheel remains.

### Updating the deployed demo

From the repository root, run:

```bash
# Rebuild the browser wheel from the current src/ tree.
uv run python ann-web-demo/tools/build_dev_wheel.py

# Upload the updated app + wheel to the Hugging Face Space.
uv run --with huggingface_hub python ann-web-demo/tools/sync_hf_space.py
```

Useful sync options:

```bash
# Update only the app + data, leaving the Space README card unchanged.
uv run --with huggingface_hub python ann-web-demo/tools/sync_hf_space.py --app-only

# Update only the Space README card from tools/hf_space_README.md.
uv run --with huggingface_hub python ann-web-demo/tools/sync_hf_space.py --readme-only
```

If only demo runtime files changed (not `src/`), skip the wheel rebuild and run
the sync command directly.

## Dev wheel workflow

The browser installs `data/quran_transcript-<version>-py3-none-any.whl`. That
wheel is generated from the current source tree. After editing anything in
`src/quran_transcript/` (including `phonetics/annotate.py`), rebuild it:

```bash
uv run python ann-web-demo/tools/build_dev_wheel.py
```

The script:

1. runs `uv build --wheel` on the repository root,
2. relaxes the wheel metadata for Pyodide (`numpy`, `pydantic`) and drops the
   native `Levenshtein` dependency,
3. replaces the wheel in `data/`,
4. regenerates `data/moshaf_schema.json` from the current source,
5. writes `data/manifest.json` (wheel name, versions, build hash, deps).

Then refresh the browser page. The status badge shows the installed
`quran-transcript` version. Use a hard refresh if the browser cached the old
wheel.

> The app reads `phonetics/annotate.py` dynamically when it loads. If you edit
> `_taj_to_possilble_mistaks`, rebuild the wheel and reload the page to see the
> new options in the Tajweed panel.

## What the demo does

- **Verse & span controls**: choose sura and aya, and select a span by words
  (`from word` / `to word`). The selected Uthmani text is phonetized with
  `quran_phonetizer(..., sura_idx=sura)` so start/stop effects are respected.
- **Moshaf settings**: generated from `MoshafAttributes` JSON schema and saved
  locally; changing any setting re-runs the phonetizer.
- **Audio**: load a local track or an audio URL, play with `<audio controls>`,
  and change playback speed. This is for the human annotator; there is no ASR.
- **Clickable Uthmani text**: rendered in the same `me_quran` font as
  `app/render_errors_html.py`, preserving Arabic shaping via the CSS Custom
  Highlight API. Click any letter cluster to open the error menu:
  1. **Insert** (green): insertion position (before/after) + heard phoneme(s).
  2. **Delete** (red): mark the clicked letter cluster deleted directly.
  3. **Replace** (yellow): expected phoneme group(s) mapped to the letter +
     heard replacement phoneme(s).
  4. **Tashkeel** (rose): detects the letter's original tashkeel (from its
     Uthmani marks, falling back to the mapped phoneme group) and offers only
     the other 3 values among fatha, damma, kasra and sukoon. Stores the
     original/heard tashkeel.
  5. **Tajweed** (blue): shown only when at least one rule's pivot or
     dependencies overlap the clicked letter (otherwise the menu item is
     hidden). The dialog reads `annotate.py` entries:
     - `correctness == "count"` → decimal count input (with `golden_len` when
       available), plus optional alternatives if `reps` is non-empty;
     - `correctness == "match"` → selectable alternatives from `reps`
       (rule names localized, phonemes shown as glyph + names).
  6. **Sifat** (purple): all 10 sifat for the mapped phoneme group(s) with all
     available alternatives. Change any sifat away from its expected value.
- **Phonetic strip**: every grouped phoneme (`chunck_phonemes`) is clickable
  and opens its Sifat panel. Hovering a group highlights its mapped Uthmani
  occurrence in teal (above annotation colors); clicking keeps a stronger
  purple preview while the dialog is open. Annotations of
  Tashkeel/Sifat/Replace/Delete/Insert also tint the corresponding phoneme groups.
- **Annotations sidebar**: cards with category colors, details, remove button,
  click to focus/highlight, clear all, and JSON export. Annotations are saved
  per `sura:aya:word-span` in `localStorage`.
- **Bilingual**: Arabic/English toggle in the header, RTL/LTR switching,
  localized labels, sura names, rule names, phonemes and sifat. Language choice
  is persisted in `localStorage`.

## Files

```text
ann-web-demo/
├── index.html
├── app.css
├── app.js              # UI, highlights, hit-testing, dialogs, annotations
├── quran.js            # Pyodide bridge + embedded Python API
├── i18n.js             # AR/EN strings + sura name list
├── audio.js            # <audio> wrapper
├── fonts/              # me_quran_Regular.ttf, HafsSmart_08.ttf
├── data/
│   ├── manifest.json
│   ├── moshaf_schema.json
│   ├── quran_transcript-<version>-py3-none-any.whl   # dev build
│   ├── Levenshtein.py  # pure-Python shim for Pyodide
│   └── attrs-*.whl, fuzzysearch-*.whl, xmltodict-*.whl
└── tools/
    └── build_dev_wheel.py
```

## Notes & limitations

- This is a demo foundation, not a final annotation platform:
  - annotations are stored only in this browser's `localStorage`;
  - audio playback has no word-level timestamps or forced alignment;
  - the phonetizer works on the selected span, and start/stop context is
    controlled by the word range.
- `Levenshtein.py` and the vendored small dependency wheels were copied from
  the sibling `../quran-muaalem/web/data/` directory, matching the approach
  used by the quran-muaalem web demo.
- The browser needs network access to load Pyodide from
  `https://cdn.jsdelivr.net/pyodide/v0.28.3/full/`.
