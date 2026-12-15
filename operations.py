import random

import pygame

import scene
import sound_event
import values

IDX_HOVER = 0
IDX_CLICKED = 1
IDX_PRESSED = 2
IDX_OPEN = 3

SFX_KEY_MAP = {
    "button_click": "click",
    "card_pick": "card",
    "good_kiss": "goodkiss",
    "bad_kiss": "badkiss",
    "pair_match": "match",
    "pair_mismatch": "wrongmatch",
    "card_drop": "snapback",
}


def _mark_button_dirty(btn) -> None:
    btn.needs_refresh = True


def _emit_sfx(game_state, key: str) -> None:
    if hasattr(sound_event, "play_sfx"):
        sound_event.play_sfx(game_state, SFX_KEY_MAP.get(key, key))


def _ensure_state_list(mapping: dict, btn, default_pressed: bool = False) -> list[bool]:
    state = mapping.get(btn)
    if not isinstance(state, list) or len(state) < 4:
        state = [False, False, default_pressed, False]
        mapping[btn] = state
    btn.state = state
    return state


def _iter_cards(game_state):
    deck = getattr(game_state, "deck", None)
    if deck is None:
        return []
    cards = getattr(deck, "deck", deck)
    if isinstance(cards, dict):
        return list(cards.values())
    return list(cards)


def _sync_card_rect(card) -> None:
    if hasattr(card, "_sync_rect"):
        card._sync_rect()
    elif hasattr(card, "rect") and hasattr(card, "posx") and hasattr(card, "posy"):
        card.rect.center = (card.posx, card.posy)


def _snap_card_home(card) -> None:
    homex = getattr(card, "homex", getattr(card, "rect").centerx)
    homey = getattr(card, "homey", getattr(card, "rect").centery)
    card.posx = homex
    card.posy = homey
    _sync_card_rect(card)


def _vacate_card_from_slots(card, game_state) -> None:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    if not isinstance(slots, list):
        return

    for r_idx, row in enumerate(slots):
        if isinstance(row, list):
            for c_idx, occupant in enumerate(row):
                if occupant is card or occupant == getattr(card, "card_id", None):
                    row[c_idx] = None
                    if hasattr(panel, "states") and r_idx < len(panel.states) and c_idx < len(panel.states[r_idx]):
                        panel.states[r_idx][c_idx] = 0


def _get_panel_slot_rects(game_state) -> list[tuple[int, int, pygame.Rect, object]]:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    if not isinstance(slots, list):
        return []

    rects = []
    for r_idx, row in enumerate(slots):
        if not isinstance(row, list):
            continue
        coord_key = f"panel{r_idx + 1}"
        base_x, base_y = values.get_coord(coord_key, (200 + r_idx * 266, 75))
        for c_idx, cell in enumerate(row):
            offset_y = (c_idx - 0.5) * 48
            rect = pygame.Rect(0, 0, 88, 44)
            rect.center = (base_x, base_y + offset_y)
            rects.append((r_idx, c_idx, rect, cell))
    return rects


def _start_bottle_spin(game_state) -> None:
    bottle = getattr(game_state, "bottle", None)
    if bottle is None:
        return
    bottle.spinning = True
    bottle.spin_speed = random.uniform(480.0, 720.0)
    bottle.spin_remaining = random.uniform(1.0, 1.8)
    _emit_sfx(game_state, "pointer")


def _resolve_bottle_spin(game_state) -> None:
    cards = [c for c in _iter_cards(game_state) if not getattr(c, "locked", False)]
    if not cards:
        cards = _iter_cards(game_state)
    if cards:
        chosen = random.choice(cards)
        game_state.current_spinner = chosen
        game_state.pointed_card = chosen
        game_state.pointed_character = chosen
    game_state.tally = getattr(game_state, "tally", 0) + values.INC_SPIN


def _check_win_condition(game_state) -> None:
    panel = getattr(game_state, "panel", None)
    if panel is None:
        return

    if getattr(panel, "solve", False):
        game_state.update_loscore()
        scene.load(3, game_state)
        return

    slots = getattr(panel, "slots", None)
    if isinstance(slots, list) and slots:
        all_filled = all(
            all(cell is not None for cell in row)
            for row in slots
            if isinstance(row, list)
        )
        if all_filled:
            panel.solve = True
            game_state.update_loscore()
            scene.load(3, game_state)


def _drop_selected_character(pos, game_state) -> None:
    card = getattr(game_state, "selected_character", None)
    if card is None:
        return

    placed = False
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)

    if isinstance(slots, list):
        for r_idx, c_idx, rect, occupant in _get_panel_slot_rects(game_state):
            if rect.collidepoint(pos) and occupant is None:
                slots[r_idx][c_idx] = card
                if hasattr(panel, "states") and r_idx < len(panel.states) and c_idx < len(panel.states[r_idx]):
                    panel.states[r_idx][c_idx] = 1
                card.posx, card.posy = rect.center
                _sync_card_rect(card)
                game_state.tally = getattr(game_state, "tally", 0) + values.INC_GUESS
                _emit_sfx(game_state, "pair_match")
                placed = True
                break

    if not placed:
        _snap_card_home(card)
        _emit_sfx(game_state, "card_drop")

    game_state.selected_character = None
    game_state.selected_card = None
    _check_win_condition(game_state)


def _update_pointed_card(pos, game_state) -> None:
    if getattr(game_state, "selected_character", None) is not None:
        return
    pointed = None
    for card in reversed(_iter_cards(game_state)):
        if hasattr(card, "rect") and card.rect.collidepoint(pos):
            pointed = card
            break
    game_state.pointed_card = pointed
    game_state.pointed_character = pointed


def _handle_mouse_motion(pos, game_state) -> None:
    card = getattr(game_state, "selected_character", None)
    if card is not None and not getattr(game_state, "input_locked", False):
        ox, oy = getattr(card, "drag_offset", (0, 0))
        card.posx = pos[0] + ox
        card.posy = pos[1] + oy
        _sync_card_rect(card)
    elif game_state.scene_id == 2:
        _update_pointed_card(pos, game_state)

    for btn in list(game_state.buttons.keys()):
        state = _ensure_state_list(game_state.buttons, btn)
        hovered = bool(btn.rect and btn.rect.collidepoint(pos))
        if state[IDX_HOVER] != hovered:
            state[IDX_HOVER] = hovered
            _mark_button_dirty(btn)

    for btn in list(game_state.hud_buttons.keys()):
        state = _ensure_state_list(game_state.hud_buttons, btn, default_pressed=True)
        hovered = bool(btn.rect and btn.rect.collidepoint(pos))
        changed = False
        if state[IDX_HOVER] != hovered:
            state[IDX_HOVER] = hovered
            changed = True
        if len(state) > IDX_CLICKED and state[IDX_CLICKED]:
            state[IDX_CLICKED] = False
            changed = True
        if len(state) > IDX_OPEN and state[IDX_OPEN]:
            state[IDX_OPEN] = False
            changed = True
        if changed:
            btn.state = list(state)
            _mark_button_dirty(btn)


def _trigger_hud_action(btn, state, game_state) -> None:
    func = getattr(btn, "func", None)
    name = getattr(btn, "name", None)

    if func == 4 or name == "sfx":
        if hasattr(sound_event, "toggle_sfx"):
            enabled = sound_event.toggle_sfx(game_state)
        else:
            enabled = not bool(
                getattr(game_state, "sfx_enabled", getattr(game_state, "sfx_on", True))
            )
            game_state.sfx_enabled = enabled
            game_state.sfx_on = enabled
        state[IDX_PRESSED] = enabled
        btn.state = list(state)
        _mark_button_dirty(btn)

    elif func == 5 or name in ("music", "bgm"):
        if hasattr(sound_event, "toggle_bgm"):
            enabled = sound_event.toggle_bgm(game_state)
        else:
            enabled = not bool(
                getattr(game_state, "bgm_on", getattr(game_state, "bgm_enabled", True))
            )
            game_state.bgm_on = enabled
            game_state.bgm_enabled = enabled
        state[IDX_PRESSED] = enabled
        btn.state = list(state)
        _mark_button_dirty(btn)


def _handle_hud_down(pos, game_state) -> bool:
    for btn in list(game_state.hud_buttons.keys()):
        if btn.rect.collidepoint(pos):
            state = _ensure_state_list(game_state.hud_buttons, btn, default_pressed=True)
            state[IDX_HOVER] = True
            state[IDX_CLICKED] = True
            btn.state = list(state)
            _mark_button_dirty(btn)
            return True
    return False


def _handle_hud_up(pos, game_state) -> bool:
    handled = False
    for btn in list(game_state.hud_buttons.keys()):
        state = _ensure_state_list(game_state.hud_buttons, btn, default_pressed=True)
        if state[IDX_CLICKED]:
            handled = True
            still_over = btn.rect.collidepoint(pos)
            state[IDX_CLICKED] = False
            state[IDX_HOVER] = still_over
            btn.state = list(state)
            _mark_button_dirty(btn)
            if still_over:
                _trigger_hud_action(btn, state, game_state)
    return handled


def _execute_button_action(btn, state, game_state) -> None:
    func = getattr(btn, "func", None)
    _emit_sfx(game_state, "button_click")

    if func == 0:  # Quit
        game_state.running = False

    elif func == 1:  # Return
        game_state.reset_round()
        scene.load(1, game_state)

    elif func in (2, 3):  # Play / Replay
        game_state.reset_round()
        scene.load(2, game_state)

    elif func == 4:  # BGM
        _trigger_hud_action(btn, state, game_state)

    elif func == 5:  # SFX
        _trigger_hud_action(btn, state, game_state)

    elif func == 6 and game_state.scene_id == 1:  # Rules (Scene 1 only)
        state[IDX_OPEN] = not state[IDX_OPEN]
        game_state.rolldown_open = state[IDX_OPEN]
        game_state.rules_open = state[IDX_OPEN]
        _mark_button_dirty(btn)


def _handle_mouse_down(pos, game_state) -> None:
    if _handle_hud_down(pos, game_state):
        return

    for btn in list(game_state.buttons.keys()):
        if btn.rect.collidepoint(pos):
            state = _ensure_state_list(game_state.buttons, btn)
            state[IDX_HOVER] = True
            state[IDX_CLICKED] = True
            _mark_button_dirty(btn)
            return

    if game_state.scene_id == 2 and not getattr(game_state, "input_locked", False):
        bottle = getattr(game_state, "bottle", None)
        if (
            bottle is not None
            and hasattr(bottle, "rect")
            and bottle.rect.collidepoint(pos)
            and not getattr(bottle, "spinning", False)
        ):
            _start_bottle_spin(game_state)
            return

        for card in reversed(_iter_cards(game_state)):
            if getattr(card, "locked", False):
                continue
            if hasattr(card, "rect") and card.rect.collidepoint(pos):
                game_state.selected_character = card
                game_state.selected_card = card
                card.drag_offset = (
                    card.rect.centerx - pos[0],
                    card.rect.centery - pos[1],
                )
                _vacate_card_from_slots(card, game_state)
                _emit_sfx(game_state, "card_pick")
                return


def _handle_mouse_up(pos, game_state) -> None:
    if _handle_hud_up(pos, game_state):
        return

    for btn in list(game_state.buttons.keys()):
        state = _ensure_state_list(game_state.buttons, btn)
        if state[IDX_CLICKED]:
            still_over = btn.rect.collidepoint(pos)
            state[IDX_CLICKED] = False
            state[IDX_HOVER] = still_over
            _mark_button_dirty(btn)
            if still_over:
                _execute_button_action(btn, state, game_state)
            return

    if game_state.scene_id == 2 and getattr(game_state, "selected_character", None) is not None:
        _drop_selected_character(pos, game_state)


def handle_event(event: pygame.event.Event, game_state) -> None:
    if event.type == pygame.QUIT:
        game_state.running = False
    elif event.type == pygame.MOUSEMOTION:
        _handle_mouse_motion(event.pos, game_state)
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        _handle_mouse_down(event.pos, game_state)
    elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
        _handle_mouse_up(event.pos, game_state)


def _update_timers(dt: float, game_state) -> None:
    frame_step = max(1, round(dt * game_state.REFERENCE_FPS if hasattr(game_state, "REFERENCE_FPS") else dt * 60.0))

    hard_frames = getattr(game_state, "hard_timer_frames", 0)
    if hard_frames > 0:
        game_state.hard_timer_frames = max(0, hard_frames - frame_step)
        if game_state.hard_timer_frames == 0:
            game_state.input_locked = False

    soft_frames = getattr(game_state, "soft_timer_frames", 0)
    if soft_frames > 0:
        game_state.soft_timer_frames = max(0, soft_frames - frame_step)

    if getattr(game_state, "hard_timer_sec", 0.0) > 0.0:
        game_state.hard_timer_sec = max(0.0, game_state.hard_timer_sec - dt)
    if getattr(game_state, "soft_timer_sec", 0.0) > 0.0:
        game_state.soft_timer_sec = max(0.0, game_state.soft_timer_sec - dt)


def update(dt: float, game_state) -> None:
    _update_timers(dt, game_state)

    bottle = getattr(game_state, "bottle", None)
    if bottle is not None and getattr(bottle, "spinning", False):
        speed = getattr(bottle, "spin_speed", 540.0)
        remaining = getattr(bottle, "spin_remaining", 0.0)
        bottle.angle = (getattr(bottle, "angle", 0.0) + speed * dt) % 360.0
        remaining -= dt
        bottle.spin_remaining = remaining
        if remaining <= 0.0:
            bottle.spinning = False
            bottle.spin_remaining = 0.0
            _resolve_bottle_spin(game_state)

    scene.update(dt, game_state)
