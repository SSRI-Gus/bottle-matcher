import pygame


import pygame
import assets

def init_audio(game_state=None, bgm_volume: float = 0.5, sfx_volume: float = 0.7) -> bool:
    if not pygame.mixer.get_init():
        try:
            pygame.mixer.init()
        except pygame.error:
            if game_state is not None:
                game_state.bgm_on = False
                game_state.bgm_enabled = False
                game_state.sfx_on = False
                game_state.sfx_enabled = False
            return False

    if not assets.audio:
        assets.preload()

    bgm_sound = assets.audio.get("bgm")
    if bgm_sound is not None:
        bgm_sound.set_volume(bgm_volume)
        if bgm_sound.get_num_channels() == 0:
            bgm_sound.play(loops=-1)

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


def toggle_bgm(game_state) -> bool:
    current = getattr(game_state, "bgm_on", getattr(game_state, "bgm_enabled", True))
    enabled = not current

    game_state.bgm_on = enabled
    game_state.bgm_enabled = enabled

    bgm_sound = assets.audio.get("bgm")
    if bgm_sound is not None:
        if enabled:
            bgm_sound.set_volume(getattr(game_state, "bgm_volume", 0.5))
            if bgm_sound.get_num_channels() == 0:
                bgm_sound.play(loops=-1)
        else:
            bgm_sound.set_volume(0.0)

    _sync_audio_button(game_state, 4, enabled)
    return enabled


def toggle_sfx(game_state) -> bool:
    current = getattr(game_state, "sfx_enabled", getattr(game_state, "sfx_on", True))
    enabled = not current
    game_state.sfx_enabled = enabled
    game_state.sfx_on = enabled

    target_volume = getattr(game_state, "sfx_volume", 0.7) if enabled else 0.0
    for name, sound in assets.audio.items():
        if name != "bgm" and sound is not None:
            sound.set_volume(target_volume)

    _sync_audio_button(game_state, 5, enabled)
    return enabled

def _sync_audio_button(game_state, func: int, enabled: bool) -> None:
    for btn, state in getattr(game_state, "buttons", {}).items():
        if getattr(btn, "func", None) == func:
            state[2] = enabled
            btn.state[2] = enabled
            btn.image = assets.slice_button(btn.func, state)
            btn.surf = btn.image


def play_sound(game_state, key):
    if not _sfx_enabled(game_state):
        return
    sounds = game_state.assets.get("sounds", {}) if isinstance(game_state.assets, dict) else {}
    sound = sounds.get(key)
    if sound is not None:
        sound.play()


def play_click(game_state):
    play_sound(game_state, "click")


def play_spin(game_state):
    play_sound(game_state, "spin")


def play_lock(game_state):
    play_sound(game_state, "lock")
