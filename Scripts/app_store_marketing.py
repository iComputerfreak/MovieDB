#!/usr/bin/env python3
"""Capture localized Movie DB marketing assets without uploading anything."""

import argparse
import datetime
import json
import os
import plistlib
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEME = "AppStore Screenshots"
TEST = "MarketingCaptureTests/testCSVWalkthrough()"
DEVICE = "com.apple.CoreSimulator.SimDeviceType.iPhone-17-Pro-Max"
DEVICE_NAME = "Movie DB Marketing"
STUDIO_DESIGN = (
    ROOT / "Assets" / "App Store Screenshots" / "AppStoreScreenshots.screenshotstudio"
    / "iphone" / "mainDesignConfiguration.plist"
)
STAGES = ("mapping", "review", "confirm", "summary", "library")
LOCALES = {
    "en-US": (
        "Movies & TV,\ntracked.",
        ("Match CSV titles", "Review the matches", "Import your selection",
         "Open your library", "Your list is ready"),
    ),
    "de-DE": (
        "Filme & Serien\nim Blick.",
        ("CSV-Titel zuordnen", "Prüfe die Treffer", "Importiere deine Auswahl",
         "Öffne deine Mediathek", "Deine Liste ist bereit"),
    ),
}


def run(*args, **kwargs):
    """Runs a local tool and propagates failures."""
    return subprocess.run(args, check=True, **kwargs)


def output(*args):
    """Returns a local tool's text output."""
    return run(*args, stdout=subprocess.PIPE, text=True).stdout.strip()


def sim(*args, **kwargs):
    """Runs a Simulator CLI command."""
    return run("xcrun", "simctl", *args, **kwargs)


def paint(destination, size, headline, library, header, renderer, theme):
    """Renders one product-led asset for the crop observed in App Store Device Preview."""
    width, height = size
    # iPhone shows an upper slice in search. Keep both elements clear of its bottom clip.
    # The header keeps clear of the iPhone navigation buttons at the outer edges.
    x, y, text_width, size_px = (610, 612, 1370, 147) if header else (350, 548, 1530, 161)
    card_x, card_y, card_width, card_height = (2030, 501, 1190, 635) if header else (1940, 381, 1530, 816)
    layer = destination.with_name(f"{destination.stem}-text.png")
    run(renderer, "headline", str(text_width), "430", str(size_px), theme["titleColor"], "-", headline, layer)
    # Show one film and one series from the library, without the status chrome or a fake device frame.
    rounded = f"roundrectangle 0,0 {card_width-1},{card_height-1} 34,34"
    shadow = f"roundrectangle {card_x+10},{card_y+15} {card_x+card_width+9},{card_y+card_height+14} 36,36"
    gradient = "-".join(theme["backgroundGradientColors"])
    run(
        "magick", "-size", f"{width}x{height}", f"gradient:{gradient}",
        "-fill", theme["backgroundGradientColors"][0], "-stroke", "none", "-draw", shadow,
        "(", str(library), "-crop", "1200x640+60+1360", "+repage",
        "-resize", f"{card_width}x{card_height}^", "-gravity", "north",
        "-extent", f"{card_width}x{card_height}", "+gravity", "-alpha", "on",
        "(", "-size", f"{card_width}x{card_height}", "xc:none", "-fill", "white", "-draw", rounded, ")",
        "-compose", "DstIn", "-composite", ")",
        "-compose", "Over", "-geometry", f"+{card_x}+{card_y}", "-composite",
        layer, "-geometry", f"+{x}+{y}", "-composite",
        "-alpha", "off", "-depth", "8", f"PNG24:{destination}",
    )
    layer.unlink()
    channels = output("magick", "identify", "-format", "%w %h %[channels]", destination).split()
    if channels[:3] != [str(width), str(height), "srgb"]:
        raise RuntimeError(f"Unexpected creative asset dimensions or alpha: {channels}")


def find_device(runtime):
    """Finds or creates the dedicated capture device; never targets a personal simulator."""
    devices = json.loads(output("xcrun", "simctl", "list", "devices", "available", "-j"))
    for item in devices["devices"].get(runtime, []):
        if item["name"] == DEVICE_NAME and item["deviceTypeIdentifier"] == DEVICE:
            return item["udid"], item["state"] == "Booted"
    return output("xcrun", "simctl", "create", DEVICE_NAME, DEVICE, runtime), False


def xcode(args, log):
    """Runs xcodebuild with xcbeautify, retaining unformatted diagnostics."""
    with log.open("w") as raw:
        with subprocess.Popen(
            ["xcodebuild", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT,
            env={**os.environ, "TEST_RUNNER_MOVIE_DB_MARKETING_CAPTURE": "1"},
        ) as build, subprocess.Popen(["xcbeautify", "--quiet"], stdin=subprocess.PIPE, text=True) as pretty:
            for line in build.stdout:
                raw.write(line)
                pretty.stdin.write(line)
            pretty.stdin.close()
            if build.wait() != 0:
                raise RuntimeError(f"Xcode command failed; see {log}")


def capture(device, build_args, folder, locale):
    """Records the UI test and exports native screenshot and recorded stage timestamps."""
    language, region = locale.split("-")
    bundle = folder / "Capture.xcresult"
    raw = folder / "RawCapture.mp4"
    sim("status_bar", device, "override", "--time", "9:41",
        "--dataNetwork", "wifi", "--wifiMode", "active", "--wifiBars", "3",
        "--cellularMode", "active", "--cellularBars", "4",
        "--batteryState", "discharging", "--batteryLevel", "100")
    sim("ui", device, "appearance", "light")
    with subprocess.Popen(
        ["xcrun", "simctl", "io", device, "recordVideo", "--codec=h264", str(raw)],
        stderr=subprocess.PIPE, text=True,
    ) as recorder:
        # simctl acknowledges the start of frame delivery before XCTest launches.
        try:
            for line in recorder.stderr:
                if "Recording started" in line:
                    break
            else:
                raise RuntimeError("Simulator video recorder did not start")
            start = time.time()
            xcode([
                *build_args, "-testLanguage", language, "-testRegion", region,
                f"-only-testing:Movie DBScreenshots/{TEST.removesuffix('()')}",
                "-resultBundlePath", str(bundle), "test-without-building",
            ], folder / "capture.log")
        finally:
            if recorder.poll() is None:
                recorder.send_signal(signal.SIGINT)
                recorder.communicate(timeout=30)

    command = ("xcrun", "xcresulttool")
    activities = output(*command, "get", "test-results", "activities", "--path", bundle, "--test-id", TEST)
    stages = {name: float(epoch) - start for name, epoch in re.findall(
        r"MOVIE_DB_CAPTURE (\w+) (\d+(?:\.\d+)?)", activities
    )}
    if set(stages) != set(STAGES):
        raise RuntimeError(f"Missing video stage markers: {set(STAGES) - set(stages)}")
    (folder / "Timing.json").write_text(json.dumps(stages, indent=2) + "\n")

    attachments = folder / "Attachments"
    run(*command, "export", "attachments", "--path", bundle, "--test-id", TEST,
        "--output-path", attachments)
    metadata = json.loads((attachments / "manifest.json").read_text())
    for test in metadata:
        for item in test["attachments"]:
            if item["suggestedHumanReadableName"].startswith("CSV Review"):
                shutil.copyfile(attachments / item["exportedFileName"], folder / "CSVReview.png")
                return
    raise RuntimeError("XCTest did not export the CSV review screenshot")


def edit_windows(stages, duration):
    """Returns timed edits with real transitions and progress, trimming idle holds."""
    start = [stages["mapping"] + 2.9, stages["review"] + 1.6, stages["confirm"] + 2.25,
             stages["summary"] + 4.25, stages["library"] + 0.25]
    end = [stages["review"] + 0.7, stages["confirm"] + 0.55, stages["summary"] + 1.0,
           start[4], min(stages["library"] + 2.85, duration)]
    windows = [(a, b - a) for a, b in zip(start, end, strict=True)]
    if any(length <= 0 for _, length in windows):
        raise RuntimeError("Capture does not contain all required motion windows")
    # Slow network runs can still fit; retain the footage, accelerate only the waiting clips.
    fixed = windows[1][1] + windows[3][1] + windows[4][1]
    variable = windows[0][1] + windows[2][1]
    speed = max(1.0, variable / max(1, 29.4 - fixed))
    return [(start, length, speed if i in (0, 2) else 1.0)
            for i, (start, length) in enumerate(windows)]


def render(folder, captions, renderer, theme):
    """Preserves interaction and progress footage in a captioned App Preview."""
    stages = json.loads((folder / "Timing.json").read_text())
    normalized = folder / "NormalizedCapture.mp4"
    # Simulator omits duplicate frames. Fill static screens before seeking into them.
    run("ffmpeg", "-v", "error", "-y", "-i", folder / "RawCapture.mp4",
        "-vf", "scale=886:1920,setsar=1,fps=30", "-an", "-c:v", "libx264",
        "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p", normalized)
    segments = []
    duration = float(output("ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", normalized))
    windows = edit_windows(stages, duration)
    positions = []
    for stage, caption, (start, length, speed) in zip(STAGES, captions, windows, strict=True):
        overlay = folder / f"{stage}-caption.png"
        run(renderer, "caption", "794", "106", "41", theme["bodyColor"],
            theme["backgroundGradientColors"][0], caption, overlay)
        segment = folder / f"{stage}.mp4"
        edited_length = length / speed
        run("ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}",
            "-i", normalized, "-i", overlay, "-t", f"{edited_length:.3f}",
            "-filter_complex", f"[0:v]setpts=(PTS-STARTPTS)/{speed:.6f},fps=30[v];[v][1:v]overlay=46:1660",
            "-an", "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
            "-pix_fmt", "yuv420p", "-b:v", "10M", "-maxrate", "12M", "-bufsize", "20M", segment)
        segments.append(segment)
        positions.append(float(output("ffprobe", "-v", "error", "-show_entries", "format=duration",
                                      "-of", "csv=p=0", segment)))

    playlist = folder / "Segments.txt"
    playlist.write_text("".join(f"file {segment.name}\n" for segment in segments))
    video = folder / "CSV-Walkthrough.mp4"
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", playlist,
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
        "-shortest", "-movflags", "+faststart", video)
    report = json.loads(output("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video))
    visual, audio = report["streams"]
    if not (15 <= float(report["format"]["duration"]) <= 30 and
            (visual["codec_name"], visual["width"], visual["height"], visual["r_frame_rate"]) ==
            ("h264", 886, 1920, "30/1") and audio["codec_name"] == "aac" and audio["channels"] == 2):
        raise RuntimeError(f"App Preview failed format checks: {video}")
    poster_time = round(positions[0] + 0.9, 2)
    run("ffmpeg", "-v", "error", "-y", "-ss", str(poster_time), "-i", video,
        "-frames:v", "1", "-update", "1", folder / "PosterFrame.png")
    frames = []
    for index, length in enumerate(positions):
        timestamp = sum(positions[:index]) + min(length / 3, 1.2)
        frame = folder / f"frame-{index:02}.png"
        run("ffmpeg", "-v", "error", "-y", "-ss", str(timestamp), "-i", video,
            "-frames:v", "1", "-vf", "scale=300:-2", "-update", "1", frame)
        frames.append(frame)
    run("magick", *frames, "+append", folder / "ContactSheet.png")
    return {"duration": float(report["format"]["duration"]), "posterSeconds": poster_time,
            "sceneSeconds": positions}


def main():
    """Builds the screenshot runner once and captures the requested localizations."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New output directory; must not already exist.")
    parser.add_argument("--runtime", default="com.apple.CoreSimulator.SimRuntime.iOS-27-2")
    parser.add_argument("--locale", choices=LOCALES, action="append", help="Repeatable; defaults to both locales.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--artwork-only", action="store_true", help="Skip Simulator capture; render only creative PNGs.")
    mode.add_argument("--capture-from", type=Path, help="Re-render from an earlier run without booting a Simulator.")
    parser.add_argument("--derived-data", type=Path, help="Optional reusable Xcode build directory.")
    args = parser.parse_args()
    destination = args.output.expanduser().resolve()
    destination.mkdir(parents=True)
    locales = args.locale or list(LOCALES)
    theme = plistlib.loads(STUDIO_DESIGN.read_bytes())
    renderer = destination / ".marketing-text"
    run("xcrun", "swiftc", ROOT / "Scripts" / "app_store_marketing_text.swift", "-o", renderer)
    manifest = {"locales": locales, "captureDate": datetime.date.today().isoformat(), "videos": {}}
    for locale in locales:
        folder = destination / locale
        folder.mkdir()
        headline, _ = LOCALES[locale]
        source = ROOT / "fastlane" / "screenshots" / locale
        library = source / "iPhone 17 Pro Max-01_Library.png"
        paint(folder / "Search-Results.png", (3840, 2560), headline, library, False, renderer, theme)
        paint(folder / "Product-Page-Header.png", (3840, 1646), headline, library, True, renderer, theme)
        if not args.artwork_only:
            # Reuse the current localized watchlist shots from the standard capture set.
            watchlist = source / "iPhone 17 Pro Max-06_WList.png"
            shutil.copyfile(watchlist, folder / "Watchlist.png")

    if not args.artwork_only:
        shutil.copyfile(ROOT / "Movie DBScreenshots" / "SampleWatchlist.csv", destination / "SampleWatchlist.csv")
    if args.capture_from:
        original = args.capture_from.expanduser().resolve()
        for locale in locales:
            folder = destination / locale
            for name in ("RawCapture.mp4", "Timing.json", "CSVReview.png"):
                shutil.copyfile(original / locale / name, folder / name)
            manifest["videos"][locale] = render(folder, LOCALES[locale][1], renderer, theme)
    elif not args.artwork_only:
        device, already_booted = find_device(args.runtime)
        manifest.update(device=DEVICE, runtime=args.runtime, xcode=output("xcodebuild", "-version"))
        derived = args.derived_data or destination / "DerivedData"
        build_args = [
            "-project", str(ROOT / "Movie DB.xcodeproj"), "-scheme", SCHEME,
            "-derivedDataPath", str(derived.expanduser().resolve()),
            "-destination", f"platform=iOS Simulator,id={device}", "-parallel-testing-enabled", "NO",
            "-collect-test-diagnostics", "never",
        ]
        try:
            if not already_booted:
                sim("boot", device)
            sim("bootstatus", device, "-b")
            xcode([*build_args, "build-for-testing"], destination / "build.log")
            for locale in locales:
                folder = destination / locale
                capture(device, build_args, folder, locale)
                manifest["videos"][locale] = render(folder, LOCALES[locale][1], renderer, theme)
        finally:
            subprocess.run(["xcrun", "simctl", "status_bar", device, "clear"], check=False)
            if not already_booted:
                subprocess.run(["xcrun", "simctl", "shutdown", device], check=False)
    (destination / "Manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Review assets: {destination}")


if __name__ == "__main__":
    main()
