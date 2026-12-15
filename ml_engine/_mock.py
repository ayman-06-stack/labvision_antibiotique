"""Outils du MOCK uniquement (résultats factices mais stables pour une même image)."""
import hashlib
import random


def rng(image_path, salt=""):
    with open(image_path, "rb") as f:
        return random.Random(hashlib.md5(f.read()).hexdigest() + salt)
