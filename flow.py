# ===== flow.py =====
import scene
import sound_event
import values

_ROLLIN_CARD_IDS: tuple[int, ...] = tuple(range(1, 9))


_ROLLIN_STEPS = (
    ("silence_lips", "silence"),
    ("starting_round", "comma"),
    ("welcoming_guests", "comma"),
    *((f"deal_card_{cid}", "beat") for cid in _ROLLIN_CARD_IDS),
    ("spinner_gap", "pause"),
    ("announce_spinner", "debug"),
)

_KISS_STEPS: tuple[tuple[str, str], ...] = (
    ("announce_pointed", "debug"),
    ("kissing_cards", "debug"),
    ("lips_sfx", "debug"),
    ("result_gate", "debug"),
    ("handoff", "debug"),
)

_WIN_ROLL_STEPS: tuple[tuple[str, str], ...] = (
    ("congrats", "silence"),
    ("solved_msg", "comma"),
    ("tally_val", "comma"),
    ("new_record", "comma"),
    ("thanks", "beat"),
)

_FLOW_STEPS: dict[str, tuple[tuple[str, str], ...]] = {
    "rollin": _ROLLIN_STEPS,
    "kiss": _KISS_STEPS,
    "win_roll": _WIN_ROLL_STEPS,
}


def _start_flow(
    game_state,
    kind: str,
    steps: tuple[tuple[str, str], ...],
) -> None:
    game_state.flow_kind = kind
    game_state.flow_steps = steps
    game_state.flow_step_idx = 0
    game_state.flow_timer_frames = 0
    game_state.flow_phase = None
    _enter_flow_step(game_state, 0)


def start_scene2_rollin(game_state) -> None:
    import scene

    game_state.pointer_visible = False
    game_state.input_locked = True
    game_state.kiss_lips_cell = 1
    game_state.kiss_hearts = {}
    game_state.rollin_card_id = None
    game_state.rollin_phase = None
    game_state.rollin_timer_frames = 0
    scene._carousel_clear(game_state)
    _start_flow(game_state, "rollin", _ROLLIN_STEPS)


def start_kiss_flow(game_state) -> None:
    spinner = getattr(game_state, "current_spinner", None)
    pointed = getattr(game_state, "pointed_card", None)
    game_state.kiss_snapshot = (spinner, pointed)
    game_state.kiss_hearts = {}
    game_state.kiss_lips_cell = None
    game_state.kiss_good = None
    game_state.kiss_upgraded = False
    game_state.pending_spinner = None
    game_state.input_locked = True
    _start_flow(game_state, "kiss", _KISS_STEPS)


def start_win_roll(game_state) -> None:
    game_state.input_locked = True
    game_state.win_icons_active = True
    _start_flow(game_state, "win_roll", _WIN_ROLL_STEPS)


def _enter_flow_step(game_state, step_idx: int) -> None:
    kind_raw = getattr(game_state, "flow_kind", None)
    kind = kind_raw if isinstance(kind_raw, str) else None
    raw_steps = getattr(game_state, "flow_steps", None)
    steps: tuple[tuple[str, str], ...] = (
            raw_steps
            if isinstance(raw_steps, tuple)
            else (_FLOW_STEPS.get(kind, ()) if kind is not None else ())
        )

    if step_idx >= len(steps):
        _finish_flow(game_state, kind)
        return

    phase, time_key = steps[step_idx]
    frames = values.TIME.get(time_key, 30)
    game_state.flow_step_idx = step_idx
    game_state.flow_phase = phase
    game_state.flow_timer_frames = frames

    if kind == "rollin":
        _enter_rollin_step(game_state, phase)
    elif kind == "kiss":
        _enter_kiss_step(game_state, phase)
    elif kind == "win_roll":
        _enter_win_roll_step(game_state, phase)


def _enter_rollin_step(game_state, phase: str) -> None:


    white = (245, 245, 250)
    blue = scene.BLUE_COLOR
    game_state.rollin_phase = phase

    if phase == "silence_lips":
        game_state.kiss_lips_cell = 1
        game_state.rollin_card_id = None
    elif phase == "starting_round":
        game_state.kiss_lips_cell = None
        scene._carousel_set(game_state, "Starting new round:", "textN", font_key="gametext", color=white)
    elif phase == "welcoming_guests":
        scene._carousel_set(game_state, "Welcoming guests", "textN", font_key="gametext", color=white)
    elif phase.startswith("deal_card_"):
        cid = int(phase.rsplit("_", 1)[-1])
        game_state.rollin_card_id = cid
        revealed = getattr(game_state, "rollin_revealed_ids", None)
        if not isinstance(revealed, set):
            revealed = set()
            game_state.rollin_revealed_ids = revealed
        revealed.add(cid)

        card = getattr(getattr(game_state, "deck", None), "deck", {}).get(cid)
        name = getattr(card, "name", "")
        sound_event.emit_sfx(game_state, "card")
        scene._carousel_set(game_state, f"{name}", "textN", font_key="gametext_small", color=white)
    elif phase == "announce_spinner":
        game_state.rollin_card_id = None
        spinner = getattr(game_state, "current_spinner", None)
        s_name = getattr(spinner, "name", "")
        scene._carousel_set(
            game_state,
            f"{s_name} is the spinner.",
            "textN",
            font_key="gametext",
            color=white,
            runs=[(s_name, blue), (" is the spinner.", white)],
        )


def _exit_flow_step(game_state, kind: str | None, phase: str | None) -> None:
    if kind == "rollin" and phase and phase.startswith("deal_card_"):
        cid = int(phase.rsplit("_", 1)[-1])
        card = getattr(getattr(game_state, "deck", None), "deck", {}).get(cid)
        if card is not None and hasattr(card, "snapback"):
            card.snapback()
        game_state.rollin_card_id = None


def _finish_flow(game_state, kind: str | None) -> None:
    game_state.flow_kind = None
    game_state.flow_steps = ()
    game_state.flow_step_idx = 0
    game_state.flow_phase = None
    game_state.flow_timer_frames = 0

    if kind == "rollin":
        _finish_rollin(game_state)
    elif kind == "kiss":
        _finish_kiss(game_state)
    elif kind == "win_roll":
        game_state.input_locked = False




def _finish_rollin(game_state) -> None:


    game_state.rollin_phase = None
    game_state.rollin_timer_frames = 0
    game_state.rollin_card_id = None
    game_state.kiss_lips_cell = None
    scene._carousel_clear(game_state)

    spinner = getattr(game_state, "current_spinner", None)
    if spinner is not None:
        s_name = getattr(spinner, "name", "")
        white = (245, 245, 250)
        scene._carousel_set(
            game_state,
            f"{s_name} is the spinner.",
            "text1",
            font_key="gametext",
            color=white,
            runs=[(s_name, scene.BLUE_COLOR), (" is the spinner.", white)],
        )
    game_state.input_locked = False


def _enter_kiss_step(game_state, phase: str) -> None:

    import sound_event

    spinner, pointed = game_state.kiss_snapshot
    game_state.kiss_phase = phase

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
            cid: 3 for cid in (getattr(spinner, "id", None), getattr(pointed, "id", None)) if cid is not None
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
        cell = 4 if is_good else 1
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


def _finish_kiss(game_state) -> None:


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


def _enter_win_roll_step(game_state, phase: str) -> None:




    white = (245, 245, 250)
    blue = scene.BLUE_COLOR
    gold = scene.GOLD_COLOR

    if phase == "congrats":
        sound_event.emit_sfx(game_state, "win")
        scene._carousel_set(
            game_state,
            "CONGRATULATIONS!",
            "text1",
            font_key="ui",
            color=blue,
        )
    elif phase == "solved_msg":
        scene._carousel_set(
            game_state,
            "All matches solved with a Tally of:",
            "textN",
            font_key="gametext",
            color=white,
        )
    elif phase == "tally_val":
        scene._carousel_set(
            game_state,
            f"{getattr(game_state, 'tally', 0)}",
            "textN",
            font_key="ui",
            color=blue,
        )
    elif phase == "new_record":
        if getattr(game_state, "new_record", False):
            sound_event.emit_sfx(game_state, "match")
            scene._carousel_set(
                game_state,
                "A NEW RECORD!",
                "textN",
                font_key="ui",
                color=gold,
            )
        else:
            game_state.flow_timer_frames = 0
    elif phase == "thanks":
        scene._carousel_set(
            game_state,
            "Thank you for playing!",
            "textN",
            font_key="ui",
            color=white,
        )


def step_flows(frame_step: int, game_state) -> None:
    kind = getattr(game_state, "flow_kind", None)
    if kind is None:
        return

    rem = max(0, getattr(game_state, "flow_timer_frames", 0) - frame_step)
    game_state.flow_timer_frames = rem
    if kind == "kiss":
        game_state.kiss_timer_frames = rem
    elif kind == "rollin":
        game_state.rollin_timer_frames = rem

    if rem == 0:
        phase = getattr(game_state, "flow_phase", None)
        _exit_flow_step(game_state, kind, phase)
        next_idx = getattr(game_state, "flow_step_idx", 0) + 1
        _enter_flow_step(game_state, next_idx)
