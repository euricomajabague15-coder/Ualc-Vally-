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


def show_previous(lines):
    """The last run stopped without finishing: show how far it got, then carry on."""
    try:
        import pygame
        pygame.init()
        screen = pygame.display.set_mode((960, 540))
        font = pygame.font.Font(None, 28)
        text = ["The last start did not finish. It got as far as:", "", "    " + lines[-1], "",
                "Steps: " + " > ".join(lines[-8:]), "", "Please send a photo of this screen.",
                "Tap the screen to try starting again."]
        clock = pygame.time.Clock()
        end = 0
        while end < 1:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    return False
                if e.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN, pygame.KEYDOWN):
                    end = 1
            screen.fill((20, 10, 10))
            y = 20
            for i, line in enumerate(text):
                raw = line
                while len(raw) > 70:
                    screen.blit(font.render(raw[:70], True, (255, 220, 160)), (16, y)); y += 28
                    raw = "  " + raw[70:]
                screen.blit(font.render(raw, True, (255, 120, 120) if i == 2 else (255, 220, 160)), (16, y))
                y += 32
            pygame.display.flip()
            clock.tick(15)
    except Exception:
        pass
    return True


def main():
    try:
        from ualc_valley.trace import previous_run
        last = previous_run()
        if last:
            show_previous(last)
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
