import math

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


class PetAnimation:
    """Animate the original PNG with overlays in its native pixel coordinates."""

    BLINKS = (2.8, 6.3, 6.7, 10.8)
    BLINK_CYCLE = 13.5
    BLINK_SECONDS = 0.24
    HAIR_DEPTH = 185
    HAIR_STEPS = 6
    HAIR_SWAY = 25

    def __init__(self, image):
        self.image = image
        self.closed_eye = QPainterPath(QPointF(423, 424))
        self.closed_eye.cubicTo(446, 429, 466, 414, 488, 419)
        self.closed_eye.cubicTo(499, 394, 502, 422, 509, 428)
        self.closed_eye.cubicTo(544, 438, 568, 465, 563, 506)
        self.closed_eye.cubicTo(558, 505, 554, 500, 553, 499)
        self.closed_eye.cubicTo(552, 520, 535, 541, 509, 542)
        self.closed_eye.cubicTo(485, 535, 466, 527, 447, 531)
        self.closed_eye.lineTo(449, 525)
        self.closed_eye.cubicTo(436, 509, 434, 499, 433, 489)
        self.closed_eye.cubicTo(429, 471, 411, 446, 423, 424)
        self.closed_eye.closeSubpath()

        self.lid = QPainterPath(QPointF(432, 469))
        self.lid.cubicTo(459, 505, 506, 527, 549, 491)
        self.lid.moveTo(434, 483)
        self.lid.quadTo(443, 483, 450, 488)
        self.lid.moveTo(532, 502)
        self.lid.quadTo(549, 502, 558, 494)

        self.skin = QLinearGradient(452, 423, 519, 535)
        self.skin.setColorAt(0, QColor('#f3b9c5'))
        self.skin.setColorAt(0.4, QColor('#f8d2d0'))
        self.skin.setColorAt(1, QColor('#fce8e5'))

        self.phone_screen = QPainterPath(QPointF(730, 593))
        self.phone_screen.cubicTo(741, 574, 752, 544, 770, 542)
        self.phone_screen.cubicTo(786, 539, 802, 547, 796, 564)
        self.phone_screen.quadTo(792, 577, 773, 606)
        self.phone_screen.quadTo(757, 596, 730, 593)
        self.phone_screen.closeSubpath()

        self.phone_glow = QLinearGradient(754, 598, 786, 544)
        self.phone_glow.setColorAt(0, QColor(125, 157, 255, 35))
        self.phone_glow.setColorAt(0.44, QColor(157, 231, 255, 125))
        self.phone_glow.setColorAt(1, QColor(230, 222, 255, 155))

        self.phone_heart = QPainterPath(QPointF(761, 588))
        self.phone_heart.cubicTo(749, 572, 756, 552, 768, 556)
        self.phone_heart.quadTo(772, 559, 769, 569)
        self.phone_heart.cubicTo(778, 558, 789, 558, 786, 567)
        self.phone_heart.quadTo(781, 577, 761, 588)

    def resize(self, height):
        self.base = self.image.scaledToHeight(height * 2, Qt.SmoothTransformation)
        self.hair_frames = {0: self.base}

    def hair_frame(self, sway):
        step = round(sway * self.HAIR_STEPS)
        if step not in self.hair_frames:
            frame = QPixmap(self.base.size())
            frame.fill(Qt.transparent)
            width, height = frame.width(), frame.height()
            depth = round(self.HAIR_DEPTH * height / self.image.height())
            shift = step / self.HAIR_STEPS * self.HAIR_SWAY * width / self.image.width()

            # Move the top of the hair more than the roots while retaining the PNG's alpha.
            painter = QPainter(frame)
            for row in range(depth):
                offset = round(shift * (1 - row / depth) ** 2)
                painter.drawPixmap(offset, row, self.base, 0, row, width, 1)
            painter.drawPixmap(0, depth, self.base, 0, depth, width, height - depth)
            painter.end()
            self.hair_frames[step] = frame
        return self.hair_frames[step]

    def draw(self, painter, target, now, call_elapsed, dragging):
        sway = 0 if dragging else math.sin(now * 2.35 + 0.7)
        frame = self.hair_frame(sway)
        painter.drawPixmap(target, frame, QRectF(frame.rect()))

        cycle = now % self.BLINK_CYCLE
        blink = 0
        for start in self.BLINKS:
            phase = (cycle - start) / self.BLINK_SECONDS
            if 0 < phase < 1:
                blink = min(1, 1.35 * math.sin(math.pi * phase))
                break

        glow = 0
        if 0 <= call_elapsed < 1.8:
            fade = min(1, call_elapsed / 0.12, (1.8 - call_elapsed) / 0.48)
            glow = fade * (0.65 + 0.35 * math.cos(call_elapsed * 10))
        if not blink and not glow:
            return

        painter.save()
        painter.translate(target.topLeft())
        painter.scale(target.width() / self.image.width(), target.height() / self.image.height())
        if blink:
            painter.setOpacity(blink)
            painter.fillPath(self.closed_eye, self.skin)
            painter.strokePath(self.lid, QPen(QColor('#291b39'), 10, Qt.SolidLine, Qt.RoundCap))
        if glow:
            painter.setOpacity(glow)
            painter.fillPath(self.phone_screen, self.phone_glow)
            painter.strokePath(self.phone_heart, QPen(QColor('#e5fcff'), 5, Qt.SolidLine, Qt.RoundCap))
        painter.restore()
