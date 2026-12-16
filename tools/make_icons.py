"""Generate the Mihrab application icon, tray mark, logo and notification chime."""
import math
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QGuiApplication, QImage, QLinearGradient,
    QPainter, QPainterPath, QPen,
)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "app" / "assets"
FONT_DIR = ASSETS / "fonts"

DARK = QColor("#07211b")
DARK2 = QColor("#0e3a2d")
DARK3 = QColor("#0a2b22")
GOLD = QColor("#c9a86a")
GOLD_LIGHT = QColor("#e6cf98")
IVORY = QColor("#f7f2e6")
GREEN = QColor("#7fa892")
GREEN_DARK = QColor("#3f745f")


def arch_path(w: float, h: float, pad_x: float, top: float, base: float) -> QPainterPath:
    p = QPainterPath()
    left, right = pad_x, w - pad_x
    shoulder = top + (base - top) * 0.40
    mid = w / 2
    p.moveTo(left, base)
    p.lineTo(left, shoulder)
    p.cubicTo(left, top + (base - top) * 0.12,
              w * 0.30, top, mid, top)
    p.cubicTo(w * 0.70, top, right, top + (base - top) * 0.12, right, shoulder)
    p.lineTo(right, base)
    p.closeSubpath()
    return p


def draw_mark(p: QPainter, w: int, h: int, detailed: bool = True, wordmark: bool = False):
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(0, 0, w, h), w * 0.215, w * 0.215)
    grad = QLinearGradient(0, 0, w * 0.9, h)
    grad.setColorAt(0.0, DARK2)
    grad.setColorAt(1.0, DARK)
    p.fillPath(bg, grad)

    top_f = 0.075
    base_f = 0.665 if wordmark else 0.825
    pad = 0.135
    arch = arch_path(w, h, w * pad, h * top_f, h * base_f)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 10))
    p.drawPath(arch)

    # outer gold arch
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(GOLD.red(), GOLD.green(), GOLD.blue(), 225),
                  max(2.0, w * 0.021), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(arch)

    # inner arch
    p.setPen(QPen(QColor(GREEN.red(), GREEN.green(), GREEN.blue(), 110),
                  max(1.0, w * 0.008)))
    p.drawPath(arch_path(w, h, w * (pad + 0.045), h * (top_f + 0.035), h * (base_f - 0.028)))

    if detailed:
        arch_h = (base_f - top_f) * h
        # ---- clock (left of arch)
        cx, cy, r = w * 0.325, h * (top_f + 0.215), w * 0.118
        p.setPen(QPen(IVORY, max(1.6, w * 0.013)))
        p.setBrush(QColor(10, 43, 34, 160))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(IVORY, max(1.6, w * 0.014), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy - r * 0.60))
        p.drawLine(QPointF(cx, cy), QPointF(cx + r * 0.46, cy + r * 0.32))
        p.setBrush(IVORY)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), max(1.0, w * 0.012), max(1.0, w * 0.012))

        # ---- mosque dome
        dcx = w * 0.635
        dr = w * 0.108
        dtop = h * (base_f - 0.155)
        dbase = h * (base_f - 0.03)
        p.setBrush(GREEN)
        p.setPen(Qt.NoPen)
        dome = QPainterPath()
        dome.moveTo(dcx - dr, dbase)
        dome.cubicTo(dcx - dr, dtop - dr * 0.55, dcx + dr, dtop - dr * 0.55, dcx + dr, dbase)
        dome.closeSubpath()
        p.drawPath(dome)
        # dome base course
        p.setBrush(GREEN_DARK)
        p.drawRect(QRectF(dcx - dr * 1.18, dbase - h * 0.012, dr * 2.36, h * 0.020))
        # finial
        p.setBrush(GOLD_LIGHT)
        p.drawEllipse(QPointF(dcx, dtop - dr * 0.52), w * 0.010, w * 0.010)

        # crescent above dome
        tcx, tcy = dcx + w * 0.012, dtop - dr * 1.25
        c1 = QPainterPath()
        c1.addEllipse(QPointF(tcx, tcy), w * 0.041, w * 0.041)
        c2 = QPainterPath()
        c2.addEllipse(QPointF(tcx + w * 0.018, tcy - w * 0.006), w * 0.036, w * 0.036)
        p.drawPath(c1.subtracted(c2))

        # ---- minaret
        mx = w * 0.805
        m_base = dbase
        m_top = h * (base_f - 0.31)
        p.setBrush(GREEN_DARK)
        p.drawRect(QRectF(mx - w * 0.022, m_top, w * 0.044, m_base - m_top))
        p.drawRect(QRectF(mx - w * 0.034, m_base - h * 0.035, w * 0.068, h * 0.018))
        p.setBrush(GREEN)
        p.drawEllipse(QPointF(mx, m_top), w * 0.028, w * 0.024)
        p.setBrush(GOLD_LIGHT)
        p.drawEllipse(QPointF(mx, m_top - h * 0.038), w * 0.010, w * 0.011)
        p.setBrush(GREEN)
        p.drawRect(QRectF(mx - w * 0.033, m_top + h * 0.020, w * 0.066, h * 0.010))
        # small side domes
        for sx, rr in ((w * 0.475, 0.032), (w * 0.772, 0.030)):
            p.setBrush(GREEN)
            p.drawEllipse(QPointF(sx, dbase - h * 0.018), w * rr, h * rr * 0.85)

        # ---- subtle horizon line behind mosque
        p.setPen(QPen(QColor(GOLD.red(), GOLD.green(), GOLD.blue(), 120),
                      max(1.0, w * 0.005)))
        p.drawLine(QPointF(w * 0.20, dbase + h * 0.004), QPointF(w * 0.86, dbase + h * 0.004))

    if wordmark:
        p.setPen(IVORY)
        f = QFont("IBM Plex Sans Arabic", 1, QFont.DemiBold)
        f.setPixelSize(int(h * 0.125))
        p.setFont(f)
        p.drawText(QRectF(0, h * 0.725, w, h * 0.13),
                   Qt.AlignHCenter | Qt.AlignVCenter, "مِحراب")
        # gold divider + small diamond
        p.setPen(QPen(QColor(GOLD.red(), GOLD.green(), GOLD.blue(), 210), max(1.0, w * 0.006)))
        y = h * 0.872
        p.drawLine(QPointF(w * 0.27, y), QPointF(w * 0.735, y))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(GOLD))
        p.save()
        p.translate(w * 0.50, y)
        p.rotate(45)
        p.drawRect(QRectF(-w * 0.013, -w * 0.013, w * 0.026, w * 0.026))
        p.restore()
        p.setPen(QColor(GOLD_LIGHT))
        f2 = QFont("IBM Plex Sans Arabic", 1, QFont.Normal)
        f2.setPixelSize(int(h * 0.042))
        p.setFont(f2)
        p.drawText(QRectF(0, h * 0.888, w, h * 0.07),
                   Qt.AlignHCenter | Qt.AlignVCenter, "رفيقك اليومي للصلاة والعبادة")


def render(size: int, path: Path, detailed=True, wordmark=False):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    draw_mark(p, size, size, detailed=detailed, wordmark=wordmark)
    p.end()
    img.save(str(path))
    return path


def make_chime(path: Path):
    sr = 44100
    dur = 1.6
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    sig = np.zeros_like(t)
    for freq, amp, delay in [(880.0, 0.34, 0.0), (1318.5, 0.26, 0.16), (1760.0, 0.14, 0.32)]:
        start = int(delay * sr)
        tt = t[: len(t) - start]
        env = np.exp(-3.2 * tt) * (1 - np.exp(-40 * tt))
        sig[start:] += amp * np.sin(2 * math.pi * freq * tt) * env
    fade = np.ones_like(sig)
    n = int(0.2 * sr)
    fade[-n:] = np.linspace(1, 0, n)
    sig = np.clip(sig * fade, -1, 1)
    stereo = np.stack([sig, sig], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication(sys.argv)
    for f in FONT_DIR.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(f))
    tmp = ASSETS / "_icon_tmp"
    tmp.mkdir(exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256, 512]
    paths = []
    for s in sizes:
        p = tmp / f"icon-{s}.png"
        render(s, p, detailed=(s >= 40), wordmark=False)
        paths.append(p)
    imgs = [Image.open(p).convert("RGBA") for p in paths]
    master = imgs[-1]
    master.save(ASSETS / "icon.ico", format="ICO", sizes=[(s, s) for s in sizes])
    master.save(ASSETS / "icon.png")
    render(1024, ASSETS / "logo.png", detailed=True, wordmark=True)
    render(64, ASSETS / "tray.png", detailed=False)
    make_chime(ASSETS / "audio" / "notify.wav")
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    print("icons + chime generated")


if __name__ == "__main__":
    main()
