"""Convert extra plus-before-Russian-vowel markers to U+0301, checking a clean source."""
import argparse
from pathlib import Path
import sys
import unicodedata

VOWELS = frozenset("аеёиоуыэюяАЕЁИОУЫЭЮЯ")
ACUTE = "\u0301"


def convert(clean: str, marked: str) -> str:
    clean = unicodedata.normalize("NFC", clean)
    marked = unicodedata.normalize("NFC", marked)
    if ACUTE in clean or ACUTE in marked:
        raise ValueError("Expected clean text and plus format, not pre-existing acute marks")
    result = []
    i = j = 0
    while i < len(clean):
        if j >= len(marked):
            raise ValueError(f"Marked text truncated at clean position {i}")
        if marked[j] == clean[i]:
            result.append(clean[i])
            i += 1
            j += 1
        elif (marked[j] == "+" and clean[i] in VOWELS
              and j + 1 < len(marked) and marked[j + 1] == clean[i]):
            result.extend((clean[i], ACUTE))
            i += 1
            j += 2
        else:
            raise ValueError(f"Unexpected text or invalid marker at clean position {i}")
    if j != len(marked):
        raise ValueError("Extra trailing text or marker")
    output = "".join(result)
    if output.replace(ACUTE, "") != clean:
        raise ValueError("Internal invariant: clean text changed")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clean", type=Path)
    parser.add_argument("marked", type=Path)
    args = parser.parse_args()
    try:
        result = convert(args.clean.read_bytes().decode("utf-8"),
                         args.marked.read_bytes().decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(result.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
