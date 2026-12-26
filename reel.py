"""Turns filmed clips (or still pictures) and short lines of text into a vertical reel."""
import re, subprocess, tempfile, wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, RATE = 1080, 1920, 30, 44100
SCENE, FADE = 3.0, 0.4                      # seconds
FONT = Path(__file__).parent / "fonts" / "Poppins-ExtraBold.ttf"
MUSIC = Path(__file__).parent / "music"
PAPER, INK = (255, 255, 255, 255), (20, 22, 34, 255)


def clean(text):
    """The font has no emoji, so drop anything it can't draw."""
    return re.sub(r"\s+", " ", re.sub(r"[^\u0020-\u024f\u2010-\u2026]", "", text)).strip()


def text_card(text, size):
    """White label behind each line, so words stay readable on any picture."""
    text = clean(text)
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not text:
        return card, (0, 0, 1, 1)
    pen = ImageDraw.Draw(card)
    while True:
        font, lines = ImageFont.truetype(str(FONT), size), [""]
        for word in text.split():
            trial = f"{lines[-1]} {word}".strip()
            if pen.textlength(trial, font) <= 800 or not lines[-1]:
                lines[-1] = trial
            else:
                lines.append(word)
        if size <= 44 or (len(lines) <= 4 and max(pen.textlength(l, font) for l in lines) <= 800):
            break
        size -= 6
    step = int(size * 1.42)
    # Instagram covers the top and bottom of the screen, so stay in between.
    top = 1180 - step * len(lines) // 2
    for i, line in enumerate(lines):
        w, y = pen.textlength(line, font), top + i * step
        pen.rounded_rectangle((W / 2 - w / 2 - 34, y, W / 2 + w / 2 + 34, y + step + 4), 22, fill=PAPER)
    for i, line in enumerate(lines):
        pen.text((W / 2, top + i * step + step / 2), line, font=font, fill=INK, anchor="mm")
    return card, (0, top - 8, W, top + step * len(lines) + 16)


def load(data):
    img = cv2.cvtColor(cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    h, w = img.shape[:2]
    scale = max(W / w, H / h)
    img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_CUBIC)
    y, x = (img.shape[0] - H) // 2, (img.shape[1] - W) // 2
    return img[y:y + H, x:x + W].copy()


class Clip:
    """Plays a filmed clip forward, cropped to fill a vertical screen."""
    def __init__(self, path):
        cmd = ["ffmpeg", "-loglevel", "error", "-i", str(path), "-an", "-t", str(SCENE + FADE + 0.2), "-vf",
               f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,crop={W}:{H}",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.p, self.at, self.frame = subprocess.Popen(cmd, stdout=subprocess.PIPE), -1, None

    def get(self, seconds):
        want = max(0, round(seconds * FPS))
        while self.at < want:
            data = self.p.stdout.read(W * H * 3)
            self.at += 1
            if len(data) == W * H * 3:      # a short clip holds its last frame
                self.frame = np.frombuffer(data, np.uint8).reshape(H, W, 3)
        if self.frame is None:
            raise RuntimeError("a clip could not be read")
        return self.frame.copy()

    def close(self):
        self.p.stdout.close()
        self.p.kill()
        self.p.wait()


def move(img, t, i):
    """Slow push in or out, with a little drift. t runs 0 to 1."""
    t = t * t * (3 - 2 * t)
    zoom = 1.04 + 0.12 * (t if i % 2 == 0 else 1 - t)
    dx = (18, -18, 0)[i % 3] * (t - 0.5) * 2
    m = np.float32([[zoom, 0, W / 2 * (1 - zoom) + dx], [0, zoom, H / 2 * (1 - zoom)]])
    return cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def stamp(frame, rgb, alpha, box, t):
    """Text slides up and fades in over the first third of a second."""
    k = min(1.0, t / 0.33)
    k = 1 - (1 - k) ** 3
    if k <= 0:
        return
    _, y0, _, y1 = (int(v) for v in box)
    shift = int((1 - k) * 50)
    part = frame[y0 + shift:y1 + shift]
    a = cv2.merge([cv2.convertScaleAbs(alpha[y0:y1], alpha=k)] * 3)
    part[:] = cv2.add(cv2.multiply(rgb[y0:y1], a, scale=1 / 255),
                      cv2.multiply(part, cv2.bitwise_not(a), scale=1 / 255))


def make_music(seconds, seed):
    """An original little tune, so there is no song license to worry about."""
    rng = np.random.default_rng(seed)
    beat = 60 / rng.choice([96, 104, 112])
    root = 110 * 2 ** (rng.integers(0, 7) / 12)
    chords = [[(0, 4, 7), (7, 11, 14), (9, 12, 16), (5, 9, 12)],
              [(9, 12, 16), (5, 9, 12), (0, 4, 7), (7, 11, 14)],
              [(0, 4, 7), (9, 12, 16), (5, 9, 12), (7, 11, 14)]][rng.integers(0, 3)]
    out = np.zeros(int((seconds + 2) * RATE), np.float32)

    def note(at, freq, length, gain, kind):
        t = np.arange(int(length * RATE)) / RATE
        if kind == "kick":
            s = np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 28)))) * np.exp(-t * 9)
        elif kind == "hat":
            s = np.diff(rng.normal(size=len(t) + 1)) * np.exp(-t * 70)
        else:
            s = sum(np.sin(2 * np.pi * freq * n * t) * np.exp(-t * (2.5 + 2 * n)) / n ** 1.6 for n in (1, 2, 3, 4))
            s *= np.minimum(1, t / 0.005)
        i = int(at * RATE)
        s = s[:max(0, len(out) - i)]
        out[i:i + len(s)] += (gain * s).astype(np.float32)

    for b in range(int(seconds / beat) + 1):
        chord, at = chords[(b // 4) % 4], b * beat
        if b % 2 == 0:
            note(at, root / 2 * 2 ** (chord[0] / 12), beat * 1.9, 0.5, "tone")
            note(at, 0, 0.4, 0.7, "kick")
        for half in (0, 1):
            pick = chord[(b * 2 + half + rng.integers(0, 2)) % 3]
            note(at + half * beat / 2, root * 2 * 2 ** (pick / 12), 0.9, 0.28, "tone")
        note(at + beat / 2, 0, 0.08, 0.05, "hat")
    out = out[:int(seconds * RATE)]
    fade = int(0.8 * RATE)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out / np.abs(out).max() * 0.6


def make_reel(shots, texts, out, seed=0):
    """shots: paths to filmed clips, or JPEG bytes. Writes out (.mp4) and a cover (.jpg)."""
    images = [load(s) if isinstance(s, bytes) else Clip(s) for s in shots]
    cards = []
    for i, text in enumerate(texts):
        card, box = text_card(text, 104 if i == 0 else 84)
        arr = np.array(card)
        cards.append((arr[..., :3].copy(), arr[..., 3].copy(), box))
    n = len(images)
    total = n * SCENE

    def scene(i, at):
        if isinstance(images[i], Clip):
            frame = images[i].get(at + FADE if i else at)
        else:
            frame = move(images[i], (at + FADE) / (SCENE + FADE), i)
        # The first words are there from frame one: that's what stops a scroll.
        stamp(frame, *cards[i], 1.0 if i == 0 else at)
        return frame

    with tempfile.TemporaryDirectory() as tmp:
        own = sorted(p for p in MUSIC.glob("*") if p.suffix.lower() in (".mp3", ".m4a", ".wav"))
        if own:
            track = own[seed % len(own)]
        else:
            track = Path(tmp) / "music.wav"
            with wave.open(str(track), "wb") as f:
                f.setnchannels(1); f.setsampwidth(2); f.setframerate(RATE)
                f.writeframes((make_music(total, seed) * 32767).astype("<i2").tobytes())
        ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
             "-stream_loop", "-1", "-i", str(track), "-map", "0:v", "-map", "1:a", "-t", str(total),
             "-af", f"afade=t=out:st={total - 0.8}:d=0.8",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709",
             "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-maxrate", "8M", "-bufsize", "16M",
             "-pix_fmt", "yuv420p", "-bf", "0", "-g", "60", "-flags", "+cgop",
             "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
             "-use_editlist", "0", "-movflags", "+faststart", str(out)],
            stdin=subprocess.PIPE)
        try:
            for f in range(int(total * FPS)):
                i, at = int(f / FPS // SCENE), (f / FPS) % SCENE
                frame = scene(i, at)
                if f == FPS // 2:
                    Image.fromarray(frame).save(Path(out).with_suffix(".jpg"), quality=88)
                left = SCENE - at
                if left < FADE and i + 1 < n:
                    frame = cv2.addWeighted(frame, left / FADE, scene(i + 1, -left), 1 - left / FADE, 0)
                ff.stdin.write(frame.tobytes())
            ff.stdin.close()
        except BrokenPipeError:
            pass
        finally:
            for clip in images:
                if isinstance(clip, Clip):
                    clip.close()
        if ff.wait():
            raise RuntimeError("ffmpeg could not build the reel")
