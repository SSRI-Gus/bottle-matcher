import asyncio

import pygame

import assets
import operations
import scene
import sound_event
from game_state import GameState


async def main() -> None:
    pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
    pygame.init()
    try:
        pygame.mixer.init()
    except pygame.error:
        print("Warning: No audio device available; running with audio disabled.")

    screen = pygame.display.set_mode((1200, 780))
    game_state = GameState()
    game_state.assets = assets.preload()
    sound_event.init_audio(game_state)

    backdrop = assets.create_backdrop(size=screen.get_size())
    clock = pygame.time.Clock()

    scene.load(1, game_state)

    while game_state.running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game_state.running = False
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
        await asyncio.sleep(0)

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
