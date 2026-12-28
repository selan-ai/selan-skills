#!/usr/bin/env python3
"""List YouTube videos and read their captions as text, with the machine's yt-dlp."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

USAGE = "usage: youtube.py latest @channel [count] | search \"words\" [count] | text <link or id> [language]"
LINK = re.compile(r"https?://(?:(?:www\.|m\.|music\.)?youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|live/|embed/)|youtu\.be/)([\w-]{11})(?![\w-])")


def run(*args: str) -> str:
    tool = shutil.which("yt-dlp")
    if not tool:
        sys.exit("yt-dlp is not on this machine. Install it: brew install yt-dlp, or pipx install yt-dlp")
    try:
        done = subprocess.run([tool, "--ignore-config", "--no-warnings", *args], capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        sys.exit("YouTube did not answer in 3 minutes")
    if done.returncode:
        sys.exit(done.stderr.strip() or "yt-dlp failed")
    return done.stdout


def video_id(video: str) -> str:
    found = LINK.match(video)
    if found:
        return found.group(1)
    if re.fullmatch(r"[\w-]{11}", video):
        return video
    sys.exit(f"Not a YouTube video link or id: {video}")


def channel_url(channel: str) -> str:
    name = re.fullmatch(r"(?:https?://(?:www\.|m\.)?youtube\.com/)?(@[\w.-]+|channel/[\w-]+)(?:/.*)?", channel)
    if not name:
        sys.exit(f"Not a YouTube channel: {channel}. Give its @name or its link")
    return f"https://www.youtube.com/{name.group(1)}/videos"


def listed(url: str, count: int) -> str:
    return run("--flat-playlist", "--playlist-end", str(count), "--print", "%(id)s  %(title)s", "--", url).strip()


def track_of(info: dict, language: str | None) -> tuple[str, bool] | None:
    """The caption track to read and whether it is automatic: written ones first, never a translation."""
    written = [code for code in info.get("subtitles") or {} if code != "live_chat"]
    automatic = list(info.get("automatic_captions") or {})
    spoken = language or info.get("language") or next((c[:-5] for c in automatic if c.endswith("-orig")), None)
    if spoken:
        base = spoken.split("-")[0]
        for codes, auto in ((written, False), (automatic, True)):
            for code in (spoken, f"{base}-orig", base):
                if code in codes:
                    return code, auto
            near = [code for code in codes if code.split("-")[0] == base]
            if near:
                return near[0], auto
    return (written[0], False) if written and not language else None


def paragraphs(captions: dict, seconds: int = 30) -> str:
    """json3 captions as lines of about `seconds` each, opening with their time."""
    lines: list[tuple[int, str]] = []
    for event in captions.get("events", []):
        said = "".join(part.get("utf8", "") for part in event.get("segs") or []).replace("\n", " ").strip()
        if not said:
            continue
        at = event.get("tStartMs", 0) // 1000
        if lines and at - lines[-1][0] < seconds:
            lines[-1] = (lines[-1][0], f"{lines[-1][1]} {said}")
        else:
            lines.append((at, said))
    return "\n".join(f"[{at // 3600}:{at // 60 % 60:02}:{at % 60:02}] {said}" for at, said in lines)


def text(video: str, language: str | None) -> str:
    url = f"https://www.youtube.com/watch?v={video_id(video)}"
    info = json.loads(run("--no-playlist", "--skip-download", "--ignore-no-formats-error", "-J", "--", url))
    track = track_of(info, language)
    if not track:
        sys.exit(f"No captions{f' in {language}' if language else ''}: {info['title']}")
    code, automatic = track
    with tempfile.TemporaryDirectory() as folder:
        run("--no-playlist", "--skip-download", "--ignore-no-formats-error", "--write-auto-subs" if automatic else "--write-subs",
            "--sub-langs", re.escape(code), "--sub-format", "json3", "-o", f"{folder}/c", "--", url)
        files = list(Path(folder).glob("*.json3"))
        if not files:
            sys.exit(f"YouTube did not give the captions: {info['title']}")
        said = paragraphs(json.loads(files[0].read_text(encoding="utf-8")))
    kind = " (automatic)" if automatic else ""
    return f"{info['title']}\n{info.get('channel')}, {info.get('upload_date')}, captions: {code}{kind}\n\n{said}"


def main(args: list[str]) -> None:
    if len(args) not in (2, 3) or args[0] not in ("latest", "search", "text"):
        sys.exit(USAGE)
    command, what, extra = args[0], args[1], args[2] if len(args) == 3 else None
    if command == "text":
        print(text(what, extra))
        return
    if extra is not None and not re.fullmatch(r"[1-9]\d?", extra):
        sys.exit(USAGE)
    count = int(extra or 5)
    print(listed(channel_url(what) if command == "latest" else f"ytsearch{count}:{what}", count))


if __name__ == "__main__":
    main(sys.argv[1:])
