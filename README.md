# chatgpt-space-page

Working files for an Arabic-first health Shorts project for the YouTube channel "Doctor Awad":
scripts, claim sheets, caption packs and the local build and check tooling.

The presenter and voice in the videos are AI-generated (a digital likeness of Dr. Ahmed Awad) and every
video, description and caption says so.

## What is here

| Folder / file | What it is |
|---|---|
| `shorts-batch-1.json`, `shorts-batch-1.md` | The 14 scripted Shorts: beats, on-screen text, verified claims with sources, captions |
| `recording/` | Final spoken lines per video (`lines_SXX.json`) |
| `batch1/` | Earlier script drafts |
| `publish/` | Caption pack builder and the page of upload-ready captions (nothing is published from here) |
| `accounts/` | Builder for the private account-opening kit |
| `gen/` | Build pipeline: slice avatar clips, retime, overlays, loudness finish, 24 hard checks |
| `pipeline/`, `s04/` | Overlay animation, finish scripts and decisions for the first published Short |
| `clone/` | Per-video audio preparation, Egyptian-Arabic pronunciation notes and scripts for the cloned voice |
| `tools/avwatch/` | `avwatch`, a measuring tool that listens to and watches videos, and `dialect_check.py` (Egyptian-vs-MSA classifier) |

## What is deliberately not here

Videos, audio, voice recordings, face images, model weights, virtual environments, build output and caches
(about 32 GB locally), and anything holding account identifiers, signed download links or keys. Scripts
refer to absolute paths under `/home/user/shorts`, where the media stays.

## Rules the content follows

- Every recommendation names the body that issued it, never a country. A Canadian body is paired with an
  American and a European one on the same point, and each is checked against its own page or paper.
- No individual medical advice, testimonials, guarantees or product promotion.
- Realistic AI content is labelled in the video, the description and the platform's AI label.
- Nothing is published without the owner seeing it and approving.
