# AnnChor Ballet Skill for Claude Code

A standalone Claude Code skill for analyzing ballet movements in local videos or YouTube links using MediaPipe Pose Landmarker Heavy and UJAnnChor reference descriptors (`12 Hz`, 11 ballet movement classes).

## ChatGPT 설치

[ChatGPT용 발레 스킬 ZIP 다운로드](https://github.com/Sonny20230603/annchor-ballet-skill/raw/refs/heads/main/annchor-ballet-chatgpt.zip)

ZIP을 그대로 ChatGPT의 **플러그인 → 스킬 → 추가 → 컴퓨터에서 업로드**에서 선택하세요. 스킬 업로드를 지원하는 계정과 작업공간이 필요합니다. 설치 후 발레 영상을 첨부하고 “동작 후보와 33개 랜드마크를 CSV로 내보내 줘”라고 요청하세요. 이 버전은 한 명을 대상으로 하며, 영상 처리를 위해 실행 환경에 MediaPipe와 OpenCV가 필요합니다.

## Installation (Claude Code)

Clone directly into your global Claude Code skills directory:

```bash
git clone https://github.com/Sonny20230603/annchor-ballet-skill.git ~/.claude/skills/annchor-ballet
cd ~/.claude/skills/annchor-ballet
pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
git clone https://github.com/Sonny20230603/annchor-ballet-skill.git "$env:USERPROFILE\.claude\skills\annchor-ballet"
cd "$env:USERPROFILE\.claude\skills\annchor-ballet"
python -m pip install -r requirements.txt
```

For YouTube links, make sure `ffmpeg` and `node` (22+) are available on `PATH`.

## CLI Usage

```bash
python scripts/analyze_ballet.py path/to/video.mp4 --confidence 0.5 --format summary
python scripts/analyze_ballet.py "https://youtu.be/VIDEO_ID" --format csv --out movements.csv
python scripts/analyze_ballet.py path/to/video.mp4 --format json --out timeline.json
python scripts/analyze_ballet.py --classes
```

CSV exports contain one row per analyzed sample, with segment times, movement candidate, sample time, and normalized x/y coordinates and visibility for all 33 pose landmarks. Undetected poses leave the landmark columns blank.

## Supported Classes

`Extension derrière`, `Courus`, `Échappés`, `Cabriole devant`, `Grand jeté`, `Pirouette`, `Sissonne fermée`, `Extension seconde`, `Tour en l’air`, `Cabriole derrière`, `Waltz step / Balancé`.

## Attribution & License

- `scripts/reference.npz` contains derived pose descriptors from the 11 reference clips in [UJAnnChor](https://github.com/dvanderhaar/UJAnnChor), distributed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The same non-commercial, share-alike terms apply to this skill package.
- Pose estimation uses Google [MediaPipe Pose Landmarker Heavy](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker).
