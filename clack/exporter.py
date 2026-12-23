"""Offscreen PNG/JPG and animated MP4/WebM exporter powered by WebKitGTK 6.0."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
from typing import Callable

from .config import ClackConfig

RENDERER_HTML = Path(__file__).resolve().parent / "renderer" / "index.html"

RESOLUTIONS: dict[str, tuple[int, int]] = {
    "1920x1080": (1920, 1080),
    "2560x1440": (2560, 1440),
    "3840x2160": (3840, 2160),
}

VIDEO_FPS_OPTIONS: tuple[int, ...] = (15, 24, 30, 60)
VIDEO_FORMATS: tuple[str, ...] = ("mp4", "webm")

MP4_ENCODER_PRIORITY: tuple[str, ...] = (
    "libx264",
    "libx264rgb",
    "libopenh264",
    "openh264",
    "h264_nvenc",
    "h264_amf",
    "h264_vaapi",
    "mpeg4",
)

WEBM_ENCODER_PRIORITY: tuple[str, ...] = (
    "libvpx-vp9",
    "libvpx",
)

_ENCODER_LINE_RE = re.compile(r"^\s*V[.\w]{5}\s+(\S+)")


def parse_resolution(value: str) -> tuple[int, int]:
    """Parse a 'WxH' resolution string into integer width and height."""
    if value in RESOLUTIONS:
        return RESOLUTIONS[value]
    try:
        w_str, h_str = value.lower().split("x", 1)
        return max(320, int(w_str)), max(240, int(h_str))
    except (ValueError, AttributeError):
        return RESOLUTIONS["1920x1080"]


def check_ffmpeg() -> tuple[bool, str]:
    """Return (available, path_or_install_hint) for ffmpeg."""
    path = shutil.which("ffmpeg")
    if path:
        return True, path
    return (
        False,
        "ffmpeg is required for MP4/WebM export. Install on Fedora: sudo dnf install ffmpeg",
    )


def list_video_encoders(ffmpeg_bin: str | None = None) -> set[str]:
    """Query `ffmpeg -hide_banner -encoders` and return available video encoder names."""
    binary = ffmpeg_bin or shutil.which("ffmpeg")
    if not binary:
        return set()
    try:
        proc = subprocess.run(
            [binary, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return set()

    encoders: set[str] = set()
    for line in (proc.stdout or "").splitlines():
        match = _ENCODER_LINE_RE.match(line)
        if match:
            encoders.add(match.group(1))
    return encoders


def select_video_encoder(
    container_fmt: str,
    ffmpeg_bin: str | None = None,
    available: set[str] | None = None,
) -> tuple[str | None, str, str | None]:
    """Select the best available encoder for container_fmt ('mp4' or 'webm').

    Returns (encoder_name, resolved_container_fmt, error_message_if_none).
    Falls back across containers if the requested container has no supported encoder.
    """
    encoders = available if available is not None else list_video_encoders(ffmpeg_bin)
    req = (container_fmt or "mp4").lower().lstrip(".")
    if req not in VIDEO_FORMATS:
        req = "mp4"

    order = (
        [(req, MP4_ENCODER_PRIORITY if req == "mp4" else WEBM_ENCODER_PRIORITY)]
        + [
            (alt, WEBM_ENCODER_PRIORITY if alt == "webm" else MP4_ENCODER_PRIORITY)
            for alt in VIDEO_FORMATS
            if alt != req
        ]
    )

    for fmt, candidates in order:
        for enc in candidates:
            if enc in encoders:
                # Avoid h264_vaapi if no render device exists
                if enc == "h264_vaapi" and not Path("/dev/dri/renderD128").exists():
                    continue
                return enc, fmt, None

    return (
        None,
        req,
        "No compatible H.264/MP4 or VP8/VP9 WebM encoder found. Check `ffmpeg -encoders`.",
    )


def _build_ffmpeg_args(
    ffmpeg_bin: str,
    encoder: str,
    output_path: Path,
    fps: int,
    width: int,
    height: int,
) -> list[str]:
    """Build fast, reliable ffmpeg stdin pipe encoding command."""
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-framerate",
        str(fps),
        "-i",
        "-",
    ]

    is_4k = max(width, height) >= 3200
    target_bitrate = "16M" if is_4k else "8M"

    if encoder in ("libx264", "libx264rgb"):
        cmd += [
            "-c:v",
            encoder,
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p" if encoder == "libx264" else "rgb24",
            "-movflags",
            "+faststart",
        ]
    elif encoder in ("libopenh264", "openh264"):
        cmd += [
            "-c:v",
            encoder,
            "-pix_fmt",
            "yuv420p",
            "-b:v",
            target_bitrate,
            "-movflags",
            "+faststart",
        ]
    elif encoder == "h264_vaapi":
        cmd += [
            "-vaapi_device",
            "/dev/dri/renderD128",
            "-vf",
            "format=nv12,hwupload",
            "-c:v",
            "h264_vaapi",
            "-movflags",
            "+faststart",
        ]
    elif encoder in ("h264_nvenc", "h264_amf"):
        cmd += [
            "-c:v",
            encoder,
            "-pix_fmt",
            "yuv420p",
            "-b:v",
            target_bitrate,
            "-movflags",
            "+faststart",
        ]
    elif encoder == "mpeg4":
        cmd += [
            "-c:v",
            "mpeg4",
            "-pix_fmt",
            "yuv420p",
            "-q:v",
            "3",
            "-movflags",
            "+faststart",
        ]
    elif encoder == "libvpx-vp9":
        cmd += [
            "-c:v",
            "libvpx-vp9",
            "-pix_fmt",
            "yuv420p",
            "-deadline",
            "good",
            "-cpu-used",
            "4",
            "-row-mt",
            "1",
            "-crf",
            "30",
            "-b:v",
            "0",
        ]
    elif encoder == "libvpx":
        cmd += [
            "-c:v",
            "libvpx",
            "-pix_fmt",
            "yuv420p",
            "-deadline",
            "good",
            "-cpu-used",
            "4",
            "-b:v",
            target_bitrate,
        ]
    else:
        cmd += ["-c:v", encoder, "-pix_fmt", "yuv420p"]

    cmd.append(str(output_path))
    return cmd


def _save_texture(texture, output_path: Path, fmt: str) -> None:
    """Save a Gdk.Texture to PNG or JPEG."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    normalized = fmt.lower().lstrip(".")
    if normalized == "png":
        ok = texture.save_to_png(str(output_path))
        if not ok:
            raise RuntimeError(f"Failed to write PNG to {output_path}")
        return

    try:
        import gi

        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        png_bytes = texture.save_to_png_bytes()
        loader = GdkPixbuf.PixbufLoader.new_with_type("png")
        loader.write(png_bytes.get_data())
        loader.close()
        pixbuf = loader.get_pixbuf()
        if pixbuf is not None:
            pixbuf.savev(str(output_path), "jpeg", ["quality"], ["95"])
            return
    except Exception:
        pass

    try:
        from io import BytesIO
        from PIL import Image

        png_bytes = texture.save_to_png_bytes().get_data()
        with Image.open(BytesIO(png_bytes)) as img:
            img.convert("RGB").save(str(output_path), format="JPEG", quality=95)
        return
    except Exception as exc:
        raise RuntimeError(
            "JPEG export requires GdkPixbuf or Pillow; export as PNG instead."
        ) from exc


def _create_export_window(width: int, height: int, title: str):
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("WebKit", "6.0")
    from gi.repository import Gdk, Gtk, WebKit

    win = Gtk.Window()
    win.set_default_size(width, height)
    win.set_size_request(width, height)
    win.set_resizable(False)
    win.set_decorated(False)
    win.set_opacity(0.0)
    win.set_can_focus(False)
    win.set_title(title)

    webview = WebKit.WebView()
    webview.set_size_request(width, height)
    settings = webview.get_settings()
    settings.set_enable_javascript(True)
    settings.set_enable_webgl(True)
    settings.set_allow_file_access_from_file_urls(True)
    settings.set_allow_universal_access_from_file_urls(False)
    bg = Gdk.RGBA()
    bg.parse("#0b0c0e")
    webview.set_background_color(bg)
    win.set_child(webview)
    return win, webview


def export_board_image(
    config: ClackConfig,
    output_path: Path,
    resolution: str | None = None,
    fmt: str | None = None,
    fill_frame: bool | None = None,
    margin_pct: int | None = None,
    on_done: Callable[[bool, str], None] | None = None,
) -> None:
    """Render the board offscreen at the requested resolution and save PNG/JPG."""
    import gi

    gi.require_version("WebKit", "6.0")
    from gi.repository import GLib, WebKit

    width, height = parse_resolution(resolution or config.export_resolution)
    target_fmt = (fmt or output_path.suffix.lstrip(".") or config.export_format).lower()
    if target_fmt not in ("png", "jpg", "jpeg"):
        target_fmt = "png"

    win, webview = _create_export_window(width, height, "Clack Offscreen Export")
    finished = {"done": False}

    def finish(ok: bool, message: str) -> None:
        if finished["done"]:
            return
        finished["done"] = True
        try:
            win.close()
            win.destroy()
        except Exception:
            pass
        if on_done is not None:
            on_done(ok, message)

    def on_snapshot_ready(view, result) -> None:
        try:
            texture = view.get_snapshot_finish(result)
            _save_texture(texture, output_path, target_fmt)
            finish(True, f"Exported {width}x{height} image to {output_path.name}")
        except Exception as exc:
            finish(False, f"Export failed: {exc}")

    def take_snapshot() -> bool:
        try:
            webview.get_snapshot(
                WebKit.SnapshotRegion.VISIBLE,
                WebKit.SnapshotOptions.NONE,
                None,
                on_snapshot_ready,
            )
        except Exception as exc:
            finish(False, f"Snapshot failed: {exc}")
        return GLib.SOURCE_REMOVE

    def on_load_changed(_view, load_event) -> None:
        if load_event != WebKit.LoadEvent.FINISHED:
            return
        cfg_json = json.dumps(
            config.to_renderer_config(
                for_export=True,
                fill_frame=fill_frame,
                margin_pct=margin_pct,
            )
        )
        content_json = json.dumps(config.content)
        script = (
            f"window.ClackEngine.setClockEnabled(false);"
            f"window.ClackEngine.setConfig({cfg_json});"
            f"window.ClackEngine.setContent({content_json}, {{animate: false}});"
            f"window.ClackEngine.renderImmediate();"
            f"window.dispatchEvent(new Event('resize'));"
        )
        webview.evaluate_javascript(script, -1, None, None, None, None, None)
        GLib.timeout_add(380, take_snapshot)

    def on_timeout() -> bool:
        if not finished["done"]:
            finish(False, "Export timed out waiting for renderer snapshot.")
        return GLib.SOURCE_REMOVE

    webview.connect("load-changed", on_load_changed)
    webview.load_uri(RENDERER_HTML.as_uri())
    win.present()
    GLib.timeout_add_seconds(20, on_timeout)


def export_board_video(
    config: ClackConfig,
    output_path: Path,
    resolution: str | None = None,
    fmt: str | None = None,
    fps: int | None = None,
    duration_sec: float | None = None,
    fill_frame: bool | None = None,
    margin_pct: int | None = None,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[str], None] | None = None,
    on_done: Callable[[bool, str], None] | None = None,
) -> None:
    """Stream split-flap frames directly into ffmpeg (no PNG temp disk round-trips)."""
    ok_ffmpeg, ffmpeg_info = check_ffmpeg()
    if not ok_ffmpeg:
        if on_done is not None:
            on_done(False, ffmpeg_info)
        return
    ffmpeg_bin = ffmpeg_info

    req_fmt = (fmt or output_path.suffix.lstrip(".") or config.export_video_format).lower()
    encoder, resolved_fmt, enc_err = select_video_encoder(req_fmt, ffmpeg_bin)
    if encoder is None:
        if on_done is not None:
            on_done(False, enc_err or "No compatible ffmpeg encoder found.")
        return

    if resolved_fmt != req_fmt:
        output_path = output_path.with_suffix(f".{resolved_fmt}")

    print(
        f"[clack] video export: container={resolved_fmt} encoder={encoder} ffmpeg={ffmpeg_bin}",
        file=sys.stderr,
    )

    import gi

    gi.require_version("WebKit", "6.0")
    from gi.repository import GLib, WebKit

    width, height = parse_resolution(resolution or config.export_resolution)
    target_fps = max(10, min(60, int(fps or config.export_video_fps or 30)))
    target_dur = max(1.0, min(30.0, float(duration_sec or config.export_video_duration_sec or 4.0)))
    total_frames = max(1, int(round(target_fps * target_dur)))
    frame_interval_ms = max(16, int(round(1000.0 / target_fps)))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = _build_ffmpeg_args(ffmpeg_bin, encoder, output_path, target_fps, width, height)

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        if on_done is not None:
            on_done(False, f"Failed to start ffmpeg ({encoder}): {exc}")
        return

    win, webview = _create_export_window(width, height, "Clack Video Export")
    state = {"done": False, "frame": 0, "capturing": False}

    def notify_progress(msg: str) -> None:
        if on_progress is not None:
            GLib.idle_add(lambda: (on_progress(msg), False)[1])

    def close_window() -> None:
        try:
            win.close()
            win.destroy()
        except Exception:
            pass

    def finish(ok: bool, message: str) -> None:
        if state["done"]:
            return
        state["done"] = True
        close_window()
        if on_done is not None:
            GLib.idle_add(lambda: (on_done(ok, message), False)[1])

    def is_cancelled() -> bool:
        return cancel_event is not None and cancel_event.is_set()

    def finalize_ffmpeg(cancelled: bool = False) -> None:
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
        if cancelled:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
            try:
                if output_path.exists():
                    output_path.unlink()
            except OSError:
                pass
            if on_done is not None:
                GLib.idle_add(lambda: (on_done(False, "Video export cancelled."), False)[1])
            return

        stderr_bytes = proc.stderr.read() if proc.stderr is not None else b""
        ret = proc.wait()
        if ret != 0:
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()
            print(
                f"[clack] ffmpeg ({encoder}) failed with exit code {ret}:\n{stderr_text}",
                file=sys.stderr,
            )
            last_line = stderr_text.splitlines()[-1] if stderr_text else f"exit code {ret}"
            if on_done is not None:
                GLib.idle_add(
                    lambda: (
                        on_done(
                            False,
                            f"ffmpeg ({encoder}) failed: {last_line}",
                        ),
                        False,
                    )[1]
                )
            return

        if on_done is not None:
            GLib.idle_add(
                lambda: (
                    on_done(
                        True,
                        f"Exported {width}x{height} {resolved_fmt.upper()} ({encoder}, {total_frames} frames) to {output_path.name}",
                    ),
                    False,
                )[1]
            )

    def on_snapshot_ready(view, result) -> None:
        if state["done"]:
            return
        if is_cancelled():
            state["done"] = True
            close_window()
            threading.Thread(target=finalize_ffmpeg, args=(True,), daemon=True).start()
            return

        try:
            texture = view.get_snapshot_finish(result)
            png_bytes = texture.save_to_png_bytes().get_data()
            if proc.stdin is None:
                raise RuntimeError("ffmpeg stdin pipe closed unexpectedly")
            proc.stdin.write(png_bytes)
        except Exception as exc:
            state["done"] = True
            close_window()
            print(f"[clack] video capture error ({encoder}): {exc}", file=sys.stderr)
            threading.Thread(target=finalize_ffmpeg, args=(True,), daemon=True).start()
            if on_done is not None:
                GLib.idle_add(lambda: (on_done(False, f"Frame capture failed: {exc}"), False)[1])
            return

        state["frame"] += 1
        state["capturing"] = False

        if (
            state["frame"] == 1
            or state["frame"] % max(1, target_fps // 4) == 0
            or state["frame"] == total_frames
        ):
            notify_progress(f"Exporting frame {state['frame']}/{total_frames}...")

        if state["frame"] >= total_frames:
            state["done"] = True
            close_window()
            notify_progress(f"Encoding {output_path.name}...")
            threading.Thread(target=finalize_ffmpeg, args=(False,), daemon=True).start()
            return

        # Immediately schedule next deterministic frame capture
        GLib.idle_add(request_next_frame)

    def do_snapshot() -> bool:
        if state["done"]:
            return GLib.SOURCE_REMOVE
        try:
            webview.get_snapshot(
                WebKit.SnapshotRegion.VISIBLE,
                WebKit.SnapshotOptions.NONE,
                None,
                on_snapshot_ready,
            )
        except Exception as exc:
            finish(False, f"Snapshot error: {exc}")
        return GLib.SOURCE_REMOVE

    def on_frame_js_done(_view, _result) -> None:
        if state["done"]:
            return
        # Allow WebKitGTK compositor a short paint window after DOM transforms update
        GLib.timeout_add(max(24, min(60, frame_interval_ms)), do_snapshot)

    def request_next_frame() -> bool:
        if state["done"]:
            return GLib.SOURCE_REMOVE
        if is_cancelled():
            state["done"] = True
            close_window()
            threading.Thread(target=finalize_ffmpeg, args=(True,), daemon=True).start()
            return GLib.SOURCE_REMOVE
        elapsed_ms = (state["frame"] / float(target_fps)) * 1000.0
        webview.evaluate_javascript(
            f"window.ClackEngine && window.ClackEngine.renderAtTime({elapsed_ms:.2f}, {base_timestamp_ms});",
            -1,
            None,
            None,
            None,
            on_frame_js_done,
        )
        return GLib.SOURCE_REMOVE

    def start_capture() -> bool:
        if state["done"]:
            return GLib.SOURCE_REMOVE
        notify_progress(f"Exporting frame 0/{total_frames}...")
        request_next_frame()
        return GLib.SOURCE_REMOVE

    import time as _time
    base_timestamp_ms = int(_time.time() * 1000)

    def on_load_changed(_view, load_event) -> None:
        if load_event != WebKit.LoadEvent.FINISHED:
            return
        cfg_json = json.dumps(
            config.to_renderer_config(
                for_export=True,
                fill_frame=fill_frame,
                margin_pct=margin_pct,
            )
        )
        content_json = json.dumps(config.content)
        script = (
            f"window.ClackEngine.setClockEnabled(false);"
            f"window.ClackEngine.setConfig({cfg_json});"
            f"window.ClackEngine.setContent({content_json}, {{animate: false}});"
            f"window.ClackEngine.prepareExportAnimation({base_timestamp_ms});"
            f"window.ClackEngine.renderAtTime(0, {base_timestamp_ms});"
            f"window.dispatchEvent(new Event('resize'));"
        )
        webview.evaluate_javascript(script, -1, None, None, None, None, None)
        GLib.timeout_add(360, start_capture)

    webview.connect("load-changed", on_load_changed)
    webview.load_uri(RENDERER_HTML.as_uri())
    win.present()
