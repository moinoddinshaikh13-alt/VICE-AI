"""Small, dependency-free Markdown formatting for the Tkinter chat transcript."""

import re


_INLINE_TOKEN = re.compile(r"(\*\*[^*]+\*\*|(?<!\*)\*[^*\n]+\*(?!\*)|`[^`\n]+`)")


def markdown_segments(value):
    """Return (text, style) segments for the safe Markdown subset used in chat."""
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    segments = []
    in_code_block = False

    def add(content, style="message"):
        if content:
            segments.append((content, style))

    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            add(line + "\n", "code")
            continue
        if not stripped:
            add("\n")
            continue

        heading = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if heading:
            add(heading.group(1) + "\n", "heading")
            continue
        bullet = re.match(r"^\s*[-*+]\s+(.+)$", line)
        if bullet:
            add("• ")
            _add_inline(segments, bullet.group(1))
            add("\n")
            continue
        numbered = re.match(r"^(\s*)(\d+)[.)]\s+(.+)$", line)
        if numbered:
            add(f"{numbered.group(1)}{numbered.group(2)}. ")
            _add_inline(segments, numbered.group(3))
            add("\n")
            continue
        if re.match(r"^\s*(---+|___+|\*\*\*+)\s*$", line):
            add("────────────────────────\n", "muted")
            continue
        _add_inline(segments, line)
        add("\n")

    return segments


def _add_inline(segments, line):
    position = 0
    for match in _INLINE_TOKEN.finditer(line):
        if match.start() > position:
            segments.append((line[position:match.start()], "message"))
        token = match.group(0)
        if token.startswith("``"):
            segments.append((token[1:-1], "inline_code"))
        elif token.startswith("**"):
            segments.append((token[2:-2], "bold"))
        else:
            segments.append((token[1:-1], "italic"))
        position = match.end()
    if position < len(line):
        segments.append((line[position:], "message"))
