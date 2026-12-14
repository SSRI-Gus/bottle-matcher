import pygame

import scene
import sound_event
import values


def get_pair_slot_positions(pair_idx, slot_offset_x=36):
    px, py = values.COORD.get(f"panel{pair_idx + 1}", (200, 75))
    pos_0 = (px - slot_offset_x, py)
    pos_1 = (px + slot_offset_x, py)
    return pos_0, pos_1


def validate(panel, deck, pair, card, pos_0=None, pos_1=None):
    if card.locked:
        return

    if pos_0 is None or pos_1 is None:
        pos_0, pos_1 = get_pair_slot_positions(pair)

    if panel.states[pair] == 0:
        panel.slots[pair][0] = card
        panel.states[pair] = 1
        card.panel_drop(pair, pos_0)

    elif panel.states[pair] == 1:
        first_card = panel.slots[pair][0]
        candidate = (min(first_card.id, card.id), max(first_card.id, card.id))

        if candidate in panel.solve:
            panel.slots[pair][1] = card
            panel.states[pair] = 2
            first_card.panel_lock(pair, pos_0)
            card.panel_lock(pair, pos_1)

            solved = sum(1 for state in panel.states if state == 2)
            if solved == 3:
                resolve(panel, deck)
        else:
            panel.slots[pair][0] = None
            panel.states[pair] = 0
            first_card.snapback()
            card.snapback()

    else:
        card.snapback()


def resolve(panel, deck, game_state=None):
    target_pair = None
    for idx, state in enumerate(panel.states):
        if state != 2:
            target_pair = idx
            break

    if target_pair is None:
        return

    pos_0, pos_1 = get_pair_slot_positions(target_pair)
    existing_card = panel.slots[target_pair][0]
    cards = deck.deck if hasattr(deck, "deck") else deck

    if existing_card is not None:
        existing_card.panel_lock(target_pair, pos_0)
        remaining = [
            card for card in cards.values()
            if not card.locked and card is not existing_card
        ]
        if len(remaining) == 1:
            partner_card = remaining[0]
            panel.slots[target_pair][1] = partner_card
            partner_card.panel_lock(target_pair, pos_1)
    else:
        remaining = [card for card in cards.values() if not card.locked]
        if len(remaining) == 2:
            card_a, card_b = remaining
            panel.slots[target_pair][0] = card_a
            panel.slots[target_pair][1] = card_b
            card_a.panel_lock(target_pair, pos_0)
            card_b.panel_lock(target_pair, pos_1)

    panel.states[target_pair] = 2
    if game_state is not None:
        scene.load(3, game_state)


def handle_event(event, game_state):
    if event.type == pygame.MOUSEMOTION:
        x, y = event.pos
        card = getattr(game_state, "selected_card", None)
        if card is not None and not card.locked:
            card.update_pos(x, y)

    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        x, y = event.pos
        updatables = getattr(game_state, "updatables", None)
        items = updatables.items if updatables is not None else []
        for button in items:
            if getattr(button, "rect", None) and button.rect.collidepoint(x, y):
                button.click_event()
                if button.func == 0:
                    game_state.running = False
                elif button.func == 1:
                    scene.load(1, game_state)
                elif button.func in (2, 3):
                    scene.load(2, game_state)
                elif button.func == 4:
                    sound_event.toggle_bgm(game_state)
                elif button.func == 5:
                    sound_event.toggle_sfx(game_state)
                elif button.func == 6:
                    game_state.rolldown_open = button.open

    elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
        pass


def update(dt, game_state):
    if hasattr(game_state, "updatables") and game_state.updatables:
        game_state.updatables.update(dt)
        timing(dt, game_state)


def timing(dt, game_state):
    if game_state.hard_timer_sec > 0.0:
        game_state.hard_timer_sec = max(0.0, game_state.hard_timer_sec - dt)
        game_state.input_locked = game_state.hard_timer_sec > 0.0

    if game_state.soft_timer_sec > 0.0:
        game_state.soft_timer_sec = max(0.0, game_state.soft_timer_sec - dt)
