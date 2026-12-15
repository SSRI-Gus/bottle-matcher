import json
from pathlib import Path

import pygame

import assets
import values
from entities import Button

FUNC_QUIT = 0
FUNC_RETURN = 1
FUNC_PLAY = 2
FUNC_REPLAY = 3
FUNC_BGM = 5
FUNC_SFX = 4
FUNC_RULES = 6

HUD_FUNCS = {FUNC_BGM, FUNC_SFX}  # 4: bgm, 5: sfx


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


def load(scene_id, game_state):
    game_state.scene_id = scene_id
    game_state.buttons.clear()
    game_state.rolldown_open = False

    if not game_state.hud_buttons:
            sfx_btn = _make_button(4, "sfx_button", (1158, 20), scene_id)
            bgm_btn = _make_button(5, "bgm_button", (1174, 20), scene_id)
            game_state.hud_buttons = {
                sfx_btn: [False, False, True, False],
                bgm_btn: [False, False, True, False],
            }


    if scene_id == 1:
        game_state.title_card = assets.images["title_card"]
        game_state.title_rect = game_state.title_card.get_rect(
            center=values.get_coord("title_card", (600, 320))
        )

        loscore_coord = values.get_coord("loscore", (160, 54))
        box_surf = assets.images.get("loscorebox") or assets.images.get("loscore")
        game_state.loscore_surf = box_surf
        game_state.loscore_rect = (
            box_surf.get_rect(center=loscore_coord) if box_surf is not None else None
        )
        game_state.loscore_text_pos = (loscore_coord[0], loscore_coord[1] + 20)
        game_state.loscore_value = _read_loscore_value(game_state)

        play_btn = _make_button(2, "center_button", (600, 670), scene_id)
        quit_btn = _make_button(0, "corner_button", (1037, 725), scene_id)
        rulebox = _make_button(6, "Rulebox", (160, 136), scene_id)

        game_state.buttons = {
            play_btn: [False, False, False, False],
            quit_btn: [False, False, False, False],
            rulebox: [False, False, False, False],
        }

    elif scene_id == 2:
        game_state.splash = assets.images["splash"]
        return_btn = _make_button(1, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {return_btn: [False, False, False, False]}

    elif scene_id == 3:
        game_state.splash = assets.images["splash"]
        replay_btn = _make_button(3, "center_button", (600, 670), scene_id)
        quit_btn = _make_button(0, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {
            replay_btn: [False, False, False, False],
            quit_btn: [False, False, False, False],
        }


def _refresh_button(btn, state) -> None:
    if not isinstance(state, list) or len(state) < 4:
        return
    if getattr(btn, "needs_refresh", False) or getattr(btn, "state", None) != state:
        anchor = btn.rect.midtop if btn.func == 6 else btn.rect.center
        btn.state = list(state)
        sliced = assets.slice_button(btn.func, state)
        if sliced is not None:
            btn.image = sliced
            btn.surf = sliced
            btn.rect = (
                btn.image.get_rect(midtop=anchor)
                if btn.func == 6
                else btn.image.get_rect(center=anchor)
            )
        btn.needs_refresh = False


def update(dt: float, game_state) -> None:
    if game_state.scene_id == 1:
        if hasattr(game_state, "rolldown_progress"):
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


def active_hilite(screen: pygame.Surface, game_state) -> None:
    card = getattr(game_state, "selected_character", None) or getattr(
        game_state, "pointed_character", None
    )
    if card is not None and hasattr(card, "rect"):
        pygame.draw.rect(screen, (255, 220, 90), card.rect.inflate(6, 6), width=3)


def bottle_spinner(screen: pygame.Surface, game_state) -> None:
    bottle = getattr(game_state, "bottle", None)
    if bottle is None or not hasattr(bottle, "rect"):
        return

    surf = getattr(bottle, "surf", None) or getattr(bottle, "image", None)
    if surf is None:
        surf = assets.images.get("pointer")
    if surf is None:
        return

    angle = getattr(bottle, "angle", 0.0)
    if angle:
        rotated = pygame.transform.rotozoom(surf, -angle, 1.0)
        rect = rotated.get_rect(center=bottle.rect.center)
        screen.blit(rotated, rect)
    else:
        screen.blit(surf, bottle.rect)


def button_state(screen: pygame.Surface, button, state) -> None:
    surf = getattr(button, "surf", None) or getattr(button, "image", None)
    if surf is None:
        surf = assets.slice_button(getattr(button, "func", 0), state)
    if surf is not None:
        screen.blit(surf, button.rect)


def cards_draw(screen: pygame.Surface, game_state) -> None:
    deck = getattr(game_state, "deck", None)
    cards = getattr(deck, "deck", deck)
    if isinstance(cards, dict):
        card_list = list(cards.values())
    elif cards is not None:
        card_list = list(cards)
    else:
        card_list = []

    selected = getattr(game_state, "selected_character", None)
    for card in card_list:
        if card is selected:
            continue
        surf = getattr(card, "surf", None) or getattr(card, "image", None)
        if surf is not None and hasattr(card, "rect"):
            screen.blit(surf, card.rect)

    if selected is not None:
        surf = getattr(selected, "surf", None) or getattr(selected, "image", None)
        if surf is not None and hasattr(selected, "rect"):
            screen.blit(surf, selected.rect)


def draw_text(
    screen: pygame.Surface,
    text: str,
    pos: tuple[int, int],
    font: pygame.font.Font | None = None,
    color: tuple[int, int, int] = (245, 245, 250),
    anchor: str = "center",
) -> None:
    active_font = font or assets.fonts.get("ui") or pygame.font.SysFont(None, 28)
    rendered = active_font.render(str(text), True, color)
    rect = rendered.get_rect(**{anchor: pos})
    screen.blit(rendered, rect)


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
            "lowscorebox"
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
        text_pos = getattr(
            game_state,
            "loscore_text_pos",
            (loscore_coord[0], loscore_coord[1] + 20),
        )
        draw_text(screen, f"{loscore_val}", text_pos, font=assets.fonts.get("ui"))

    elif game_state.scene_id == 2:
        cards_draw(screen, game_state)
        bottle_spinner(screen, game_state)
        active_hilite(screen, game_state)
        draw_text(
            screen,
            f"Tally: {getattr(game_state, 'tally', 0)}",
            values.get_coord("tally", (600, 695)),
            font=assets.fonts.get("ui"),
        )

    elif game_state.scene_id == 3:
        splash = getattr(game_state, "splash", None)
        if isinstance(splash, pygame.Surface):
            screen.blit(splash, (0, 0))
        draw_text(
            screen,
            f"Final Tally: {getattr(game_state, 'tally', 0)}",
            values.get_coord("text1", (600, 360)),
            font=assets.fonts.get("ui"),
        )
        if getattr(game_state, "new_record", False):
            draw_text(
                screen,
                "New Low Score!",
                values.get_coord("text2", (600, 390)),
                font=assets.fonts.get("ui"),
            )

    for btn, state in game_state.buttons.items():
        button_state(screen, btn, state)

    for btn, state in game_state.hud_buttons.items():
        button_state(screen, btn, state)
