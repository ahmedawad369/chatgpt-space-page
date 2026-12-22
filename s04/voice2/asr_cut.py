import json, sys, subprocess
import numpy as np
from faster_whisper import WhisperModel
res={}
for mname in ["large","small"]:
    m = WhisperModel("/home/user/shorts/voice/model-%s"%mname, device="cpu", compute_type="int8", cpu_threads=4)
    for n in ["05","10"]:
        raw = subprocess.run(["ffmpeg","-v","error","-i","lines_norm/line%s.wav"%n,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout
        audio = np.frombuffer(raw, dtype=np.float32)
        segs,_ = m.transcribe(audio, language="ar", word_timestamps=True, vad_filter=False, beam_size=5, condition_on_previous_text=False)
        t=[(round(s.start,2),round(s.end,2),s.text.strip(),[(w.word.strip(),round(w.probability,2)) for w in (s.words or [])]) for s in segs]
        res[f"{mname}-{n}"]=t
        print(mname,n,json.dumps(t,ensure_ascii=False),flush=True)
json.dump(res,open("asr_cut.json","w"),ensure_ascii=False,indent=1)
print("DONE")
