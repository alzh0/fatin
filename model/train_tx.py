"""Train فَطِن's small on-device language model (the "context model").

Why: the TF-IDF classifier only knows which words and letter groups it has seen.
It cannot tell "never share this code" (a real sign-in email) from "send me the
code" (a scam). A small pretrained multilingual transformer reads the whole
sentence, so it learns who is asking whom for what.

Base model: paraphrase-multilingual-MiniLM-L12-v2 (Apache-2.0, 50+ languages incl.
Arabic and English). We make it phone-sized in three steps:
  1. Keep only Arabic, Latin, digit, punctuation and emoji tokens of its 250k
     vocabulary (top --vocab by frequency), which removes ~80% of the weights.
  2. Fine-tune it on our training split (scam vs safe), with light text noise
     (typos, emoji, stretched letters) so messy messages still work.
  3. Export to ONNX and quantize to int8 for ONNX Runtime on Android.

Run (needs internet once to download the base model, then fully offline):
  pip install -r requirements-tx.txt
  python -m data.build_dataset
  PYTHONPATH=. python -m model.train_tx --out model/tx
Outputs (in --out):  fatin_tx.int8.onnx, tokenizer.json, fatin_vocab.txt, fatin_tx_params.json, tx_metrics.json
"""
import argparse
import csv
import json
import random
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
BASE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MAX_LEN = 128
SPECIALS = ["<s>", "<pad>", "</s>", "<unk>"]


# ---------------------------------------------------------------- vocab pruning
def _allowed_char(c: str) -> bool:
    o = ord(c)
    return (
        0x20 <= o < 0x7F                       # ASCII
        or 0xA0 <= o <= 0x24F                  # Latin-1 + Latin Extended
        or 0x600 <= o <= 0x6FF or 0x750 <= o <= 0x77F or 0x8A0 <= o <= 0x8FF  # Arabic
        or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF                      # Arabic forms
        or 0x2000 <= o <= 0x2BFF               # punctuation, currency, arrows, symbols
        or 0x1F000 <= o <= 0x1FAFF or o == 0xFE0F  # emoji
        or o == 0x2581                          # SentencePiece space mark
    )


def prune_tokenizer(tok_json: dict, keep_top: int) -> tuple[dict, list[int]]:
    """Return a new tokenizer.json dict and the list of old ids kept (new id = position)."""
    model = tok_json["model"]
    assert model["type"] == "Unigram", model["type"]
    vocab = model["vocab"]
    special_ids = [i for i, (p, _) in enumerate(vocab) if p in SPECIALS]
    singles, rest = [], []
    for i, (piece, score) in enumerate(vocab):
        if piece in SPECIALS or piece == "<mask>":
            continue
        if not all(_allowed_char(c) for c in piece):
            continue
        body = piece.replace("▁", "")
        (singles if len(body) <= 1 else rest).append((score, i))
    rest.sort(reverse=True)
    keep = sorted(set(special_ids) | {i for _, i in singles} | {i for _, i in rest[: max(0, keep_top - len(singles))]})
    # specials must stay first and in order so <s>=0 <pad>=1 </s>=2 <unk>=3
    keep = special_ids + [i for i in keep if i not in special_ids]
    new_vocab = [vocab[i] for i in keep]
    new = json.loads(json.dumps(tok_json))
    new["model"]["vocab"] = new_vocab
    new["model"]["unk_id"] = 3
    new["added_tokens"] = [t for t in new.get("added_tokens", []) if t["content"] in SPECIALS]
    for t in new["added_tokens"]:
        t["id"] = SPECIALS.index(t["content"])
    pp = new.get("post_processor") or {}
    if pp.get("type") == "RobertaProcessing":
        pp["sep"], pp["cls"] = ["</s>", 2], ["<s>", 0]
    elif pp.get("type") == "TemplateProcessing":
        for name, spec in pp.get("special_tokens", {}).items():
            spec["ids"] = [SPECIALS.index(name)]
    # Use a plain, documented normalizer so the Java tokenizer on the phone can match it exactly:
    # NFKC, any run of whitespace -> one space, trim; then SentencePiece-style "▁" word marks.
    new["normalizer"] = {"type": "Sequence", "normalizers": [
        {"type": "NFKC"},
        # invisible characters, tatweel and Arabic diacritics carry no meaning but break words apart
        {"type": "Replace", "pattern": {"Regex": "[\\u00AD\\u0640\\u064B-\\u065F\\u0670\\u200B-\\u200F\\u202A-\\u202E\\u2060-\\u206F\\uFEFF]"}, "content": ""},
        {"type": "Replace", "pattern": {"Regex": "\\s+"}, "content": " "},
        {"type": "Strip", "strip_left": True, "strip_right": True}]}
    new["pre_tokenizer"] = {"type": "Metaspace", "replacement": "\u2581", "prepend_scheme": "always", "split": True}
    new["decoder"] = {"type": "Metaspace", "replacement": "\u2581", "prepend_scheme": "always", "split": True}
    new["truncation"] = {"direction": "Right", "max_length": MAX_LEN, "strategy": "LongestFirst", "stride": 0}
    new["padding"] = None
    return new, keep


def prune_model(model, keep: list[int]):
    import torch
    emb = model.get_input_embeddings()
    new = torch.nn.Embedding(len(keep), emb.weight.shape[1], padding_idx=1)
    new.weight.data = emb.weight.data[torch.tensor(keep)].clone()
    model.set_input_embeddings(new)
    model.config.vocab_size = len(keep)
    model.config.pad_token_id, model.config.bos_token_id, model.config.eos_token_id = 1, 0, 2
    return model


# ---------------------------------------------------------------- data
def load(split):
    rows = list(csv.DictReader(open(DATA / f"{split}.csv", encoding="utf-8")))
    return [r["text"] for r in rows], [int(r["label"]) for r in rows], rows


def noisy(text: str, rng: random.Random) -> str:
    """Light augmentation: the same noise tests/robustness.py checks against."""
    from tests import robustness as rb
    fns = [rb.typo, rb.emoji, rb.elongate, rb.tashkeel_tatweel, rb.digits_ar, rb.upper_mix]
    if TRICKS:
        # deliberate evasion tricks (tests/redteam.py) applied to TRAINING messages only; the red-team test uses held-out ones
        from tests import redteam as rt
        fns += [rt.invisible_mix, rt.persian_letters, rt.spaced_letters, rt.defanged_words, rt.homoglyph_links, rt.split_link_lines]
    return rng.choice(fns)(text, rng)


TRICKS = False


# ---------------------------------------------------------------- train / eval
def predict(model, tok, texts, bs=64):
    import torch
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), bs):
            enc = tok(texts[i:i + bs], padding=True, truncation=True, max_length=MAX_LEN, return_tensors="pt")
            enc = {k: v.to(model.device) for k, v in enc.items()}
            out += torch.softmax(model(**enc).logits, -1)[:, 1].float().cpu().tolist()
    return out


def binary_metrics(y, probs, t=0.5):
    tp = sum(1 for a, p in zip(y, probs) if a and p >= t)
    fp = sum(1 for a, p in zip(y, probs) if not a and p >= t)
    fn = sum(1 for a, p in zip(y, probs) if a and p < t)
    tn = len(y) - tp - fp - fn
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    return {"n": len(y), "accuracy": round((tp + tn) / len(y), 4), "precision": round(prec, 4), "recall": round(rec, 4),
            "f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0, "confusion_matrix": [[tn, fp], [fn, tp]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE, help="HF id or local folder of the base model")
    ap.add_argument("--out", default=str(ROOT / "model/tx"))
    ap.add_argument("--vocab", type=int, default=40000)
    ap.add_argument("--epochs", type=float, default=3)
    ap.add_argument("--lr", type=float, default=4e-5)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--aug", type=float, default=0.3, help="share of extra noisy copies of training messages")
    ap.add_argument("--aug-tricks", action="store_true", help="also augment with the red-team evasion tricks")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--device", default="auto", help="auto (GPU if available), cpu or cuda")
    ap.add_argument("--keep-fp32", action="store_true", help="also keep fatin_tx.fp32.onnx")
    a = ap.parse_args()
    global TRICKS
    TRICKS = a.aug_tricks

    import torch
    from tokenizers import Tokenizer
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, PreTrainedTokenizerFast

    torch.manual_seed(a.seed)
    rng = random.Random(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    # 1. prune
    base_tok = AutoTokenizer.from_pretrained(a.base)
    tok_json = json.loads(base_tok.backend_tokenizer.to_str())
    new_json, keep = prune_tokenizer(tok_json, a.vocab)
    (out / "tokenizer.json").write_text(json.dumps(new_json, ensure_ascii=False), encoding="utf-8")
    tok = PreTrainedTokenizerFast(tokenizer_object=Tokenizer.from_file(str(out / "tokenizer.json")),
                                  bos_token="<s>", eos_token="</s>", unk_token="<unk>", pad_token="<pad>",
                                  cls_token="<s>", sep_token="</s>", model_max_length=MAX_LEN)
    model = AutoModelForSequenceClassification.from_pretrained(a.base, num_labels=2)
    model = prune_model(model, keep)
    print(f"vocab {len(tok_json['model']['vocab'])} -> {len(keep)}; params {sum(p.numel() for p in model.parameters())/1e6:.1f}M")

    # 2. fine-tune
    X, y, _ = load("train")
    Xt, yt, test_rows = load("test")
    # keep 10% of the training split aside to tune how the model and the rules are combined
    idx = list(range(len(X)))
    rng.shuffle(idx)
    val_idx = set(idx[: len(X) // 10])
    Xv = [X[i] for i in sorted(val_idx)]; yv = [y[i] for i in sorted(val_idx)]
    X = [X[i] for i in range(len(X)) if i not in val_idx]; y = [y[i] for i in range(len(y)) if i not in val_idx]
    extra = [(noisy(t, rng), l) for t, l in zip(X, y) if rng.random() < a.aug]
    pairs = list(zip(X, y)) + extra
    # class balance: weight the loss so scams (minority) count as much as safe messages
    pos = sum(l for _, l in pairs)
    w = torch.tensor([len(pairs) / (2 * (len(pairs) - pos)), len(pairs) / (2 * pos)], dtype=torch.float)
    dev = torch.device("cuda" if a.device == "auto" and torch.cuda.is_available() else ("cpu" if a.device == "auto" else a.device))
    model.to(dev)
    print("training on", dev, torch.cuda.get_device_name(0) if dev.type == "cuda" else "", flush=True)
    lossf = torch.nn.CrossEntropyLoss(weight=w.to(dev))
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    steps = int(len(pairs) / a.bs * a.epochs)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, s / max(1, steps * 0.06)) * max(0.0, (steps - s) / steps))
    step, t0 = 0, time.time()
    while step < steps:
        rng.shuffle(pairs)
        model.train()
        for i in range(0, len(pairs), a.bs):
            if step >= steps:
                break
            batch = pairs[i:i + a.bs]
            enc = tok([b[0] for b in batch], padding=True, truncation=True, max_length=MAX_LEN, return_tensors="pt")
            enc = {k: v.to(dev) for k, v in enc.items()}
            loss = lossf(model(**enc).logits, torch.tensor([b[1] for b in batch], device=dev))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            step += 1
            if step % 50 == 0:
                print(f"step {step}/{steps} loss {loss.item():.3f} {time.time()-t0:.0f}s", flush=True)

    probs = predict(model, tok, Xt)
    report = {"base": a.base, "vocab": len(keep), "train_size": len(X), "train_with_noise": len(pairs),
              "test": binary_metrics(yt, probs)}
    by_src = {}
    for r, p in zip(test_rows, probs):
        by_src.setdefault(r["source"], ([], []))
        by_src[r["source"]][0].append(int(r["label"])); by_src[r["source"]][1].append(p)
    report["test_by_source"] = {k: binary_metrics(v[0], v[1]) for k, v in by_src.items()}
    print(json.dumps(report["test"]))

    # 3. export ONNX + int8 (always from the CPU copy)
    model.to("cpu")
    model.eval()
    enc = tok(["test message"], return_tensors="pt")
    fp32 = out / "fatin_tx.fp32.onnx"
    torch.onnx.export(model, (enc["input_ids"], enc["attention_mask"]), str(fp32),
                      input_names=["input_ids", "attention_mask"], output_names=["logits"],
                      dynamic_axes={"input_ids": {0: "b", 1: "t"}, "attention_mask": {0: "b", 1: "t"}, "logits": {0: "b"}},
                      opset_version=17, dynamo=False)
    from onnxruntime.quantization import QuantType, quantize_dynamic
    # plain vocab for the Java tokenizer: one "piece<TAB>score" per line, line number = id
    with open(out / "fatin_vocab.txt", "w", encoding="utf-8", newline="\n") as f:
        for piece, score in new_json["model"]["vocab"]:
            f.write(f"{piece}\t{score:.6f}\n")
    (out / "fatin_tx_params.json").unlink(missing_ok=True)

    # Plain per-tensor int8 can wreck a few messages. Try several settings, measure each against
    # the full-precision model on the validation part, keep the most faithful small one.
    from model.tx_infer import TxScorer
    int8 = out / "fatin_tx.int8.onnx"
    # fidelity sample: validation part + 1000 training messages (never the test sets)
    fid = Xv + random.Random(a.seed + 1).sample(X, min(1000, len(X)))
    pv_full = predict(model, tok, fid)
    # recommended pre-processing (shape inference + graph clean-up) makes quantization more faithful
    try:
        from onnxruntime.quantization.shape_inference import quant_pre_process
        pre = out / "fatin_tx.pre.onnx"
        quant_pre_process(str(fp32), str(pre), skip_symbolic_shape=True)
        src_model = pre
    except Exception as e:
        print("pre-processing skipped:", str(e)[:120])
        src_model = fp32
    import onnx
    head_nodes = [n.name for n in onnx.load(str(src_model)).graph.node
                  if n.op_type in ("MatMul", "Gemm") and ("classifier" in n.name or "pooler" in n.name)]
    candidates = {
        "per_channel": dict(per_channel=True, weight_type=QuantType.QInt8),
        "per_channel_reduce_range": dict(per_channel=True, reduce_range=True, weight_type=QuantType.QInt8),
        "per_channel_uint8": dict(per_channel=True, weight_type=QuantType.QUInt8),
        "per_tensor": dict(per_channel=False, weight_type=QuantType.QInt8),
        "matmul_only": dict(per_channel=True, weight_type=QuantType.QInt8, op_types_to_quantize=["MatMul"]),
        "per_channel_fp32_head": dict(per_channel=True, weight_type=QuantType.QInt8, nodes_to_exclude=head_nodes),
        "per_channel_fp32_head_reduce": dict(per_channel=True, reduce_range=True, weight_type=QuantType.QInt8, nodes_to_exclude=head_nodes),
    }
    trials = {}
    for name, kw in candidates.items():
        path = out / f"cand_{name}.onnx"
        try:
            quantize_dynamic(str(src_model), str(path), **kw)
            path.replace(int8)
            qv = TxScorer(out).probs(fid)
            diffs = sorted(abs(x - z) for x, z in zip(qv, pv_full))
            flips = sum((x >= 0.5) != (z >= 0.5) for x, z in zip(qv, pv_full))
            trials[name] = {"max_diff": round(diffs[-1], 4), "p99_diff": round(diffs[int(len(diffs) * 0.99)], 4),
                            "flips": flips, "mb": round(int8.stat().st_size / 1e6, 1)}
            int8.replace(out / f"cand_{name}.onnx")
        except Exception as e:  # some settings are not supported by every onnxruntime version
            trials[name] = {"error": str(e)[:200]}
        print(name, trials[name], flush=True)
    ok = {k: v for k, v in trials.items() if "error" not in v}
    # fewest decision flips, then smallest p99 difference, then smallest file (embeddings in fp32 cost ~45 MB)
    pick = min(ok, key=lambda k: (ok[k]["flips"], ok[k]["p99_diff"] > 0.05, ok[k]["mb"] > 60, ok[k]["p99_diff"], ok[k]["mb"]))
    (out / f"cand_{pick}.onnx").replace(int8)
    for k in candidates:
        (out / f"cand_{k}.onnx").unlink(missing_ok=True)
    if src_model != fp32:
        src_model.unlink(missing_ok=True)
    if not a.keep_fp32:
        fp32.unlink()
    report["quantization_trials"] = trials
    report["quantization"] = pick

    s = TxScorer(out)
    q = s.probs(Xt)
    report["test_int8"] = binary_metrics(yt, q)
    report["int8_vs_fp32_max_diff"] = round(max(abs(x - z) for x, z in zip(q, probs)), 4)
    report["int8_vs_fp32_flips"] = sum((x >= 0.5) != (z >= 0.5) for x, z in zip(q, probs))
    report["int8_size_mb"] = round(int8.stat().st_size / 1e6, 1)

    # 4. tune the blend with the rules on the validation part, then score test + context set
    from model.scoring import DEFAULTS, combine
    from rules.engine import analyze
    pv = s.probs(Xv)
    hv = [analyze(t)["hits"] for t in Xv]

    def flag_acc(params, probs, hits, ys):
        return sum((combine(p, h, params)["verdict"] != "safe") == bool(l) for p, h, l in zip(probs, hits, ys)) / len(ys)
    best = None
    for w in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for veto in (0.0, 0.1, 0.2, 0.3):
            prm = dict(DEFAULTS, w_classifier=w, veto_below=veto)
            acc = flag_acc(prm, pv, hv, yv)
            if best is None or acc > best[0] + 1e-9:
                best = (acc, prm)
    params = best[1]
    params["model"] = "tx"
    report["blend_params"] = params
    report["val_flag_accuracy"] = round(best[0], 4)
    ht = [analyze(t)["hits"] for t in Xt]
    report["test_blend"] = binary_metrics(yt, [1.0 if combine(p, h, params)["verdict"] != "safe" else 0.0 for p, h in zip(q, ht)])
    (out / "fatin_tx_params.json").write_text(json.dumps(params, indent=2), encoding="utf-8")
    # held-out context set (never trained or tuned on): report only
    from scripts.eval_context import load_rows, report as ctx_report
    crow = load_rows()
    cs = TxScorer(out)
    report["context_eval"] = ctx_report("tx", crow, [cs.verdict(r["text"]) for r in crow])[0]
    (out / "tx_metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    from scripts.runlog import from_confusion, log_run
    st = {k: getattr(a, k) for k in vars(a) if k in ("base", "lr", "aug", "aug_tricks", "vocab", "seed", "epochs", "max_len")}
    st["val_flag_accuracy"] = report.get("val_flag_accuracy")
    log_run("train", "AI model int8", "test split", from_confusion(report["test_int8"]["confusion_matrix"]), settings=st, note=str(out.name))
    log_run("train", "AI model + rules", "test split", from_confusion(report["test_blend"]["confusion_matrix"]), settings=st, note=str(out.name))
    print(json.dumps({k: report[k] for k in ("quantization", "context_eval", "test_int8", "test_blend", "blend_params", "int8_vs_fp32_max_diff", "int8_vs_fp32_flips", "int8_size_mb")}))


if __name__ == "__main__":
    main()
