#!/usr/bin/env python3
"""
Workflow Tamizha — YouTube Shorts & Instagram Reels Builder v3.2
(FluxoCut Pop Viral + Day X/100 Series Badge + Editorial Motion-Graphic Mode)
Zero-Billing Colab & Local Render Pipeline

Upgrades:
1. FluxoCut-style "Pop Viral" captions: active-word Bounce/Pop scale animation,
   thick black stroke outline, soft Gaussian glow, and auto-fit within 750px.
2. Optional `series_tag` (e.g., "DAY 08/100") pill next to scene counter (1/3) in top card.
3. Optional `--style editorial` (or config `visual_style: "editorial"`) minimalist
   textured motion-graphic mode with geometric dividers & two-tone highlight cards.
4. -14 LUFS loudness normalization + trailing silence trim for seamless Shorts loop.
5. Strict 1080x1920 Safe-Zone Grid & <= 7.2 MB H.264 + AAC 48 kHz mono output.
"""

import argparse
import json
import math
import os
import subprocess
import tempfile
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# --- Brand & Safe-Zone Constants ---
WIDTH, HEIGHT = 1080, 1920
FPS = 30
X_CENTER = 540
MAX_CAPTION_W = 750

TOP_CARD_Y1, TOP_CARD_Y2 = 180, 420
STAGE_Y1, STAGE_Y2 = 440, 1360
CAPTION_Y1, CAPTION_Y2 = 1380, 1580
SAFE_X1, SAFE_X2 = 120, 960

# Brand Palette
NAVY_BG = (10, 16, 32)          # #0A1020
CYAN_ACCENT = (0, 229, 255)     # #00E5FF
GOLD_HIGHLIGHT = (255, 214, 10) # #FFD60A
CORAL_RED = (255, 77, 77)       # #FF4D4D
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

# Editorial Mode Palette
PAPER_BG = (242, 240, 235)
DARK_INK = (24, 28, 38)
MUTED_INK = (90, 98, 112)
EDITORIAL_TEAL = (14, 124, 123)
EDITORIAL_RED = (186, 59, 59)


def find_font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if path and os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_fonts(tamil_font_path: Optional[str] = None, latin_font_path: Optional[str] = None):
    tamil_candidates = [
        tamil_font_path or "",
        "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansTamil-Bold.ttf",
        "/content/fonts/NotoSansTamil-Bold.ttf",
    ]
    latin_candidates = [
        latin_font_path or "",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/content/fonts/NotoSans-Bold.ttf",
    ]
    return {
        "ta_cap": find_font(tamil_candidates, 40),
        "en_cap": find_font(latin_candidates, 40),
        "ta_title": find_font(tamil_candidates, 36),
        "en_title": find_font(latin_candidates, 36),
        "badge": find_font(latin_candidates, 26),
        "ed_big": find_font(tamil_candidates, 46),
        "ed_big_en": find_font(latin_candidates, 46),
        "tamil_candidates": tamil_candidates,
        "latin_candidates": latin_candidates,
    }


def is_tamil_char(ch: str) -> bool:
    return "\u0B80" <= ch <= "\u0BFF"


def choose_font_for_word(word: str, fonts: dict, kind: str = "cap") -> ImageFont.FreeTypeFont:
    if any(is_tamil_char(c) for c in word):
        return fonts[f"ta_{kind}"]
    return fonts[f"en_{kind}"]


def get_dynamic_pop_font(word: str, fonts: dict, scale: float) -> ImageFont.FreeTypeFont:
    size = max(28, int(round(40 * scale)))
    cands = fonts["tamil_candidates"] if any(is_tamil_char(c) for c in word) else fonts["latin_candidates"]
    return find_font(cands, size)


def draw_rounded_rect(
    base: Image.Image,
    bbox: Tuple[int, int, int, int],
    radius: int,
    fill_rgba: Tuple[int, int, int, int],
    outline_rgba: Optional[Tuple[int, int, int, int]] = None,
    outline_width: int = 2,
) -> None:
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.rounded_rectangle(bbox, radius=radius, fill=fill_rgba, outline=outline_rgba, width=outline_width)
    base.alpha_composite(overlay)


def measure_word(draw: ImageDraw.ImageDraw, word: str, font: ImageFont.FreeTypeFont) -> float:
    return draw.textlength(word, font=font)


def wrap_words_into_lines(draw: ImageDraw.ImageDraw, words: List[str], fonts: dict, max_w: int) -> List[List[str]]:
    lines: List[List[str]] = []
    cur: List[str] = []
    cur_w = 0.0
    space_w = draw.textlength(" ", font=fonts["en_cap"])
    for w in words:
        f = choose_font_for_word(w, fonts, "cap")
        ww = measure_word(draw, w, f)
        add_w = ww + (space_w if cur else 0.0)
        if cur and (cur_w + add_w > max_w):
            lines.append(cur)
            cur = [w]
            cur_w = ww
        else:
            cur.append(w)
            cur_w += add_w
    if cur:
        lines.append(cur)
    return lines[:2]


def render_editorial_stage(
    stage_w: int,
    stage_h: int,
    scene_title: str,
    caption_text: str,
    badge_text: Optional[str],
    badge_type: str,
    local_t: float,
    fonts: dict,
) -> Image.Image:
    stage = Image.new("RGBA", (stage_w, stage_h), (*PAPER_BG, 255))
    d = ImageDraw.Draw(stage)

    # Subtle architectural grid
    for gx in range(40, stage_w, 80):
        d.line([(gx, 0), (gx, stage_h)], fill=(226, 223, 216, 255), width=1)
    for gy in range(40, stage_h, 80):
        d.line([(0, gy), (stage_w, gy)], fill=(226, 223, 216, 255), width=1)

    # Animated vertical accent divider
    accent = EDITORIAL_RED if badge_type == "before" else EDITORIAL_TEAL
    div_h = int(min(1.0, local_t / 0.35) * (stage_h - 180))
    d.rounded_rectangle((72, 90, 82, 90 + div_h), radius=5, fill=(*accent, 255))

    # Minimalist geometric icon circle
    cx, cy = stage_w // 2, 260
    d.ellipse((cx - 76, cy - 76, cx + 76, cy + 76), fill=(*accent, 30), outline=(*accent, 255), width=4)
    d.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=(*accent, 255))

    # Two-tone editorial headline inside stage
    ed_font = fonts["ed_big"] if any(is_tamil_char(c) for c in scene_title) else fonts["ed_big_en"]
    d.text((stage_w // 2, 430), scene_title[:28], font=ed_font, fill=(*DARK_INK, 255), anchor="mm")

    # Sub-callout card
    d.rounded_rectangle((120, 510, stage_w - 120, 720), radius=24, fill=(255, 255, 255, 235), outline=(*accent, 180), width=3)
    sub_font = choose_font_for_word(caption_text, fonts, "title")
    d.text((stage_w // 2, 615), caption_text[:34], font=sub_font, fill=(*accent, 255), anchor="mm")

    if badge_text:
        d.text((stage_w // 2, 790), badge_text, font=fonts["badge"], fill=(*MUTED_INK, 255), anchor="mm")

    return stage


def render_pop_captions(
    canvas: Image.Image,
    caption_words: List[str],
    active_word_idx: int,
    word_progress: float,
    fonts: dict,
) -> None:
    if not caption_words:
        return
    draw = ImageDraw.Draw(canvas)
    lines = wrap_words_into_lines(draw, caption_words, fonts, MAX_CAPTION_W - 30)
    box_h = 78 * len(lines) + 38
    box_cy = (CAPTION_Y1 + CAPTION_Y2) // 2

    draw_rounded_rect(
        canvas,
        (SAFE_X1, box_cy - box_h // 2, SAFE_X2, box_cy + box_h // 2),
        radius=22,
        fill_rgba=(10, 16, 32, 224),
        outline_rgba=(0, 229, 255, 120),
        outline_width=2,
    )

    pop_scale = 1.06 + 0.16 * math.exp(-word_progress * 5.5) * math.cos(word_progress * math.pi * 0.5)
    glow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    text_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)

    space_w = draw.textlength(" ", font=fonts["en_cap"])
    word_global_idx = 0
    start_y = box_cy - (len(lines) - 1) * 36

    for li, line_words in enumerate(lines):
        word_fonts = []
        widths = []
        for w in line_words:
            is_active = (word_global_idx + len(word_fonts)) == active_word_idx
            f = get_dynamic_pop_font(w, fonts, pop_scale) if is_active else choose_font_for_word(w, fonts, "cap")
            word_fonts.append(f)
            widths.append(measure_word(draw, w, f))

        total_line_w = sum(widths) + space_w * max(0, len(line_words) - 1)
        if total_line_w > MAX_CAPTION_W:
            shrink = MAX_CAPTION_W / total_line_w
            widths = [w_px * shrink for w_px in widths]
            total_line_w = MAX_CAPTION_W

        cur_x = X_CENTER - total_line_w / 2.0
        y_pos = start_y + li * 72

        for wi, w in enumerate(line_words):
            f = word_fonts[wi]
            is_active = word_global_idx == active_word_idx
            is_num = (not any(is_tamil_char(c) for c in w)) and any(c.isdigit() for c in w)

            if is_active:
                color = (*CYAN_ACCENT, 255) if is_num else (*GOLD_HIGHLIGHT, 255)
                glow_color = (*CYAN_ACCENT, 175) if is_num else (*GOLD_HIGHLIGHT, 175)
                glow_draw.text((cur_x, y_pos), w, font=f, fill=glow_color, anchor="lm")
            elif is_num:
                color = (*CYAN_ACCENT, 255)
            else:
                color = (*WHITE, 255)

            text_draw.text(
                (cur_x, y_pos),
                w,
                font=f,
                fill=color,
                anchor="lm",
                stroke_width=4,
                stroke_fill=(*BLACK, 255),
            )
            cur_x += widths[wi] + space_w
            word_global_idx += 1

    glow_blurred = glow_layer.filter(ImageFilter.GaussianBlur(radius=6))
    canvas.alpha_composite(glow_blurred)
    canvas.alpha_composite(text_layer)


def render_frame(
    t: float,
    total_dur: float,
    visuals: List[Image.Image],
    scene_title: str,
    scene_idx: int,
    total_scenes: int,
    series_tag: Optional[str],
    visual_style: str,
    caption_text: str,
    caption_words: List[str],
    active_word_idx: int,
    word_progress: float,
    badge_text: Optional[str],
    badge_type: str,
    local_t: float,
    scene_dur: float,
    fonts: dict,
) -> np.ndarray:
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (*NAVY_BG, 255))

    # 1. Center Visual Stage (y=440..1360)
    stage_w, stage_h = SAFE_X2 - SAFE_X1, STAGE_Y2 - STAGE_Y1
    if visual_style == "editorial" or not visuals:
        stage_rgba = render_editorial_stage(
            stage_w, stage_h, scene_title, caption_text, badge_text, badge_type, local_t, fonts
        )
    else:
        src = visuals[scene_idx % len(visuals)]
        progress_scene = min(max(local_t / max(scene_dur, 0.1), 0.0), 1.0)
        kb_scale = 1.0 + 0.06 * progress_scene
        punch = 0.06 * math.exp(-local_t / 0.12) if local_t < 0.35 else 0.0
        scale = kb_scale + punch

        crop_w = int(src.width / scale)
        crop_h = int(src.height / scale)
        cx = src.width // 2 + int(12 * math.sin(progress_scene * math.pi))
        cy = src.height // 2
        x0 = max(0, min(src.width - crop_w, cx - crop_w // 2))
        y0 = max(0, min(src.height - crop_h, cy - crop_h // 2))
        cropped = src.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize((stage_w, stage_h), Image.Resampling.LANCZOS)
        stage_rgba = cropped.convert("RGBA")

    mask = Image.new("L", (stage_w, stage_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, stage_w, stage_h), radius=28, fill=255)
    canvas.paste(stage_rgba, (SAFE_X1, STAGE_Y1), mask)

    if badge_text and visual_style != "editorial":
        badge_color = CORAL_RED if badge_type == "before" else (GOLD_HIGHLIGHT if badge_type == "stat" else CYAN_ACCENT)
        tmp_d = ImageDraw.Draw(canvas)
        bw = int(tmp_d.textlength(badge_text, font=fonts["badge"])) + 44
        bx1 = X_CENTER - bw // 2
        by1 = STAGE_Y1 + 24
        draw_rounded_rect(canvas, (bx1, by1, bx1 + bw, by1 + 52), radius=26, fill_rgba=(10, 16, 32, 225), outline_rgba=(*badge_color, 255), outline_width=3)
        tmp_d.text((X_CENTER, by1 + 26), badge_text, font=fonts["badge"], fill=(*badge_color, 255), anchor="mm")

    # 2. Top Scene Card + Animated Progress Bar + Scene Pill + Optional Day X/100 Series Badge
    draw_rounded_rect(
        canvas,
        (SAFE_X1, TOP_CARD_Y1, SAFE_X2, TOP_CARD_Y2),
        radius=24,
        fill_rgba=(10, 16, 32, 210),
        outline_rgba=(0, 229, 255, 160),
        outline_width=2,
    )
    draw = ImageDraw.Draw(canvas)

    bar_x1, bar_x2 = SAFE_X1 + 28, SAFE_X2 - 28
    bar_y1, bar_y2 = TOP_CARD_Y1 + 26, TOP_CARD_Y1 + 38
    draw.rounded_rectangle((bar_x1, bar_y1, bar_x2, bar_y2), radius=6, fill=(30, 44, 72, 255))
    prog = min(max(t / max(total_dur, 0.1), 0.0), 1.0)
    fill_x2 = max(bar_x1 + 12, int(bar_x1 + (bar_x2 - bar_x1) * prog))
    draw.rounded_rectangle((bar_x1, bar_y1, fill_x2, bar_y2), radius=6, fill=(*CYAN_ACCENT, 255))

    pill_txt = f"{scene_idx + 1}/{max(1, total_scenes)}"
    draw.rounded_rectangle((SAFE_X1 + 28, TOP_CARD_Y1 + 56, SAFE_X1 + 114, TOP_CARD_Y1 + 96), radius=14, fill=(0, 229, 255, 45))
    draw.text((SAFE_X1 + 71, TOP_CARD_Y1 + 76), pill_txt, font=fonts["badge"], fill=(*CYAN_ACCENT, 255), anchor="mm")

    if series_tag:
        sw = int(draw.textlength(series_tag, font=fonts["badge"])) + 34
        sx2 = SAFE_X2 - 28
        sx1 = sx2 - sw
        draw.rounded_rectangle((sx1, TOP_CARD_Y1 + 56, sx2, TOP_CARD_Y1 + 96), radius=14, fill=(255, 214, 10, 35), outline=(*GOLD_HIGHLIGHT, 200), width=2)
        draw.text(((sx1 + sx2) // 2, TOP_CARD_Y1 + 76), series_tag, font=fonts["badge"], fill=(*GOLD_HIGHLIGHT, 255), anchor="mm")

    title_font = choose_font_for_word(scene_title, fonts, "title")
    draw.text((X_CENTER, TOP_CARD_Y1 + 150), scene_title[:36], font=title_font, fill=(*WHITE, 255), anchor="mm")

    # 3. FluxoCut Pop Viral Captions
    render_pop_captions(canvas, caption_words, active_word_idx, word_progress, fonts)

    return np.array(canvas.convert("RGB"))


def get_audio_duration(audio_path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_path,
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


def build_short(config_path: str, output_mp4: str, style_override: Optional[str] = None) -> None:
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    fonts = load_fonts(cfg.get("tamil_font"), cfg.get("latin_font"))
    vo_path = cfg["voiceover_wav"]
    bgm_path = cfg.get("bgm_wav")
    visual_paths = cfg.get("visual_images", [])
    visuals = [Image.open(p).convert("RGB") for p in visual_paths if os.path.exists(p)]
    beats: List[Dict] = cfg["beats"]
    series_tag = cfg.get("series_tag")
    visual_style = style_override or cfg.get("visual_style", "default")

    with tempfile.TemporaryDirectory() as tmpdir:
        clean_vo = os.path.join(tmpdir, "vo_trimmed.wav")
        subprocess.run([
            "ffmpeg", "-y", "-i", vo_path,
            "-af", "silenceremove=stop_periods=-1:stop_duration=0.15:stop_threshold=-45dB",
            "-ar", "48000", "-ac", "1", clean_vo,
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        total_dur = get_audio_duration(clean_vo)
        mixed_wav = os.path.join(tmpdir, "mixed_norm.wav")

        if bgm_path and os.path.exists(bgm_path):
            subprocess.run([
                "ffmpeg", "-y", "-i", clean_vo, "-stream_loop", "-1", "-i", bgm_path,
                "-filter_complex",
                f"[1:a]volume=-16dB,atrim=0:{total_dur:.3f}[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5:LRA=11[out]",
                "-map", "[out]", "-ar", "48000", "-ac", "1", mixed_wav,
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-i", clean_vo,
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-ar", "48000", "-ac", "1", mixed_wav,
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        total_frames = int(math.ceil(total_dur * FPS))
        total_scenes = max(len(visuals), len({b.get("scene_idx", 0) for b in beats}))

        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(FPS),
            "-i", "-",
            "-i", mixed_wav,
            "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-maxrate", "1300k", "-bufsize", "2600k",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "1",
            "-shortest", "-movflags", "+faststart",
            output_mp4,
        ]
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        for fi in range(total_frames):
            t = fi / FPS
            active_beat = beats[-1]
            for b in beats:
                if b["start"] <= t < b["end"]:
                    active_beat = b
                    break
            b_start, b_end = active_beat["start"], max(active_beat["end"], active_beat["start"] + 0.1)
            cap_str = active_beat.get("caption", "")
            words = cap_str.split()
            if words:
                frac = min(max((t - b_start) / (b_end - b_start), 0.0), 0.999)
                scaled = frac * len(words)
                active_wi = int(scaled)
                word_prog = scaled - active_wi
            else:
                active_wi = -1
                word_prog = 0.0

            frame = render_frame(
                t=t,
                total_dur=total_dur,
                visuals=visuals,
                scene_title=active_beat.get("title", "Workflow Tamizha"),
                scene_idx=active_beat.get("scene_idx", 0),
                total_scenes=total_scenes,
                series_tag=series_tag,
                visual_style=active_beat.get("visual_style", visual_style),
                caption_text=cap_str,
                caption_words=words,
                active_word_idx=active_wi,
                word_progress=word_prog,
                badge_text=active_beat.get("badge"),
                badge_type=active_beat.get("badge_type", "stat"),
                local_t=max(0.0, t - b_start),
                scene_dur=b_end - b_start,
                fonts=fonts,
            )
            proc.stdin.write(frame.tobytes())

        proc.stdin.close()
        proc.wait()
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed with exit code {proc.returncode}")

    size_mb = os.path.getsize(output_mp4) / (1024 * 1024)
    print(f"[v3.2] Rendered {output_mp4} ({total_dur:.2f}s, {size_mb:.2f} MB, style={visual_style})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Workflow Tamizha YouTube Shorts Builder v3.2")
    parser.add_argument("--config", required=True, help="Path to daily pack render config JSON")
    parser.add_argument("--output", required=True, help="Output MP4 path")
    parser.add_argument("--style", choices=["default", "editorial"], default=None, help="Override visual style")
    args = parser.parse_args()
    build_short(args.config, args.output, style_override=args.style)
