# SnapCaption Pipeline

Modular reversible video pipeline with human checkpoints.

```
WATCH → SELECT → DOWNLOAD → CLIP → CAPTION → RENDER → POST
```

## Quick Start

```bash
cd /Users/allanodora/Projects/SnapCaption-Pipeline

# Run full pipeline (5s test mode)
python3 pipeline.py --mode 5s

# Use your own video (skip WATCH/SELECT/DOWNLOAD)
python3 pipeline.py --start 3 --end 7 --input-video /path/to/video.mp4 --mode 5s

# Run specific stage range
python3 pipeline.py --start 1 --end 3

# Check status
python3 pipeline.py --status

# Jump to stage
python3 pipeline.py --go-to 4

# Re-run stage
python3 pipeline.py --rerun 5 --mode 10s

# Use custom file override
python3 pipeline.py --use 3:/path/to/my_clips.mp4
```

## Pipeline Stages

| Stage | Name | Description | Status |
|-------|------|-------------|--------|
| 1 | WATCH | Fetch topics from RSS + Google Trends | ✅ Working |
| 2 | SELECT | Score topics with ContentScorer, pick top 5 | ✅ Working |
| 3 | DOWNLOAD | Accept raw video or manual clips | ✅ Working |
| 4 | CLIP | Copy/assemble video clips | ✅ Working |
| 5 | CAPTION | Run SnapCaption on video | 🔄 Placeholder |
| 6 | RENDER | Final output with burned-in captions | 🔄 Placeholder |
| 7 | POST | Export for posting | 🔄 Placeholder |

## Control Commands

- `go_to(stage)` - Jump to specific stage
- `rerun(stage)` - Re-run a stage
- `use(stage, file)` - Use custom file instead of generating
- `status` - Show pipeline status

## Version Control

Each run creates a timestamped folder:
```
runs/run_20260405_161827/
├── manifest.json
├── stage_1_watch.json
├── stage_2_select.json
├── stage_3_download.json
├── stage_3_download/          # Manual clips go here
├── stage_4_clip.mp4           # 58MB video file
├── stage_5_caption_5s.srt     # Caption output (placeholder)
├── stage_6_render_v1.mp4      # Final output (placeholder)
└── stage_7_post_ready.mp4     # Ready to post (placeholder)
```

## What's Working

1. **WATCH**: Fetches 260+ topics from 16 RSS sources
2. **SELECT**: Scores topics, picks top 5 by engagement potential
3. **DOWNLOAD/CLIP**: Accepts `--input-video` for raw talking head

## Next Steps (Not Implemented)

- Integrate actual SnapCaption for CAPTION stage
- Auto-scrape clips from social media for DOWNLOAD stage
- Add transitions/intro for CLIP stage
- Full RENDER with burned-in captions
- POST export automation

## Requirements

- Python 3.9+
- ffmpeg (for video processing)
- requests (for RSS fetching)
- pytrends (optional, for Google Trends)