from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QImage, QPainter

from lightbrowse.agent_loop import Observation
from scripts.d1_visual_action_smoke import _fixture_capture_ready


def _observation(image: QImage | None) -> Observation:
    if image is None:
        return Observation("obs", "https://fixture.lightbrowse.test/")
    buffer = QBuffer()
    assert buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    return Observation("obs", "https://fixture.lightbrowse.test/", screenshot=bytes(buffer.data()))


def _fixture_image(*, target: str = "top-right") -> QImage:
    image = QImage(1000, 700, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    if target != "absent":
        target_rect = {
            "top-right": (760, 60, 120, 120),
            "bottom-left": (100, 480, 120, 120),
            "center": (440, 260, 120, 120),
        }[target]
        painter.fillRect(*target_rect, QColor("#ffd400"))
    painter.fillRect(8, 8, 10, 10, QColor("#101010"))
    painter.end()
    return image


def test_visual_smoke_stops_before_d1_when_capture_is_missing():
    ready, error = _fixture_capture_ready(_observation(None), "top-right")

    assert not ready
    assert "D1 was not called" in error


def test_visual_smoke_stops_before_d1_when_capture_is_not_an_image():
    observation = Observation("obs", "https://fixture.lightbrowse.test/", screenshot=b"not an image")

    ready, error = _fixture_capture_ready(observation, "top-right")

    assert not ready
    assert "undecodable" in error


def test_visual_smoke_requires_the_expected_target_pixel():
    ready, error = _fixture_capture_ready(_observation(_fixture_image()), "top-right")
    wrong_position, position_error = _fixture_capture_ready(
        _observation(_fixture_image()), "bottom-left"
    )

    assert ready and error is None
    assert not wrong_position
    assert "not rendered" in position_error


def test_visual_smoke_accepts_rendered_absent_target_fixture():
    ready, error = _fixture_capture_ready(_observation(_fixture_image(target="absent")), "absent")

    assert ready and error is None
