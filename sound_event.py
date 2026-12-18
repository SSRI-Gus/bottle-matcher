import pygame

import assets





def emit_sfx(game_state, key: str, volume: float | None = None) -> None:
    if not is_sfx_enabled(game_state):
        return

    sound = assets.audio.get(key)
    if sound is None and isinstance(getattr(game_state, "assets", None), dict):
        sound = game_state.assets.get("audio", {}).get(key)

    if sound is not None:
        if volume is not None:
            sound.set_volume(volume)
        sound.play()




def init_audio(game_state=None, bgm_volume: float = 0.5, sfx_volume: float = 0.7) -> bool:
    if not pygame.mixer.get_init():
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        except pygame.error:
            if game_state is not None:
                game_state.bgm_on = False
                game_state.bgm_enabled = False
                game_state.sfx_on = False
                game_state.sfx_enabled = False
                _sync_audio_button(game_state, 4, True)  # 4: sfx
                _sync_audio_button(game_state, 5, True)  # 5: bgm
            return False

    if not assets.audio:
        assets.preload()

    bgm_sound = assets.audio.get("bgm")
    if bgm_sound is not None:
        bgm_sound.set_volume(bgm_volume)
        bgm_sound.stop()
        channel = bgm_sound.play(loops=-1)
        if game_state is not None:
            game_state.bgm_channel = channel

    for name, sound in assets.audio.items():
        if name != "bgm" and sound is not None:
            sound.set_volume(sfx_volume)

    if game_state is not None:
        game_state.bgm_on = True
        game_state.bgm_enabled = True
        game_state.sfx_on = True
        game_state.sfx_enabled = True
        game_state.bgm_volume = bgm_volume
        game_state.sfx_volume = sfx_volume
        _sync_audio_button(game_state, 4, True)
        _sync_audio_button(game_state, 5, True)

    return True


def toggle_sfx(game_state, btn=None, state=None) -> bool:
    current = bool(getattr(game_state, "sfx_enabled", getattr(game_state, "sfx_on", True)))
    enabled = not current

    game_state.sfx_enabled = enabled
    game_state.sfx_on = enabled

    target_volume = float(getattr(game_state, "sfx_volume", 0.7)) if enabled else 0.0
    for name, sound in assets.audio.items():
        if name != "bgm" and sound is not None:
            sound.set_volume(target_volume)

    _sync_audio_button(game_state, 4, enabled)
    if btn is not None and isinstance(state, list) and len(state) >= 3:
        state[2] = enabled
        btn.state = list(state)
        btn.needs_refresh = True
    return enabled


def toggle_bgm(game_state, btn=None, state=None) -> bool:
    current = bool(
        getattr(game_state, "bgm_on", getattr(game_state, "bgm_enabled", True))
    )
    enabled = not current
    game_state.bgm_on = enabled
    game_state.bgm_enabled = enabled

    target_vol = float(getattr(game_state, "bgm_volume", 0.5)) if enabled else 0.0

    bgm_sound = assets.audio.get("bgm")
    if bgm_sound is not None:
        bgm_sound.set_volume(target_vol)

    bgm_channel = getattr(game_state, "bgm_channel", None)
    if bgm_channel is not None:
        bgm_channel.set_volume(target_vol)

    if pygame.mixer.get_init():
        if enabled:
            pygame.mixer.music.set_volume(target_vol)
            pygame.mixer.music.unpause()
        else:
            pygame.mixer.music.set_volume(0.0)
            pygame.mixer.music.pause()

    _sync_audio_button(game_state, 5, enabled)
    if btn is not None and isinstance(state, list) and len(state) >= 3:
        state[2] = enabled
        btn.state = list(state)
        btn.needs_refresh = True
    return enabled


def _sync_audio_button(game_state, func: int, enabled: bool) -> None:
    hud_buttons = getattr(game_state, "hud_buttons", {})
    for btn, state in hud_buttons.items():
        if getattr(btn, "func", None) == func:
            anchor = btn.rect.center
            if isinstance(state, list) and len(state) >= 4:
                hovered = bool(state[0])
                state[2] = enabled
                target_state = [hovered, False, enabled, False]
                state[:] = target_state
            else:
                target_state = [False, False, enabled, False]
                hud_buttons[btn] = list(target_state)

            btn.state = list(target_state)
            sliced = assets.slice_button(btn.func, target_state)
            if sliced is not None:
                btn.image = sliced
                btn.surf = sliced
                btn.rect = btn.image.get_rect(center=anchor)
            btn.needs_refresh = False


def is_sfx_enabled(game_state) -> bool:
    return bool(
        getattr(game_state, "sfx_enabled", getattr(game_state, "sfx_on", True))
    )


def play_sfx(game_state, key: str) -> None:
    if not is_sfx_enabled(game_state):
        return

    sounds = (
        game_state.assets.get("audio", {})
        if hasattr(game_state, "assets") and isinstance(game_state.assets, dict)
        else {}
    )
    sound = sounds.get(key) or assets.audio.get(key)
    if sound is not None:
        sound.play()
