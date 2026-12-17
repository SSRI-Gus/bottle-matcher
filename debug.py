# ===== debug.py =====
from pathlib import Path

import scene
import values


def debug_card_init(game_state, card) -> None:
    if not is_debug(game_state):
        return

    print(f"[DEBUG] Card {card.id}: portrait={card.portrait}, gender={card.gender}, name={card.name}")


def debug_scene2_pointer(game_state) -> None:
    if not is_debug(game_state):
        return

    print(f"[DEBUG] Scene 2 pointer initialized: {game_state.pointer}")

def is_debug(game_state) -> bool:
    return bool(getattr(game_state, "debug", False))


def debug_log(game_state, message: str) -> None:
    if not is_debug(game_state):
        return

    print(f"[DEBUG] {message}")

def debug_scene2_draw(game_state) -> None:
    if not is_debug(game_state):
        return

    print(f"[DEBUG] Scene 2 draw: tally={getattr(game_state, 'tally', 0)}, pointer={getattr(game_state, 'pointer', None)}")


def debug_dump_state(game_state, output_path: str | Path | None = None) -> None:
    if not is_debug(game_state):
        return
    if hasattr(game_state, "dump_state"):
        game_state.dump_state(output_path)


def debug_win_round(game_state) -> None:
    if not is_debug(game_state):
        return
    _call_win(game_state)



def _call_dump(game_state):
    if not getattr(game_state, "debug", False):
        return
    dump_fn = getattr(game_state, "dump_state", None)
    if callable(dump_fn):
        dump_fn()


def _call_win(game_state):
    if not getattr(game_state, "debug", False):
        return

    panel = getattr(game_state, "panel", None)
    if panel is not None:
        panel.states = [2, 2, 2, 2]
        if hasattr(panel, "slots") and hasattr(panel, "solve"):
            deck_cards = getattr(getattr(game_state, "deck", None), "deck", {})
            for idx, pair in enumerate(panel.solve[:4]):
                if idx < len(panel.slots) and isinstance(panel.slots[idx], list):
                    a_id, b_id = pair
                    if len(panel.slots[idx]) >= 2:
                        card_a = deck_cards.get(a_id, panel.slots[idx][0])
                        card_b = deck_cards.get(b_id, panel.slots[idx][1])
                        panel.slots[idx][0] = card_a
                        panel.slots[idx][1] = card_b
                        for c in (card_a, card_b):
                            if c is not None and hasattr(c, "locked"):
                                c.locked = True

    win_scene_id = 3
    game_state.scene_id = win_scene_id
    scene.load(win_scene_id, game_state)

import pygame

import scene


class MuckWinButton:
    """Self-contained debug-only button in top-left of Scene 2 that calls _call_win."""

    def __init__(self, rect: pygame.Rect | None = None):
        self.rect = rect if rect is not None else pygame.Rect(16, 16, 116, 36)
        self.hovered = False
        self.pressed = False

    def handle_event(self, event: pygame.event.Event, game_state) -> bool:
        if not is_debug(game_state) or getattr(game_state, "scene_id", None) != 2:
            return False

        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
            return False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
                return True
            return False

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was_pressed = self.pressed
            self.pressed = False
            self.hovered = self.rect.collidepoint(event.pos)
            if was_pressed and self.hovered:
                _call_win(game_state)
                return True

        return False

    def draw(self, screen: pygame.Surface, game_state) -> None:
        if not is_debug(game_state) or getattr(game_state, "scene_id", None) != 2:
            return

        bg = (195, 75, 55) if self.pressed else ((225, 110, 65) if self.hovered else (150, 55, 45))
        pygame.draw.rect(screen, bg, self.rect, border_radius=6)
        pygame.draw.rect(screen, (255, 225, 140), self.rect, width=2, border_radius=6)

        font = pygame.font.SysFont(None, 22)
        label = font.render("MUCK WIN", True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=self.rect.center))

def debug_panel_solutions(screen: pygame.Surface, game_state) -> None:
    if not is_debug(game_state) or getattr(game_state, "scene_id", None) != 2:
        return

    panel = getattr(game_state, "panel", None)
    solve = getattr(panel, "solve", None)
    if not isinstance(solve, list):
        return

    font = pygame.font.SysFont(None, 22)

    for idx, pair in enumerate(solve[:4]):
        base_x, base_y = values.get_coord(f"panel{idx + 1}", (200 + idx * 266, 75))
        if isinstance(pair, (tuple, list)):
            label = " ".join(str(x) for x in pair)
        else:
            label = str(pair)

        surf = font.render(label, True, (255, 235, 130))
        rect = surf.get_rect(center=(int(round(base_x)), int(round(base_y)) - 54))  # noqa: RUF046
        screen.blit(surf, rect)
