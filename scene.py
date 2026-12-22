import json
from pathlib import Path

import pygame

import assets
import debug
import entities
import flow
import values
from entities import Button


FUNC_QUIT = 0
FUNC_RETURN = 1
FUNC_PLAY = 2
FUNC_REPLAY = 3
FUNC_BGM = 5
FUNC_SFX = 4
FUNC_RULES = 6
HUD_FUNCS = {FUNC_BGM, FUNC_SFX}  # 4: sfx, 5: bgm
_HUD_SCALE = 2.0


def _scale_hud_surface(surf: pygame.Surface, func: int) -> pygame.Surface:
    if func not in HUD_FUNCS:
        return surf
    w = max(1, int(round(surf.get_width() * _HUD_SCALE)))  # noqa: RUF046
    h = max(1, int(round(surf.get_height() * _HUD_SCALE)))  # noqa: RUF046
    return pygame.transform.scale(surf, (w, h))


def _make_button(
    func: int,
    coord_key: str,
    fallback: tuple[int, int] = (0, 0),
    scene_id: int = 0,
) -> Button:
    pos = values.get_coord(coord_key, fallback)

    state = [False, False, False, False]
    if func in HUD_FUNCS:
        state = [False, False, True, False]

    sprite = assets.slice_button(func, state)
    if sprite is None:
            sprite = pygame.Surface((120, 48), pygame.SRCALPHA)
            sprite.fill((80, 90, 110))

    sprite = _scale_hud_surface(sprite, func)

    rect = sprite.get_rect(midtop=pos) if func == FUNC_RULES else sprite.get_rect(center=pos)
    btn = Button(func=func, pos=pos, scene_id=scene_id, surf=sprite, rect=rect)
    btn.state = list(state)
    btn.needs_refresh = False
    return btn


def _read_loscore_value(game_state) -> int:
    raw = getattr(game_state, "loscore", None)
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw

    loscore_path = getattr(
        game_state, "loscore_path", Path(__file__).resolve().parent / "loscore.json"
    )
    if Path(loscore_path).exists():
        try:
            data = json.loads(Path(loscore_path).read_text(encoding="utf-8"))
            if isinstance(data, dict):
                val = data.get("loscore")
                if isinstance(val, int) and not isinstance(val, bool):
                    return val
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass

    return 99


############ CAROUSEL & TEXT HELPERS ############
_CAROUSEL_BOX_W = 332
_CAROUSEL_BOX_COLOR = (48, 36, 98, 180)  # indigo, ~180 alpha, no border
_CAROUSEL_PAD_Y = 2
_CAROUSEL_GAP_Y = 2


def _carousel_clear(game_state) -> None:
    game_state.text_carousel = [None, None, None, None]
    game_state.text_cursor = 0


def _carousel_set(
    game_state,
    text: str,
    line: str = "textN",
    *,
    font_key: str = "gametext",
    color: tuple[int, int, int] = (245, 245, 250),
    anchor: str = "center",
    runs: list[tuple[str, tuple[int, int, int]]] | None = None,
) -> None:
    slots: list[dict[str, object] | None] = getattr(game_state, "text_carousel", None)  # type: ignore[assignment]
    if not isinstance(slots, list) or len(slots) != 4:
        slots = [None, None, None, None]
        game_state.text_carousel = slots

    resolved_runs: list[tuple[str, tuple[int, int, int]]] = (
        list(runs) if runs is not None else [(str(text), color)]
    )

    entry: dict[str, object] = {
        "text": str(text),
        "runs": resolved_runs,
        "font_key": font_key,
        "color": color,
        "anchor": anchor,
    }

    if line in ("text1", "text2", "text3", "text4"):
        idx = int(line[-1]) - 1
        slots[idx] = entry
        game_state.text_cursor = min(max(game_state.text_cursor, idx + 1), 4)
        return

    cursor = getattr(game_state, "text_cursor", 0)
    if cursor < 4:
        slots[cursor] = entry
        game_state.text_cursor = cursor + 1
    else:
        slots[3] = slots[2]
        slots[2] = slots[1]
        slots[1] = slots[0]
        slots[0] = entry
        game_state.text_cursor = 1


def _carousel_draw(screen: pygame.Surface, game_state) -> None:
    slots = getattr(game_state, "text_carousel", None)
    if not isinstance(slots, list):
        return

    white = (245, 245, 250)
    rendered_rows: list[tuple[int, pygame.Surface, str, tuple[int, int]]] = []
    max_box_h = 0

    for idx, entry in enumerate(slots):
        if entry is None:
            continue

        font_key = str(entry.get("font_key", "gametext"))
        fallback_color = entry.get("color", white)
        default_color = fallback_color if isinstance(fallback_color, tuple) else white
        anchor = str(entry.get("anchor", "center"))
        active_font = assets.fonts.get(font_key) or assets.fonts.get("ui") or pygame.font.SysFont(None, 26)

        raw_runs = entry.get("runs")
        if isinstance(raw_runs, list) and raw_runs:
            segments: list[tuple[str, tuple[int, int, int]]] = [
                (str(seg_text), seg_color if isinstance(seg_color, tuple) else default_color)
                for seg_text, seg_color in raw_runs
            ]
        else:
            segments = [(str(entry.get("text", "")), default_color)]

        line_surf = _render_text_runs(active_font, segments)
        max_h = line_surf.get_height()

        coord = values.get_coord(f"text{idx + 1}", (600, 360 + idx * 30))
        rendered_rows.append((idx, line_surf, anchor, coord))
        max_box_h = max(max_box_h, max_h + _CAROUSEL_PAD_Y * 2)

    if not rendered_rows:
        return

    step_y = max_box_h + _CAROUSEL_GAP_Y
    base_y = rendered_rows[0][3][1]
    box_surf = pygame.Surface((_CAROUSEL_BOX_W, max_box_h), pygame.SRCALPHA)
    box_surf.fill(_CAROUSEL_BOX_COLOR)

    for idx, line_surf, anchor, pos in rendered_rows:
        center_x = int(round(pos[0]))  # noqa: RUF046
        coord_y = int(round(pos[1]))  # noqa: RUF046
        target_y = base_y + idx * step_y if idx > 0 and coord_y - base_y < step_y else coord_y

        bg_rect = box_surf.get_rect(center=(center_x, target_y))
        screen.blit(box_surf, bg_rect)

        text_rect = line_surf.get_rect(**{anchor: (center_x, target_y)})
        screen.blit(line_surf, text_rect)


def _slice_strip_cell(sheet: pygame.Surface | None, cell_1based: int, cols: int) -> pygame.Surface | None:
    if sheet is None or cols <= 0:
        return None
    idx = min(max(cell_1based - 1, 0), cols - 1)
    cell_w = sheet.get_width() // cols
    rect = pygame.Rect(idx * cell_w, 0, cell_w, sheet.get_height())
    return sheet.subsurface(rect).copy()


def _kiss_overlays_draw(screen: pygame.Surface, game_state) -> None:
    hearts = getattr(game_state, "kiss_hearts", None) or {}
    deck_cards = getattr(getattr(game_state, "deck", None), "deck", {}) or {}
    heart_sheet = assets.images.get("icons")
    for card_id, cell in hearts.items():
        card = deck_cards.get(card_id)
        surf = _slice_strip_cell(heart_sheet, cell, 6)
        if card is not None and surf is not None and hasattr(card, "rect"):
            screen.blit(surf, (card.rect.x - 12, card.rect.y - 12))

    lips_cell = getattr(game_state, "kiss_lips_cell", None)
    if lips_cell is not None:
        lips_surf = _slice_strip_cell(assets.images.get("lips"), lips_cell, 2)
        if lips_surf is not None:
            pos = values.get_coord("center", (600, 414))
            screen.blit(lips_surf, lips_surf.get_rect(center=pos))


def _panel_lock_icons_draw(screen: pygame.Surface, game_state) -> None:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    states = getattr(panel, "states", None)
    if not isinstance(slots, list) or not isinstance(states, list):
        return

    surf = _slice_strip_cell(assets.images.get("icons"), 1, 6)
    if surf is None:
        return

    for r_idx, row in enumerate(slots):
        if r_idx >= len(states) or states[r_idx] != 2 or not isinstance(row, list):
            continue
        for card in row:
            if card is not None and hasattr(card, "rect"):
                screen.blit(surf, (card.rect.x - 12, card.rect.y - 12))


def _win_text1_icons_draw(screen: pygame.Surface, game_state) -> None:
    if getattr(game_state, "scene_id", None) != 3:
        return
    if not getattr(game_state, "win_icons_active", False):
        return
    icon_surf = _slice_strip_cell(assets.images.get("icons"), 4, 6)  # cell 4: Plain
    if icon_surf is None:
        return
    t1_x, t1_y = values.get_coord("text1", (600, 360))
    half_box = _CAROUSEL_BOX_W // 2
    pad_x = 8
    screen.blit(
        icon_surf,
        icon_surf.get_rect(midright=(int(t1_x) - half_box - pad_x, int(t1_y))),
    )
    screen.blit(
        icon_surf,
        icon_surf.get_rect(midleft=(int(t1_x) + half_box + pad_x, int(t1_y))),
    )


def load(scene_id, game_state):
    game_state.scene_id = scene_id
    game_state.buttons.clear()
    game_state.rules_open = False
    game_state.rolldown_progress = 0.0
    game_state.rolldown_open = False
    _carousel_clear(game_state)
    if scene_id != 3:
        game_state.win_icons_active = False

    if not game_state.hud_buttons:
        sfx_btn = _make_button(FUNC_SFX, "sfx_button", (1158, 20), scene_id)
        bgm_btn = _make_button(FUNC_BGM, "bgm_button", (1174, 20), scene_id)
        game_state.hud_buttons = {
            sfx_btn: [False, False, True, False],
            bgm_btn: [False, False, True, False],
        }

    if scene_id == 1:
        play_btn = _make_button(FUNC_PLAY, "center_button", (600, 670), scene_id)
        rules_btn = _make_button(FUNC_RULES, "rulebox", (160, 136), scene_id)
        quit_btn = _make_button(FUNC_QUIT, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {
            play_btn: [False, False, False, False],
            rules_btn: [False, False, False, False],
            quit_btn: [False, False, False, False],
        }

        game_state.title_card = assets.images["title_card"]
        game_state.title_rect = game_state.title_card.get_rect(
            center=values.get_coord("title_card", (600, 320))
        )

        loscore_coord = values.get_coord("loscorebox", values.get_coord("loscore", (160, 54)))
        base_x, base_y = loscore_coord
        box_surf = assets.images.get("loscorebox") or assets.images.get("loscore")
        game_state.loscore_surf = box_surf
        game_state.loscore_rect = (
            box_surf.get_rect(center=(int(round(base_x)), int(round(base_y))))  # noqa: RUF046
            if box_surf is not None
            else None
        )
        game_state.loscore_text_pos = (int(round(base_x)), int(round(base_y)) + 20)  # noqa: RUF046
        game_state.loscore_value = _read_loscore_value(game_state)


    elif scene_id == 2:
        game_state.splash = assets.images["splash"]
        return_btn = _make_button(FUNC_RETURN, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {return_btn: [False, False, False, False]}

        if getattr(game_state, "pointer", None) is None:
            game_state.pointer = entities.Pointer()

        if (
            getattr(game_state, "kiss_phase", None) is None
            and getattr(game_state, "flow_kind", None) != "rollin"
            and not getattr(game_state, "rollin_completed", False)
        ):
            game_state.rollin_revealed_ids = set()
            game_state.pointer_visible = False
            flow.start_scene2_rollin(game_state)




    elif scene_id == 3:
        game_state.splash = assets.images["splash"]
        replay_btn = _make_button(FUNC_REPLAY, "center_button", (600, 670), scene_id)
        quit_btn = _make_button(FUNC_QUIT, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {
            replay_btn: [False, False, False, False],
            quit_btn: [False, False, False, False],
        }
        flow.start_win_roll(game_state)


def _refresh_button(btn, state) -> None:
    if not isinstance(state, list) or len(state) < 4:
        return
    if getattr(btn, "needs_refresh", False) or getattr(btn, "state", None) != state:
        anchor = btn.rect.midtop if btn.func == FUNC_RULES else btn.rect.center
        btn.state = list(state)
        sliced = assets.slice_button(btn.func, state)
        if sliced is not None:
            sliced = _scale_hud_surface(sliced, btn.func)
            btn.image = sliced
            btn.surf = sliced
            btn.rect = (
                btn.image.get_rect(midtop=anchor)
                if btn.func == FUNC_RULES
                else btn.image.get_rect(center=anchor)
            )
        btn.needs_refresh = False


################## UPDATE SCENE ######################

def update(dt: float, game_state) -> None:
    if game_state.scene_id == 1 and hasattr(game_state, "rolldown_progress"):
        target = 1.0 if getattr(game_state, "rules_open", False) else 0.0
        speed = 6.0
        if game_state.rolldown_progress < target:
            game_state.rolldown_progress = min(
                target, game_state.rolldown_progress + speed * dt
            )
        elif game_state.rolldown_progress > target:
            game_state.rolldown_progress = max(
                target, game_state.rolldown_progress - speed * dt
            )

    for btn, state in game_state.buttons.items():
        _refresh_button(btn, state)

    for btn, state in game_state.hud_buttons.items():
        _refresh_button(btn, state)


GOLD_COLOR = (255, 220, 90)
BLUE_COLOR = (90, 175, 255)


def active_hilite(screen: pygame.Surface, game_state) -> None:
    hovered = getattr(game_state, "hovered_card", None) or getattr(game_state, "selected_card", None)
    kiss_phase = getattr(game_state, "kiss_phase", None)

    if kiss_phase is not None:
        snap_spinner, snap_pointed = getattr(game_state, "kiss_snapshot", (None, None))
        spinner = snap_spinner
        pointed = snap_pointed
    else:
        pointed = getattr(game_state, "pointed_card", None)
        spinner = getattr(game_state, "current_spinner", None)

    blue = (80, 175, 255)
    gold = (255, 220, 90)

    for card in (spinner, pointed):
        if card is not None and card is not hovered and hasattr(card, "rect"):
            pygame.draw.rect(screen, blue, card.rect.inflate(6, 6), width=3)

    if hovered is not None and hasattr(hovered, "rect") and kiss_phase is None:
        pygame.draw.rect(screen, gold, hovered.rect.inflate(6, 6), width=3)


def _set_spinner_text1(game_state, spinner) -> None:
    if spinner is None:
        return
    s_name = getattr(spinner, "name", "")
    white = (245, 245, 250)
    _carousel_set(
        game_state,
        f"{s_name} is the spinner.",
        "text1",
        color=white,
        runs=[(s_name, BLUE_COLOR), (" is the spinner.", white)],
    )


def _set_autosolve_text1(game_state) -> None:
    white = (245, 245, 250)
    _carousel_set(
        game_state,
        "Locked, awaiting resolution",
        "text1",
        font_key="gametext",
        color=white,
        runs=[("Locked, awaiting resolution", white)],
    )


def pointer_spinner(screen: pygame.Surface, game_state) -> None:
    if getattr(game_state, "kiss_phase", None) is not None:
        return

    pointer = getattr(game_state, "pointer", None)
    if pointer is None or not hasattr(pointer, "rect"):
        return

    is_active = (
        bool(getattr(pointer, "hovered", False))
        and not getattr(pointer, "spinning", False)
        and not getattr(game_state, "input_locked", False)
    )
    cell_surf = assets.slice_pointer(is_active)
    if cell_surf is None:
        return

    angle = float(getattr(pointer, "angle", 0.0)) % 360.0
    rotated = pygame.transform.rotozoom(cell_surf, -angle, 1.0) if angle else cell_surf
    display_rect = rotated.get_rect(center=pointer.rect.center)
    screen.blit(rotated, display_rect)

    if not getattr(pointer, "spinning", False) and not getattr(game_state, "input_locked", False):
        pointer.display_rect = display_rect


def button_state(screen: pygame.Surface, button, state) -> None:
    surf = getattr(button, "surf", None) or getattr(button, "image", None)
    if surf is None:
        surf = assets.slice_button(getattr(button, "func", 0), state)
    if surf is not None:
        screen.blit(surf, button.rect)


def panel_slots_draw(screen: pygame.Surface, game_state) -> None:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    if not isinstance(slots, list):
        return

    slot_w = 72
    slot_h = 72
    step_x = 78

    slot_surf = pygame.Surface((slot_w, slot_h), pygame.SRCALPHA)
    pygame.draw.rect(
        slot_surf,
        (35, 42, 58, 136),
        slot_surf.get_rect(),
        border_radius=6,
    )

    for r_idx, row in enumerate(slots):
        if not isinstance(row, list):
            continue
        base_x, base_y = values.get_coord(f"panel{r_idx + 1}", (200 + r_idx * 266, 75))
        for c_idx, _cell in enumerate(row):
            offset_x = int(round((c_idx - 0.5) * step_x))  # noqa: RUF046
            rect = slot_surf.get_rect(
                center=(int(round(base_x)) + offset_x, int(round(base_y)))  # noqa: RUF046
            )
            screen.blit(slot_surf, rect)





def cards_draw(screen: pygame.Surface, game_state) -> None:
    deck = getattr(game_state, "deck", None)
    cards = getattr(deck, "deck", deck)
    if isinstance(cards, dict):
        card_list = list(cards.values())
    elif cards is not None:
        card_list = list(cards)
    else:
        card_list = []

    selected = getattr(game_state, "selected_card", None)
    for card in card_list:
        if card is selected:
            continue
        surf = getattr(card, "surf", None) or getattr(card, "image", None)
        if surf is not None and hasattr(card, "rect"):
            screen.blit(surf, card.rect)
            _draw_card_name_tag(screen, card)

    if selected is not None:
        surf = getattr(selected, "surf", None) or getattr(selected, "image", None)
        if surf is not None and hasattr(selected, "rect"):
            screen.blit(surf, selected.rect)
            _draw_card_name_tag(screen, selected)


def draw_text(
    screen: pygame.Surface,
    text: str,
    pos: tuple[int, int] | str = "center",
    *,
    font_key: str = "ui",
    color: tuple[int, int, int] = (245, 245, 250),
    anchor: str = "center",
    entity=None,
    fallback_pos: tuple[int, int] = (600, 414),
) -> None:
    active_font = assets.fonts.get(font_key) or assets.fonts.get("ui") or pygame.font.SysFont(None, 28)

    if isinstance(pos, str):
        resolved_pos = values.get_coord(pos, fallback_pos)
    else:
        resolved_pos = pos

    if entity is not None:
        text = getattr(entity, "name", text)
        if isinstance(pos, str) and pos not in values.COORD:
            resolved_pos = (
                getattr(entity, "posx", resolved_pos[0]),
                getattr(entity, "posy", resolved_pos[1]),
            )

    rendered = active_font.render(str(text), True, color)
    rect = rendered.get_rect(**{anchor: resolved_pos})
    screen.blit(rendered, rect)


def _render_text_runs(
    font: pygame.font.Font,
    runs: list[tuple[str, tuple[int, int, int]]],
) -> pygame.Surface:
    surfs = [font.render(text, True, color) for text, color in runs]
    width = max(1, sum(s.get_width() for s in surfs))
    height = max((s.get_height() for s in surfs), default=font.get_height())
    out = pygame.Surface((width, height), pygame.SRCALPHA)
    pen_x = 0
    for surf in surfs:
        out.blit(surf, (pen_x, (height - surf.get_height()) // 2))
        pen_x += surf.get_width()
    return out


def _draw_rulebox_content(screen: pygame.Surface, rules_rect: pygame.Rect) -> None:
    font = assets.fonts.get("gametext_small") or assets.fonts.get("ui") or pygame.font.SysFont(None, 16)
    white = (245, 245, 250)
    blue = BLUE_COLOR
    green = (80, 220, 120)
    red = (235, 85, 85)

    icon_sheet = assets.images.get("icons")
    icon_locked = _slice_strip_cell(icon_sheet, 1, 6)  # cell 1: Locked
    icon_bad = _slice_strip_cell(icon_sheet, 2, 6)     # cell 2: Bad
    icon_good = _slice_strip_cell(icon_sheet, 3, 6)    # cell 3: Good
    icon_plain = _slice_strip_cell(icon_sheet, 4, 6)   # cell 4: plain

    gap_h = max(6, font.get_linesize() // 2)
    pad_x = 6
    line_gap = 2

    entries = [
        ([("GOAL:", blue)], icon_plain, icon_plain),
        ([("Solve 4 pairs with lowest tally", white)], None, None),
        None,
        ([("Spin the bottle for clues: ", blue), (f"+{values.INC_SPIN}", red)], None, None),
        ([("The resulting kiss will be:", white)], None, None),
        None,
        ([("GOOD KISS", green), (":", white)], icon_good, None),
        ([("A potential match (Out of 3)", white)], None, None),
        None,
        ([("BAD KISS", red)], icon_bad, None),
        ([("Not a potential match", white)], None, None),
        None,
        ([("Drag portraits in panel to solve:", blue)], None, None),
        None,
        ([("If it's NOT a match: ", white), (f"+{values.INC_GUESS}", red)], None, None),
        ([("If it's a match: Pair is locked", white)], None, icon_locked),
        None,
        ([("Each round is fully randomized", white)], None, None),
        ([("Each character likes 3 others", white)], None, None),
        ([("But only one is mutual", white)], None, None),
    ]

    built = []
    total_h = 0
    for entry in entries:
        if entry is None:
            total_h += gap_h
            continue
        runs, left_ico, right_ico = entry
        text_surf = _render_text_runs(font, runs)
        row_h = max(
            text_surf.get_height(),
            left_ico.get_height() if left_ico is not None else 0,
            right_ico.get_height() if right_ico is not None else 0,
        )
        built.append((text_surf, left_ico, right_ico, row_h))
        total_h += row_h + line_gap
    if built:
        total_h -= line_gap

    cursor_y = rules_rect.centery - total_h // 2
    entry_idx = 0
    for entry in entries:
        if entry is None:
            cursor_y += gap_h
            continue
        text_surf, left_ico, right_ico, row_h = built[entry_idx]
        entry_idx += 1
        row_center_y = cursor_y + row_h // 2

        text_rect = text_surf.get_rect(center=(rules_rect.centerx, row_center_y))
        screen.blit(text_surf, text_rect)

        if left_ico is not None:
            l_rect = left_ico.get_rect(midright=(text_rect.left - pad_x, row_center_y))
            screen.blit(left_ico, l_rect)
        if right_ico is not None:
            r_rect = right_ico.get_rect(midleft=(text_rect.right + pad_x - 6, row_center_y))
            screen.blit(right_ico, r_rect)

        cursor_y += row_h + line_gap


def _tally_draw(screen: pygame.Surface, game_state) -> None:
    tally_pos = values.get_coord("tally", (600, 695))
    center = (int(round(tally_pos[0])), int(round(tally_pos[1])))  # noqa: RUF046

    box_surf = pygame.Surface((160, 44), pygame.SRCALPHA)
    box_surf.fill((35, 42, 58, 136))
    screen.blit(box_surf, box_surf.get_rect(center=center))

    font = assets.fonts.get("ui") or pygame.font.SysFont(None, 28)
    white = (245, 245, 250)
    red = (235, 85, 85)
    tally_val = getattr(game_state, "tally", 0)

    label_surf = _render_text_runs(font, [("Tally ", white), (f"{tally_val}", red)])
    screen.blit(label_surf, label_surf.get_rect(center=center))

def _draw_card_at(screen: pygame.Surface, card, center: tuple[int, int] | None = None) -> None:
    surf = getattr(card, "surf", None) or getattr(card, "image", None)
    if surf is None or not hasattr(card, "rect"):
        return
    rect = surf.get_rect(center=center) if center is not None else card.rect
    screen.blit(surf, rect)
    draw_text(
        screen,
        str(getattr(card, "name", "")),
        (rect.centerx, rect.bottom -8 ),
        font_key="gametext_small",
        anchor="center",
    )
def _draw_card_name_tag_at(screen: pygame.Surface, card, rect: pygame.Rect) -> None:
        name = getattr(card, "name", None)
        if not name or rect is None:
            return
        draw_text(
            screen,
            str(name),
            (rect.centerx, rect.bottom -8 ),
            font_key="gametext_small",
            anchor="center",
        )


def _draw_card_name_tag(screen: pygame.Surface, card) -> None:
        rect = getattr(card, "rect", None)
        if rect is not None:
            _draw_card_name_tag_at(screen, card, rect)


def _cards_rollin_draw(screen: pygame.Surface, game_state) -> None:
        revealed = getattr(game_state, "rollin_revealed_ids", None)
        if not revealed:
            return

        deck_cards = getattr(getattr(game_state, "deck", None), "deck", {}) or {}
        active_cid = getattr(game_state, "rollin_card_id", None)
        center = values.get_coord("center", (600, 414))

        for cid in sorted(revealed):
            card = deck_cards.get(cid)
            if card is None:
                continue
            surf = getattr(card, "surf", None) or getattr(card, "image", None)
            if surf is None or not hasattr(card, "rect"):
                continue

            rect = surf.get_rect(center=center) if cid == active_cid else card.rect
            screen.blit(surf, rect)
            _draw_card_name_tag_at(screen, card, rect)

# scene.py -> _cards_rollin_draw() (pseudocode)



def draw(screen: pygame.Surface, game_state) -> None:
    backdrop = getattr(game_state, "backdrop", None)
    if backdrop is not None:
        screen.blit(backdrop, (0, 0))

    if game_state.scene_id == 1:
        title_card = getattr(game_state, "title_card", None)
        title_rect = getattr(game_state, "title_rect", None)
        if title_card is not None and title_rect is not None:
            screen.blit(title_card, title_rect)

        box_surf = getattr(game_state, "loscore_surf", None) or assets.images.get(
            "loscorebox"
        )
        loscore_coord = values.get_coord("loscore", (160, 54))
        loscore_rect = getattr(game_state, "loscore_rect", None)
        if box_surf is not None:
            if loscore_rect is None:
                loscore_rect = box_surf.get_rect(center=loscore_coord)
            screen.blit(box_surf, loscore_rect)

        loscore_val = getattr(game_state, "loscore_value", None)
        if loscore_val is None:
            loscore_val = _read_loscore_value(game_state)

        loscore_x, loscore_y = values.get_coord("loscorebox", (160, 54))
        draw_text(screen, f"{loscore_val}", (loscore_x, loscore_y + 16), font_key="ui")

    elif game_state.scene_id == 2:
                splash_surf = assets.images.get("splash")
                splash_rect = assets.anchors.get("splash")
                panel_surf = assets.images.get("panel_overlay")
                panel_rect = assets.anchors.get("panel_overlay")
                if panel_surf is not None and panel_rect is not None:
                    screen.blit(panel_surf, panel_rect)
                if splash_surf is not None and splash_rect is not None:
                    screen.blit(splash_surf, splash_rect)
                panel_slots_draw(screen, game_state)

                rollin_phase = getattr(game_state, "rollin_phase", None)
                flow_kind = getattr(game_state, "flow_kind", None)

                if rollin_phase is not None:
                    _cards_rollin_draw(screen, game_state)
                else:
                    cards_draw(screen, game_state)

                spinner_ready = rollin_phase is None and flow_kind != "rollin"
                if spinner_ready:
                    pointer_spinner(screen, game_state)
                    active_hilite(screen, game_state)

                _tally_draw(screen, game_state)
                _panel_lock_icons_draw(screen, game_state)

        ### DEBUG ###
                if getattr(game_state, "debug", False):
                    debug.debug_panel_solutions(screen, game_state)
                    muck_rect = pygame.Rect(16, 16, 110, 36)
                    pygame.draw.rect(screen, (180, 60, 60), muck_rect, border_radius=6)
                    draw_text(screen, "WIN -> 3", muck_rect.center)

    elif game_state.scene_id == 3:
        splash = getattr(game_state, "splash", None)
        if isinstance(splash, pygame.Surface):
            screen.blit(assets.images["splash"], assets.anchors["splash"])

    for btn, state in game_state.buttons.items():
        button_state(screen, btn, state)

    for btn, state in game_state.hud_buttons.items():
        button_state(screen, btn, state)

    if game_state.scene_id == 1 and getattr(game_state, "rules_open", False):
        rules_rect = None
        for btn in game_state.buttons:
            if getattr(btn, "func", None) == FUNC_RULES:
                rules_rect = btn.rect
                break

        if rules_rect is not None:
            _draw_rulebox_content(screen, rules_rect)

    _carousel_draw(screen, game_state)
    _win_text1_icons_draw(screen, game_state)
    _kiss_overlays_draw(screen, game_state)
    # scene.py — draw() (after _carousel_draw / _kiss_overlays_draw)
    if (
        getattr(game_state, "scene_id", None) == 2
        and getattr(game_state, "flow_kind", None) != "rollin"
        and getattr(game_state, "kiss_phase", None) is None
    ):
        from operations import _autosolve_lock

        locked = _autosolve_lock(game_state)
        was_locked = getattr(game_state, "_autosolve_text_set", False)

        if locked and not was_locked:
            # Reset carousel lines before populating line N
            if hasattr(game_state, "carousel_lines"):
                game_state.carousel_lines.clear()
            _carousel_set(
                game_state,
                "Locked, resolve last pair",
                "textN",
                font_key="gametext",
                color=(245, 245, 250),
            )
            game_state._autosolve_text_set = True
        elif not locked and was_locked:
            game_state._autosolve_text_set = False
