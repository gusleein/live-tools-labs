"""Алфавитный маппинг Return треков: A=0, B=1, ..."""


def letter_to_index(letter: str) -> int:
    """'A' → 0, 'B' → 1, ... Raises ValueError если невалидно."""
    letter = letter.strip().upper()
    if len(letter) != 1 or not letter.isalpha():
        raise ValueError(f"Invalid return letter: {letter!r}")
    return ord(letter) - ord("A")


def index_to_letter(index: int) -> str:
    """0 → 'A', 1 → 'B', ..."""
    return chr(ord("A") + index)


def get_return_track(song, letter: str):
    """Возвращает return track по букве или None."""
    try:
        idx = letter_to_index(letter)
        tracks = song.return_tracks
        if idx < len(tracks):
            return tracks[idx]
    except (ValueError, Exception):
        pass
    return None
