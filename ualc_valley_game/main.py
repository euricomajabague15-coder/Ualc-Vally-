"""Entry point for the phone (Android / web) build. If the game crashes, the error is shown on screen."""
import asyncio
import os
import sys
import traceback


def show_crash(text):
    """Show the error on the screen (so it can be photographed) and keep it there."""
    try:
        import pygame
        pygame.init()
        screen = pygame.display.set_mode((960, 540))
        font = pygame.font.Font(None, 22)
        lines = ["UALC Valley could not start - please send a photo of this screen", ""]
        for raw in text.splitlines()[-22:]:
            while len(raw) > 105:
                lines.append(raw[:105])
                raw = "  " + raw[105:]
            lines.append(raw)
        clock = pygame.time.Clock()
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    return
            screen.fill((20, 10, 10))
            for i, line in enumerate(lines[:32]):
                screen.blit(font.render(line, True, (255, 220, 160) if i else (255, 120, 120)), (12, 10 + i * 16))
            pygame.display.flip()
            clock.tick(15)
    except Exception:
        pass


def main():
    try:
        from ualc_valley.game import Game
        asyncio.run(Game().run_async())
    except SystemExit:
        raise
    except BaseException:
        text = traceback.format_exc()
        try:
            base = os.environ.get("ANDROID_PRIVATE") or os.path.expanduser("~")
            with open(os.path.join(base, "crash_log.txt"), "w", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
        print(text, file=sys.stderr)
        show_crash(text)


main()
