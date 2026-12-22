import json
import random
from pathlib import Path

import entities
import values

DEFAULT_LOSCORE_PATH = Path(__file__).resolve().parent / "loscore.json"
DEFAULT_DEBUG_PATH = Path(__file__).resolve().parent / "debug.json"
REFERENCE_FPS = 60.0


class GameState:
    def __init__(self, loscore_path=DEFAULT_LOSCORE_PATH, debug_path=DEFAULT_DEBUG_PATH):
        self.debug = False
        self.loscore_path = Path(loscore_path)
        self.debug_path = Path(debug_path)
        self.running = True
        self.sfx_enabled = True
        self.bgm_on = True
        self.sfx_on = True
        self.scene_id = 1
        self.splash = True
        self.hud_buttons = {}
        self.buttons = {}
        self.rules_open = False
        self.rolldown_open = False
        self.rolldown_progress = 0.0
        self.rules_width = 0
        self.rules_height = 0
        self.assets = {}
        self.text_carousel: list[dict[str, object] | None] = [None, None, None, None]
        self.text_cursor = 0
        self.kiss_phase: str | None = None
        self.kiss_timer_frames: int = 0
        self.kiss_snapshot: tuple[object, object] = (None, None)
        self.kiss_hearts: dict[int, int] = {}       # card_id -> 1-based cell index (1..4)
        self.kiss_lips_cell: int | None = None       # 1-based cell index (1..2) or None
        self.kiss_good: bool | None = None
        self.kiss_upgraded: bool = False
        self.hard_timer_sec = 0.0
        self.soft_timer_sec = 0.0
        self.hard_timer_frames = 0
        self.soft_timer_frames = 0
        self.load = True
        self.loscore = self.load_loscore()
        self.low_score = self.loscore
        self.reset()

    def reset(self):
        self.tally = 0
        self.new_record = False
        self.input_locked = False
        self.hard_timer_sec = 0.0
        self.soft_timer_sec = 0.0
        self.hard_timer_frames = 0
        self.soft_timer_frames = 0
        self.pointed_card = None
        self.selected_card = None
        self.hovered_card = None
        self.win_icons_active = False
        self.deck = entities.Deck()
        self.panel = entities.Panel(self.deck.pairs)
        self.pointer = entities.Pointer()
        self.pointer.spinning = False
        self.pointer.angle = 0.0
        self.pointer_visible = False
        self.rules_open = False
        self.rolldown_open = False
        self.rolldown_progress = 0.0

        card_pool = list(self.deck.deck.values())
        self.current_spinner = random.choice(card_pool) if card_pool else None
        if self.current_spinner is not None and hasattr(self.pointer, "_angle_to_card"):
                    self.pointer.angle = float(self.pointer._angle_to_card(self.current_spinner)) % 360.0

    def reset_round(self):
        self.reset()

    ### SAVE file operations ###

    def load_loscore(self):
        try:
            if not self.loscore_path.exists():
                return None

            with self.loscore_path.open("r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                return None

            value = data.get("loscore")

            if isinstance(value, int) and not isinstance(value, bool):
                return value

            return None
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return None

    def save_loscore(self):
        try:
            self.loscore_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"loscore": self.loscore}
            with self.loscore_path.open("w", encoding="utf-8") as file:
                json.dump(payload, file, indent=2)
        except OSError:
            pass

    def update_loscore(self, round_tally=None):
        compare = self.tally if round_tally is None else round_tally

        if self.loscore is None or compare < self.loscore:
            self.loscore = compare
            self.low_score = compare
            self.new_record = True
            self.save_loscore()

    def _release_selected_card(self):
        selected = self.selected_card
        if selected is not None:
            if hasattr(selected, "homex") and hasattr(selected, "homey"):
                selected.posx = selected.homex
                selected.posy = selected.homey
            if hasattr(selected, "_sync_rect"):
                selected._sync_rect()
            self.selected_card = None

    def timer_hard(self, time_key: str):
        frames = values.TIME.get(time_key, 0)
        if frames > 0:
            self.hard_timer_frames = max(self.hard_timer_frames, frames)
            self.input_locked = True
            self._release_selected_card()

    def timer_soft(self, time_key: str):
        frames = values.TIME.get(time_key, 0)
        if frames > 0:
            self.soft_timer_frames = max(self.soft_timer_frames, frames)

    #### DEBUG functions ####
    def dump_state(self, output_path=None):
        target = Path(output_path) if output_path is not None else self.debug_path
        snapshot = {
            "running": self.running,
            "scene_id": self.scene_id,
            "bgm_on": self.bgm_on,
            "sfx_on": self.sfx_on,
            "input_locked": self.input_locked,
            "hard_timer_frames": getattr(self, "hard_timer_frames", 0),
            "soft_timer_frames": getattr(self, "soft_timer_frames", 0),
            "tally": self.tally,
            "loscore": self.loscore,
            "new_record": self.new_record,
            "rules_open": self.rules_open,
            "rules_width": self.rules_width,
            "rules_height": self.rules_height,
            "current_spinner": repr(self.current_spinner),
            "pointed_card": repr(self.pointed_card),
            "selected_card": repr(self.selected_card),
            "button_count": len(self.buttons),
            "hud_button_count": len(self.hud_buttons),
            "deck": _serialize_deck(getattr(self, "deck", None)),
            "panel": _serialize_panel(getattr(self, "panel", None)),
        }
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8") as file:
                json.dump(snapshot, file, indent=2, default=str)
        except OSError:
            pass


def _serialize_card(card) -> dict[str, object] | str | None:
    if card is None:
        return None
    if not hasattr(card, "id"):
        return repr(card)
    return {
        "id": card.id,
        "name": getattr(card, "name", None),
        "gender": getattr(card, "gender", None),
        "portrait": getattr(card, "portrait", None),
        "pos": [getattr(card, "posx", None), getattr(card, "posy", None)],
        "home": [getattr(card, "homex", None), getattr(card, "homey", None)],
        "likes": getattr(card, "likes", None),
        "match": getattr(card, "match", None),
        "locked": getattr(card, "locked", False),
        "selected": getattr(card, "selected", False),
    }


def _serialize_deck(deck) -> dict | None:
    if deck is None:
        return None
    raw_cards = getattr(deck, "deck", {})
    cards_out = {}
    if isinstance(raw_cards, dict):
        for cid, card in raw_cards.items():
            cards_out[str(cid)] = _serialize_card(card)
    return {
        "pairs": list(getattr(deck, "pairs", [])),
        "cards": cards_out,
    }


def _serialize_panel(panel) -> dict | None:
    if panel is None:
        return None
    raw_slots = getattr(panel, "slots", [])
    slots_out = []
    if isinstance(raw_slots, list):
        for row in raw_slots:
            if isinstance(row, list):
                slots_out.append([_serialize_card(cell) for cell in row])
            else:
                slots_out.append(_serialize_card(row))
    return {
        "solve": list(getattr(panel, "solve", [])),
        "states": list(getattr(panel, "states", [])),
        "slots": slots_out,
        "complete": panel.is_complete() if hasattr(panel, "is_complete") else None,
    }
