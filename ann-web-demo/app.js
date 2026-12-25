import { initQuran, quranMeta, quranPhonetize, quranVersion } from "./quran.js";
import { AudioController } from "./audio.js";
import {
  initI18n,
  getLang,
  setLang,
  t,
  suraNameEn,
} from "./i18n.js";

const $ = (id) => document.getElementById(id);

const MOSHAF_STORAGE_KEY = "ann_moshaf_settings_v1";
const ANNOTATIONS_STORAGE_KEY = "ann_annotations_v1";
const AUDIO_SPEED_KEY = "ann_audio_speed_v1";

const BASIC_MOSHAF_FIELDS = [
  "rewaya",
  "recitation_speed",
  "madd_monfasel_len",
  "madd_mottasel_len",
  "madd_mottasel_waqf",
  "madd_aared_len",
  "madd_alleen_len",
  "ghonna_lam_and_raa",
  "meem_mokhfah",
  "tasheel_or_madd",
];

const CATEGORIES = ["insert", "delete", "replace", "tashkeel", "tajweed", "sifat"];
const HIGHLIGHT_NAMES = [
  ...CATEGORIES.map((c) => `ann-${c}`),
  "ann-hover",
  "ann-selected",
  "ann-preview",
  "ann-preview-tashkeel",
  "ann-preview-tajweed",
  "ann-preview-sifat",
  "ann-group-hover",
  "ann-focus",
];
const CATEGORY_PRIORITY = {
  insert: 2,
  delete: 3,
  replace: 4,
  tashkeel: 5,
  tajweed: 6,
  sifat: 7,
};

const TASHKEEL_VALUES = [
  { value: "fatha", glyph: "\u0640\u064E" },
  { value: "dama", glyph: "\u0640\u064F" },
  { value: "kasra", glyph: "\u0640\u0650" },
  { value: "skoon", glyph: "\u0640\u0652" },
];

const TASHKEEL_MARKS = [
  { value: "fatha", chars: ["\u064E", "\u064B"] },
  { value: "dama", chars: ["\u064F", "\u064C"] },
  { value: "kasra", chars: ["\u0650", "\u064D"] },
  { value: "skoon", chars: ["\u0652"] },
];

const LOADING_KEYS = {
  manifest: "loading.manifest",
  pyodide: "loading.pyodide",
  numpy: "loading.numpy",
  micropip: "loading.micropip",
  pydantic: "loading.pydantic",
  deps: "loading.deps",
  wheel: "loading.wheel",
  shim: "loading.shim",
  python: "loading.python",
  ready: "loading.ready",
};
const LOADING_ORDER = Object.keys(LOADING_KEYS);

const state = {
  meta: null,
  moshafSchema: null,
  moshafDefaults: {},
  moshafSettings: {},
  data: null,
  clusters: [],
  charToCluster: [],
  uthNode: null,
  annotations: [],
  selected: null,
  hoveredClusterIndex: null,
  menuOpen: false,
  menuAffectedRules: [],
  editor: null,
  focusedAnnotationId: null,
  loadSeq: 0,
  loadingKey: null,
  audio: null,
  audioName: "",
  audioError: null,
  speed: 1,
};

// --------------------------------------------------------------------------
// Generic helpers

function h(tag, className = "", text = undefined) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function formatNumber(value) {
  if (typeof value !== "number") return String(value);
  if (Number.isInteger(value)) return String(value);
  return String(Number(value.toFixed(2)));
}

function newId() {
  if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  return `ann-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 9)}`;
}

function supportsHighlights() {
  return !!(
    window.CSS &&
    CSS.highlights &&
    typeof window.Highlight === "function" &&
    typeof Highlight.prototype.add === "function"
  );
}

function announce(message) {
  const el = $("liveRegion");
  if (!el) return;
  el.textContent = "";
  window.setTimeout(() => {
    el.textContent = message;
  }, 20);
}

function localize(entity, lang = getLang()) {
  if (!entity) return "";
  const primary = entity[lang];
  if (primary) return primary;
  return entity.en || entity.ar || "";
}

function otherLang(lang = getLang()) {
  return lang === "ar" ? "en" : "ar";
}

// --------------------------------------------------------------------------
// Phoneme & sifat display helpers

function phonemeName(ch, lang = getLang()) {
  const map = state.meta && state.meta.phoneme_map;
  const entry = map && map[ch];
  if (!entry) return ch;
  return entry[lang] || entry.en || ch;
}

function phonemeSeqNames(text, lang = getLang()) {
  if (!text) return "";
  const labels = [...text].map((ch) => phonemeName(ch, lang));
  const grouped = [];
  for (const label of labels) {
    if (grouped.length && grouped[grouped.length - 1][0] === label) {
      grouped[grouped.length - 1][1] += 1;
    } else {
      grouped.push([label, 1]);
    }
  }
  return grouped
    .map(([label, count]) => (count > 1 ? `${label} ×${count}` : label))
    .join(" + ");
}

function sifatFieldDef(key) {
  if (!state.meta) return null;
  return state.meta.sifat_fields.find((f) => f.key === key) || null;
}

function sifatFieldLabel(key, lang = getLang()) {
  const def = sifatFieldDef(key);
  if (!def) return key;
  return def[lang] || def.en || key;
}

function sifatOptionLabelFromField(field, value, lang = getLang()) {
  if (!field) return String(value);
  const option = field.options.find((o) => o.value === value);
  if (!option) return String(value);
  return option[lang] || option.en || String(value);
}

function sifatOptionLabel(key, value, lang = getLang()) {
  return sifatOptionLabelFromField(sifatFieldDef(key), value, lang);
}

function tashkeelGlyph(value) {
  const entry = TASHKEEL_VALUES.find((item) => item.value === value);
  return entry ? entry.glyph : "";
}

function tashkeelLabel(value) {
  return t(`tashkeel.${value}`);
}

function makeTashkeelLine(label, value) {
  const line = h("div", "ann-line");
  line.appendChild(document.createTextNode(`${label}: `));
  const glyph = tashkeelGlyph(value);
  if (glyph) line.appendChild(h("span", "haraka-glyph", glyph));
  line.appendChild(document.createTextNode(` ${tashkeelLabel(value)}`));
  return line;
}

function ruleLocalized(rule, lang = getLang()) {
  if (!rule) return "";
  return rule[`name_${lang}`] || rule.name_en || rule.name_ar || rule.rule_type || "";
}

function repLocalized(rep, lang = getLang()) {
  if (!rep) return "";
  return rep[lang] || rep.en || rep.ar || rep.value || "";
}

function phonemeInfoLine(prefix, phText) {
  const line = h("div", "ann-line");
  line.appendChild(document.createTextNode(`${prefix}: `));
  if (!phText) {
    line.appendChild(document.createTextNode("—"));
    return line;
  }
  line.appendChild(h("span", "ph-glyph", phText));
  const names = phonemeSeqNames(phText, getLang());
  if (names) line.appendChild(document.createTextNode(` (${names})`));
  return line;
}

// --------------------------------------------------------------------------
// Text clusters (Uthmani)

function isAttachedChar(ch) {
  if (ch === "\u0640" || ch === "\u06E5" || ch === "\u06E6") return true;
  return /\p{M}/u.test(ch);
}

function isSpaceChar(ch) {
  return /\s/.test(ch);
}

function buildClusters(text) {
  const clusters = [];
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    const start = i;
    if (isSpaceChar(ch)) {
      clusters.push({ start, end: start + 1, text: ch, isSpace: true });
      i += 1;
      continue;
    }
    i += 1;
    while (i < text.length && isAttachedChar(text[i])) {
      i += 1;
    }
    clusters.push({
      start,
      end: i,
      text: text.slice(start, i),
      isSpace: false,
    });
  }
  return clusters;
}

function buildCharClusterMap(text, clusters) {
  const map = new Array(text.length).fill(-1);
  clusters.forEach((cluster, index) => {
    for (let i = cluster.start; i < cluster.end; i += 1) {
      map[i] = index;
    }
  });
  return map;
}

function groupsForSpans(spans) {
  if (!state.data) return [];
  const clean = (spans || []).filter(
    (s) => Array.isArray(s) && s.length === 2 && s[1] > s[0]
  );
  if (!clean.length) return [];
  const out = [];
  for (const group of state.data.sifat_groups) {
    if (group.end_uth <= group.start_uth) continue;
    const overlaps = clean.some(
      ([start, end]) =>
        group.start_uth < end && group.end_uth > start
    );
    if (overlaps) out.push(group.index);
  }
  return out;
}

function uthTextSlice(span) {
  if (!state.data || !span) return "";
  const text = state.data.uthmani_text;
  const start = clamp(span[0], 0, text.length);
  const end = clamp(span[1], start, text.length);
  return text.slice(start, end);
}

// --------------------------------------------------------------------------
// Highlights (CSS Custom Highlight API)

function makeRange(start, end) {
  if (!state.uthNode) return null;
  const length = state.uthNode.length;
  const s = clamp(start, 0, length);
  const e = clamp(end, s, length);
  if (s >= e) return null;
  const range = document.createRange();
  range.setStart(state.uthNode, s);
  range.setEnd(state.uthNode, e);
  return range;
}

function setNamedHighlight(name, ranges, priority = 0) {
  if (!supportsHighlights()) return;
  CSS.highlights.delete(name);
  if (!ranges || !ranges.length) return;
  const highlight = new Highlight();
  for (const range of ranges) {
    if (range) highlight.add(range);
  }
  try {
    highlight.priority = priority;
  } catch {
    /* older implementations */
  }
  CSS.highlights.set(name, highlight);
}

function clearAllHighlights() {
  if (!supportsHighlights()) return;
  for (const name of HIGHLIGHT_NAMES) CSS.highlights.delete(name);
}

function clearPreviewHighlights() {
  if (!supportsHighlights()) return;
  for (const name of [
    "ann-preview",
    "ann-preview-tashkeel",
    "ann-preview-tajweed",
    "ann-preview-sifat",
  ]) {
    CSS.highlights.delete(name);
  }
}

function setPreviewSpans(spans, category = "neutral") {
  clearGroupHoverHighlight();
  if (!supportsHighlights()) return;
  clearPreviewHighlights();
  const ranges = [];
  for (const span of spans || []) {
    if (!span) continue;
    const range = makeRange(span[0], span[1]);
    if (range) ranges.push(range);
  }
  if (!ranges.length) return;
  const name =
    category === "tajweed"
      ? "ann-preview-tajweed"
      : category === "sifat"
      ? "ann-preview-sifat"
      : category === "tashkeel"
      ? "ann-preview-tashkeel"
      : "ann-preview";
  setNamedHighlight(name, ranges, 15);
}

function clearGroupHoverHighlight() {
  if (!supportsHighlights()) return;
  CSS.highlights.delete("ann-group-hover");
}

function setGroupHoverHighlight(group) {
  if (!supportsHighlights()) return;
  clearGroupHoverHighlight();
  if (!group || !(group.end_uth > group.start_uth)) return;
  const range = makeRange(group.start_uth, group.end_uth);
  setNamedHighlight("ann-group-hover", range ? [range] : [], 40);
}

function annotationSpans(annotation) {
  if (
    annotation.category === "tajweed" &&
    Array.isArray(annotation.spans) &&
    annotation.spans.length
  ) {
    return annotation.spans;
  }
  if (Array.isArray(annotation.uth_span)) return [annotation.uth_span];
  return [];
}

function updateAnnotationHighlights() {
  if (!supportsHighlights()) return;
  const rangesByCat = {};
  for (const cat of CATEGORIES) rangesByCat[cat] = [];
  for (const annotation of state.annotations) {
    if (!rangesByCat[annotation.category]) continue;
    for (const span of annotationSpans(annotation)) {
      const range = makeRange(span[0], span[1]);
      if (range) rangesByCat[annotation.category].push(range);
    }
  }
  for (const cat of CATEGORIES) {
    setNamedHighlight(`ann-${cat}`, rangesByCat[cat], CATEGORY_PRIORITY[cat]);
  }

  const focusRanges = [];
  if (state.focusedAnnotationId) {
    const annotation = state.annotations.find(
      (a) => a.id === state.focusedAnnotationId
    );
    if (annotation) {
      for (const span of annotationSpans(annotation)) {
        const range = makeRange(span[0], span[1]);
        if (range) focusRanges.push(range);
      }
    }
  }
  setNamedHighlight("ann-focus", focusRanges, 30);
}

function setSelectedCluster(cluster) {
  state.selected = cluster || null;
  if (!supportsHighlights()) return;
  if (!cluster) {
    setNamedHighlight("ann-selected", [], 20);
    return;
  }
  const range = makeRange(cluster.start, cluster.end);
  setNamedHighlight("ann-selected", range ? [range] : [], 20);
}

function setHoveredCluster(index) {
  if (state.hoveredClusterIndex === index) return;
  state.hoveredClusterIndex = index;
  if (!supportsHighlights()) return;
  if (index === null || index === undefined) {
    setNamedHighlight("ann-hover", [], 0);
    return;
  }
  const cluster = state.clusters[index];
  if (!cluster || cluster.isSpace) {
    setNamedHighlight("ann-hover", [], 0);
    return;
  }
  const range = makeRange(cluster.start, cluster.end);
  setNamedHighlight("ann-hover", range ? [range] : [], 0);
}

// --------------------------------------------------------------------------
// Hit-testing the Uthmani text

function clusterRect(cluster) {
  if (!state.uthNode || !cluster) return null;
  try {
    const range = document.createRange();
    range.setStart(state.uthNode, cluster.start);
    range.setEnd(state.uthNode, cluster.end);
    const rect = range.getBoundingClientRect();
    if (!rect || (rect.width === 0 && rect.height === 0)) return null;
    return rect;
  } catch {
    return null;
  }
}

function caretOffsetAtPoint(x, y) {
  if (typeof document.caretPositionFromPoint === "function") {
    try {
      const pos = document.caretPositionFromPoint(x, y);
      if (pos && pos.offsetNode === state.uthNode) return pos.offset;
    } catch {
      /* try fallback */
    }
  }
  if (typeof document.caretRangeFromPoint === "function") {
    try {
      const range = document.caretRangeFromPoint(x, y);
      if (range && range.startContainer === state.uthNode) return range.startOffset;
    } catch {
      /* ignore */
    }
  }
  return null;
}

function pointInRect(x, y, rect, slack = 2) {
  return (
    x >= rect.left - slack &&
    x <= rect.right + slack &&
    y >= rect.top - slack &&
    y <= rect.bottom + slack
  );
}

function pointRectDistance(x, y, rect) {
  const dx = Math.max(rect.left - x, 0, x - rect.right);
  const dy = Math.max(rect.top - y, 0, y - rect.bottom);
  return Math.hypot(dx, dy);
}

function findClusterAtPoint(x, y, { fullScan = true } = {}) {
  if (!state.uthNode || !state.uthNode.length) return null;

  // In RTL text with combining marks, caretPositionFromPoint can land on a
  // neighbouring cluster even when the pointer is inside the glyph. Use it
  // only as a hint, then hit-test the actual cluster rects.
  const offset = caretOffsetAtPoint(x, y);
  if (offset !== null && offset !== undefined) {
    const length = state.uthNode.length;
    const centerChar = clamp(offset, 0, length - 1);
    const centerCluster =
      state.charToCluster[centerChar] ?? state.charToCluster[Math.max(0, centerChar - 1)];
    if (centerCluster !== undefined && centerCluster >= 0) {
      let best = null;
      let bestDistance = Infinity;
      const radius = 8;
      for (
        let index = Math.max(0, centerCluster - radius);
        index <= Math.min(state.clusters.length - 1, centerCluster + radius);
        index += 1
      ) {
        const cluster = state.clusters[index];
        if (!cluster || cluster.isSpace) continue;
        const rect = clusterRect(cluster);
        if (!rect) continue;
        if (pointInRect(x, y, rect, 1)) {
          return { cluster, index, rect };
        }
        const distance = pointRectDistance(x, y, rect);
        if (distance < bestDistance) {
          bestDistance = distance;
          best = { cluster, index, rect };
        }
      }
      if (best && bestDistance <= 2) return best;
      if (!fullScan) return null;
    }
  }
  if (!fullScan) return null;

  let best = null;
  let bestDistance = Infinity;
  for (let index = 0; index < state.clusters.length; index += 1) {
    const cluster = state.clusters[index];
    if (!cluster || cluster.isSpace) continue;
    const rect = clusterRect(cluster);
    if (!rect) continue;
    if (pointInRect(x, y, rect, 1)) {
      return { cluster, index, rect };
    }
    const distance = pointRectDistance(x, y, rect);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = { cluster, index, rect };
    }
  }
  return best && bestDistance <= 3 ? best : null;
}

let hoverRaf = null;
let lastHoverPoint = null;

function onUthmaniPointerMove(event) {
  if (!state.uthNode || state.editor || state.menuOpen) {
    setHoveredCluster(null);
    return;
  }
  lastHoverPoint = { x: event.clientX, y: event.clientY };
  if (hoverRaf !== null) return;
  hoverRaf = window.requestAnimationFrame(() => {
    hoverRaf = null;
    if (!lastHoverPoint || state.editor || state.menuOpen) {
      setHoveredCluster(null);
      return;
    }
    const hit = findClusterAtPoint(lastHoverPoint.x, lastHoverPoint.y, {
      fullScan: false,
    });
    setHoveredCluster(hit ? hit.index : null);
  });
}

function onUthmaniPointerLeave() {
  lastHoverPoint = null;
  if (hoverRaf !== null) {
    window.cancelAnimationFrame(hoverRaf);
    hoverRaf = null;
  }
  setHoveredCluster(null);
}

function onUthmaniClick(event) {
  if (!state.data || state.editor) return;
  const hit = findClusterAtPoint(event.clientX, event.clientY);
  if (!hit) {
    hideLetterMenu();
    setSelectedCluster(null);
    return;
  }
  const alreadySelected =
    state.selected &&
    state.selected.start === hit.cluster.start &&
    state.selected.end === hit.cluster.end;
  if (alreadySelected && state.menuOpen) {
    hideLetterMenu();
    setSelectedCluster(null);
    return;
  }
  setHoveredCluster(null);
  setSelectedCluster(hit.cluster);
  showLetterMenu(hit.cluster, hit.rect);
}

// --------------------------------------------------------------------------
// Letter popup menu

function positionLetterMenu(rect) {
  const menu = $("letterMenu");
  if (!menu || !rect) return;
  const margin = 8;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const mw = menu.offsetWidth;
  const mh = menu.offsetHeight;
  let left = rect.left + rect.width / 2 - mw / 2;
  left = clamp(left, margin, Math.max(margin, vw - mw - margin));
  let top = rect.bottom + margin;
  if (top + mh > vh - margin) {
    top = rect.top - mh - margin;
  }
  top = clamp(top, margin, Math.max(margin, vh - mh - margin));
  menu.style.left = `${Math.round(left)}px`;
  menu.style.top = `${Math.round(top)}px`;
}

function showLetterMenu(cluster, rect) {
  const menu = $("letterMenu");
  const label = $("letterMenuLetter");
  label.textContent = cluster.text;
  label.setAttribute("title", t("menu.letter", { letter: cluster.text }));

  // Only offer Tajweed when at least one rule touches this letter.
  const affectedRules = rulesAffectingCluster(cluster);
  state.menuAffectedRules = affectedRules;
  const tajweedItem = menu.querySelector('[data-menu-action="tajweed"]');
  if (tajweedItem) tajweedItem.hidden = affectedRules.length === 0;

  menu.hidden = false;
  state.menuOpen = true;
  const freshRect = rect || clusterRect(cluster);
  positionLetterMenu(freshRect);
}

function hideLetterMenu() {
  const menu = $("letterMenu");
  if (menu) menu.hidden = true;
  state.menuOpen = false;
}

function repositionLetterMenu() {
  if (!state.menuOpen || !state.selected) return;
  const rect = clusterRect(state.selected);
  if (rect) positionLetterMenu(rect);
}

function onMenuAction(action) {
  const cluster = state.selected;
  if (!cluster) return;
  hideLetterMenu();
  if (action === "delete") {
    setSelectedCluster(null);
    addDeleteAnnotation(cluster);
    return;
  }
  setSelectedCluster(null);
  if (action === "insert") openInsertDialog(cluster);
  else if (action === "replace") openReplaceDialog(cluster);
  else if (action === "tashkeel") openTashkeelDialog(cluster);
  else if (action === "tajweed") {
    openTajweedDialog(cluster, state.menuAffectedRules);
  } else if (action === "sifat") {
    const groupIndices = groupsForSpans([[cluster.start, cluster.end]]);
    openSifatDialog(groupIndices, { cluster });
  }
}

// --------------------------------------------------------------------------
// Selection keys, local persistence

function selectionKey() {
  if (!state.data) return null;
  return `${state.data.sura_idx}:${state.data.aya_idx}:${state.data.selected_word_start}-${state.data.selected_word_end}`;
}

function readAnnotationStore() {
  try {
    const raw = localStorage.getItem(ANNOTATIONS_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function writeAnnotationStore(store) {
  try {
    localStorage.setItem(ANNOTATIONS_STORAGE_KEY, JSON.stringify(store));
  } catch {
    /* storage may be unavailable */
  }
}

function loadAnnotationsForSelection() {
  const store = readAnnotationStore();
  const key = selectionKey();
  const items = key && Array.isArray(store[key]) ? store[key] : [];
  state.annotations = items.filter(
    (a) => a && typeof a === "object" && a.id && CATEGORIES.includes(a.category)
  );
  state.focusedAnnotationId = null;
}

function saveAnnotationsForSelection() {
  const store = readAnnotationStore();
  const key = selectionKey();
  if (!key) return;
  if (state.annotations.length) store[key] = state.annotations;
  else delete store[key];
  writeAnnotationStore(store);
}

function addAnnotation(payload) {
  if (!state.data) return;
  const annotation = {
    id: newId(),
    created_at: new Date().toISOString(),
    ...payload,
  };
  state.focusedAnnotationId = null;
  state.annotations.push(annotation);
  saveAnnotationsForSelection();
  updateAnnotationsUi();
  announce(t("ann.added"));
}

function removeAnnotation(id) {
  state.annotations = state.annotations.filter((a) => a.id !== id);
  if (state.focusedAnnotationId === id) state.focusedAnnotationId = null;
  saveAnnotationsForSelection();
  updateAnnotationsUi();
}

function clearAnnotations() {
  if (!state.annotations.length) return;
  if (!window.confirm(t("ann.clearConfirm"))) return;
  state.annotations = [];
  state.focusedAnnotationId = null;
  saveAnnotationsForSelection();
  updateAnnotationsUi();
}

function updateAnnotationsUi() {
  if (state.focusedAnnotationId) {
    const exists = state.annotations.some((a) => a.id === state.focusedAnnotationId);
    if (!exists) state.focusedAnnotationId = null;
  }
  updateAnnotationHighlights();
  updatePhoneticAnnotationClasses();
  renderAnnotations();
  updateSelectionSummaries();
}

// --------------------------------------------------------------------------
// Rendering: Uthmani text

function renderUthmani() {
  const container = $("uthmaniContainer");
  clearAllHighlights();
  container.replaceChildren();
  state.uthNode = document.createTextNode(state.data ? state.data.uthmani_text : "");
  container.appendChild(state.uthNode);
  state.selected = null;
  state.hoveredClusterIndex = null;
  updateAnnotationHighlights();
  if (state.focusedAnnotationId) {
    // focus highlight was already added by updateAnnotationHighlights()
  }
}

// --------------------------------------------------------------------------
// Rendering: phonetic strip

function renderPhonetic() {
  const strip = $("phoneticStrip");
  clearGroupHoverHighlight();
  strip.replaceChildren();
  const data = state.data;
  if (!data || !data.sifat_groups.length) {
    strip.textContent = "—";
    return;
  }
  const lang = getLang();
  const phonemes = data.phonemes;
  let cursor = 0;
  for (const group of data.sifat_groups) {
    if (group.start_ph > cursor) {
      strip.appendChild(
        document.createTextNode(phonemes.slice(cursor, group.start_ph))
      );
    }
    const span = h("span", "ph-group", group.phonemes);
    span.dataset.groupIndex = String(group.index);
    span.title = phonemeSeqNames(group.phonemes, lang);
    span.addEventListener("click", (event) => {
      event.stopPropagation();
      if (state.editor) return;
      hideLetterMenu();
      setSelectedCluster(null);
      openSifatDialog([group.index], { source: "phonetic" });
    });
    span.addEventListener("mouseenter", () => {
      if (state.editor || state.menuOpen) return;
      setGroupHoverHighlight(group);
    });
    span.addEventListener("mouseleave", () => {
      if (state.editor) return;
      clearGroupHoverHighlight();
    });
    strip.appendChild(span);
    cursor = group.end_ph;
  }
  if (cursor < phonemes.length) {
    strip.appendChild(document.createTextNode(phonemes.slice(cursor)));
  }
  updatePhoneticAnnotationClasses();
}

function updatePhoneticAnnotationClasses() {
  const strip = $("phoneticStrip");
  if (!strip) return;
  const priority = {
    sifat: 6,
    tajweed: 5,
    tashkeel: 4,
    replace: 3,
    delete: 2,
    insert: 1,
  };
  const groupCategory = new Map();
  const put = (groupIndex, category) => {
    if (!Number.isInteger(groupIndex)) return;
    const old = groupCategory.get(groupIndex);
    if (!old || priority[category] > priority[old]) {
      groupCategory.set(groupIndex, category);
    }
  };
  for (const annotation of state.annotations) {
    if (
      annotation.category === "sifat" &&
      Number.isInteger(annotation.group_index)
    ) {
      put(annotation.group_index, "sifat");
    }
    if (Array.isArray(annotation.group_indices)) {
      for (const gi of annotation.group_indices) {
        put(gi, annotation.category);
      }
    }
  }
  strip.querySelectorAll(".ph-group").forEach((el) => {
    const index = Number(el.dataset.groupIndex);
    for (const cat of CATEGORIES) el.classList.remove(`ann-${cat}`);
    const cat = groupCategory.get(index);
    if (cat) el.classList.add(`ann-${cat}`);
  });
}

// --------------------------------------------------------------------------
// Render annotations sidebar

function makeUthSnippet(span) {
  const text = uthTextSlice(span).trim();
  if (!text) return "";
  return text.length > 80 ? `${text.slice(0, 80)}…` : text;
}

function toggleFocusedAnnotation(id) {
  state.focusedAnnotationId =
    state.focusedAnnotationId === id ? null : id;
  document.querySelectorAll(".ann-card").forEach((card) => {
    card.classList.toggle(
      "focused",
      card.dataset.id === state.focusedAnnotationId
    );
  });
  updateAnnotationHighlights();
}

function renderAnnotations() {
  const list = $("annotationsList");
  const lang = getLang();
  $("annotationsTitle").textContent = t("ann.title", {
    n: state.annotations.length,
  });
  $("exportBtn").disabled = !state.annotations.length;
  $("clearBtn").disabled = !state.annotations.length;
  list.replaceChildren();

  if (!state.annotations.length) {
    list.appendChild(h("div", "empty-state", t("ann.empty")));
    return;
  }

  const ordered = [...state.annotations].reverse();
  for (const annotation of ordered) {
    const card = h("div", `ann-card cat-${annotation.category}`);
    card.dataset.id = annotation.id;
    card.tabIndex = 0;
    card.setAttribute("role", "button");
    if (annotation.id === state.focusedAnnotationId) {
      card.classList.add("focused");
    }
    card.addEventListener("click", (event) => {
      if (event.target.closest(".ann-remove")) return;
      toggleFocusedAnnotation(annotation.id);
    });
    card.addEventListener("keydown", (event) => {
      if (event.target.closest(".ann-remove")) return;
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        toggleFocusedAnnotation(annotation.id);
      }
    });

    const head = h("div", "ann-head");
    head.appendChild(h("span", "ann-badge", t(`cat.${annotation.category}`)));
    const removeBtn = h("button", "ann-remove", "×");
    removeBtn.type = "button";
    removeBtn.title = t("ann.remove");
    removeBtn.setAttribute("aria-label", t("ann.remove"));
    removeBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      removeAnnotation(annotation.id);
    });
    head.appendChild(removeBtn);
    card.appendChild(head);

    const snippet = makeUthSnippet(annotation.uth_span);
    if (snippet) {
      card.appendChild(h("div", "ann-snippet", snippet));
    }

    if (annotation.category === "insert") {
      const key =
        annotation.anchor === "before"
          ? "card.insertedBefore"
          : "card.insertedAfter";
      card.appendChild(
        h(
          "div",
          "ann-line",
          t(key, { letter: annotation.letter_text || "" })
        )
      );
      card.appendChild(
        phonemeInfoLine(t("card.heard"), annotation.phonemes || "")
      );
    } else if (annotation.category === "delete") {
      card.appendChild(
        h(
          "div",
          "ann-line",
          t("card.deletedLetter", { letter: annotation.letter_text || "" })
        )
      );
    } else if (annotation.category === "replace") {
      card.appendChild(
        phonemeInfoLine(t("card.expected"), annotation.expected_ph || "")
      );
      card.appendChild(
        phonemeInfoLine(t("card.heard"), annotation.heard_ph || "")
      );
    } else if (annotation.category === "tashkeel") {
      card.appendChild(
        makeTashkeelLine(
          t("tashkeel.original"),
          annotation.expected_tashkeel
        )
      );
      card.appendChild(
        makeTashkeelLine(t("card.heard"), annotation.heard_tashkeel)
      );
    } else if (annotation.category === "tajweed") {
      const ruleName = ruleLocalized(annotation.rule, lang);
      card.appendChild(
        h("div", "ann-line", t("card.rule", { name: ruleName }))
      );
      const detail = annotation.detail || {};
      if (detail.kind === "count") {
        const expected = detail.expected_count;
        const hasExpected =
          typeof expected === "number" && expected !== -1 && expected !== null;
        card.appendChild(
          h(
            "div",
            "ann-line",
            hasExpected
              ? t("card.count", {
                  count: formatNumber(detail.count),
                  expected: formatNumber(expected),
                })
              : t("card.countNoExpected", {
                  count: formatNumber(detail.count),
                })
          )
        );
      } else if (detail.kind === "alternative") {
        card.appendChild(
          h(
            "div",
            "ann-line",
            t("card.alternative", {
              label: repLocalized(detail.alternative, lang),
            })
          )
        );
      } else if (detail.kind === "free") {
        card.appendChild(
          h(
            "div",
            "ann-line",
            t("card.alternative", { label: detail.text || "" })
          )
        );
      }
    } else if (annotation.category === "sifat") {
      const groupLine = h("div", "ann-line");
      groupLine.appendChild(document.createTextNode(`${t("sifat.group")}: `));
      groupLine.appendChild(
        h("span", "ph-glyph", annotation.group_phonemes || "")
      );
      const names = phonemeSeqNames(annotation.group_phonemes || "", lang);
      if (names) groupLine.appendChild(document.createTextNode(` (${names})`));
      card.appendChild(groupLine);
      for (const change of annotation.changes || []) {
        card.appendChild(
          h(
            "div",
            "ann-line",
            t("card.sifatChange", {
              field: sifatFieldLabel(change.field, lang),
              expected: sifatOptionLabel(change.field, change.expected, lang),
              heard: sifatOptionLabel(change.field, change.heard, lang),
            })
          )
        );
      }
    }

    list.appendChild(card);
  }
}

// --------------------------------------------------------------------------
// Sidebar actions

function exportAnnotations() {
  if (!state.data || !state.annotations.length) return;
  const payload = {
    exported_at: new Date().toISOString(),
    sura_idx: state.data.sura_idx,
    aya_idx: state.data.aya_idx,
    sura_name: state.data.sura_name,
    word_start: state.data.selected_word_start,
    word_end: state.data.selected_word_end,
    uthmani_text: state.data.uthmani_text,
    annotations: state.annotations,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `annotations_${payload.sura_idx}_${payload.aya_idx}_${
    payload.word_start + 1
  }-${payload.word_end + 1}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1500);
}

// --------------------------------------------------------------------------
// Moshaf settings form

function fieldChoices(prop) {
  if (!prop) return null;
  if (prop.const !== undefined) return { values: [prop.const], nullable: false };
  if (Array.isArray(prop.enum)) return { values: prop.enum, nullable: false };
  if (Array.isArray(prop.anyOf)) {
    const values = [];
    let nullable = false;
    for (const alt of prop.anyOf) {
      if (alt.type === "null") nullable = true;
      else if (Array.isArray(alt.enum)) values.push(...alt.enum);
      else if (alt.const !== undefined) values.push(alt.const);
    }
    if (values.length) return { values, nullable };
  }
  return null;
}

function defaultMoshafValue(key) {
  const prop = state.moshafSchema?.properties?.[key];
  if (state.moshafDefaults[key] !== undefined) return state.moshafDefaults[key];
  if (prop && prop.default !== undefined) return prop.default;
  const choices = fieldChoices(prop);
  if (choices) return choices.nullable ? null : choices.values[0];
  return undefined;
}

function allDefaultMoshafValues() {
  const values = {};
  const props = state.moshafSchema?.properties || {};
  for (const key of Object.keys(props)) {
    values[key] = defaultMoshafValue(key);
  }
  return values;
}

function normalizeMoshafValue(key, rawValue) {
  const prop = state.moshafSchema?.properties?.[key];
  if (!prop) return rawValue;
  const choices = fieldChoices(prop);
  if (rawValue === null || rawValue === "__null__") {
    if (choices && choices.nullable) return null;
    return defaultMoshafValue(key);
  }
  if (choices) {
    const found = choices.values.find((v) => String(v) === String(rawValue));
    return found !== undefined ? found : defaultMoshafValue(key);
  }
  if (prop.type === "integer" || prop.type === "number") {
    const num = Number(rawValue);
    return Number.isFinite(num) ? num : defaultMoshafValue(key);
  }
  return rawValue;
}

function readStoredMoshaf() {
  try {
    const raw = localStorage.getItem(MOSHAF_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function saveMoshafSettings() {
  try {
    localStorage.setItem(
      MOSHAF_STORAGE_KEY,
      JSON.stringify(state.moshafSettings)
    );
  } catch {
    /* storage may be unavailable */
  }
}

function moshafFieldLabel(key, prop, lang) {
  if (lang === "ar") return prop.field_arabic_name || prop.title || key;
  return prop.title || key.replace(/_/g, " ");
}

function moshafOptionLabel(prop, value, lang) {
  if (value === null || value === undefined) return t("moshaf.auto");
  if (lang === "ar" && prop.field_arabic_attrs_map) {
    const mapped = prop.field_arabic_attrs_map[value];
    if (mapped !== undefined) return mapped;
  }
  return String(value).replace(/_/g, " ");
}

function makeMoshafRow(key, prop) {
  const lang = getLang();
  const row = h("label", "moshaf-row");
  row.title = prop.description || "";
  const name = h("span", "moshaf-name", moshafFieldLabel(key, prop, lang));
  row.appendChild(name);

  const choices = fieldChoices(prop);
  if (choices) {
    const select = h("select", "moshaf-input");
    select.dataset.field = key;
    if (choices.nullable) {
      const opt = document.createElement("option");
      opt.value = "__null__";
      opt.textContent = t("moshaf.auto");
      select.appendChild(opt);
    }
    for (const value of choices.values) {
      const opt = document.createElement("option");
      opt.value = String(value);
      opt.textContent = moshafOptionLabel(prop, value, lang);
      select.appendChild(opt);
    }
    const current =
      state.moshafSettings[key] !== undefined
        ? state.moshafSettings[key]
        : defaultMoshafValue(key);
    select.value = current === null ? "__null__" : String(current);
    select.addEventListener("change", () => {
      onMoshafChanged(key, select.value);
    });
    row.appendChild(select);
  } else {
    const input = document.createElement("input");
    input.className = "moshaf-input";
    input.type =
      prop.type === "integer" || prop.type === "number" ? "number" : "text";
    input.dataset.field = key;
    const current =
      state.moshafSettings[key] !== undefined
        ? state.moshafSettings[key]
        : defaultMoshafValue(key);
    input.value = current === null || current === undefined ? "" : String(current);
    input.addEventListener("change", () => {
      onMoshafChanged(key, input.value);
    });
    row.appendChild(input);
  }
  return row;
}

function makeMoshafGroup(keys, title) {
  if (!keys.length) return null;
  const group = h("div", "moshaf-group");
  if (title) group.appendChild(h("div", "moshaf-group-title", title));
  for (const key of keys) {
    const prop = state.moshafSchema.properties[key];
    if (!prop) continue;
    group.appendChild(makeMoshafRow(key, prop));
  }
  return group;
}

function buildMoshafForm() {
  if (!state.moshafSchema) return;
  const form = $("moshafForm");
  const panel = $("moshafPanel");
  const wasOpen = panel ? panel.open : false;
  form.replaceChildren();
  const props = state.moshafSchema.properties || {};
  const basicKeys = BASIC_MOSHAF_FIELDS.filter((k) => k in props);
  const advancedKeys = Object.keys(props).filter(
    (k) => !basicKeys.includes(k)
  );
  const basicGroup = makeMoshafGroup(basicKeys, t("moshaf.basic"));
  if (basicGroup) form.appendChild(basicGroup);
  if (advancedKeys.length) {
    const details = h("details", "moshaf-advanced");
    details.appendChild(
      h(
        "summary",
        "",
        t("moshaf.advanced", { n: advancedKeys.length })
      )
    );
    const advGroup = makeMoshafGroup(advancedKeys, "");
    if (advGroup) details.appendChild(advGroup);
    form.appendChild(details);
  }
  if (panel) panel.open = wasOpen;
}

function onMoshafChanged(key, rawValue) {
  const value = normalizeMoshafValue(key, rawValue);
  state.moshafSettings[key] = value;
  saveMoshafSettings();
  loadSelection();
}

function resetMoshafSettings() {
  state.moshafSettings = allDefaultMoshafValues();
  saveMoshafSettings();
  buildMoshafForm();
  loadSelection();
}

// --------------------------------------------------------------------------
// Controls / selection

function populateSuraSelect(selectedSura = 1) {
  const select = $("suraSelect");
  select.replaceChildren();
  for (const sura of state.meta.suras) {
    const opt = document.createElement("option");
    opt.value = String(sura.index);
    opt.textContent = suraDisplayName(sura.index);
    select.appendChild(opt);
  }
  select.value = String(selectedSura);
}

function suraDisplayName(suraIndex) {
  if (getLang() === "ar") {
    const sura = state.meta?.suras.find((s) => s.index === suraIndex);
    return `${suraIndex}. ${sura ? sura.name_ar : ""}`.trim();
  }
  return `${suraIndex}. ${suraNameEn(suraIndex)}`;
}

function populateAyaSelect(numAyat, selectedAya = 1) {
  const select = $("ayaSelect");
  select.replaceChildren();
  for (let i = 1; i <= numAyat; i += 1) {
    const opt = document.createElement("option");
    opt.value = String(i);
    opt.textContent = String(i);
    select.appendChild(opt);
  }
  select.value = String(Math.min(Math.max(1, selectedAya), numAyat));
}

function populateWordSelects(words, start, end) {
  const fromSelect = $("fromWordSelect");
  const toSelect = $("toWordSelect");
  fromSelect.replaceChildren();
  toSelect.replaceChildren();
  words.forEach((word, index) => {
    const label = `${index + 1}. ${word}`;
    const optFrom = document.createElement("option");
    optFrom.value = String(index);
    optFrom.textContent = label;
    fromSelect.appendChild(optFrom);
    const optTo = document.createElement("option");
    optTo.value = String(index);
    optTo.textContent = label;
    toSelect.appendChild(optTo);
  });
  fromSelect.value = String(start);
  toSelect.value = String(end);
}

function updateSelectionSummaries() {
  const data = state.data;
  if (data) {
    $("rangeSummary").textContent = t("controls.rangeSummary", {
      from: data.selected_word_start + 1,
      to: data.selected_word_end + 1,
      total: data.uthmani_words.length,
    });
    $("spanMeta").textContent = `${suraDisplayName(data.sura_idx)} · ${t(
      "controls.aya"
    )} ${data.aya_idx}`;
    $("phoneticMeta").textContent = t("text.groupCount", {
      n: data.sifat_groups.length,
    });
  } else {
    $("rangeSummary").textContent = "";
    $("spanMeta").textContent = "";
    $("phoneticMeta").textContent = "";
  }
  $("annotationsTitle").textContent = t("ann.title", {
    n: state.annotations.length,
  });
  $("exportBtn").disabled = !state.annotations.length;
  $("clearBtn").disabled = !state.annotations.length;
}

function loadSelection({ resetSpan = false } = {}) {
  if (!state.meta) return;
  const seq = ++state.loadSeq;
  const sura = Number($("suraSelect").value);
  const aya = Number($("ayaSelect").value);
  if (!sura || !aya) return;

  let wordStart = null;
  let wordEnd = null;
  if (!resetSpan) {
    const fromValue = $("fromWordSelect").value;
    const toValue = $("toWordSelect").value;
    if (fromValue !== "" && toValue !== "") {
      wordStart = Number(fromValue);
      wordEnd = Number(toValue);
    }
  }

  $("rangeSummary").textContent = t("status.computing");
  $("loadError").hidden = true;

  let data;
  try {
    data = quranPhonetize({
      sura,
      aya,
      word_start: wordStart,
      word_end: wordEnd,
      settings: state.moshafSettings,
    });
  } catch (err) {
    console.error(err);
    if (seq === state.loadSeq) {
      const banner = $("loadError");
      banner.textContent = String(err && err.message ? err.message : err);
      banner.hidden = false;
    }
    return;
  }
  if (seq !== state.loadSeq) return;

  hideLetterMenu();
  closeEditorDialog();
  setHoveredCluster(null);

  state.data = data;
  state.clusters = buildClusters(data.uthmani_text);
  state.charToCluster = buildCharClusterMap(
    data.uthmani_text,
    state.clusters
  );
  state.selected = null;
  state.focusedAnnotationId = null;

  if (resetSpan || !$("fromWordSelect").options.length) {
    populateWordSelects(
      data.uthmani_words,
      data.selected_word_start,
      data.selected_word_end
    );
  } else {
    $("fromWordSelect").value = String(data.selected_word_start);
    $("toWordSelect").value = String(data.selected_word_end);
  }

  loadAnnotationsForSelection();
  renderUthmani();
  renderPhonetic();
  renderAnnotations();
  updateSelectionSummaries();
  updatePhoneticAnnotationClasses();
}

// --------------------------------------------------------------------------
// Dialog framework

function resetEditorState() {
  clearPreviewHighlights();
  clearGroupHoverHighlight();
  state.editor = null;
  const body = $("dialogBody");
  if (body) body.replaceChildren();
  const errorEl = $("dialogError");
  if (errorEl) {
    errorEl.hidden = true;
    errorEl.textContent = "";
  }
  const addBtn = $("dialogAddBtn");
  if (addBtn) addBtn.hidden = false;
  const cancelBtn = $("dialogCancelBtn");
  if (cancelBtn) cancelBtn.textContent = t("dialog.cancel");
  const title = $("dialogTitle");
  if (title) title.textContent = "";
  const desc = $("dialogDesc");
  if (desc) {
    desc.textContent = "";
    desc.hidden = false;
  }
}

function closeEditorDialog() {
  const dlg = $("editorDialog");
  if (dlg.open) dlg.close();
  if (state.editor) resetEditorState();
  setSelectedCluster(null);
}

function openEditorDialog({
  category,
  title,
  desc,
  buildBody,
  collect,
  noAdd = false,
}) {
  const dlg = $("editorDialog");
  if (dlg.open) dlg.close();
  clearGroupHoverHighlight();
  resetEditorState();

  state.editor = {
    category,
    collect: typeof collect === "function" ? collect : null,
  };
  $("dialogTitle").textContent = title || "";
  $("dialogDesc").textContent = desc || "";
  $("dialogDesc").hidden = !desc;
  $("dialogError").hidden = true;
  $("dialogError").textContent = "";
  const body = $("dialogBody");
  body.replaceChildren();
  if (typeof buildBody === "function") buildBody(body);

  const hasAdd = !noAdd && typeof collect === "function";
  $("dialogAddBtn").hidden = !hasAdd;
  $("dialogCancelBtn").textContent = t(hasAdd ? "dialog.cancel" : "dialog.close");
  dlg.showModal();
}

function showDialogError(message) {
  const errorEl = $("dialogError");
  if (!errorEl) return;
  errorEl.textContent = message;
  errorEl.hidden = false;
  try {
    errorEl.scrollIntoView({ block: "nearest" });
  } catch {
    /* ignore */
  }
}

function submitEditorDialog() {
  if (!state.editor || typeof state.editor.collect !== "function") return;
  try {
    const payload = state.editor.collect();
    if (!payload) return;
    const editor = state.editor;
    addAnnotation(payload);
    // addAnnotation updates UI while the dialog is still open; closing clears
    // previews and editor DOM without touching the saved annotation.
    if (state.editor === editor) closeEditorDialog();
  } catch (err) {
    showDialogError(err && err.message ? err.message : String(err));
  }
}

function createUthPreview(label, text, extraClass = "uth-snippet") {
  const box = h("div", "selection-preview");
  if (label) box.appendChild(h("span", "label", label));
  box.appendChild(h("div", extraClass, text || "—"));
  return box;
}

function createExpectedGroupPreview(groupText, namesText) {
  const box = h("div", "selection-preview");
  box.appendChild(h("div", "ph-snippet", groupText));
  if (namesText) box.appendChild(h("span", "label", namesText));
  return box;
}

function updateRadioGroupClasses(group) {
  group.querySelectorAll(".radio-option").forEach((label) => {
    const input = label.querySelector('input[type="radio"]');
    label.classList.toggle("selected", !!(input && input.checked));
  });
}

function createPhonemePicker() {
  let sequence = "";
  const lang = getLang();
  const wrap = h("div", "phoneme-picker");
  const search = document.createElement("input");
  search.type = "search";
  search.className = "phoneme-search";
  search.placeholder = t("phoneme.search");
  search.setAttribute("aria-label", t("phoneme.search"));

  const grid = h("div", "phoneme-grid");
  const empty = h("div", "phoneme-empty", t("phoneme.noResults"));
  empty.hidden = true;
  const buttons = [];
  for (const phoneme of state.meta.phonemes) {
    const btn = h("button", "phoneme-btn");
    btn.type = "button";
    btn.title = `${phoneme.ar} — ${phoneme.en}`;
    btn.append(
      h("span", "glyph", phoneme.char),
      h("span", "name", lang === "ar" ? phoneme.ar : phoneme.en)
    );
    btn.addEventListener("click", () => {
      sequence += phoneme.char;
      updateSelected();
    });
    grid.appendChild(btn);
    buttons.push({ btn, phoneme });
  }
  grid.appendChild(empty);

  const selected = h("div", "selected-phonemes");
  const head = h("div", "selected-phonemes-head");
  head.appendChild(h("span", "", t("phoneme.selected")));
  const clearBtn = h("button", "btn-link danger", t("phoneme.clear"));
  clearBtn.type = "button";
  clearBtn.disabled = true;
  clearBtn.addEventListener("click", () => {
    sequence = "";
    updateSelected();
  });
  head.appendChild(clearBtn);
  const seqEl = h("div", "seq empty", t("phoneme.empty"));
  const namesEl = h("div", "names", "");
  selected.append(head, seqEl, namesEl);

  function updateSelected() {
    if (!sequence) {
      seqEl.textContent = t("phoneme.empty");
      seqEl.classList.add("empty");
      namesEl.textContent = "";
      clearBtn.disabled = true;
    } else {
      seqEl.textContent = sequence;
      seqEl.classList.remove("empty");
      namesEl.textContent = phonemeSeqNames(sequence, lang);
      clearBtn.disabled = false;
    }
  }

  search.addEventListener("input", () => {
    const query = search.value.trim().toLowerCase();
    let any = false;
    for (const { btn, phoneme } of buttons) {
      const haystack = `${phoneme.char} ${phoneme.ar} ${phoneme.en}`.toLowerCase();
      const show = !query || haystack.includes(query);
      btn.hidden = !show;
      if (show) any = true;
    }
    empty.hidden = any;
  });

  wrap.append(search, grid, selected);
  return {
    element: wrap,
    getSequence: () => sequence,
  };
}

// --------------------------------------------------------------------------
// Insert dialog

function openInsertDialog(cluster) {
  let anchor = "after";
  let picker = null;
  openEditorDialog({
    category: "insert",
    title: t("insert.title"),
    desc: t("insert.desc"),
    buildBody: (body) => {
      body.appendChild(createUthPreview(t("menu.letterLabel"), cluster.text));

      const anchorBlock = h("div", "form-row");
      anchorBlock.appendChild(h("span", "option-label", t("insert.anchor")));
      const anchorGroup = h("div", "anchor-options inline-options");
      for (const [value, label] of [
        ["after", t("insert.after")],
        ["before", t("insert.before")],
      ]) {
        const optionLabel = h("label", "anchor-option");
        if (value === anchor) optionLabel.classList.add("selected");
        const input = document.createElement("input");
        input.type = "radio";
        input.name = "insertAnchor";
        input.value = value;
        input.checked = value === anchor;
        input.addEventListener("change", () => {
          if (!input.checked) return;
          anchor = value;
          anchorGroup.querySelectorAll(".anchor-option").forEach((el) => {
            el.classList.toggle("selected", el === optionLabel);
          });
        });
        optionLabel.append(input, h("span", "", label));
        anchorGroup.appendChild(optionLabel);
      }
      anchorBlock.appendChild(anchorGroup);
      body.appendChild(anchorBlock);

      const heardBlock = h("div", "form-row");
      heardBlock.appendChild(h("span", "option-label", t("insert.heardLabel")));
      picker = createPhonemePicker();
      heardBlock.appendChild(picker.element);
      body.appendChild(heardBlock);
    },
    collect: () => {
      const sequence = picker ? picker.getSequence() : "";
      if (!sequence) throw new Error(t("insert.needPhoneme"));
      return {
        category: "insert",
        anchor,
        uth_span: [cluster.start, cluster.end],
        letter_text: cluster.text,
        phonemes: sequence,
        group_indices: groupsForSpans([[cluster.start, cluster.end]]),
      };
    },
  });
}

// --------------------------------------------------------------------------
// Delete annotation (direct)

function addDeleteAnnotation(cluster) {
  addAnnotation({
    category: "delete",
    uth_span: [cluster.start, cluster.end],
    letter_text: cluster.text,
    group_indices: groupsForSpans([[cluster.start, cluster.end]]),
  });
}

// --------------------------------------------------------------------------
// Replace dialog

function openReplaceDialog(cluster) {
  const groupIndices = groupsForSpans([[cluster.start, cluster.end]]);
  const expectedGroups = groupIndices
    .map((index) => state.data.sifat_groups[index])
    .filter(Boolean);
  const expectedPh = expectedGroups.map((g) => g.phonemes).join("");
  let picker = null;

  openEditorDialog({
    category: "replace",
    title: t("replace.title"),
    desc: t("replace.desc"),
    buildBody: (body) => {
      body.appendChild(createUthPreview(t("menu.letterLabel"), cluster.text));

      const expectedBlock = h("div", "form-row");
      expectedBlock.appendChild(h("span", "option-label", t("replace.expected")));
      if (!expectedGroups.length) {
        expectedBlock.appendChild(h("p", "option-hint", t("replace.expectedNone")));
      } else {
        for (const group of expectedGroups) {
          expectedBlock.appendChild(
            createExpectedGroupPreview(
              group.phonemes,
              phonemeSeqNames(group.phonemes, getLang())
            )
          );
        }
      }
      body.appendChild(expectedBlock);

      const heardBlock = h("div", "form-row");
      heardBlock.appendChild(h("span", "option-label", t("replace.heard")));
      picker = createPhonemePicker();
      heardBlock.appendChild(picker.element);
      body.appendChild(heardBlock);
    },
    collect: () => {
      const sequence = picker ? picker.getSequence() : "";
      if (!sequence) throw new Error(t("replace.needPhoneme"));
      return {
        category: "replace",
        uth_span: [cluster.start, cluster.end],
        letter_text: cluster.text,
        expected_ph: expectedPh,
        groups: expectedGroups.map((g) => ({ phonemes: g.phonemes })),
        heard_ph: sequence,
        group_indices: groupIndices,
      };
    },
  });
}

// --------------------------------------------------------------------------
// Tashkeel dialog

function detectOriginalTashkeel(cluster) {
  const text = cluster.text || "";
  for (const mark of TASHKEEL_MARKS) {
    if (mark.chars.some((ch) => text.includes(ch))) return mark.value;
  }
  const groupIndices = groupsForSpans([[cluster.start, cluster.end]]);
  if (groupIndices.length && state.data) {
    const lastGroup =
      state.data.sifat_groups[groupIndices[groupIndices.length - 1]];
    const phonemes = lastGroup ? lastGroup.phonemes : "";
    if (phonemes) {
      const last = phonemes[phonemes.length - 1];
      if (last === "\u064E") return "fatha";
      if (last === "\u064F") return "dama";
      if (last === "\u0650") return "kasra";
    }
  }
  return "skoon";
}

function openTashkeelDialog(cluster) {
  const original = detectOriginalTashkeel(cluster);
  const options = TASHKEEL_VALUES.filter((item) => item.value !== original);
  const originalEntry = TASHKEEL_VALUES.find(
    (item) => item.value === original
  );
  let selectedValue = null;

  openEditorDialog({
    category: "tashkeel",
    title: t("tashkeel.title"),
    desc: t("tashkeel.desc"),
    buildBody: (body) => {
      body.appendChild(createUthPreview(t("menu.letterLabel"), cluster.text));

      const summary = h("div", "tashkeel-summary");
      summary.appendChild(h("span", "label", t("tashkeel.original")));
      const badge = h("span", "tashkeel-badge");
      if (originalEntry) {
        badge.appendChild(h("span", "haraka-glyph", originalEntry.glyph));
      }
      badge.appendChild(h("span", "", tashkeelLabel(original)));
      summary.appendChild(badge);
      body.appendChild(summary);

      const block = h("div", "form-row");
      block.appendChild(
        h("span", "option-label", t("tashkeel.optionsLabel"))
      );
      const group = h("div", "tashkeel-options");
      for (const option of options) {
        const labelEl = h("label", "tashkeel-option");
        const input = document.createElement("input");
        input.type = "radio";
        input.name = "tashkeelValue";
        input.value = option.value;
        const glyph = h("span", "haraka-glyph", option.glyph);
        const name = h(
          "span",
          "tashkeel-option-name",
          tashkeelLabel(option.value)
        );
        labelEl.append(input, glyph, name);
        input.addEventListener("change", () => {
          if (!input.checked) return;
          selectedValue = option.value;
          group.querySelectorAll(".tashkeel-option").forEach((el) => {
            el.classList.toggle("selected", el === labelEl);
          });
        });
        group.appendChild(labelEl);
      }
      block.appendChild(group);
      body.appendChild(block);
      setPreviewSpans([[cluster.start, cluster.end]], "tashkeel");
    },
    collect: () => {
      if (!selectedValue) throw new Error(t("tashkeel.needValue"));
      return {
        category: "tashkeel",
        uth_span: [cluster.start, cluster.end],
        letter_text: cluster.text,
        expected_tashkeel: original,
        heard_tashkeel: selectedValue,
        group_indices: groupsForSpans([[cluster.start, cluster.end]]),
      };
    },
  });
}

// --------------------------------------------------------------------------
// Tajweed dialog

function ruleTouchesCluster(rule, cluster) {
  const spans = rule.all_spans && rule.all_spans.length
    ? rule.all_spans
    : rule.spans || [];
  for (const [start, end] of spans) {
    if (end > start) {
      if (start < cluster.end && end > cluster.start) return true;
    } else if (start >= cluster.start && start < cluster.end) {
      return true;
    }
  }
  return false;
}

function rulesAffectingCluster(cluster) {
  if (!state.data) return [];
  return state.data.rules.filter((rule) => ruleTouchesCluster(rule, cluster));
}

function ruleDisplaySpans(rule) {
  if (rule.spans && rule.spans.length) return rule.spans;
  return (rule.all_spans || []).filter(([start, end]) => end > start);
}

function createRepRadioOption(name, rep, repIndex, lang) {
  const optionLabel = h("label", "radio-option");
  const input = document.createElement("input");
  input.type = "radio";
  input.name = name;
  input.value = String(repIndex);
  const content = h("span", "rep-names");
  if (rep.kind === "phoneme" && rep.value) {
    content.appendChild(h("span", "rep-glyph", rep.value));
  }
  content.appendChild(
    h("span", "", repLocalized(rep, lang) || rep.value || "")
  );
  optionLabel.append(input, content);
  return optionLabel;
}

function buildTajweedRuleOptions(rule, ruleIndex, lang) {
  const box = h("div", "rule-options-box");
  const entries = state.meta.annotate_options?.[rule.rule_type] || [];

  if (!entries.length) {
    box.appendChild(h("p", "option-hint", t("tajweed.noOptions")));
    const block = document.createElement("label");
    block.className = "option-block";
    block.appendChild(h("span", "option-label", t("tajweed.freeLabel")));
    const input = document.createElement("input");
    input.type = "text";
    input.className = "text-input";
    input.dataset.role = "free-fallback";
    input.placeholder = t("tajweed.freePlaceholder");
    block.appendChild(input);
    box.appendChild(block);
    return box;
  }

  entries.forEach((entry, entryIndex) => {
    const entryBlock = h("div", "entry-block");
    entryBlock.dataset.entryIndex = String(entryIndex);
    entryBlock.dataset.correctness = entry.correctness;
    if (entries.length > 1) {
      entryBlock.appendChild(
        h(
          "p",
          "option-label",
          t("tajweed.optionN", { n: entryIndex + 1 })
        )
      );
    }

    const altName = `tajweed_alt_${ruleIndex}_${entryIndex}`;
    let altGroup = null;
    const updateAltClasses = () => {
      if (altGroup) updateRadioGroupClasses(altGroup);
    };

    const makeAltGroup = (promptText) => {
      const block = h("div", "option-block");
      block.appendChild(h("p", "option-label", promptText));
      const group = h("div", "radio-group");
      entry.reps.forEach((rep, repIndex) => {
        group.appendChild(createRepRadioOption(altName, rep, repIndex, lang));
      });
      group.addEventListener("change", () => {
        updateAltClasses();
        const anyChecked = [...group.querySelectorAll('input[type="radio"]')].some(
          (r) => r.checked
        );
        if (anyChecked) {
          const countInput = entryBlock.querySelector('[data-role="count"]');
          if (countInput) countInput.value = "";
        }
      });
      block.appendChild(group);
      return { block, group };
    };

    if (entry.correctness === "count") {
      const countBlock = document.createElement("label");
      countBlock.className = "option-block";
      countBlock.appendChild(
        h("span", "option-label", t("tajweed.countLabel"))
      );
      const row = h("div", "count-row");
      const input = document.createElement("input");
      input.type = "number";
      input.step = "any";
      input.min = "0";
      input.inputMode = "decimal";
      input.className = "count-input";
      input.dataset.role = "count";
      row.appendChild(input);
      const expected =
        typeof rule.golden_len === "number" && rule.golden_len !== -1
          ? rule.golden_len
          : null;
      if (expected !== null) {
        row.appendChild(
          h(
            "span",
            "pill blue",
            t("tajweed.expectedCount", { n: formatNumber(expected) })
          )
        );
      }
      countBlock.appendChild(row);
      entryBlock.appendChild(countBlock);

      if (entry.reps && entry.reps.length) {
        const { block, group } = makeAltGroup(t("tajweed.alternativeLabel"));
        altGroup = group;
        entryBlock.appendChild(block);
        input.addEventListener("input", () => {
          if (input.value.trim() !== "") {
            group.querySelectorAll('input[type="radio"]').forEach((radio) => {
              radio.checked = false;
            });
            updateAltClasses();
          }
        });
      }
    } else if (entry.reps && entry.reps.length) {
      const { block, group } = makeAltGroup(t("tajweed.matchPrompt"));
      altGroup = group;
      entryBlock.appendChild(block);
    } else {
      const block = document.createElement("label");
      block.className = "option-block";
      block.appendChild(h("span", "option-label", t("tajweed.freeLabel")));
      const input = document.createElement("input");
      input.type = "text";
      input.className = "text-input";
      input.dataset.role = "free";
      input.placeholder = t("tajweed.freePlaceholder");
      block.appendChild(input);
      entryBlock.appendChild(block);
    }

    box.appendChild(entryBlock);
  });

  return box;
}

function openTajweedDialog(cluster, precomputedRules = null) {
  const lang = getLang();
  const rules = precomputedRules || rulesAffectingCluster(cluster);

  if (!rules.length) {
    openEditorDialog({
      category: "tajweed",
      title: t("tajweed.title"),
      desc: t("tajweed.desc"),
      noAdd: true,
      buildBody: (body) => {
        body.appendChild(h("div", "empty-state", t("tajweed.none")));
      },
    });
    return;
  }

  let selectedRuleIndex = 0;
  const ruleEls = [];

  openEditorDialog({
    category: "tajweed",
    title: t("tajweed.title"),
    desc: t("tajweed.desc"),
    buildBody: (body) => {
      const preview = createUthPreview(t("menu.letterLabel"), cluster.text);
      body.appendChild(preview);

      const list = h("div", "rule-list");
      rules.forEach((rule, index) => {
        const card = h("div", "rule-option");
        card.tabIndex = 0;
        card.setAttribute("role", "radio");
        card.setAttribute("aria-checked", index === 0 ? "true" : "false");
        card.dataset.ruleIndex = String(index);

        const head = h("div", "rule-option-head");
        head.appendChild(h("span", "rule-radio"));
        const titleBox = h("div", "rule-title");
        titleBox.appendChild(
          h("strong", "", ruleLocalized(rule, lang))
        );
        const secondaryName = ruleLocalized(rule, otherLang(lang));
        const secondaryBits = [secondaryName];
        if (rule.tag) secondaryBits.push(rule.tag);
        titleBox.appendChild(
          h(
            "small",
            "",
            secondaryBits.filter(Boolean).join(" · ")
          )
        );
        head.appendChild(titleBox);
        card.appendChild(head);

        const spansText = ruleDisplaySpans(rule)
          .map(([start, end]) => uthTextSlice([start, end]).trim())
          .filter(Boolean)
          .join(" … ");
        card.appendChild(h("div", "rule-snippet", spansText || cluster.text));

        const optionsBox = buildTajweedRuleOptions(rule, index, lang);
        optionsBox.hidden = index !== 0;
        card.appendChild(optionsBox);

        card.addEventListener("click", (event) => {
          if (event.target.closest(".rule-options-box")) return;
          selectRule(index);
        });
        card.addEventListener("keydown", (event) => {
          if (event.target.closest(".rule-options-box")) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            selectRule(index);
          }
        });
        list.appendChild(card);
        ruleEls.push({ card, optionsBox, rule });
      });
      body.appendChild(list);

      function selectRule(index) {
        selectedRuleIndex = index;
        ruleEls.forEach((entry, i) => {
          const selected = i === index;
          entry.card.classList.toggle("selected", selected);
          entry.card.setAttribute("aria-checked", selected ? "true" : "false");
          entry.optionsBox.hidden = !selected;
        });
        const rule = rules[index];
        const spans = ruleDisplaySpans(rule);
        setPreviewSpans(
          spans.length ? spans : [[cluster.start, cluster.end]],
          "tajweed"
        );
      }

      selectRule(0);
    },
    collect: () => {
      const rule = rules[selectedRuleIndex];
      if (!rule) throw new Error(t("tajweed.needRule"));
      const ruleEntry = ruleEls[selectedRuleIndex];
      const optionsBox = ruleEntry.optionsBox;
      const entries = state.meta.annotate_options?.[rule.rule_type] || [];
      let detail = null;

      if (!entries.length) {
        const input = optionsBox.querySelector('[data-role="free-fallback"]');
        const text = (input?.value || "").trim();
        if (!text) throw new Error(t("tajweed.needValue"));
        detail = { kind: "free", text };
      } else {
        const blocks = [...optionsBox.querySelectorAll(".entry-block")];
        for (const block of blocks) {
          const entry = entries[Number(block.dataset.entryIndex)];
          if (!entry) continue;
          if (entry.correctness === "count") {
            const countInput = block.querySelector('[data-role="count"]');
            const countText = (countInput?.value || "").trim();
            const checked = block.querySelector('input[type="radio"]:checked');
            if (countText !== "") {
              const count = Number(countText);
              if (!Number.isFinite(count) || count < 0) {
                throw new Error(t("tajweed.needValue"));
              }
              const expected =
                typeof rule.golden_len === "number" && rule.golden_len !== -1
                  ? rule.golden_len
                  : null;
              detail = { kind: "count", count, expected_count: expected };
              break;
            }
            if (checked) {
              const rep = (entry.reps || [])[Number(checked.value)];
              if (rep) {
                detail = { kind: "alternative", alternative: rep };
                break;
              }
            }
          } else if (entry.reps && entry.reps.length) {
            const checked = block.querySelector('input[type="radio"]:checked');
            if (checked) {
              const rep = entry.reps[Number(checked.value)];
              if (rep) {
                detail = { kind: "alternative", alternative: rep };
                break;
              }
            }
          } else {
            const input = block.querySelector('[data-role="free"]');
            const text = (input?.value || "").trim();
            if (text) {
              detail = { kind: "free", text };
              break;
            }
          }
        }
        if (!detail) {
          const hasCount = entries.some((e) => e.correctness === "count");
          const hasMatch = entries.some(
            (e) => e.correctness !== "count" && e.reps && e.reps.length
          );
          if (hasMatch && !hasCount) {
            throw new Error(t("tajweed.needAlternative"));
          }
          throw new Error(t("tajweed.needValue"));
        }
      }

      const spans = ruleDisplaySpans(rule);
      const finalSpans = spans.length
        ? spans
        : [[cluster.start, cluster.end]];
      return {
        category: "tajweed",
        uth_span: [cluster.start, cluster.end],
        letter_text: cluster.text,
        spans: finalSpans,
        group_indices: groupsForSpans(finalSpans),
        rule: {
          rule_type: rule.rule_type,
          name_ar: rule.name_ar,
          name_en: rule.name_en,
        },
        detail,
      };
    },
  });
}

// --------------------------------------------------------------------------
// Sifat dialog

function openSifatDialog(groupIndices, options = {}) {
  const lang = getLang();
  const cluster = options.cluster || null;
  const uniqueIndices = [
    ...new Set(
      (groupIndices || []).filter(
        (index) =>
          Number.isInteger(index) &&
          state.data &&
          index >= 0 &&
          index < state.data.sifat_groups.length
      )
    ),
  ];

  if (!uniqueIndices.length) {
    openEditorDialog({
      category: "sifat",
      title: t("sifat.title"),
      desc: t("sifat.desc"),
      noAdd: true,
      buildBody: (body) => {
        body.appendChild(h("div", "empty-state", t("sifat.none")));
      },
    });
    return;
  }

  const groups = uniqueIndices.map((index) => state.data.sifat_groups[index]);
  let selectedGroupIndex = groups[0].index;

  openEditorDialog({
    category: "sifat",
    title: t("sifat.title"),
    desc: t("sifat.desc"),
    buildBody: (body) => {
      let tabsEl = null;
      if (groups.length > 1) {
        tabsEl = h("div", "group-tabs");
        for (const group of groups) {
          const tab = h("button", "group-tab");
          tab.type = "button";
          tab.dataset.groupIndex = String(group.index);
          tab.append(
            h("span", "glyph", group.phonemes),
            h("span", "", phonemeSeqNames(group.phonemes, lang))
          );
          tab.addEventListener("click", () => {
            selectedGroupIndex = group.index;
            renderContent();
          });
          tabsEl.appendChild(tab);
        }
        body.appendChild(tabsEl);
      }

      const content = h("div", "sifat-content");
      body.appendChild(content);

      function updateTabs() {
        if (!tabsEl) return;
        tabsEl.querySelectorAll(".group-tab").forEach((tab) => {
          tab.classList.toggle(
            "selected",
            Number(tab.dataset.groupIndex) === selectedGroupIndex
          );
        });
      }

      function renderContent() {
        content.replaceChildren();
        updateTabs();
        const group =
          groups.find((g) => g.index === selectedGroupIndex) || groups[0];

        const mapping = h("div", "mapping-grid");
        const phBox = h("div", "mapping-box");
        phBox.appendChild(h("span", "label", t("sifat.group")));
        phBox.appendChild(h("div", "ph-snippet", group.phonemes));
        mapping.appendChild(phBox);
        const uthBox = h("div", "mapping-box");
        uthBox.appendChild(h("span", "label", t("sifat.mapped")));
        const mapped =
          group.end_uth > group.start_uth
            ? state.data.uthmani_text.slice(group.start_uth, group.end_uth).trim()
            : "";
        uthBox.appendChild(h("div", "uth-snippet", mapped || "—"));
        mapping.appendChild(uthBox);
        content.appendChild(mapping);

        const table = h("div", "sifat-table");
        for (const field of state.meta.sifat_fields) {
          const row = h("div", "sifat-row");
          row.dataset.field = field.key;
          const expected = group.sifa[field.key];
          const fieldLabel = document.createElement("label");
          fieldLabel.className = "sifat-field-label";
          fieldLabel.appendChild(
            h("span", "", field[lang] || field.en || field.key)
          );
          fieldLabel.appendChild(
            h(
              "small",
              "",
              `${t("sifat.expected")}: ${sifatOptionLabelFromField(
                field,
                expected,
                lang
              )}`
            )
          );

          const select = document.createElement("select");
          select.dataset.field = field.key;
          for (const option of field.options) {
            const optEl = document.createElement("option");
            optEl.value = option.value;
            optEl.textContent = option[lang] || option.en || option.value;
            if (option.value === expected) optEl.selected = true;
            select.appendChild(optEl);
          }
          select.addEventListener("change", () => {
            const changed = select.value !== expected;
            row.classList.toggle("changed", changed);
            select.classList.toggle("changed-select", changed);
          });
          row.append(fieldLabel, select);
          table.appendChild(row);
        }
        content.appendChild(table);

        const span =
          group.end_uth > group.start_uth
            ? [[group.start_uth, group.end_uth]]
            : cluster
            ? [[cluster.start, cluster.end]]
            : [];
        setPreviewSpans(span, "sifat");
      }

      renderContent();
    },
    collect: () => {
      const group =
        groups.find((g) => g.index === selectedGroupIndex) || groups[0];
      if (!group) throw new Error(t("sifat.none"));
      const body = $("dialogBody");
      const changes = [];
      for (const field of state.meta.sifat_fields) {
        const select = body.querySelector(
          `.sifat-row[data-field="${field.key}"] select`
        );
        if (!select) continue;
        const expected = group.sifa[field.key];
        const heard = select.value;
        if (heard !== expected) {
          changes.push({ field: field.key, expected, heard });
        }
      }
      if (!changes.length) throw new Error(t("sifat.needChange"));
      const span =
        group.end_uth > group.start_uth
          ? [group.start_uth, group.end_uth]
          : cluster
          ? [cluster.start, cluster.end]
          : [0, 0];
      return {
        category: "sifat",
        uth_span: span,
        letter_text: cluster
          ? cluster.text
          : state.data.uthmani_text.slice(span[0], span[1]).trim(),
        group_index: group.index,
        group_phonemes: group.phonemes,
        changes,
      };
    },
  });
}

// --------------------------------------------------------------------------
// Audio

function updateAudioStatus() {
  const el = $("audioStatus");
  if (!el) return;
  if (state.audioError) {
    el.textContent = t(state.audioError.key, state.audioError.params || {});
    el.classList.add("error-text");
  } else {
    el.classList.remove("error-text");
    el.textContent = state.audioName
      ? t("audio.loaded", { name: state.audioName })
      : t("audio.none");
  }
}

function setAudioError(key, params) {
  state.audioError = { key, params: params || {} };
  updateAudioStatus();
}

function initAudio() {
  const audioEl = $("audioPlayer");
  state.audio = new AudioController(audioEl);

  let savedSpeed = 1;
  try {
    const raw = localStorage.getItem(AUDIO_SPEED_KEY);
    if (raw && Number(raw) > 0) savedSpeed = Number(raw);
  } catch {
    /* ignore */
  }
  state.speed = savedSpeed;
  const speedSelect = $("audioSpeed");
  if ([...speedSelect.options].some((o) => Number(o.value) === savedSpeed)) {
    speedSelect.value = String(savedSpeed);
  } else {
    savedSpeed = Number(speedSelect.value) || 1;
    state.speed = savedSpeed;
    speedSelect.value = String(savedSpeed);
  }
  state.audio.setSpeed(state.speed);

  speedSelect.addEventListener("change", () => {
    state.speed = Number(speedSelect.value) || 1;
    state.audio.setSpeed(state.speed);
    try {
      localStorage.setItem(AUDIO_SPEED_KEY, String(state.speed));
    } catch {
      /* ignore */
    }
  });

  $("audioFileInput").addEventListener("change", (event) => {
    const file = event.target.files && event.target.files[0];
    if (!file) return;
    try {
      const name = state.audio.loadFile(file);
      state.audioName = name;
      state.audioError = null;
      updateAudioStatus();
    } catch (err) {
      setAudioError("audio.fileError", {
        message: err && err.message ? err.message : String(err),
      });
    } finally {
      event.target.value = "";
    }
  });

  const loadFromUrl = () => {
    const url = $("audioUrlInput").value.trim();
    if (!url) {
      $("audioUrlInput").focus();
      return;
    }
    try {
      const name = state.audio.loadUrl(url);
      state.audioName = name;
      state.audioError = null;
      updateAudioStatus();
    } catch (err) {
      setAudioError("audio.error", {
        message: err && err.message ? err.message : String(err),
      });
    }
  };
  $("audioUrlBtn").addEventListener("click", loadFromUrl);
  $("audioUrlInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      loadFromUrl();
    }
  });

  audioEl.addEventListener("error", () => {
    if (!audioEl.getAttribute("src")) return;
    const err = audioEl.error;
    setAudioError("audio.error", {
      message: err ? `code ${err.code}` : "",
    });
  });

  updateAudioStatus();
}

// --------------------------------------------------------------------------
// Language refresh

function updateLanguageToggle() {
  const btn = $("langToggle");
  if (!btn) return;
  if (getLang() === "ar") {
    btn.textContent = t("lang.english");
    btn.setAttribute("aria-label", t("lang.switchToEnglish"));
  } else {
    btn.textContent = t("lang.arabic");
    btn.setAttribute("aria-label", t("lang.switchToArabic"));
  }
}

function refreshLanguageUi() {
  updateLanguageToggle();
  if (state.loadingKey) {
    $("loadingMessage").textContent = t(state.loadingKey);
  }
  updateAudioStatus();
  if (state.meta) {
    hideLetterMenu();
    closeEditorDialog();
    const suraSelect = $("suraSelect");
    for (const opt of suraSelect.options) {
      opt.textContent = suraDisplayName(Number(opt.value));
    }
    if (state.moshafSchema) buildMoshafForm();
    if (state.data) {
      renderPhonetic();
      renderAnnotations();
      updateSelectionSummaries();
      updateAnnotationHighlights();
    }
    updateRuntimeBadge();
    $("langToggle").blur();
  }
}

function handleLanguageToggle() {
  setLang(getLang() === "ar" ? "en" : "ar");
  refreshLanguageUi();
}

// --------------------------------------------------------------------------
// Loading / bootstrap

function updateRuntimeBadge() {
  const badge = $("runtimeBadge");
  if (!badge) return;
  badge.textContent = t("status.ready", { version: quranVersion() });
}

function onInitProgress(step) {
  const key = LOADING_KEYS[step];
  if (key) {
    state.loadingKey = key;
    const message = $("loadingMessage");
    if (message) message.textContent = t(key);
  }
  const progress = $("loadingProgress");
  if (progress) {
    const index = LOADING_ORDER.indexOf(step);
    if (index >= 0) {
      progress.hidden = false;
      progress.value = Math.round(((index + 1) / LOADING_ORDER.length) * 100);
    }
  }
}

function showLoadingError(error) {
  const panel = $("loadingPanel");
  if (panel) panel.classList.add("error");
  const spinner = panel?.querySelector(".loading-spinner");
  if (spinner) spinner.hidden = true;
  const progress = $("loadingProgress");
  if (progress) progress.hidden = true;
  const message = $("loadingMessage");
  if (message) {
    message.classList.add("error");
    message.textContent = t("loading.failed", {
      message: error && error.message ? error.message : String(error),
    });
  }
}

function wireUiEvents() {
  $("langToggle").addEventListener("click", handleLanguageToggle);

  $("suraSelect").addEventListener("change", () => {
    const suraIndex = Number($("suraSelect").value);
    const sura = state.meta.suras.find((s) => s.index === suraIndex);
    populateAyaSelect(sura ? sura.num_ayat : 1, 1);
    loadSelection({ resetSpan: true });
  });
  $("ayaSelect").addEventListener("change", () => {
    loadSelection({ resetSpan: true });
  });
  $("fromWordSelect").addEventListener("change", () => {
    const from = Number($("fromWordSelect").value);
    const to = Number($("toWordSelect").value);
    if (from > to) $("toWordSelect").value = String(from);
    loadSelection();
  });
  $("toWordSelect").addEventListener("change", () => {
    const from = Number($("fromWordSelect").value);
    const to = Number($("toWordSelect").value);
    if (to < from) $("fromWordSelect").value = String(to);
    loadSelection();
  });
  $("resetSpanBtn").addEventListener("click", () => {
    if (!state.data) return;
    populateWordSelects(
      state.data.uthmani_words,
      0,
      Math.max(0, state.data.uthmani_words.length - 1)
    );
    loadSelection();
  });

  $("resetMoshafBtn").addEventListener("click", resetMoshafSettings);

  const uthmaniContainer = $("uthmaniContainer");
  uthmaniContainer.addEventListener("pointermove", onUthmaniPointerMove);
  uthmaniContainer.addEventListener("pointerleave", onUthmaniPointerLeave);
  uthmaniContainer.addEventListener("click", onUthmaniClick);

  $("letterMenu").addEventListener("click", (event) => {
    const button = event.target.closest("[data-menu-action]");
    if (!button) return;
    onMenuAction(button.dataset.menuAction);
  });
  $("letterMenuClose").addEventListener("click", () => {
    hideLetterMenu();
    setSelectedCluster(null);
  });

  document.addEventListener("pointerdown", (event) => {
    const menu = $("letterMenu");
    if (menu.hidden) return;
    if (menu.contains(event.target)) return;
    if ($("uthmaniContainer").contains(event.target)) return;
    hideLetterMenu();
    setSelectedCluster(null);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.menuOpen) {
      hideLetterMenu();
      setSelectedCluster(null);
    }
  });

  window.addEventListener("resize", repositionLetterMenu);
  window.addEventListener("scroll", repositionLetterMenu, true);

  const dialog = $("editorDialog");
  $("dialogAddBtn").addEventListener("click", submitEditorDialog);
  $("dialogCancelBtn").addEventListener("click", closeEditorDialog);
  $("dialogCloseBtn").addEventListener("click", closeEditorDialog);
  dialog.addEventListener("close", () => {
    if (state.editor) resetEditorState();
    setSelectedCluster(null);
  });
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeEditorDialog();
  });

  $("clearBtn").addEventListener("click", clearAnnotations);
  $("exportBtn").addEventListener("click", exportAnnotations);
}

async function bootstrap() {
  initI18n();
  updateLanguageToggle();
  initAudio();
  wireUiEvents();

  try {
    await initQuran(onInitProgress);

    const schemaResp = await fetch("data/moshaf_schema.json", { cache: "no-store" });
    if (!schemaResp.ok) {
      throw new Error(`Could not load data/moshaf_schema.json (HTTP ${schemaResp.status})`);
    }
    const schemaPayload = await schemaResp.json();
    state.moshafSchema = schemaPayload.schema;
    state.moshafDefaults = schemaPayload.defaults || {};

    state.meta = quranMeta();
    state.moshafSettings = allDefaultMoshafValues();
    const storedMoshaf = readStoredMoshaf();
    for (const [key, value] of Object.entries(storedMoshaf)) {
      if (state.moshafSchema.properties && key in state.moshafSchema.properties) {
        state.moshafSettings[key] = normalizeMoshafValue(key, value);
      }
    }

    populateSuraSelect(1);
    populateAyaSelect(state.meta.suras[0].num_ayat, 1);
    buildMoshafForm();

    $("loadingPanel").hidden = true;
    $("workspace").hidden = false;
    $("runtimeBadge").hidden = false;
    updateRuntimeBadge();
    $("highlightWarn").hidden = supportsHighlights();

    loadSelection({ resetSpan: true });
  } catch (error) {
    console.error(error);
    showLoadingError(error);
  }
}

bootstrap();
