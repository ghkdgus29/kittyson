"""What the words that come with a photo say: a cat, or a lion.

The sources (pixabay.py, wikimedia.py) leave out by it what need not be downloaded and shown to Claude (check.py).
"""

import re

CATS = {"cat", "cats", "kitten", "kittens", "kitty"}
BIG_CATS = {"lion", "lioness", "tiger", "leopard", "cheetah", "jaguar", "panther", "puma", "cougar", "lynx", "bobcat"}


def names_big_cat(text: str) -> bool:
    return bool(_words(text) & BIG_CATS)


def described_as_cat(text: str) -> bool:
    """English words that name a cat, and no big cat."""
    return bool(_words(text) & CATS) and not names_big_cat(text)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))
