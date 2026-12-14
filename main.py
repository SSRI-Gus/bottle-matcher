from pathlib import Path

import pygame

import assets
import operations
import scene
import sound_event
from game_state import GameState

import os
os.environ.setdefault("SDL_AUDIODRIVER", "pulseaudio")

pygame.init()
try:
    pygame.mixer.init()
except pygame.error:
    print("Warning: No audio device available; running with audio disabled.")

screen = pygame.display.set_mode((1200, 780))
assets.preload()

backdrop = assets.create_backdrop(size=screen.get_size())

clock = pygame.time.Clock()




# Initialize audio, centralized state, assets, and initial title scene (1)

game_state = GameState()
sound_event.init_audio(game_state)

print("Mixer init:", pygame.mixer.get_init())
bgm = assets.audio.get("bgm")
print("BGM sound:", bgm, "channels:", bgm.get_num_channels() if bgm else None, "vol:", bgm.get_volume() if bgm else None)

game_state.assets = assets.preload()
buttons = [
    scene._make_button(5, "sfx_btn", (600, 420), scene_id=1),
    scene._make_button(4, "bgm_btn", (1100, 50), scene_id=1),
]
scene.load(1, game_state)
#sound_event.toggle_bgm(game_state)
running = True

while running:
    dt = clock.tick(60) / 1000.0
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif not game_state.input_locked and event.type in (
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
            pygame.MOUSEMOTION,
        ):
            operations.handle_event(event, game_state)

    operations.update(dt, game_state)
    scene.update(dt, game_state)
    screen.blit(backdrop, (0, 0))
    scene.draw(screen, game_state)
    pygame.display.flip()

pygame.quit()
