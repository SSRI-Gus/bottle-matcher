from pathlib import Path

import pygame

from values import SCREEN_HEIGHT, SCREEN_WIDTH


def main():
    #console
    print(f"Starting BOTTLE MATCHER! with pygame version: {pygame.version.ver}")
    readme_path = Path(__file__).resolve().parent / "README.md"
    print(readme_path.read_text(encoding="utf-8"))

    #boot
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.font.init()
    title_font= pygame.font.SysFont("arial", 48, bold=True)
    title_surface = title_font.render("BOTTLE MATCHER", True, (255, 255, 255))
    title_rect = title_surface.get_rect(center=(SCREEN_WIDTH // 2, 80))
    screen.blit(title_surface, title_rect)
    scene = "title"
    game_clock = pygame.time.Clock()
    dt = 0.0

    # Gameloop
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                print("Closing Game")
                return
        screen.fill("Black")
        if scene == "title":
            screen.blit(title_surface, title_rect)
        # update display always last
        dt = game_clock.tick(60) / 1000
        print(dt)
        pygame.display.flip()


if __name__ == "__main__":
    main()
