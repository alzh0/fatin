"""Run the int8 context model (model/train_tx.py) with ONNX Runtime, as the phone does.
Used by scripts/eval_context.py and tests. Mirrors android/.../TxModel.java."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MAX_LEN = 128


class TxScorer:
    def __init__(self, folder=None):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        folder = Path(folder or ROOT / "model/tx")
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tok.enable_truncation(MAX_LEN)
        so = ort.SessionOptions()
        so.intra_op_num_threads = 2
        self.sess = ort.InferenceSession(str(folder / "fatin_tx.int8.onnx"), so, providers=["CPUExecutionProvider"])
        pf = folder / "fatin_tx_params.json"
        self.params = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else None

    def ids(self, text: str) -> list[int]:
        return self.tok.encode(text).ids

    def prob(self, text: str) -> float:
        ids = np.array([self.ids(text)], dtype=np.int64)
        logits = self.sess.run(["logits"], {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]
        e = np.exp(logits - logits.max())
        return float(e[1] / e.sum())

    def probs(self, texts):
        return [self.prob(t) for t in texts]

    def result(self, text: str, word_prob=None) -> dict:
        """With word_prob: the shipped mix (average with the word model). Pass a function text -> probability to read
        long messages in windows like the phone does; a plain number scores the whole text once."""
        from model.scoring import combine, window_prob
        from rules.engine import analyze
        mw = (self.params or {}).get("mix_word", 0.5)

        def one(t):
            p = self.prob(t)
            wp = word_prob(t) if callable(word_prob) else word_prob
            return p if wp is None else mw * wp + (1 - mw) * p
        p = one(text) if isinstance(word_prob, (int, float)) else window_prob(text, one)
        return combine(p, analyze(text)["hits"], self.params)

    def verdict(self, text: str) -> str:
        return self.result(text)["verdict"]
