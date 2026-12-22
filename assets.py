from pathlib import Path

import pygame

import values

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
PORTRAIT_COLS = 9        # Total columns on bm_32singles.png (col 8 is unused)
PORTRAIT_ACTIVE_COLS = 8 # Columns 0..7 hold IDs 1..32
PORTRAIT_ROWS = 4        # 4 rows x 8 portraits = 32 portraits
BUTTON_COLS = 3
BUTTON_ROWS = 4       # Rows 0..3 for func 0..3
HUD_COLS = 4
HUD_ROWS = 2          # Rows 0..2 for func 4..6
RULEBOX_COLS = 1
RULEBOX_ROWS = 2  # Row 0 (visual row 1): idle, Row 1 (visual row 2): hovered
POINTER_COLS = 1
POINTER_ROWS = 2  # Row 0: idle, Row 1: hovered/second cell

images: dict[str, pygame.Surface] = {}
fonts: dict[str, pygame.font.Font] = {}
audio: dict[str, pygame.mixer.Sound | None] = {}
anchors: dict[str, pygame.Rect] = {}




def slice_pointer(hovered: bool) -> pygame.Surface | None:
    sheet = images.get("pointer")
    if sheet is None:
        return None
    row = 1 if hovered else 0
    return _slice_cell(sheet, col=0, row=row, cols=POINTER_COLS, rows=POINTER_ROWS)

def _resolve_asset_path(image_path: str | Path) -> Path:
    path = Path(image_path)
    if path.is_absolute() or path.exists():
        return path
    return ASSETS_DIR / path


def create_backdrop(
    image_path: str | Path | None = "images/bm_backdrop.png",
    size: tuple[int, int] = (1200, 780),
    fallback_color: tuple[int, int, int] = (30, 35, 45),
) -> pygame.Surface:
    if image_path is None and "backdrop" in images:
        base_img = images["backdrop"]
    elif image_path is not None:
        resolved = _resolve_asset_path(image_path)
        if resolved.exists():
            img = pygame.image.load(str(resolved))
            base_img = img.convert() if pygame.display.get_surface() else img
        elif "backdrop" in images:
            base_img = images["backdrop"]
        else:
            base_img = None
    else:
        base_img = None

    if base_img is not None:
        if base_img.get_size() != size:
            return pygame.transform.smoothscale(base_img, size)
        return base_img.copy()

    backdrop = pygame.Surface(size)
    if pygame.display.get_surface():
        backdrop = backdrop.convert()
    backdrop.fill(fallback_color)
    return backdrop




#### STATIC RECTR POSITIONING #####


def _anchor_image(
    key: str,
    coord_key: str,
    fallback: tuple[int, int] = (600, 414),
    mode: str = "center",
) -> pygame.Rect:
    surf = images[key]
    pos = values.get_coord(coord_key, fallback)
    rect = surf.get_rect()
    setattr(rect, mode, pos)
    anchors[key] = rect
    return rect


def _build_static_anchors(fallback: tuple[int, int] = (600, 414)) -> dict[str, pygame.Rect]:
    anchors.clear()
    # Map asset image keys to coordinate keys in values
    static_map: dict[str, str] = {
        "splash": "center",
        "panel_overlay": "panels",
    }
    for img_key, coord_key in static_map.items():
        if img_key in images:
            _anchor_image(img_key, coord_key, fallback=fallback, mode="center")
    return anchors





########## SLICE SPRITES ################



def _get_state_column(state: list[bool], func: int) -> int:
    is_hovered, is_clicked, is_pressed, is_open = state

    if func in (4, 5):
        if is_pressed:
            return 2 if is_hovered else 3
        return 1 if is_hovered else 0

    if func == 6 and is_open:
        return 1
    if is_clicked:
        return 2
    if is_hovered:
        return 1
    return 0




def _get_sheet_and_row(func: int) -> tuple[pygame.Surface | None, int, int, int]:
    if func < 4:
        return images.get("buttons"), BUTTON_COLS, BUTTON_ROWS, func
    hud_row_map = {4: 0, 5: 1}
    return images.get("hud_buttons"), HUD_COLS, HUD_ROWS, hud_row_map.get(func, 0)


def _slice_cell(sheet: pygame.Surface, col: int, row: int, cols: int, rows: int) -> pygame.Surface:
    cell_w = sheet.get_width() // cols
    cell_h = sheet.get_height() // rows

    row = min(max(row, 0), rows - 1)
    col = min(max(col, 0), cols - 1)

    rect = pygame.Rect(col * cell_w, row * cell_h, cell_w, cell_h)
    return sheet.subsurface(rect).copy()


def slice_button(func: int, state: list[bool]) -> pygame.Surface:


    if func == 6:
        is_hovered, is_clicked, _is_pressed, is_open = state
        if is_clicked or is_open:
            long_surf = images.get("rulebox_long")
            if long_surf is not None:
                return long_surf.copy()

        rulebox_sheet = images.get("rulebox")
        if rulebox_sheet is not None:
            row = 1 if is_hovered else 0
            return _slice_cell(rulebox_sheet, col=0, row=row, cols=RULEBOX_COLS, rows=RULEBOX_ROWS)

    sheet, cols, rows, row = _get_sheet_and_row(func)
    col = _get_state_column(state, func)

    if sheet is None:
        surf = pygame.Surface((120, 48), pygame.SRCALPHA)
        surf.fill((80, 90, 110))
        return surf

    return _slice_cell(sheet, col, row, cols, rows)


def slice_portrait(portrait: int) -> pygame.Surface:
    if not 1 <= portrait <= 32:
        raise ValueError(f"portrait_id must be between 1 and 32, got {portrait}")

    sheet = images.get("portraits")
    if sheet is None:
        surf = pygame.Surface((64, 64), pygame.SRCALPHA)
        surf.fill((90, 170, 210))
        return surf

    idx = portrait - 1
    row = idx // PORTRAIT_ACTIVE_COLS  # 0..3
    col = idx % PORTRAIT_ACTIVE_COLS   # 0..7 (never reaches unused col 8)

    return _slice_cell(sheet, col, row, PORTRAIT_COLS, PORTRAIT_ROWS)









def _load_image(path, fallback_size=(100, 140), fallback_color=(60, 70, 90)):
    if path.exists():
        img = pygame.image.load(str(path))
        return img.convert_alpha() if pygame.display.get_surface() else img
    surf = pygame.Surface(fallback_size, pygame.SRCALPHA)
    surf.fill(fallback_color)
    return surf


def _load_font(path, size):
    if path.exists():
        return pygame.font.Font(str(path), size)
    return pygame.font.SysFont(None, size)


def _load_sound(path):
    if path.exists() and pygame.mixer.get_init():
        return pygame.mixer.Sound(str(path))
    return None


def preload():
    global images, fonts, audio

    images = {
        "splash": _load_image(ASSETS_DIR / "images" / "bm_splash.png", (800, 600), (25, 30, 45)),
        "backdrop": _load_image(ASSETS_DIR / "images" / "bm_backdrop.png", (1200, 780), (45, 55, 80)),
        "pointer": _load_image(ASSETS_DIR / "images" / "bm_pointer.png", (80, 160), (90, 170, 210)),
        "portraits": _load_image(ASSETS_DIR / "images" / "bm_32singles.png", (80, 160), (90, 170, 210)),
        "icons": _load_image(ASSETS_DIR / "images" / "bm_icon_heart.png", (80, 160), (90, 170, 210)),
        "lips": _load_image(ASSETS_DIR / "images" / "bm_icon_lips.png", (80, 160), (90, 170, 210)),
        "buttons": _load_image(ASSETS_DIR / "images" / "bm_buttons.png", (80, 160), (90, 170, 210)),
        "hud_buttons": _load_image(ASSETS_DIR / "images" / "bm_hud_buttons.png", (80, 160), (90, 170, 210)),
        "title_card": _load_image(ASSETS_DIR / "images" / "bm_titlecard.png", (80, 160), (90, 170, 210)),
        "panel_overlay": _load_image(ASSETS_DIR / "images" / "bm_panel_overlay.png", (80, 160), (90, 170, 210)),
        "loscorebox": _load_image(ASSETS_DIR / "images" / "bm_loscore.png", (80, 160), (90, 170, 210)),
        "rulebox": _load_image(ASSETS_DIR / "images" / "bm_rulebox.png", (80, 160), (90, 170, 210)),
        "rulebox_long": _load_image(ASSETS_DIR / "images" / "bm_rulebox_long.png", (80, 160), (90, 170, 210)),
    }
    _build_static_anchors()

    fonts = {
        "ui": _load_font(ASSETS_DIR / "fonts" / "FunBlob.ttf", 28),
        "gametext": _load_font(ASSETS_DIR / "fonts" / "Audex-Regular.ttf", 26),
        "gametext_small": _load_font(ASSETS_DIR / "fonts" / "Audex-Regular.ttf", 16),
    }

    audio = {
        "bgm": _load_sound(ASSETS_DIR / "audio" / "bm_bgm.mp3"),
        "click": _load_sound(ASSETS_DIR / "audio" / "bm_click.ogg"),
        "badkiss": _load_sound(ASSETS_DIR / "audio" / "bm_badkiss.ogg"),
        "card": _load_sound(ASSETS_DIR / "audio" / "bm_card.ogg"),
        "goodkiss": _load_sound(ASSETS_DIR / "audio" / "bm_goodkiss.ogg"),
        "match": _load_sound(ASSETS_DIR / "audio" / "bm_match.ogg"),
        "pointer": _load_sound(ASSETS_DIR / "audio" / "bm_pointer.ogg"),
        "scene": _load_sound(ASSETS_DIR / "audio" / "bm_scene.ogg"),
        "snapback": _load_sound(ASSETS_DIR / "audio" / "bm_snapback.ogg"),
        "win": _load_sound(ASSETS_DIR / "audio" / "bm_win.ogg"),
        "wrongmatch": _load_sound(ASSETS_DIR / "audio" / "bm_wrongmatch.ogg"),
        "kissing" : _load_sound(ASSETS_DIR / "audio" / "bm_kissing.ogg")
    }

    return {
        "images": images,
        "fonts": fonts,
        "audio": audio,
    }
