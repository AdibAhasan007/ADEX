"""ADIX Media Specialist

Provides toolchain preflight, metadata probing, and bounded media transformations
(trimming, audio extraction, format transcoding) via local FFmpeg toolchains.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


class MediaSpecialist:
    """Specialist engine for local audio and video processing."""

    @classmethod
    def preflight(cls) -> dict[str, Any]:
        """Verify presence of ffmpeg and ffprobe on system PATH."""
        ffmpeg_bin = shutil.which("ffmpeg")
        ffprobe_bin = shutil.which("ffprobe")

        ffmpeg_version: str | None = None
        if ffmpeg_bin:
            try:
                res = subprocess.run(
                    [ffmpeg_bin, "-version"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                if res.returncode == 0 and res.stdout:
                    first_line = res.stdout.splitlines()[0]
                    ffmpeg_version = first_line.strip()
            except Exception:
                ffmpeg_version = "Unknown"

        ready = bool(ffmpeg_bin and ffprobe_bin)

        missing = []
        if not ffmpeg_bin:
            missing.append("ffmpeg")
        if not ffprobe_bin:
            missing.append("ffprobe")

        return {
            "ready": ready,
            "ffmpeg": bool(ffmpeg_bin),
            "ffprobe": bool(ffprobe_bin),
            "version": ffmpeg_version,
            "missing": missing,
            "instructions": (
                "FFmpeg is available on PATH."
                if ready
                else "Install FFmpeg on Windows via: `winget install Gyan.FFmpeg` or download from https://ffmpeg.org/download.html and add to PATH."
            ),
        }

    @classmethod
    def probe(cls, file_path: str | Path) -> dict[str, Any]:
        """Extract media streams and format metadata using ffprobe."""
        path = Path(file_path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Media file not found: {path}")

        status = cls.preflight()
        if not status["ffprobe"]:
            # Truthful fallback: report raw file stats when ffprobe is absent
            return {
                "file_name": path.name,
                "size_bytes": path.stat().st_size,
                "format_name": path.suffix.lstrip(".").lower(),
                "duration": None,
                "video": None,
                "audio": None,
                "probed_by": "filesystem_stat",
                "notice": "Install FFmpeg/ffprobe to view codec, resolution, and stream metadata.",
            }

        cmd = [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"ffprobe failed: {res.stderr.strip()}")
            data = json.loads(res.stdout)
        except Exception as err:
            raise RuntimeError(f"Could not probe media: {err}") from err

        fmt = data.get("format", {})
        streams = data.get("streams", [])

        video_info = None
        audio_info = None

        for stream in streams:
            codec_type = stream.get("codec_type")
            if codec_type == "video" and not video_info:
                video_info = {
                    "codec": stream.get("codec_name"),
                    "width": stream.get("width"),
                    "height": stream.get("height"),
                    "fps": stream.get("avg_frame_rate"),
                }
            elif codec_type == "audio" and not audio_info:
                audio_info = {
                    "codec": stream.get("codec_name"),
                    "sample_rate": stream.get("sample_rate"),
                    "channels": stream.get("channels"),
                }

        duration_sec = None
        try:
            if fmt.get("duration"):
                duration_sec = float(fmt["duration"])
        except ValueError:
            pass

        return {
            "file_name": path.name,
            "size_bytes": path.stat().st_size,
            "format_name": fmt.get("format_name", path.suffix.lstrip(".")),
            "duration": duration_sec,
            "bit_rate": fmt.get("bit_rate"),
            "video": video_info,
            "audio": audio_info,
            "probed_by": "ffprobe",
        }

    @classmethod
    def transform(
        cls,
        input_path: str | Path,
        output_path: str | Path,
        operation: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a media transformation using ffmpeg."""
        in_p = Path(input_path).resolve()
        out_p = Path(output_path).resolve()

        if not in_p.is_file():
            raise FileNotFoundError(f"Input file not found: {in_p}")

        status = cls.preflight()
        if not status["ffmpeg"]:
            raise RuntimeError(
                "FFmpeg is not installed or not on system PATH. Install with `winget install Gyan.FFmpeg`."
            )

        params = params or {}
        out_p.parent.mkdir(parents=True, exist_ok=True)

        cmd: list[str] = ["ffmpeg", "-y"]

        if operation == "trim":
            start_sec = str(params.get("start_sec", 0))
            end_sec = params.get("end_sec")
            cmd.extend(["-ss", start_sec])
            if end_sec is not None:
                cmd.extend(["-to", str(end_sec)])
            cmd.extend(["-i", str(in_p), "-c", "copy", str(out_p)])

        elif operation == "extract_audio":
            audio_format = params.get("format", "wav").lower()
            codec = "pcm_s16le" if audio_format == "wav" else "libmp3lame"
            cmd.extend(["-i", str(in_p), "-vn", "-c:a", codec, str(out_p)])

        elif operation == "convert":
            cmd.extend(["-i", str(in_p), str(out_p)])

        elif operation == "resize":
            width = int(params.get("width", 1280))
            height = int(params.get("height", 720))
            cmd.extend([
                "-i",
                str(in_p),
                "-vf",
                f"scale={width}:{height}",
                "-c:a",
                "copy",
                str(out_p),
            ])

        elif operation == "burn_subtitles":
            subtitles_path = params.get("subtitles_path")
            if not subtitles_path:
                raise ValueError("Operation 'burn_subtitles' requires 'subtitles_path' in params.")
            sub_p = Path(subtitles_path).resolve()
            if not sub_p.is_file():
                raise FileNotFoundError(f"Subtitle file not found: {sub_p}")
            escaped_sub = str(sub_p).replace("\\", "/").replace(":", "\\:")
            cmd.extend(["-i", str(in_p), "-vf", f"subtitles='{escaped_sub}'", "-c:a", "copy", str(out_p)])

        elif operation in ("join", "concat"):
            join_files = params.get("files", [])
            all_files = [in_p] + [Path(f).resolve() for f in join_files]
            for f in all_files:
                if not f.is_file():
                    raise FileNotFoundError(f"File to join not found: {f}")
            concat_list = out_p.parent / f"{out_p.stem}_concat_list.txt"
            try:
                with open(concat_list, "w", encoding="utf-8") as cl:
                    for f in all_files:
                        cl.write(f"file '{f.as_posix()}'\n")
                cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(out_p)]
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
                if res.returncode != 0:
                    raise RuntimeError(f"FFmpeg error: {res.stderr.strip()}")
            finally:
                if concat_list.exists():
                    concat_list.unlink(missing_ok=True)
            if not out_p.is_file():
                raise RuntimeError(f"FFmpeg completed but output was not created at: {out_p}")
            return {
                "success": True,
                "operation": operation,
                "output_path": str(out_p),
                "size_bytes": out_p.stat().st_size,
            }

        elif operation == "adjust_volume":
            volume_db = params.get("volume_db")
            volume_ratio = params.get("volume_ratio")
            if volume_db is not None:
                vol_filter = f"volume={volume_db}dB"
            elif volume_ratio is not None:
                vol_filter = f"volume={volume_ratio}"
            else:
                vol_filter = "volume=1.0"
            cmd.extend(["-i", str(in_p), "-af", vol_filter, "-c:v", "copy", str(out_p)])

        elif operation == "change_speed":
            speed = float(params.get("speed", 1.0))
            if speed <= 0:
                raise ValueError("Speed factor must be positive.")
            pts = 1.0 / speed
            cmd.extend([
                "-i",
                str(in_p),
                "-filter_complex",
                f"[0:v]setpts={pts}*PTS[v];[0:a]atempo={speed}[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
                str(out_p),
            ])

        else:
            raise ValueError(f"Unsupported media operation: '{operation}'")

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"FFmpeg error: {res.stderr.strip()}")
        except subprocess.TimeoutExpired as err:
            raise RuntimeError("FFmpeg transform operation timed out after 60 seconds.") from err

        if not out_p.is_file():
            raise RuntimeError(f"FFmpeg completed but output was not created at: {out_p}")

        return {
            "success": True,
            "operation": operation,
            "output_path": str(out_p),
            "size_bytes": out_p.stat().st_size,
        }
