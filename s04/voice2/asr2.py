import json, sys, subprocess
import numpy as np
from faster_whisper import WhisperModel
m = WhisperModel("/home/user/shorts/voice/model-large", device="cpu", compute_type="int8", cpu_threads=4)
raw = subprocess.run(["ffmpeg","-v","error","-i","/home/user/shorts/s04/voice2/rec2_16k.wav","-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout
audio = np.frombuffer(raw, dtype=np.float32)
segs, info = m.transcribe(audio, language="ar", word_timestamps=True, vad_filter=False, beam_size=5, condition_on_previous_text=False)
out = []
for s in segs:
    out.append({"start": round(s.start,2), "end": round(s.end,2), "text": s.text.strip(), "words": [[round(w.start,2), round(w.end,2), w.word, round(w.probability,2)] for w in (s.words or [])]})
    print(out[-1]["start"], out[-1]["end"], out[-1]["text"], flush=True)
json.dump(out, open("/home/user/shorts/s04/voice2/asr2_large.json","w"), ensure_ascii=False, indent=1)
print("DONE")
