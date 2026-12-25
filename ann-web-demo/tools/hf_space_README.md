---
title: Recitation Annotation Studio
emoji: 📝
colorFrom: green
colorTo: pink
sdk: static
app_file: index.html
short_description: Bilingual Quran recitation annotation demo
license: mit
pinned: false
header: mini
fullWidth: true
tags:
  - quran
  - tajweed
  - annotation
  - arabic
  - browser
---

# Recitation Annotation Studio

A browser-only demo for annotating Quranic recitation errors with
[`quran-transcript`](https://github.com/obadx/quran-transcript).

**Open the app:** [Recitation Annotation Studio](https://obadx-ann-web-demo.static.hf.space)

## Features

- Uthmani text rendered with the `me_quran` font; click any letter to annotate.
- Six error categories with distinct colors: Insert, Delete, Replace, Tashkeel,
  Tajweed, and Sifat.
- **Tashkeel**: detects the letter's original haraka and offers only the other
  three values among fatha, damma, kasra and sukoon.
- **Tajweed**: only shown when a rule's pivot or dependencies overlap the
  clicked letter; count and match rules come from `annotate.py`.
- **Sifat**: all 10 articulation attributes with their available alternatives.
- Phonetic strip: hover a phoneme group to highlight its Uthmani occurrence;
  click it to open Sifat.
- Select sura, aya and a word span; change Moshaf settings; load an audio track
  from a local file or URL.
- Bilingual Arabic/English UI (RTL/LTR), annotations saved per span in
  `localStorage`, and JSON export.

The demo runs the real `quran-transcript` package in the browser via Pyodide,
using a wheel built from the current source tree and included in `data/`.
No audio is uploaded to a server; all processing happens locally in the
browser (Pyodide itself loads from jsDelivr).
