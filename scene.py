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
FUNC_BGM = 4
FUNC_SFX = 5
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
    sprite: pygame.Surface | None = None
    if func == 4 or func ==5:
        state = [False, False, True, False]

    sprite = assets.slice_button(func, state)

    if sprite is None:
        sprite = pygame.Surface((120, 48), pygame.SRCALPHA)
        sprite.fill((80, 90, 110))

    rect = sprite.get_rect(center=pos)
    return Button(func=func, pos=pos, scene_id=scene_id, surf=sprite, rect=rect)






def load(scene_id, game_state):
    game_state.scene_id = scene_id
    game_state.buttons.clear()
    game_state.rolldown_open = False

    if not game_state.hud_buttons:
        sfx_btn = _make_button(5, "sfx_button", (1158, 20), scene_id)
        bgm_btn = _make_button(4, "bgm_button", (1174, 20), scene_id)
        game_state.hud_buttons = {sfx_btn: 0, bgm_btn: 0}

    if scene_id == 1:

        game_state.title_card = assets.images["title_card"]
        game_state.title_rect = game_state.title_card.get_rect(
            center=values.get_coord("title_card", (600, 320))
        )
        game_state.loscore = assets.images["loscore"]
        game_state.loscore_rect = game_state.loscore.get_rect(
            center=values.get_coord("loscore", (600, 320))
        )
        play_btn = _make_button(2, "center_button", (600, 670), scene_id)
        quit_btn = _make_button(0, "corner_button", (1037, 725), scene_id)
        rulebox =  _make_button(6, "Rulebox", (160, 136), scene_id)
        # Load loscore from loscore.json, falling back to 99
        loscore_value = 99
        loscore_path = Path(__file__).resolve().parent / "loscore.json"
        if loscore_path.exists():
            try:
                data = json.loads(loscore_path.read_text(encoding="utf-8"))
                loscore_value = data.get("loscore", 99) if isinstance(data, dict) else 99
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                loscore_value = 99

        # Position at "loscore" coord + 20px downward on Y
        base_x, base_y = values.get_coord("loscore", (600, 320))

        # During scene load:
        base_x, base_y = values.get_coord("loscore", (600, 320))
        game_state.loscore_text_pos = (base_x, base_y + 20)
        game_state.loscore_value = loscore_value  # loaded from loscore.json or fallback 99


        game_state.buttons = {play_btn: 0, quit_btn: 0, rulebox: 0,}

    elif scene_id == 2:
        game_state.splash = assets.images["splash"]
        return_btn = _make_button(1, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {return_btn: 0}
    elif scene_id == 3:
        game_state.splash = assets.images["splash"]
        replay_btn = _make_button(3, "center_button", (600, 670), scene_id)
        quit_btn = _make_button(0, "corner_button", (1037, 725), scene_id)
        game_state.buttons = {replay_btn: 0, quit_btn: 0}

#temporary frame
def update(dt: float, game_state) -> None:
    if game_state.scene_id == 1:
        # 1. Animate rolldown panel if present on game_state
        if hasattr(game_state, "rolldown_progress"):
            target = 1.0 if getattr(game_state, "rules_open", False) else 0.0
            speed = 6.0  # units per second
            if game_state.rolldown_progress < target:
                game_state.rolldown_progress = min(target, game_state.rolldown_progress + speed * dt)
            elif game_state.rolldown_progress > target:
                game_state.rolldown_progress = max(target, game_state.rolldown_progress - speed * dt)

        # 2. Keep button sprites/rects synced if state changed
        for btn, state in game_state.buttons.items():
            if getattr(btn, "needs_refresh", False):
                anchor = btn.rect.midtop if btn.func == 6 else btn.rect.center
                btn.image = assets.slice_button(btn.func, state)
                btn.surf = btn.image
                btn.rect = btn.image.get_rect(midtop=anchor) if btn.func == 6 else btn.image.get_rect(center=anchor)
                btn.needs_refresh = False



def draw(screen, game_state):
    if game_state.scene_id == 1:
        screen.blit(game_state.title_card, game_state.title_rect)
        screen.blit(game_state.loscore, game_state.loscore_rect)
        for btn, state in game_state.buttons.items():
            button_state(screen, btn, state)

        rolldown(screen, game_state)

        font = assets.fonts["gametext"]
        loscore_value = getattr(game_state, "loscore_value", 99)
        text_pos = getattr(game_state, "loscore_text_pos", (600, 340))
        loscore_surf = font.render(str(loscore_value), True, (255, 255, 255))
        loscore_rect = loscore_surf.get_rect(center=text_pos)
        screen.blit(loscore_surf, loscore_rect)




    elif game_state.scene_id == 2:
        screen.blit(game_state.splash, (0, 0))
        for idx, slot in enumerate(game_state.panel):
            slot_pos = values.get_coord(f"panel{idx + 1}", getattr(slot.rect, "center", (0, 0)))
            screen.blit(slot.image, slot.image.get_rect(center=slot_pos))
        bottle_spinner(screen, game_state)
        for card in game_state.deck.values():
            if card != game_state.selected_character:
                card.rect.center = (card.posx, card.posy)
                assets.cards_draw(screen, card)
        active_hilite(screen, game_state.current_spinner, (255, 215, 0))
        active_hilite(screen, game_state.pointed_character, (255, 105, 180))
        if game_state.selected_character:
            game_state.selected_character.rect.center = (
                game_state.selected_character.posx,
                game_state.selected_character.posy,
            )
            assets.cards_draw(screen, game_state.selected_character)
        for btn, state in game_state.buttons.items():
            button_state(screen, btn, state)
        draw_text(
            screen,
            f"Tally: {game_state.tally}",
            "ui",
            (255, 255, 255),
            values.get_coord("tally", (600, 695)),
        )
    elif game_state.scene_id == 3:
        screen.blit(game_state.splash, (0, 0))
        for btn, state in game_state.buttons.items():
            button_state(screen, btn, state)
        draw_text(
            screen,
            "Congratulations!",
            "gametext",
            (255, 215, 0),
            values.get_coord("text1", (600, 360)),
        )
        draw_text(
            screen,
            f"Final Tally: {game_state.tally}",
            "ui",
            (255, 255, 255),
            values.get_coord("text2", (600, 390)),
        )
        if game_state.new_record:
            draw_text(
                screen,
                "New Record!",
                "ui",
                (100, 255, 150),
                values.get_coord("text3", (600, 420)),
            )

    for btn, state in game_state.hud_buttons.items():
        button_state(screen, btn, state)


# --- Helpers ---
def active_hilite(screen, card, color):
    if card:
        card.rect.center = (card.posx, card.posy)
        pygame.draw.rect(screen, color, card.rect.inflate(8, 8), 4, border_radius=8)


def bottle_spinner(screen, game_state):
    center_pos = values.get_coord("center", game_state.bottle.rect.center)
    rotated = pygame.transform.rotate(
        game_state.bottle.original_image,
        game_state.bottle.angle,
    )
    rect = rotated.get_rect(center=center_pos)
    screen.blit(rotated, rect)


def button_state(screen, button, state):
    screen.blit(button.surf, button.rect)


def draw_text(screen, text, font_key, color, center_pos):
    font = assets.fonts.get(font_key) or assets.fonts.get("key")
    #surf = font.render(str(text), True, color)
   # screen.blit(surf, surf.get_rect(center=center_pos))


def rolldown(screen, game_state):
    if not getattr(game_state, "rolldown_open", False):
        return

    rx, ry = values.get_coord("Rulebox", (160, 136))
    panel_rect = pygame.Rect(0, 0, 320, 220)
    panel_rect.center = (rx, ry)
    pygame.draw.rect(screen, (30, 30, 40), panel_rect, border_radius=10)
    pygame.draw.rect(screen, (255, 215, 0), panel_rect, 2, border_radius=10)
    draw_text(
        screen,
        "Rules",
        "ui",
        (255, 255, 255),
        (panel_rect.centerx, panel_rect.top + 28),
    )
