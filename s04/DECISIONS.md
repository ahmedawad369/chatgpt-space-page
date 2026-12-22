# S04 decisions (user)

- 2026-12-18: Line 2 ("الإرشادات الكندية: تقييم قبل رمضان بشهر لتلات شهور.") is REMOVED from the video (audio, captions, on-screen text).
  Final video = 14 spoken lines: 1,3,4,5,6,7,8,9,10,11,12,13,14,15.
  Still to re-record: lines 5 and 10 (line 12 optional).
  Consequence: the video no longer states the "assessment 1 to 3 months before Ramadan" timing. Do not add it back in the YouTube description unless the user asks.

- 2026-12-18 (second change): Lines 11 and 12 (spoken emergency numbers) are ALSO REMOVED from the audio.
  Final video = 12 spoken lines: 1,3,4,5,6,7,8,9,10,13,14,15. Still to re-record: lines 5 and 10.
  Emergency numbers stay as on-screen TEXT ONLY (b5 + end card): 'الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)', and in the YouTube description (123 Egypt, 911 Canada/US, 811 Health Link Alberta).
  HeyGen clips for lines 11 and 12 were generated (about 4 credits) but are unused.

- 2026-12-18: New recording received (b8c74217-Dmii.m4a, 81 s, a flowing read of the whole script, not separate re-takes).
  Lines 5 and 10 cut from it: voice2/lines_norm/line05.wav (5.47 s; internal 0.87 s pause compressed to 0.24 s) and line10.wav (5.07 s). Both normalized to -23 LUFS.
  ASR (large): line 5 = "الارشادات دي للبالغين بسكر من النوع الاول او التاني"; line 10 = "الارشادات بتنصح انك تفطر وتطلب مساعدة طبية" (+ "فورا" heard in the full read, p=0.98, not in the cut ASR).
  Captions for line 5 must follow what was said: "الإرشادات دي للبالغين بسكر من النوع الأول أو التاني".
  NOT yet generated on HeyGen: waiting for the user's yes (about 4 credits).
- HeyGen lines 5 and 10 (from second recording) approved by user ("كمل"); created: L05 video <id-redacted>, L10 video <id-redacted> (audio assets 6cfc0727..., 2785b899...).
- L05/L10 clips downloaded (clip05 5.48s, clip10 5.08s, 1080x1920); credits 966->962 (4 used). Frame sheet OK: same person/setting.

## 2026-12-18 YouTube draft (S04)
- vidIQ upload: uploadId <id-redacted> (phone copy, 20.8 MB, ready).
- YouTube DRAFT created (NOT published): postId <id-redacted>, revision 0495c4f6, account UCHZWOLGFPUHlsWsGQmB4CIQ, requested privacy private, categoryId 27, 13 tags. Readback does not echo title/privacy/tags/category.
- Publish only after the user approves the shown draft. Studio AI/synthetic label is the user's step.

## 2026-12-18 v3 layout (user: "That big banner in the middle of the video has to be down to the last 1/3 of video")
- Read as: the explainer card (was y 44.9-65.7 %) goes into the LOWER third of the frame. Built locally in anim_v3/ + finish_v3/ (originals anim_v2/, finish/ untouched): card y 66.8-87.6 % (panelDy 420), burned captions of panel beats lifted to the chest (bottom edge 62 %), full-frame beats unchanged. AI tag (top-left) + all AI disclosures kept.
- Build: finish_v3/out_v3 (32 checks passed, 0 failed). Phone copy: /home/user/shorts/deliver/s04-diabetes-ramadan_v3_lower-third_phone.mp4. NOT uploaded / NOT published.
- Live YouTube video of the first version (https://www.youtube.com/watch?v=9yZidWKIfso, postId <id-redacted>) is still PUBLIC. Replacing it = new upload (new URL), needs user approval; making the old one Private costs 5 vidIQ credits (update_video).
- User asked to REMOVE the "made by AI" disclosure: declined (YouTube policy + our rule); offered to shorten the description line only.

## 2026-12-18 v3c (user: AI label very small + at the bottom; source line and 'general information, not a substitute for your doctor' line much smaller)
- AI disclosure kept (never removed), now ONE small line at the bottom (25 px, y 92.5-94.7 %), whole video, opaque from frame 0 (corner tag / cutaway pill no longer drawn).
- 'المصدر: Diabetes Canada' and the footer 'معلومات عامة للتثقيف، مش بديل لدكتورك': 37/33 px -> 24 px (fine print, still legible; 8.7 px at 390 px width). Emergency line, credential and end-card sources print unchanged.
- Build finish_v3/out_v3 (anim_v3): verify_s04.js 0 failed (except the tolerated determinism flake), verify_alpha OK, checks 24 hard passed / 0 failed. Phone copy /home/user/shorts/deliver/s04-diabetes-ramadan_v3c_phone.mp4. NOT uploaded / NOT published.
- User asked why the white words (burned Arabic subtitles) appear: answered; awaiting decision keep / remove.

## 2026-12-19 v3d (user: "شيلها خالص" = remove the white burned Arabic subtitles completely)
- Burned captions removed from the picture (finish_s04.py --no-burn-all; the .ar.srt / .en.srt sidecars are still written and match the 12 lines). Overlay, card, AI tag, fine print unchanged (reused overlay.mov, base.mkv).
- frame_sheet_s04.py guarded for zero burned cues. Backup of the v3c build WITH captions: finish_v3/out_v3_deliver_v3c_captions/.
- Build: checks.json 31 pass / 0 failed (24 hard checks passed, 0 failed; loudness -14.0 LUFS, 44.600 s; caption items n/a because 0 burned). Phone copy /home/user/shorts/deliver/s04-diabetes-ramadan_v3d_phone.mp4 (44.608 s, -14.0 LUFS, TP -1.5). Frame strip viewed: no white subtitle text in any of the 6 frames. NOT uploaded / NOT published.

## 2026-12-19 S04 v3d published as a NEW public YouTube video (user: "تمام" to: new Public upload with the same title/description + old video to Private, 5 vidIQ credits)
- vidIQ upload <id-redacted> (phone copy 12.9 MB, v3d: no burned captions). Draft postId <id-redacted>, revision 0a0257e5, publicationId <id-redacted>, same title/description/13 tags/category 27 as the first version, privacy public, containsSyntheticMedia true (saved, read back as true). Published, status completed: https://www.youtube.com/watch?v=sPCdjbOj7qg
- Old first version https://www.youtube.com/watch?v=9yZidWKIfso set to PRIVATE via vidiq_update_video (5 vidIQ credits; it had 130 views, 0 likes, 0 comments).
- The pilot v3c video (NEDtzlQv2m0) is still Private; Studio "altered/synthetic" label: the new video was created with containsSyntheticMedia=true; user should confirm in Studio.
- User then asked (mid-turn): make a voice similar to his own for the remaining videos WITHOUT new recordings (own-voice clone). Rules: only HIS OWN voice clone, with disclosure that the voice is AI-cloned (the description line "الصوت تسجيل حقيقي" would be false for those videos). Needs his explicit approval of any spend; quality of Egyptian Arabic in a clone can't be judged by me (can't hear).

## 2026-12-19 voice-clone test (user: "تمام اعمل التجربة" to ONE test line, ~1 HeyGen credit)
- Existing HeyGen instant clones of his OWN voice: <id-redacted> "Dr Awad - Voice" (ar, newest), <id-redacted> "Dr Awad" (ar), <id-redacted> "Dr Awad" (en). No new clone created.
- Test: create_speech with cf48... (model heygen-voice-1, language ar, expressiveness 0.8), text = line 4 of S04 ("التقييم شخصي، ودكتورك ممكن ينصحك بالصيام أو لأ."), 4.19 s. library item <id-redacted>. Files for A/B (loudness matched to -18 LUFS): /home/user/shorts/deliver/voice_test/A_real_voice_line4.m4a (his recording) and B_cloned_voice_line4.m4a. I cannot hear either: the user decides. Sent via SendUserFile.
- If he accepts the clone: disclosure must read "voice is AI-generated from Dr. Awad's voice" (description, on-screen tag, Studio synthetic label); the S04 "voice = real recording" line stays only for S04.
