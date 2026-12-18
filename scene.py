import json
from pathlib import Path

import pygame

import assets
import debug
import entities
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


############ LOAD SCENE ############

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
        return_btn = _make_button(1, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {return_btn: [False, False, False, False]}

        if getattr(game_state, "pointer", None) is None:
            game_state.pointer = entities.Pointer()

        # debug._call_dump(game_state)

        # debug.debug_scene2_pointer(game_state)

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
    pointed = getattr(game_state, "pointed_card", None)
    spinner = getattr(game_state, "current_spinner", None)

    blue = (80, 175, 255)
    gold = (255, 220, 90)

    for card in (spinner, pointed):
        if card is not None and card is not hovered and hasattr(card, "rect"):
            pygame.draw.rect(screen, blue, card.rect.inflate(6, 6), width=3)

    if hovered is not None and hasattr(hovered, "rect"):
        pygame.draw.rect(screen, gold, hovered.rect.inflate(6, 6), width=3)


def pointer_spinner(screen: pygame.Surface, game_state) -> None:
    pointer = getattr(game_state, "pointer", None)
    if pointer is None or not hasattr(pointer, "rect"):
        return

    surf = getattr(pointer, "surf", None) or getattr(pointer, "image", None)
    if surf is None:
        surf = assets.images.get("pointer")
    if surf is None:
        return

    angle = getattr(pointer, "angle", 0.0)
    if angle:
        rotated = pygame.transform.rotozoom(surf, -angle, 1.0)
        rect = rotated.get_rect(center=pointer.rect.center)
        screen.blit(rotated, rect)
    else:
        screen.blit(surf, pointer.rect)

    if (
        getattr(pointer, "hovered", False)
        and not getattr(pointer, "spinning", False)
        and not getattr(game_state, "input_locked", False)
    ):
        pygame.draw.rect(screen, GOLD_COLOR, pointer.rect.inflate(6, 6), width=3)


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

    if selected is not None:
        surf = getattr(selected, "surf", None) or getattr(selected, "image", None)
        if surf is not None and hasattr(selected, "rect"):
            screen.blit(surf, selected.rect)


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
        if getattr(game_state, "rules_open", False):
                    rx, ry = values.get_coord("rulebox", (160, 136))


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
        cards_draw(screen, game_state)
        pointer_spinner(screen, game_state)
        active_hilite(screen, game_state)
        draw_text(screen, f"Tally: {getattr(game_state, 'tally', 0)}", "tally", font_key="ui")

        ### DEBUG ###
        if getattr(game_state, "debug", False):
            debug.debug_panel_solutions(screen, game_state)
            muck_rect = pygame.Rect(16, 16, 110, 36)
            pygame.draw.rect(screen, (180, 60, 60), muck_rect, border_radius=6)
            draw_text(screen, "WIN -> 3", muck_rect.center)
            # debug.debug_scene2_draw(game_state)

    elif game_state.scene_id == 3:
        splash = getattr(game_state, "splash", None)
        if isinstance(splash, pygame.Surface):
            screen.blit(assets.images["splash"], assets.anchors["splash"])

        draw_text(screen, f"Final Tally: {getattr(game_state, 'tally', 0)}", "text1", font_key="ui")

        if getattr(game_state, "new_record", False):
            draw_text(screen, "New Low Score!", "text2", font_key="ui")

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
                        rx = rules_rect.centerx
                        cy = rules_rect.centery
                        draw_text(
                            screen,
                            "abcdefghijklmnopqrstuvwyz",
                            (rx, cy ),
                            font_key="gametext_small",
                            anchor="center",
                        )
                        draw_text(
                            screen,
                            "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                            (rx, cy ),
                            font_key="gametext_small",
                            anchor="center",
                        )
