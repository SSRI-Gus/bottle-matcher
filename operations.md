import random

import pygame

import scene
import sound_event
import values

IDX_HOVER = 0
IDX_CLICKED = 1
IDX_PRESSED = 2
IDX_OPEN = 3
MAX_TALLY = 99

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
    if hasattr(card, "snapback"):
        card.snapback()
        return
    homex = getattr(card, "homex", card.rect.centerx)
    homey = getattr(card, "homey", card.rect.centery)
    card.posx = homex
    card.posy = homey
    _sync_card_rect(card)


def _recompute_row_state(panel, r_idx: int) -> None:
    if not hasattr(panel, "states") or not isinstance(panel.states, list) or r_idx >= len(panel.states):
        return
    if panel.states[r_idx] == 2:
        return
    row = panel.slots[r_idx]
    occupied_count = sum(1 for cell in row if cell is not None)
    panel.states[r_idx] = 1 if occupied_count > 0 else 0


def _vacate_card_from_slots(card, game_state) -> None:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    if not isinstance(slots, list):
        return

    panel_states = getattr(panel, "states", None)
    card_id = getattr(card, "id", getattr(card, "card_id", None))

    for r_idx, row in enumerate(slots):
        if not isinstance(row, list):
            continue
        row_state = (
            panel_states[r_idx]
            if isinstance(panel_states, list) and r_idx < len(panel_states)
            else 0
        )
        if row_state == 2:
            continue

        for c_idx, occupant in enumerate(row):
            occupant_id = (
                getattr(occupant, "id", getattr(occupant, "card_id", None))
                if occupant is not None
                else None
            )
            if occupant is card or (card_id is not None and occupant_id == card_id):
                row[c_idx] = None
                _recompute_row_state(panel, r_idx)


def _get_panel_slot_rects(game_state) -> list[tuple[int, int, pygame.Rect, object]]:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    if not isinstance(slots, list):
        return []

    rects = []
    slot_w = 72
    slot_h = 72
    step_x = 78

    for r_idx, row in enumerate(slots):
        if not isinstance(row, list):
            continue
        coord_key = f"panel{r_idx + 1}"
        base_x, base_y = values.get_coord(coord_key, (200 + r_idx * 266, 75))
        for c_idx, cell in enumerate(row):
            offset_x = int(round((c_idx - 0.5) * step_x))  # noqa: RUF046
            rect = pygame.Rect(0, 0, slot_w, slot_h)
            rect.center = (int(round(base_x)) + offset_x, int(round(base_y)))  # noqa: RUF046
            rects.append((r_idx, c_idx, rect, cell))
    return rects


def _start_pointer_spin(game_state) -> None:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    panel_states = getattr(panel, "states", None)
    if isinstance(slots, list):
        for r_idx, row in enumerate(slots):
            if not isinstance(row, list):
                continue
            row_state = (
                panel_states[r_idx]
                if isinstance(panel_states, list) and r_idx < len(panel_states)
                else 0
            )
            if row_state == 2:
                continue
            changed = False
            for c_idx, occupant in enumerate(row):
                if occupant is None or getattr(occupant, "locked", False):
                    continue
                row[c_idx] = None
                _snap_card_home(occupant)
                changed = True
            if changed:
                _recompute_row_state(panel, r_idx)

    pointer = getattr(game_state, "pointer", None)
    if pointer is None:
        return
    pointer.spinning = True
    pointer.spin_speed = random.uniform(480.0, 720.0)
    pointer.spin_remaining = random.uniform(1.0, 1.8)
    _emit_sfx(game_state, "pointer")


def _resolve_pointer_spin(game_state) -> None:
    current_spinner = getattr(game_state, "current_spinner", None)
    all_cards = _iter_cards(game_state)
    if not all_cards:
        return

    unlocked_cards = [c for c in all_cards if not getattr(c, "locked", False)]
    pool = unlocked_cards if unlocked_cards else all_cards

    # Avoid landing on the current spinner card when another option exists
    candidates = [c for c in pool if c is not current_spinner]
    if not candidates and current_spinner is not None:
        candidates = [c for c in all_cards if c is not current_spinner]
    if not candidates:
        candidates = pool

    chosen = random.choice(candidates)
    game_state.pointed_card = chosen
    game_state.pointed_character = chosen
    _add_tally(game_state, values.INC_SPIN)
    game_state.timer_hard("debug")


def _autosolve_lock(game_state) -> bool:
    panel = getattr(game_state, "panel", None)
    states = getattr(panel, "states", None)
    if not isinstance(states, list):
        return False
    solved_count = sum(1 for s in states if s == 2)
    return solved_count >= 3


def _check_win_condition(game_state) -> None:
    panel = getattr(game_state, "panel", None)
    if panel is None:
        return

    is_done = panel.is_complete() if hasattr(panel, "is_complete") else all(
        s == 2 for s in getattr(panel, "states", [])
    )
    if is_done:
        if hasattr(game_state, "update_loscore"):
            game_state.update_loscore()
        scene.load(3, game_state)


def _get_valid_pairs(panel, game_state) -> set[tuple[int, int]]:
  valid: set[tuple[int, int]] = set()
  solve_list = getattr(panel, "solve", None)
  if isinstance(solve_list, (list, tuple, set)):
    for pair in solve_list:
      if isinstance(pair, (list, tuple)) and len(pair) >= 2:
        a, b = pair[0], pair[1]
        if a is not None and b is not None:
          valid.add((min(a, b), max(a, b)))

  deck_pairs = getattr(getattr(game_state, "deck", None), "pairs", None)
  if isinstance(deck_pairs, (list, tuple, set)):
    for pair in deck_pairs:
      if isinstance(pair, (list, tuple)) and len(pair) >= 2:
        a, b = pair[0], pair[1]
        if a is not None and b is not None:
          valid.add((min(a, b), max(a, b)))

  return valid


def _evaluate_pair_row(
    panel,
    r_idx: int,
    slot_rects_by_row: dict[int, list[tuple[int, pygame.Rect]]],
    game_state,
) -> None:
    row = panel.slots[r_idx]
    if len(row) < 2 or row[0] is None or row[1] is None:
        _recompute_row_state(panel, r_idx)
        return

    card_a, card_b = row[0], row[1]
    id_a = getattr(card_a, "id", None)
    id_b = getattr(card_b, "id", None)
    pair_tuple = (min(id_a, id_b), max(id_a, id_b)) if id_a is not None and id_b is not None else None
    target_pair = panel.solve[r_idx] if hasattr(panel, "solve") and r_idx < len(panel.solve) else None

    if pair_tuple is not None and target_pair is not None and pair_tuple == tuple(target_pair):
        panel.states[r_idx] = 2
        row_rects = dict(slot_rects_by_row.get(r_idx, []))
        for c_idx, c_card in ((0, card_a), (1, card_b)):
            pos = row_rects[c_idx].center if c_idx in row_rects else (c_card.posx, c_card.posy)
            if hasattr(c_card, "panel_lock"):
                c_card.panel_lock(r_idx, pos)
            else:
                c_card.locked = True
                c_card.selected = False
                c_card.posx, c_card.posy = pos
                _sync_card_rect(c_card)

        if getattr(game_state, "current_spinner", None) in (card_a, card_b):
            active_cards = [c for c in _iter_cards(game_state) if not getattr(c, "locked", False)]
            game_state.current_spinner = random.choice(active_cards) if active_cards else None

        _emit_sfx(game_state, "pair_match")
    else:
        row[0] = None
        row[1] = None
        panel.states[r_idx] = 0
        for c_card in (card_a, card_b):
            c_card.locked = False
            _snap_card_home(c_card)
        _emit_sfx(game_state, "pair_mismatch")


def _drop_selected_character(pos, game_state) -> None:
  card = getattr(game_state, "selected_character", None)
  if card is None:
    return

  placed = False
  panel = getattr(game_state, "panel", None)
  slots = getattr(panel, "slots", None)
  slot_rects = _get_panel_slot_rects(game_state)

  if isinstance(slots, list):
    rects_by_row: dict[int, list[tuple[int, pygame.Rect]]] = {}
    for r_idx, c_idx, rect, _cell in slot_rects:
      rects_by_row.setdefault(r_idx, []).append((c_idx, rect))

    for r_idx, c_idx, rect, occupant in slot_rects:
      panel_states = getattr(panel, "states", None)
      row_state = (
          panel_states[r_idx]
          if isinstance(panel_states, list) and r_idx < len(panel_states)
          else 0
      )
      if (
          rect.inflate(16, 16).collidepoint(pos)
          and occupant is None
          and row_state != 2
      ):
        slots[r_idx][c_idx] = card
        if hasattr(card, "panel_drop"):
          card.panel_drop(r_idx, rect.center)
        else:
          card.posx, card.posy = rect.center
          _sync_card_rect(card)

        pair_complete = (
            len(slots[r_idx]) >= 2
            and slots[r_idx][0] is not None
            and slots[r_idx][1] is not None
        )
        _recompute_row_state(panel, r_idx)
        solved = _evaluate_pair_row(panel, r_idx, rects_by_row, game_state)

        if pair_complete and not solved:
          game_state.tally = (
              getattr(game_state, "tally", 0) + values.INC_GUESS
          )

        placed = True
        break

  if not placed:
    _snap_card_home(card)
    _emit_sfx(game_state, "card_drop")

  card.selected = False
  game_state.selected_character = None
  game_state.selected_card = None
  _check_win_condition(game_state)




def _add_tally(game_state, amount: int) -> None:
  current = getattr(game_state, "tally", 0)
  game_state.tally = min(MAX_TALLY, current + amount)

def _update_pointed_card(pos, game_state) -> None:
    hovered = None
    for card in reversed(_iter_cards(game_state)):
        if hasattr(card, "rect") and card.rect.collidepoint(pos):
            hovered = card
            break
    game_state.hovered_card = hovered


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

    elif func == 4 or func == 5:  # BGM / SFX
        _trigger_hud_action(btn, state, game_state)

    elif func == 6 and game_state.scene_id == 1:  # Rules (Scene 1 only)
        state[IDX_OPEN] = not state[IDX_OPEN]
        game_state.rolldown_open = state[IDX_OPEN]
        game_state.rules_open = state[IDX_OPEN]
        _mark_button_dirty(btn)


def _handle_mouse_down(pos, game_state) -> None:
  # MUCK
  if (
      getattr(game_state, "debug", False)
      and game_state.scene_id == 2
      and pygame.Rect(16, 16, 110, 36).collidepoint(pos)
  ):
    scene.load(3, game_state)
    return
  # MUCK

  if _handle_hud_down(pos, game_state):
    return

  for btn in list(game_state.buttons.keys()):
    if btn.rect.collidepoint(pos):
      state = _ensure_state_list(game_state.buttons, btn)
      state[IDX_HOVER] = True
      state[IDX_CLICKED] = True
      _mark_button_dirty(btn)
      return

  if (
      game_state.scene_id == 2
      and not getattr(game_state, "input_locked", False)
      and not _autosolve_lock(game_state)
  ):
    pointer = getattr(game_state, "pointer", None)
    if (
        pointer is not None
        and hasattr(pointer, "rect")
        and pointer.rect.collidepoint(pos)
        and not getattr(pointer, "spinning", False)
    ):
      _start_pointer_spin(game_state)
      return

  if game_state.scene_id == 2 and not getattr(
      game_state, "input_locked", False
  ):
    for card in reversed(_iter_cards(game_state)):
      if getattr(card, "locked", False):
        continue
      if hasattr(card, "rect") and card.rect.collidepoint(pos):
        card.selected = True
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
    frame_step = max(
        1,
        round(
            dt * game_state.REFERENCE_FPS
            if hasattr(game_state, "REFERENCE_FPS")
            else dt * 60.0
        ),
    )

    hard_frames = getattr(game_state, "hard_timer_frames", 0)
    if hard_frames > 0:
        game_state.hard_timer_frames = max(0, hard_frames - frame_step)
        if game_state.hard_timer_frames == 0:
            game_state.input_locked = False
            pointed = getattr(game_state, "pointed_card", None)
            if pointed is not None:
                game_state.current_spinner = pointed
            game_state.pointed_card = None
            game_state.pointed_character = None

    soft_frames = getattr(game_state, "soft_timer_frames", 0)
    if soft_frames > 0:
        game_state.soft_timer_frames = max(0, soft_frames - frame_step)

    if getattr(game_state, "hard_timer_sec", 0.0) > 0.0:
        game_state.hard_timer_sec = max(0.0, game_state.hard_timer_sec - dt)
    if getattr(game_state, "soft_timer_sec", 0.0) > 0.0:
        game_state.soft_timer_sec = max(0.0, game_state.soft_timer_sec - dt)


def update(dt: float, game_state) -> None:
    _update_timers(dt, game_state)

    pointer = getattr(game_state, "pointer", None)
    if pointer is not None and getattr(pointer, "spinning", False):
        speed = getattr(pointer, "spin_speed", 540.0)
        remaining = getattr(pointer, "spin_remaining", 0.0)
        pointer.angle = (getattr(pointer, "angle", 0.0) + speed * dt) % 360.0
        remaining -= dt
        pointer.spin_remaining = remaining
        if remaining <= 0.0:
            pointer.spinning = False
            pointer.spin_remaining = 0.0
            _resolve_pointer_spin(game_state)

    scene.update(dt, game_state)
