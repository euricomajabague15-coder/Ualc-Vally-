"""Entry point for the web / phone build (pygbag looks for main.py with an async main)."""
import asyncio

from ualc_valley.game import Game

asyncio.run(Game().run_async())
