"""Phone-level evidence: facebook/wav2vec2-xlsr-53-espeak-cv-ft (IPA CTC phones) read through its own vocab.json
(no phonemizer/espeak needed), plus an optional second model for the glottal stop (MostafaMaroof w2v-bert).

Outputs are model posteriors and greedy CTC read-outs with times: measurements, not hearing.
"""
import json
import os

import numpy as np

from .common import MODELS, UserError, log

FRAME_S = 0.02            # wav2vec2 stride: 320 samples @16 kHz
MODEL_DIRS = {"xlsr53-espeak": "w2v-xlsr53-espeak", "lv60-espeak": "w2v-lv60-espeak"}
MAX_SINGLE_S = 50.0       # longer audio is run in overlapping chunks
CHUNK_S, OVERLAP_S = 30.0, 2.0


class PhoneModel:
    def __init__(self, name="xlsr53-espeak", threads=2):
        d = os.path.join(MODELS, MODEL_DIRS.get(name, name))
        if not os.path.isdir(d):
            raise UserError(f"phone model '{name}' not found at {d}. Download it (see README, 'Models'):\n"
                            f"  venv/bin/python -c \"from huggingface_hub import snapshot_download as s; "
                            f"s('facebook/wav2vec2-xlsr-53-espeak-cv-ft', local_dir='{d}')\"")
        import torch
        import transformers
        torch.set_num_threads(int(threads))
        self.torch = torch
        self.model = transformers.Wav2Vec2ForCTC.from_pretrained(d).eval()
        self.fe = transformers.Wav2Vec2FeatureExtractor.from_pretrained(d)
        with open(os.path.join(d, "vocab.json"), encoding="utf-8") as f:
            vocab = json.load(f)
        self.id2tok = {v: k for k, v in vocab.items()}
        self.tok2id = vocab
        self.blank = vocab["<pad>"]
        self.name = name

    def _infer(self, wav):
        if len(wav) < 8000:                       # model needs some context; pad very short clips with zeros
            wav = np.concatenate([wav, np.zeros(8000 - len(wav), np.float32)])
        inp = self.fe(wav, sampling_rate=16000, return_tensors="pt")
        with self.torch.inference_mode():
            lg = self.model(**inp).logits[0].float()
        return self.torch.log_softmax(lg, -1).numpy()

    def run(self, wav, chunk_s=CHUNK_S, max_single_s=MAX_SINGLE_S):
        """-> (log-posteriors [T,V], greedy tokens).  Audio over max_single_s is chunked (30 s, 2 s overlap); chunks are stitched
        on absolute frame indices (a chunk of N samples yields (N-400)//320+1 frames, so naive concatenation would drift)."""
        n = len(wav) / 16000.0
        if n <= max_single_s:
            lp = self._infer(wav)
            return lp, self.greedy(lp)
        hop_f = int(round((chunk_s - OVERLAP_S) / FRAME_S))
        half = int(round(OVERLAP_S / 2 / FRAME_S))
        starts, pos = [], 0
        while True:
            starts.append(pos)
            if pos * 320 + int(chunk_s * 16000) >= len(wav):
                break
            pos += hop_f
        total = max(0, (len(wav) - 400) // 320 + 1)
        out, V = None, None
        for k, s0 in enumerate(starts):
            a = s0 * 320
            lpc = self._infer(wav[a:a + int(chunk_s * 16000)])
            if out is None:
                V = lpc.shape[1]
                out = np.full((max(total, s0 + len(lpc)), V), -30.0, np.float32)
            lo = 0 if k == 0 else s0 + half
            hi = out.shape[0] if k == len(starts) - 1 else starts[k + 1] + half
            g0, g1 = max(lo, s0), min(hi, s0 + len(lpc))
            out[g0:g1] = lpc[g0 - s0:g1 - s0]
        lp = out[:max(total, 1)]
        return lp, self.greedy(lp)

    def greedy(self, lp):
        pr = np.exp(lp)
        ids = pr.argmax(-1).tolist()
        toks, prev, start = [], None, 0
        for f, i in enumerate(ids + [None]):
            if i != prev:
                if prev is not None and prev != self.blank:
                    toks.append(dict(tok=self.id2tok[prev], t0=round(start * FRAME_S, 3), t1=round(f * FRAME_S, 3),
                                     peak=round(float(pr[start:f, prev].max()), 3)))
                start, prev = f, i
        return toks

    def max_post(self, lp, tok, a, b):
        """max posterior of token `tok` over frames whose time falls in [a, b] (seconds)"""
        if tok not in self.tok2id:
            return 0.0
        f0, f1 = max(0, int(a / FRAME_S)), min(len(lp), int(b / FRAME_S) + 1)
        if f1 <= f0:
            return 0.0
        return float(np.exp(lp[f0:f1, self.tok2id[tok]]).max())


def phones_in(toks, a, b):
    """phone tokens whose centre falls in [a, b]"""
    return [t for t in toks if a <= (t["t0"] + t["t1"]) / 2 <= b]


def phone_string(toks):
    return " ".join(t["tok"] for t in toks)


# --------------------------------------------------------------------------- optional: glottal-stop model
class GlottalModel:
    """MostafaMaroof/w2v-bert-2.0-arabic-phoneme-asr: MSA phone set where `<` = ʔ, `q` = ق (uvular), `j` = ج.
    It cannot separate [g] from [dʒ] (writes `j` for both) but it does emit `<` at colloquial ق.  Heavy: 2.2 GB, ~4 GB RAM."""

    def __init__(self, threads=2):
        d = os.path.join(MODELS, "ma-w2vbert-arabic-phoneme")
        if not os.path.isdir(d):
            raise UserError(f"glottal-stop model not found at {d} (see README, 'Models', for the download command)")
        import torch
        import transformers
        torch.set_num_threads(int(threads))
        self.torch = torch
        self.model = transformers.Wav2Vec2BertForCTC.from_pretrained(d).eval()
        self.fe = transformers.AutoFeatureExtractor.from_pretrained(d)
        with open(os.path.join(d, "vocab.json"), encoding="utf-8") as f:
            vocab = json.load(f)
        self.id2tok = {v: k for k, v in vocab.items()}
        self.tok2id = vocab
        self.blank = vocab["[PAD]"]

    def run(self, wav):
        if len(wav) > 16000 * 60:
            raise UserError("--deep (glottal model) supports audio up to 60 s")
        inp = self.fe(wav, sampling_rate=16000, return_tensors="pt")
        with self.torch.inference_mode():
            lg = self.model(**inp).logits[0].float()
        lp = self.torch.log_softmax(lg, -1).numpy()
        pr = np.exp(lp)
        ids = pr.argmax(-1).tolist()
        n = max(1, len(ids))
        fs = (len(wav) / 16000.0) / n                      # seconds per output frame
        toks, prev, start = [], None, 0
        for f, i in enumerate(ids + [None]):
            if i != prev:
                if prev is not None and prev != self.blank:
                    toks.append(dict(tok=self.id2tok[prev], t0=round(start * fs, 3), t1=round(f * fs, 3),
                                     peak=round(float(pr[start:f, prev].max()), 3)))
                start, prev = f, i
        return lp, toks, fs
