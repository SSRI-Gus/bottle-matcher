import random

import pygame

import assets
import game_state  # noqa: F401
import values

_USED_PORTRAITS: set = set()


def reset_used_portraits() -> None:
    _USED_PORTRAITS.clear()


def pick_unique_portrait(portraits):
    if not portraits:
        return None
    available = [p for p in portraits if p not in _USED_PORTRAITS]
    if not available:
        _USED_PORTRAITS.clear()
        available = list(portraits)
    picked = random.choice(available)
    _USED_PORTRAITS.add(picked)
    return picked




class Card:
    def __init__(self, card_id, match_pair, likes_tuple, image=None, portraits=None):
            self.id = card_id

            if card_id <= 3:
                self.gender = 0
            elif card_id <= 6:
                self.gender = 1
            else:
                self.gender = random.choice([0, 1])

            # 0: female, 1: male
            if self.gender == 0:
                self.name = values.NAMES[random.randint(0, 24)]
                picked = pick_unique_portrait(list(range(1, 17)))
            else:
                self.name = values.NAMES[random.randint(25, 49)]
                picked = pick_unique_portrait(list(range(17, 33)))

            self.portrait: int = picked if isinstance(picked, int) else 1

            self.homex, self.homey = values.get_coord(f"card{card_id}", (600, 414))
            self.posx = self.homex
            self.posy = self.homey

            self.surf: pygame.Surface = assets.slice_portrait(self.portrait)
            self.image: pygame.Surface = image if isinstance(image, pygame.Surface) else self.surf
            self.rect: pygame.Rect = self.surf.get_rect(center=(self.posx, self.posy))

            self.likes = likes_tuple  # tuple of 3 distinct card IDs (excluding self.id)
            self.match = match_pair  # sorted tuple (smaller_id, larger_id)

            # Flags
            self.locked = False
            self.selected = False
            # debug.debug_card_init(game_state, self)


    def _sync_rect(self) -> None:
            if self.rect is not None:
                self.rect.center = (int(round(self.posx)), int(round(self.posy)))  # noqa: RUF046

    def update_pos(self, mx, my):
        if not self.locked:
            self.posx = mx
            self.posy = my
            self._sync_rect()

    def panel_drop(self, pair_idx, slot_pos):
        self.selected = False
        self.posx, self.posy = slot_pos
        self._sync_rect()

    def panel_lock(self, pair_idx, slot_pos):
        self.selected = False
        self.locked = True
        self.posx, self.posy = slot_pos
        self._sync_rect()

    def snapback(self):
        self.posx = self.homex
        self.posy = self.homey
        self.selected = False
        self._sync_rect()


class Deck:
    def __init__(self):
        reset_used_portraits()
        self.deck = {}
        self.pairs, card_data = self.matchmaker()

        card_id = 1
        while card_id <= 8:
            info = card_data[card_id]
            card = Card(card_id, info["match"], info["likes"])
            self.deck[card_id] = card
            card_id += 1

    def matchmaker(self):
        all_ids = list(range(1, 9))
        shuffled_ids = all_ids.copy()
        random.shuffle(shuffled_ids)

        pairs = []
        partner_map = {}

        for i in range(0, len(shuffled_ids), 2):
            a = shuffled_ids[i]
            b = shuffled_ids[i + 1]
            pair_tuple = (min(a, b), max(a, b))
            pairs.append(pair_tuple)
            partner_map[a] = b
            partner_map[b] = a

        card_data = {}
        for cid in all_ids:
            partner_id = partner_map[cid]
            match_tuple = (min(cid, partner_id), max(cid, partner_id))

            other_non_partner_ids = [x for x in all_ids if x != cid and x != partner_id]
            extra_likes = random.sample(other_non_partner_ids, 2)
            likes_list = [partner_id] + extra_likes
            random.shuffle(likes_list)
            likes_tuple = tuple(likes_list)

            card_data[cid] = {
                "match": match_tuple,
                "likes": likes_tuple,
            }

        return pairs, card_data


class Panel:
    def __init__(self, solve_pairs):
        self.solve = list(solve_pairs)         # 4 target tuples (smaller_id, larger_id)
        self.states = [0, 0, 0, 0]             # 0: open, 1: one in, 2: locked
        self.slots = [[None, None] for _ in range(4)]

    def is_complete(self):
        return all(state == 2 for state in self.states)



class Pointer:
    def __init__(self):
            self.homex, self.homey = values.get_coord("center", (600, 414))
            self.posx = self.homex
            self.posy = self.homey
            self.angle = 0.0
            self.momentum = 0.0
            self.spin_speed = 0.0
            self.spin_remaining = 0.0
            self.spinning = False
            self.state = 0
            self.surf = assets.images.get("pointer")
            self.image = self.surf
            if self.surf is not None:
                self.rect = self.surf.get_rect(center=(int(round(self.posx)), int(round(self.posy))))  # noqa: RUF046
            else:
                self.rect = pygame.Rect(0, 0, 48, 48)
                self.rect.center = (int(round(self.posx)), int(round(self.posy)))  # noqa: RUF046


    def snap_slip(self, deck_cards):
        sector = int((self.angle % 360) // 45)  # 0..7
        for step in range(8):
            idx = (sector + step) % 8
            card_id = idx + 1
            card = deck_cards.get(card_id)
            if card is not None and not card.locked:
                self.angle = idx * 45
                return card
        return None


class Button:
    def __init__(
        self,
        func: int,
        pos: tuple[int, int],
        scene_id: int,
        surf: pygame.Surface | None = None,
        rect: pygame.Rect | None = None,
    ):
        self.func = func  # 0:Quit, 1:Return, 2:Play, 3:Replay, 4:bgm, 5:sfx, 6:rules
        self.scene = scene_id

        self.state: list[bool] = [False, False, False, False]
        self.needs_refresh: bool = False
        self.image: pygame.Surface = (
            surf if surf is not None else assets.slice_button(self.func, self.state)
        )
        self.surf: pygame.Surface = self.image
        self.rect: pygame.Rect = (
            rect if rect is not None else self.image.get_rect(center=pos)
        )



    def hover_update(self, mouse_pos):
        self.hover = self.rect is not None and self.rect.collidepoint(mouse_pos)

    def click_event(self):
        if self.hover:
            self.clicked = True
            if self.func in (4, 5):
                self.pressed = not self.pressed
            elif self.func == 6:
                self.open = not self.open


class HudButtons:
    def __init__(self, *buttons):
        self.items = list(buttons)

    def add(self, *buttons):
        self.items.extend(buttons)

    def clear(self):
        self.items.clear()


class Buttons:
    def __init__(self, *buttons):
        self.items = list(buttons)

    def add(self, *buttons):
        self.items.extend(buttons)

    def clear(self):
        self.items.clear()


class Updatables:
    def __init__(self, *items):
        self.items = list(items)

    def add(self, *items):
        self.items.extend(items)

    def clear(self):
        self.items.clear()

    def update(self, *args, **kwargs):
        for item in self.items:
            item.update(*args, **kwargs)
