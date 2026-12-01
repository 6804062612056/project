"""Launch the 2-player local Thai Checkers (Mak-hot) game.

Usage:  python main.py
"""
import pygame

from ui import App


def main() -> None:
    pygame.init()
    try:
        App().run()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
