"""Folding of Persian text, so that search treats the ways of writing a letter alike."""

import re

_SAME = str.maketrans(
    {
        **dict(zip("يىكةأإآؤ", "ییکهاااو", strict=True)),
        **{chr(0x6F0 + i): str(i) for i in range(10)},
        **{chr(0x660 + i): str(i) for i in range(10)},
    }
)
# short vowels, tatweel and half-spaces
_DROPPED = re.compile("[\u064b-\u065f\u0670\u0640\u200c\u200d]")


def fold(value: str) -> str:
    return _DROPPED.sub("", value).translate(_SAME).lower()
