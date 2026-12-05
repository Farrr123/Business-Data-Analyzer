"""Crisp minimalist stroke SVG icons and vector app icon rendered via QSvgRenderer."""

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Clean 24x24 monochrome stroke SVG inner bodies (Lucide / SF-inspired).
_SVG_PATHS: dict[str, str] = {
    "upload": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/>'
        '<line x1="12" y1="3" x2="12" y2="15"/>'
    ),
    "shield-check": (
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
        '<path d="m9 12 2 2 4-4"/>'
    ),
    "pie-chart": (
        '<path d="M21.21 15.89A10 10 0 1 1 8 2.83"/>'
        '<path d="M22 12A10 10 0 0 0 12 2v10z"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" y1="15" x2="12" y2="3"/>'
    ),
    "play": '<polygon points="6 4 20 12 6 20 6 4"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "arrow-right": (
        '<line x1="5" y1="12" x2="19" y2="12"/>'
        '<polyline points="12 5 19 12 12 19"/>'
    ),
    "chevron-down": '<polyline points="6 9 12 15 18 9"/>',
    "chevron-right": '<polyline points="9 18 15 12 9 6"/>',
    "search": (
        '<circle cx="11" cy="11" r="8"/>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65"/>'
    ),
    "folder-open": (
        '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5'
        'l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2'
        'h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>'
    ),
    "external-link": (
        '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
        '<polyline points="15 3 21 3 21 9"/>'
        '<line x1="10" y1="14" x2="21" y2="3"/>'
    ),
    "alert-triangle": (
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16'
        'a2 2 0 0 0 1.73-3Z"/>'
        '<line x1="12" y1="9" x2="12" y2="13"/>'
        '<line x1="12" y1="17" x2="12.01" y2="17"/>'
    ),
    "check-circle": (
        '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>'
        '<polyline points="22 4 12 14.01 9 11.01"/>'
    ),
    "x": (
        '<line x1="18" y1="6" x2="6" y2="18"/>'
        '<line x1="6" y1="6" x2="18" y2="18"/>'
    ),
    "file-spreadsheet": (
        '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<path d="M8 13h2"/><path d="M8 17h2"/>'
        '<path d="M14 13h2"/><path d="M14 17h2"/>'
    ),
}

_APP_ICON_SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect x="4" y="4" width="56" height="56" rx="14" fill="#1B2A4A"/>
  <rect x="15" y="34" width="8" height="16" rx="2.5" fill="#5EA3D8"/>
  <rect x="28" y="24" width="8" height="26" rx="2.5" fill="#FFFFFF"/>
  <rect x="41" y="14" width="8" height="36" rx="2.5" fill="#34D399"/>
</svg>"""

_PIXMAP_CACHE: dict[tuple[str, str, int, float, float], QPixmap] = {}
_APP_ICON_CACHE: list[QIcon] = []


def _build_svg_xml(name: str, color: str, stroke_width: float = 2.0) -> bytes:
    body = _SVG_PATHS.get(name)
    if body is None:
        raise KeyError(f"Unknown SVG icon name: '{name}'")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="{stroke_width}" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</svg>'
    )
    return svg.encode("utf-8")


def svg_pixmap(
    name: str,
    color: str = "#526075",
    size: int = 16,
    *,
    dpr: float = 2.0,
    stroke_width: float = 2.0,
) -> QPixmap:
    """Render a crisp HiDPI QPixmap from a named monochrome SVG stroke icon."""
    cache_key = (name, color, size, dpr, stroke_width)
    cached = _PIXMAP_CACHE.get(cache_key)
    if cached is not None:
        return cached

    px_size = max(1, round(size * dpr))
    image = QImage(px_size, px_size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    renderer = QSvgRenderer(QByteArray(_build_svg_xml(name, color, stroke_width)))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0.0, 0.0, float(px_size), float(px_size)))
    painter.end()

    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(dpr)
    _PIXMAP_CACHE[cache_key] = pixmap
    return pixmap


def svg_icon(
    name: str,
    color: str = "#526075",
    size: int = 16,
    *,
    stroke_width: float = 2.0,
) -> QIcon:
    """Create a QIcon backed by a crisp HiDPI SVG pixmap."""
    icon = QIcon()
    pix = svg_pixmap(name, color=color, size=size, dpr=2.0, stroke_width=stroke_width)
    icon.addPixmap(pix, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pix, QIcon.Mode.Active, QIcon.State.Off)
    return icon


def create_app_icon() -> QIcon:
    """Build a multi-resolution vector application icon for Windows/macOS/Linux."""
    if _APP_ICON_CACHE:
        return _APP_ICON_CACHE[0]

    renderer = QSvgRenderer(QByteArray(_APP_ICON_SVG))
    icon = QIcon()
    for px in (16, 24, 32, 48, 64, 128):
        img = QImage(px, px, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter, QRectF(0.0, 0.0, float(px), float(px)))
        painter.end()
        icon.addPixmap(QPixmap.fromImage(img))

    _APP_ICON_CACHE.append(icon)
    return icon


def nav_icon_size(size: int = 16) -> QSize:
    """Return standard QSize for sidebar/button icons."""
    return QSize(size, size)
