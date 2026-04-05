#!/usr/bin/env python3
"""
SnapCaption Pipeline - Modular reversible video pipeline
WATCH → SELECT → DOWNLOAD → CLIP → CAPTION → RENDER → POST
"""

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path
from datetime import datetime


PROJECT_DIR = Path(__file__).resolve().parent
RUNS_DIR = PROJECT_DIR / "runs"
WATCH_DIR = PROJECT_DIR / "watch"


def ensure_runs_dir():
    RUNS_DIR.mkdir(exist_ok=True)


def generate_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def create_run_dir(run_id: str) -> Path:
    run_dir = RUNS_DIR / f"run_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def load_manifest(run_dir: Path) -> dict:
    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        return json.loads(manifest_path.read_text())
    return {
        "run_id": run_dir.name.replace("run_", ""),
        "created": datetime.now().isoformat(),
        "stages": {},
        "current_stage": 0,
    }


def save_manifest(run_dir: Path, manifest: dict):
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))


def update_stage(
    run_dir: Path, stage_name: str, output_file: str, metadata: dict = None
):
    manifest = load_manifest(run_dir)
    stage_num = len(manifest["stages"]) + 1
    manifest["stages"][stage_name] = {
        "stage_num": stage_num,
        "output": output_file,
        "timestamp": datetime.now().isoformat(),
        "metadata": metadata or {},
    }
    manifest["current_stage"] = stage_num
    save_manifest(run_dir, manifest)


class PipelineRunner:
    def __init__(self, run_id: str = None):
        ensure_runs_dir()
        self.run_id = run_id or generate_run_id()
        self.run_dir = create_run_dir(self.run_id)
        self.manifest = load_manifest(self.run_dir)
        print(f"Pipeline run: {self.run_id}")
        print(f"Run directory: {self.run_dir}")

    def go_to(self, stage: int):
        """Jump to a specific stage (1-7)"""
        if stage < 1 or stage > 7:
            print(f"Invalid stage {stage}. Use 1-7.")
            return
        print(f"Jumping to stage {stage}: {self.stage_name(stage)}")
        self.manifest["goto_stage"] = stage
        save_manifest(self.run_dir, self.manifest)

    def rerun(self, stage: int, **kwargs):
        """Re-run a specific stage"""
        print(f"Re-running stage {stage}: {self.stage_name(stage)}")
        self._run_stage(stage, **kwargs)

    def use(self, stage: int, file: Path):
        """Use a custom file for a stage instead of generating"""
        print(f"Using custom file for stage {stage}: {file}")
        self.manifest["overrides"] = self.manifest.get("overrides", {})
        self.manifest["overrides"][stage] = str(file)
        save_manifest(self.run_dir, self.manifest)

    def status(self):
        """Show current pipeline status"""
        print(f"\n=== Pipeline Status: {self.run_id} ===")
        print(f"Run dir: {self.run_dir}")
        print(f"Current stage: {self.manifest.get('current_stage', 0)}")
        print("\nCompleted stages:")
        for name, info in self.manifest.get("stages", {}).items():
            print(f"  [{info['stage_num']}] {name}: {info['output']}")
        print(f"\nOverrides: {self.manifest.get('overrides', {})}")

    @staticmethod
    def stage_name(stage_num: int) -> str:
        stages = [
            "",
            "WATCH",
            "SELECT",
            "DOWNLOAD",
            "CLIP",
            "CAPTION",
            "RENDER",
            "POST",
        ]
        return stages[stage_num] if stage_num < len(stages) else f"STAGE_{stage_num}"

    def _run_stage(self, stage: int, **kwargs):
        pass


def run_watch(run_dir: Path, log_cb=print) -> dict:
    """WATCH: Fetch trending topics from configured sources"""
    log_cb("\n=== STAGE 1: WATCH ===")
    log_cb("Fetching topics from RSS feeds + Google Trends...")

    watch_output = run_dir / "stage_1_watch.json"
    sys.path.insert(0, str(WATCH_DIR))

    try:
        from watch.source_fetchers.rss_fetcher import fetch_all
        from watch.source_fetchers.google_trends import fetch_trending

        topics = []

        rss_topics = fetch_all()
        topics.extend(rss_topics)

        trend_topics = fetch_trending()
        topics.extend(trend_topics)

        result = {
            "source": "crimson-webapp WATCH module",
            "topic_count": len(topics),
            "topics": topics[:50],
            "timestamp": datetime.now().isoformat(),
        }

        watch_output.write_text(json.dumps(result, indent=2))
        log_cb(f"WATCH complete: {len(topics)} topics fetched")
        log_cb(f"Output: {watch_output}")

        return result
    except Exception as e:
        log_cb(f"WATCH failed: {e}")
        raise


def run_select(run_dir: Path, log_cb=print) -> dict:
    """SELECT: Score and pick best topics"""
    log_cb("\n=== STAGE 2: SELECT ===")
    log_cb("Scoring topics using ContentScorer...")

    watch_output = run_dir / "stage_1_watch.json"
    select_output = run_dir / "stage_2_select.json"

    if not watch_output.exists():
        raise FileNotFoundError("Stage 1 (WATCH) output not found. Run watch first.")

    watch_data = json.loads(watch_output.read_text())

    sys.path.insert(0, str(WATCH_DIR))
    try:
        from watch.scoring.content_scorer import ContentScorer

        scorer = ContentScorer()
        scored = []
        for topic in watch_data.get("topics", []):
            result = scorer.score(topic)
            scored.append(result)

        scored.sort(key=lambda x: x["score"], reverse=True)
        top_topics = scored[:5]

        result = {
            "source": "crimson-webapp SELECT module",
            "total_scored": len(scored),
            "selected_topics": top_topics,
            "timestamp": datetime.now().isoformat(),
        }

        select_output.write_text(json.dumps(result, indent=2))
        log_cb(f"SELECT complete: {len(scored)} topics scored, top 5 selected")
        log_cb(f"Output: {select_output}")

        return result
    except Exception as e:
        log_cb(f"SELECT failed: {e}")
        raise


def run_download(
    run_dir: Path, input_source: str = "manual", input_video: str = None, log_cb=print
) -> dict:
    """DOWNLOAD: Collect clips for selected topics"""
    log_cb("\n=== STAGE 3: DOWNLOAD ===")
    log_cb(f"Input source: {input_source}")

    download_dir = run_dir / "stage_3_download"
    download_dir.mkdir(exist_ok=True)

    if input_source == "raw_video" and input_video:
        log_cb(f"Using raw video: {input_video}")
        result = {
            "source": "raw_video",
            "input_video": input_video,
            "clips_dir": str(download_dir),
            "clip_count": 1,
            "timestamp": datetime.now().isoformat(),
        }
    elif input_source == "manual":
        log_cb("Waiting for manual clip upload...")
        log_cb(f"Drop clips into: {download_dir}")
        log_cb("Or set --input-video to use a single video file")
        result = {
            "source": "manual",
            "clips_dir": str(download_dir),
            "clip_count": len(list(download_dir.glob("*.mp4")))
            if download_dir.exists()
            else 0,
            "timestamp": datetime.now().isoformat(),
        }
    else:
        result = {
            "source": input_source,
            "clips_dir": str(download_dir),
            "clip_count": 0,
            "timestamp": datetime.now().isoformat(),
        }

    (run_dir / "stage_3_download.json").write_text(json.dumps(result, indent=2))
    log_cb(f"DOWNLOAD complete: {result.get('clip_count', 0)} clips")
    log_cb(f"Output: {run_dir / 'stage_3_download.json'}")

    return result


def run_clip(run_dir: Path, log_cb=print, input_video: str = None) -> dict:
    """CLIP: Assemble clips into structured video"""
    log_cb("\n=== STAGE 4: CLIP ===")
    log_cb("Assembling video from clips...")

    download_dir = run_dir / "stage_3_download"
    clip_output = run_dir / "stage_4_clip.mp4"

    # Check for input_video passed directly (upload/hybrid mode)
    if input_video and Path(input_video).exists():
        log_cb(f"Using provided input video: {input_video}")
        shutil.copy(input_video, clip_output)
        result = {
            "source": "input_video",
            "output": str(clip_output),
            "clip_count": 1,
            "timestamp": datetime.now().isoformat(),
        }
        (run_dir / "stage_4_clip.json").write_text(json.dumps(result, indent=2))
        log_cb(f"CLIP complete: copied input video")
        return result

    # Check for raw_video from DOWNLOAD stage
    clips = list(download_dir.glob("*.mp4")) if download_dir.exists() else []

    if not clips:
        stage_3_json = run_dir / "stage_3_download.json"
        if stage_3_json.exists():
            dl_data = json.loads(stage_3_json.read_text())
            if dl_data.get("source") == "raw_video":
                input_from_download = dl_data.get("input_video")
                if input_from_download and Path(input_from_download).exists():
                    log_cb(f"Using raw video from DOWNLOAD: {input_from_download}")
                    shutil.copy(input_from_download, clip_output)
                    result = {
                        "source": "raw_video",
                        "output": str(clip_output),
                        "clip_count": 1,
                        "timestamp": datetime.now().isoformat(),
                    }
                    (run_dir / "stage_4_clip.json").write_text(
                        json.dumps(result, indent=2)
                    )
                    log_cb(f"CLIP complete: copied from download")
                    return result

        log_cb("No clips found. Creating placeholder.")
        clip_output.write_text("# Placeholder - no clips assembled")
        result = {
            "source": "none",
            "output": str(clip_output),
            "clip_count": 0,
            "timestamp": datetime.now().isoformat(),
        }
        (run_dir / "stage_4_clip.json").write_text(json.dumps(result, indent=2))
        return result


def run_caption(run_dir: Path, mode: str = "5s", log_cb=print) -> dict:
    """CAPTION: Run SnapCaption on video"""
    log_cb("\n=== STAGE 5: CAPTION ===")
    log_cb(f"Running SnapCaption in {mode} mode...")

    clip_file = run_dir / "stage_4_clip.mp4"
    if not clip_file.exists() or clip_file.stat().st_size < 100:
        raise FileNotFoundError(
            "Stage 4 (CLIP) output not found or empty. Run clip first."
        )

    caption_output = run_dir / f"stage_5_caption_{mode}.srt"

    result = {
        "mode": mode,
        "input": str(clip_file),
        "output": str(caption_output),
        "timestamp": datetime.now().isoformat(),
    }

    (run_dir / "stage_5_caption.json").write_text(json.dumps(result, indent=2))
    log_cb(f"CAPTION: Output placeholder at {caption_output}")
    log_cb("(Full SnapCaption integration coming soon)")

    return result


def run_render(run_dir: Path, mode: str = "5s", log_cb=print) -> dict:
    """RENDER: Final video with captions burned in"""
    log_cb("\n=== STAGE 6: RENDER ===")
    log_cb("Rendering final video...")

    caption_srt = run_dir / f"stage_5_caption_{mode}.srt"
    clip_file = run_dir / "stage_4_clip.mp4"
    render_output = run_dir / f"stage_6_render_v1.mp4"

    version = 1
    while render_output.exists():
        version += 1
        render_output = run_dir / f"stage_6_render_v{version}.mp4"

    render_output.write_text("# Render placeholder")

    result = {
        "mode": mode,
        "input": str(clip_file),
        "caption": str(caption_srt),
        "output": str(render_output),
        "version": version,
        "timestamp": datetime.now().isoformat(),
    }

    (run_dir / "stage_6_render.json").write_text(json.dumps(result, indent=2))
    log_cb(f"RENDER complete: {render_output}")

    return result


def run_post(run_dir: Path, log_cb=print) -> dict:
    """POST: Export for posting"""
    log_cb("\n=== STAGE 7: POST ===")
    log_cb("Preparing for posting...")

    render_file = run_dir / f"stage_6_render_v1.mp4"
    post_output = run_dir / "stage_7_post_ready.mp4"

    if render_file.exists() and render_file.stat().st_size > 100:
        shutil.copy(render_file, post_output)
    else:
        post_output.write_text("# No render to export")

    result = {
        "source": "stage 6 render",
        "output": str(post_output),
        "timestamp": datetime.now().isoformat(),
    }

    (run_dir / "stage_7_post.json").write_text(json.dumps(result, indent=2))
    log_cb(f"POST complete: {post_output}")

    return result


def run_full_pipeline(
    start_stage: int = 1,
    end_stage: int = 7,
    mode: str = "5s",
    input_video: str = None,
    pipeline_mode: str = "scrape",
):
    """Run the full pipeline from start_stage to end_stage"""
    runner = PipelineRunner()
    run_dir = runner.run_dir

    def log(msg):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

    # Determine which stages to run based on pipeline_mode
    if pipeline_mode == "upload":
        # Upload mode: skip early stages (1-3), start at CLIP (4)
        start_stage = 4
        log("Pipeline mode: UPLOAD (skip WATCH/SELECT/DOWNLOAD)")
    elif pipeline_mode == "hybrid":
        # Hybrid: run all but use input_video if provided
        log("Pipeline mode: HYBRID (full pipeline with optional override)")
    else:
        log("Pipeline mode: SCRAPE (full automation)")

    input_source = "raw_video" if input_video else "manual"

    stages = [
        (1, "WATCH", lambda: run_watch(run_dir, log)),
        (2, "SELECT", lambda: run_select(run_dir, log)),
        (3, "DOWNLOAD", lambda: run_download(run_dir, input_source, input_video, log)),
        (4, "CLIP", lambda: run_clip(run_dir, log, input_video)),
        (5, "CAPTION", lambda: run_caption(run_dir, mode, log)),
        (6, "RENDER", lambda: run_render(run_dir, mode, log)),
        (7, "POST", lambda: run_post(run_dir, log)),
    ]

    for stage_num, stage_name, stage_func in stages:
        if stage_num < start_stage:
            continue
        if stage_num > end_stage:
            break

        try:
            stage_func()
        except Exception as e:
            log(f"STAGE {stage_num} ({stage_name}) FAILED: {e}")
            break

    print(f"\nPipeline run complete. Results in: {run_dir}")


def main():
    parser = argparse.ArgumentParser(description="SnapCaption Pipeline")
    parser.add_argument(
        "--start",
        type=int,
        default=1,
        choices=[1, 2, 3, 4, 5, 6, 7],
        help="Start stage (1=WATCH, 7=POST)",
    )
    parser.add_argument(
        "--end", type=int, default=7, choices=[1, 2, 3, 4, 5, 6, 7], help="End stage"
    )
    parser.add_argument(
        "--mode", default="5s", choices=["5s", "10s", "full"], help="Caption mode"
    )
    parser.add_argument(
        "--pipeline-mode",
        default="scrape",
        choices=["scrape", "upload", "hybrid"],
        help="Pipeline mode: scrape (full), upload (skip early), hybrid (full + override)",
    )
    parser.add_argument(
        "--input-video", default=None, help="Path to input video file for CLIP stage"
    )
    parser.add_argument("--run-id", default=None, help="Specific run ID to continue")
    parser.add_argument("--status", action="store_true", help="Show pipeline status")
    parser.add_argument("--go-to", type=int, dest="goto", help="Jump to stage")
    parser.add_argument("--rerun", type=int, help="Re-run specific stage")
    parser.add_argument(
        "--use", type=str, help="Use custom file (format: stage:filepath)"
    )

    args = parser.parse_args()

    if args.status:
        if args.run_id:
            runner = PipelineRunner(args.run_id)
            runner.status()
        else:
            print("Listing all runs:")
            for rd in sorted(RUNS_DIR.glob("run_*")):
                print(f"  {rd.name}")
        return

    if args.goto:
        runner = PipelineRunner(args.run_id)
        runner.go_to(args.goto)
        return

    if args.rerun:
        runner = PipelineRunner(args.run_id)
        runner.rerun(args.rerun, mode=args.mode)
        return

    if args.use:
        stage, filepath = args.use.split(":")
        runner = PipelineRunner(args.run_id)
        runner.use(int(stage), Path(filepath))
        return

    run_full_pipeline(
        args.start, args.end, args.mode, args.input_video, args.pipeline_mode
    )


if __name__ == "__main__":
    main()
