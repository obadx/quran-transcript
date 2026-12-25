// Minimal wrapper around an <audio controls> element.
// No ASR is involved here: the annotator listens to the track while clicking
// letters in the Uthmani text.

export class AudioController {
  constructor(audioEl) {
    this.audio = audioEl;
    this.objectUrl = null;
    this.name = "";
    this.speed = 1;
  }

  _revoke() {
    if (this.objectUrl) {
      URL.revokeObjectURL(this.objectUrl);
      this.objectUrl = null;
    }
  }

  _applySpeed() {
    try {
      this.audio.defaultPlaybackRate = this.speed;
      this.audio.playbackRate = this.speed;
    } catch {
      /* ignore */
    }
  }

  _setSource(src, name) {
    this.audio.src = src;
    this.audio.load();
    this.name = name;
    this._applySpeed();
    return name;
  }

  loadFile(file) {
    if (!file) throw new Error("No file selected");
    this._revoke();
    const url = URL.createObjectURL(file);
    this.objectUrl = url;
    return this._setSource(url, file.name || "audio");
  }

  loadUrl(url) {
    const trimmed = (url || "").trim();
    if (!trimmed) throw new Error("Empty URL");
    this._revoke();
    let name = trimmed;
    try {
      const parsed = new URL(trimmed, window.location.href);
      const last = parsed.pathname.split("/").filter(Boolean).pop();
      name = decodeURIComponent(last || parsed.hostname || trimmed);
    } catch {
      /* keep raw url as name */
    }
    return this._setSource(trimmed, name);
  }

  setSpeed(rate) {
    this.speed = Number(rate) || 1;
    this._applySpeed();
  }

  destroy() {
    this.audio.pause();
    this.audio.removeAttribute("src");
    this.audio.load();
    this._revoke();
  }
}
