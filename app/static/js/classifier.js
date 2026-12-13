/* فَطِن on-device classifier: TF-IDF + Logistic Regression.
 * Re-implements model/features.py exactly; weights come from model/fatin_model.json
 * (exported by model/train.py). */
(function (root) {
  "use strict";
  const normalize = (root.FatinRules || (typeof require !== "undefined" ? require("./rules.js") : null)).normalize;

  const URL_RE = /(?:https?:\/\/|www\.)[^\s]+|(?<![a-z0-9@._-])(?:[a-z0-9-]+\.)+[a-z]{2,}(?:\/[^\s]*)?/gu;
  const PHONE_RE = /(?:\+?966|00966|0)5[0-9]{8}|(?:\+|00)[0-9]{9,14}|[0-9]{9,}/gu;
  const NUM_RE = /[0-9]+/gu;
  const TOKEN_RE = /[a-z0-9_؀-ۿ]+/gu;

  function clean(text) {
    return normalize(text).replace(URL_RE, " urltok ").replace(PHONE_RE, " phonetok ").replace(NUM_RE, "0");
  }

  function analyzer(text, charN) {
    const t = clean(text);
    const words = t.match(TOKEN_RE) || [];
    const feats = words.map((w) => "w:" + w);
    for (let i = 0; i + 1 < words.length; i++) feats.push("b:" + words[i] + " " + words[i + 1]);
    for (const w of words) {
      const p = " " + w + " ";
      for (const n of charN) for (let i = 0; i + n <= p.length; i++) feats.push("c:" + p.slice(i, i + n));
    }
    return feats;
  }

  class Classifier {
    constructor(model) {
      if (model.format !== "fatin-tfidf-lr-v1") throw new Error("Unknown model format " + model.format);
      this.model = model;
      this.features = model.features;
      this.charN = model.char_n;
      this.params = model.params;
    }

    /** Returns {prob, top: [[feature, contribution], ...]} */
    predict(text) {
      const counts = new Map();
      for (const f of analyzer(text, this.charN)) {
        if (Object.prototype.hasOwnProperty.call(this.features, f)) counts.set(f, (counts.get(f) || 0) + 1);
      }
      let norm = 0;
      const vals = [];
      for (const [f, c] of counts) {
        const [idf, coef] = this.features[f];
        const v = (this.model.sublinear_tf ? 1 + Math.log(c) : c) * idf;
        vals.push([f, v, coef]);
        norm += v * v;
      }
      norm = Math.sqrt(norm) || 1;
      let z = this.model.intercept;
      const contrib = [];
      for (const [f, v, coef] of vals) {
        const c = (v / norm) * coef;
        z += c;
        contrib.push([f, c]);
      }
      contrib.sort((a, b) => b[1] - a[1]);
      return { prob: 1 / (1 + Math.exp(-z)), top: contrib.slice(0, 8) };
    }
  }

  const api = { Classifier, analyzer, clean };
  root.FatinClassifier = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : this);
