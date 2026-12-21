import random

import pygame

import flow
import scene
import sound_event
import values

IDX_HOVER = 0
IDX_CLICKED = 1
IDX_PRESSED = 2
IDX_OPEN = 3

##### KISS LOOP HELPERS#####

_KISS_STEPS: tuple[tuple[str, str], ...] = (
    ("announce_pointed", "debug"),
    ("kissing_cards", "debug"),
    ("lips_sfx", "debug"),
    ("result_gate", "debug"),
    ("handoff", "debug"),
)


def _begin_kiss_resolution(game_state) -> None:
    spinner = getattr(game_state, "current_spinner", None)
    pointed = getattr(game_state, "pointed_card", None)
    game_state.kiss_snapshot = (spinner, pointed)
    game_state.kiss_hearts = {}
    game_state.kiss_lips_cell = None
    game_state.kiss_good = None
    game_state.kiss_upgraded = False
    game_state.input_locked = True
    game_state.pending_spinner = None
    game_state._kiss_step_idx = 0
    _enter_kiss_step(game_state, 0)


def _enter_kiss_step(game_state, step_idx: int) -> None:
    if step_idx >= len(_KISS_STEPS):
        _finish_kiss_resolution(game_state)
        return

    phase, time_key = _KISS_STEPS[step_idx]
    spinner, pointed = game_state.kiss_snapshot
    game_state.kiss_phase = phase
    game_state.kiss_timer_frames = values.TIME.get(time_key, 30)

    white = (245, 245, 250)
    blue = scene.BLUE_COLOR



    if phase == "announce_pointed" and pointed is not None:
        p_name = getattr(pointed, "name", "")
        scene._carousel_set(
            game_state,
            f"the bottle assigned {p_name}",
            "textN",
            color=white,
            runs=[("the bottle assigned ", white), (p_name, blue)],
        )
    elif phase == "kissing_cards":
        s_name = getattr(spinner, "name", "")
        p_name = getattr(pointed, "name", "")
        scene._carousel_set(
            game_state,
            f"{s_name} and {p_name} are kissing",
            "textN",
            color=white,
            runs=[(s_name, blue), (" and ", white), (p_name, blue), (" are kissing", white)],
        )
        game_state.kiss_hearts = {
            cid: 4 for cid in (getattr(spinner, "id", None), getattr(pointed, "id", None)) if cid is not None
        }
    elif phase == "lips_sfx":
        sound_event.emit_sfx(game_state, "kissing")
        game_state.kiss_lips_cell = 2
    elif phase == "result_gate":
        game_state.kiss_lips_cell = None
        s_likes = getattr(spinner, "likes", ()) or ()
        p_likes = getattr(pointed, "likes", ()) or ()
        s_id = getattr(spinner, "id", None)
        p_id = getattr(pointed, "id", None)
        is_good = (p_id in s_likes) or (s_id in p_likes)
        game_state.kiss_good = is_good
        sound_event.emit_sfx(game_state, "goodkiss" if is_good else "badkiss")
        label = "It was a GOOD KISS" if is_good else "It was a BAD KISS"
        color = (80, 220, 120) if is_good else (235, 85, 85)
        scene._carousel_set(game_state, label, "textN", color=color)
        cell = 3 if is_good else 2  # 3: Good, 2: Bad
        game_state.kiss_hearts = {cid: cell for cid in (s_id, p_id) if cid is not None}
    elif phase == "handoff":
        active_spinner = game_state.current_spinner if game_state.kiss_upgraded else pointed
        name = getattr(active_spinner, "name", "")
        scene._carousel_set(
            game_state,
            f"{name} is now the spinner.",
            "textN",
            color=white,
            runs=[(name, blue), (" is now the spinner.", white)],
        )


def _finish_kiss_resolution(game_state) -> None:
    _, pointed = game_state.kiss_snapshot
    game_state.kiss_phase = None
    game_state.kiss_timer_frames = 0
    game_state.kiss_hearts = {}
    game_state.kiss_lips_cell = None
    scene._carousel_clear(game_state)

    white = (245, 245, 250)
    blue = scene.BLUE_COLOR

    if pointed is not None:
        game_state.current_spinner = pointed
        game_state.kiss_upgraded = True
        p_name = getattr(pointed, "name", "")
        scene._carousel_set(
            game_state,
            f"{p_name} is the spinner.",
            "text1",
            color=white,
            runs=[(p_name, blue), (" is the spinner.", white)],
        )
    game_state.pending_spinner = None
    game_state.pointed_card = None
    game_state.input_locked = False


def _step_kiss_resolution(frame_step: int, game_state) -> None:
    phase = getattr(game_state, "kiss_phase", None)
    if phase is None:
        return
    rem = max(0, getattr(game_state, "kiss_timer_frames", 0) - frame_step)
    game_state.kiss_timer_frames = rem
    if rem == 0:
        idx = getattr(game_state, "_kiss_step_idx", 0) + 1
        game_state._kiss_step_idx = idx
        _enter_kiss_step(game_state, idx)

#####BUTTONS AN CARDS HELPERS#####

def _mark_button_dirty(btn) -> None:
    btn.needs_refresh = True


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
    homex = getattr(card, "homex", getattr(card, "rect").centerx)
    homey = getattr(card, "homey", getattr(card, "rect").centery)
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


def _snapback_unlocked(game_state) -> None:
    panel = getattr(game_state, "panel", None)
    slots = getattr(panel, "slots", None)
    states = getattr(panel, "states", None)
    if not isinstance(slots, list):
        return

    for r_idx, row in enumerate(slots):
        if not isinstance(row, list):
            continue
        row_state = (
            states[r_idx]
            if isinstance(states, list) and r_idx < len(states)
            else 0
        )
        if row_state == 2:
            continue

        for c_idx, occupant in enumerate(row):
            if occupant is not None and not getattr(occupant, "locked", False):
                row[c_idx] = None
                _snap_card_home(occupant)
        _recompute_row_state(panel, r_idx)

##### POINTER HELPERS #####

_SPIN_DURATION_SEC = 3.0
_SPIN_TURNS_RANGE = (4, 6)  # full rotations added before landing


def _pick_pointer_target(game_state):
    current_spinner = getattr(game_state, "current_spinner", None)
    cards = [
        c
        for c in _iter_cards(game_state)
        if not getattr(c, "locked", False) and c is not current_spinner
    ]
    return random.choice(cards) if cards else None


def _start_pointer_spin(game_state) -> None:
    if _autosolve_lock(game_state):
        return
    pointer = getattr(game_state, "pointer", None)
    if pointer is None:
        return

    chosen = _pick_pointer_target(game_state)
    if chosen is None:
        return

    _snapback_unlocked(game_state)
    game_state.input_locked = True

    start_angle = float(getattr(pointer, "angle", 0.0)) % 360.0
    target_angle = pointer._angle_to_card(chosen) % 360.0
    delta_to_target = (target_angle - start_angle) % 360.0
    turns = random.randint(*_SPIN_TURNS_RANGE)
    total_delta = turns * 360.0 + delta_to_target

    pointer.hovered = False
    pointer.spinning = True
    pointer.spin_target_card = chosen
    pointer.spin_duration = _SPIN_DURATION_SEC
    pointer.spin_remaining = _SPIN_DURATION_SEC
    pointer.spin_start_angle = start_angle
    pointer.spin_target_angle = target_angle
    pointer.spin_total_delta = total_delta

    sound_event.emit_sfx(game_state, "pointer")


def _resolve_pointer_spin(game_state) -> None:
    pointer = getattr(game_state, "pointer", None)
    chosen = getattr(pointer, "spin_target_card", None) if pointer is not None else None
    if chosen is None:
        chosen = _pick_pointer_target(game_state)
    if chosen is None:
        game_state.input_locked = False
        return

    # Lock exact final angle (matches end of ease curve)
    if pointer is not None:
        pointer.angle = float(getattr(pointer, "spin_target_angle", pointer.angle)) % 360.0
        pointer.spin_target_card = None

    game_state.pointed_card = chosen
    game_state.pending_spinner = chosen
    game_state.tally = getattr(game_state, "tally", 0) + values.INC_SPIN
    game_state.input_locked = True
    game_state.kiss_delay_frames = values.TIME.get("debug", 150)

def _autosolve_lock(game_state) -> bool:
    panel = getattr(game_state, "panel", None)
    states = getattr(panel, "states", None)
    if not isinstance(states, list):
        return False
    solved_pairs = sum(1 for state in states if state == 2)
    return solved_pairs >= 3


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

    solve_pairs = getattr(panel, "solve", []) or []
    valid_pairs = {
        (min(pair[0], pair[1]), max(pair[0], pair[1]))
        for pair in solve_pairs
        if isinstance(pair, (tuple, list)) and len(pair) >= 2
    }
    card_match_a = getattr(card_a, "match", None)
    card_match_b = getattr(card_b, "match", None)
    is_valid_match = pair_tuple is not None and (
        pair_tuple in valid_pairs
        or (card_match_a is not None and tuple(card_match_a) == pair_tuple)
        or (card_match_b is not None and tuple(card_match_b) == pair_tuple)
    )

    if is_valid_match:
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
            active_kiss = getattr(game_state, "kiss_phase", None) is not None
            if not active_kiss and getattr(game_state, "current_spinner", None) in (card_a, card_b):
                active_cards = [c for c in _iter_cards(game_state) if not getattr(c, "locked", False)]
                new_spinner = random.choice(active_cards) if active_cards else None
                game_state.current_spinner = new_spinner

                if new_spinner is not None:
                    scene._set_spinner_text1(game_state, new_spinner)
                    game_state.pending_spinner = None
                    game_state.pointed_card = new_spinner

        sound_event.emit_sfx(game_state, "match")
    else:
        game_state.tally = getattr(game_state, "tally", 0) + values.INC_GUESS
        row[0] = None
        row[1] = None
        panel.states[r_idx] = 0
        for c_card in (card_a, card_b):
            c_card.locked = False
            _snap_card_home(c_card)
        sound_event.emit_sfx(game_state, "wrongmatch")


def _drop_selected_card(pos, game_state) -> None:
    card = getattr(game_state, "selected_card", None)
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
            if rect.collidepoint(pos) and occupant is None and row_state != 2:
                slots[r_idx][c_idx] = card
                if hasattr(card, "panel_drop"):
                    card.panel_drop(r_idx, rect.center)
                else:
                    card.posx, card.posy = rect.center
                    _sync_card_rect(card)

                _recompute_row_state(panel, r_idx)
                _evaluate_pair_row(panel, r_idx, rects_by_row, game_state)
                placed = True
                break

    if not placed:
        _snap_card_home(card)
        sound_event.emit_sfx(game_state, "snapback")

    game_state.selected_card = None
    _check_win_condition(game_state)


def _update_pointed_card(pos, game_state) -> None:
    selected = getattr(game_state, "selected_card", None)
    if selected is not None:
        game_state.hovered_card = selected
        return
    hovered = None
    for card in reversed(_iter_cards(game_state)):
        if hasattr(card, "rect") and card.rect.collidepoint(pos):
            hovered = card
            break
    game_state.hovered_card = hovered


##### PLAYER INPUT HELPERS AND LOGIC ######

def _handle_mouse_motion(pos, game_state) -> None:
    card = getattr(game_state, "selected_card", None)
    if card is not None and not getattr(game_state, "input_locked", False):
        ox, oy = getattr(card, "drag_offset", (0, 0))
        card.posx = pos[0] + ox
        card.posy = pos[1] + oy
        _sync_card_rect(card)

    elif game_state.scene_id == 2:
            _update_pointed_card(pos, game_state)
            pointer = getattr(game_state, "pointer", None)
            if pointer is not None:
                pointer.hovered = (
                    not getattr(game_state, "input_locked", False)
                    and not _autosolve_lock(game_state)
                    and not getattr(pointer, "spinning", False)
                    and hasattr(pointer, "rect")
                    and pointer.rect.collidepoint(pos)
                )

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

    sound_event.emit_sfx(game_state, "click")
    if func == 4 or name == "sfx":
        sound_event.toggle_sfx(game_state, btn, state)
    elif func == 5 or name in ("music", "bgm"):
        sound_event.toggle_bgm(game_state, btn, state)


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
    sound_event.emit_sfx(game_state, "click")

    if func == 0:  # Quit
        game_state.running = False

    elif func == 1:  # Return
        game_state.reset_round()
        scene.load(1, game_state)

    elif func in (2, 3):  # Play / Replay
        game_state.reset_round()
        scene.load(2, game_state)

    elif func == 4:  # BGM  # noqa: SIM114
        _trigger_hud_action(btn, state, game_state)

    elif func == 5:  # SFX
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

    if game_state.scene_id == 2 and not getattr(game_state, "input_locked", False):
        pointer = getattr(game_state, "pointer", None)
        if (
            pointer is not None
            and hasattr(pointer, "rect")
            and pointer.rect.collidepoint(pos)
            and not getattr(pointer, "spinning", False)
        ):
            _start_pointer_spin(game_state)
            return

    for card in reversed(_iter_cards(game_state)):
        if getattr(card, "locked", False):
            continue
        if hasattr(card, "rect") and card.rect.collidepoint(pos):
            game_state.selected_card = card
            card.drag_offset = (
                card.rect.centerx - pos[0],
                card.rect.centery - pos[1],
            )
            _vacate_card_from_slots(card, game_state)
            sound_event.emit_sfx(game_state, "card")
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

    if game_state.scene_id == 2 and getattr(game_state, "selected_card", None) is not None:
        _drop_selected_card(pos, game_state)


def handle_event(event: pygame.event.Event, game_state) -> None:
    if event.type == pygame.QUIT:
        game_state.running = False
    elif event.type == pygame.MOUSEMOTION:
        _handle_mouse_motion(event.pos, game_state)
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        _handle_mouse_down(event.pos, game_state)
    elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
        _handle_mouse_up(event.pos, game_state)


# operations.py -> _update_timers(dt: float, game_state)
def _update_timers(dt: float, game_state) -> None:
    frame_step = max(
        1,
        round(
            dt * game_state.REFERENCE_FPS
            if hasattr(game_state, "REFERENCE_FPS")
            else dt * 60.0
        ),
    )

    flow.step_flows(frame_step, game_state)

    delay_frames = getattr(game_state, "kiss_delay_frames", 0)

    if delay_frames > 0 and getattr(game_state, "kiss_phase", None) is None:
        rem_delay = max(0, delay_frames - frame_step)
        game_state.kiss_delay_frames = rem_delay
        if rem_delay == 0:
            _begin_kiss_resolution(game_state)

    _step_kiss_resolution(frame_step, game_state)

    hard_frames = getattr(game_state, "hard_timer_frames", 0)
    if hard_frames > 0:
        game_state.hard_timer_frames = max(0, hard_frames - frame_step)
        if game_state.hard_timer_frames == 0:
            game_state.input_locked = False
            if getattr(game_state, "kiss_phase", None) is None:  # noqa: SIM102
                if hard_frames == 0 and getattr(game_state, "hard_timer_sec", 0.0) <= 0.0:
                    pending = getattr(game_state, "pending_spinner", None)
                    if pending is not None:
                        game_state.current_spinner = pending
                        game_state.pending_spinner = None
                        game_state.pointed_card = None

    if getattr(game_state, "hard_timer_sec", 0.0) > 0.0:
        game_state.hard_timer_sec = max(0.0, game_state.hard_timer_sec - dt)
        if (
            game_state.hard_timer_sec == 0.0
            and getattr(game_state, "hard_timer_frames", 0) == 0
            and getattr(game_state, "kiss_phase", None) is None
        ):
            game_state.input_locked = False
            pending = getattr(game_state, "pending_spinner", None)
            if pending is not None:
                game_state.current_spinner = pending
                game_state.pending_spinner = None
                game_state.pointed_card = None

    soft_frames = getattr(game_state, "soft_timer_frames", 0)
    if soft_frames > 0:
        game_state.soft_timer_frames = max(0, soft_frames - frame_step)

    if getattr(game_state, "soft_timer_sec", 0.0) > 0.0:
        game_state.soft_timer_sec = max(0.0, game_state.soft_timer_sec - dt)


def update(dt: float, game_state) -> None:
    _update_timers(dt, game_state)

    pointer = getattr(game_state, "pointer", None)
    if pointer is not None and getattr(pointer, "spinning", False):
            duration = max(0.001, getattr(pointer, "spin_duration", _SPIN_DURATION_SEC))
            remaining = max(0.0, getattr(pointer, "spin_remaining", 0.0) - dt)
            pointer.spin_remaining = remaining

            u = 1.0 - (remaining / duration)
            eased = 1.0 - (1.0 - u) * (1.0 - u)
            start_angle = getattr(pointer, "spin_start_angle", 0.0)
            delta = getattr(pointer, "spin_total_delta", 0.0)
            pointer.angle = (start_angle + delta * eased) % 360.0

            if remaining <= 0.0:
                pointer.spinning = False
                pointer.spin_remaining = 0.0
                pointer.spin_speed = 0.0
                _resolve_pointer_spin(game_state)

    scene.update(dt, game_state)
