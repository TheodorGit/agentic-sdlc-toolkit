"""PreToolUse hook: blocks git commits that break the commit rules or would open an editor."""

import json
import os
import re
import shlex
import sys
from pathlib import Path

NAME = "commit_rules.py"
SHELL_TOOLS = ("Bash", "PowerShell")
PLACEHOLDER = "__commit_rules_text_{}__"
PLACEHOLDER_RE = re.compile(r"__commit_rules_text_(\d+)__")
CAT_HEREDOC_RE = re.compile(r"\$\(\s*cat\s+(__commit_rules_text_\d+__)\s*\)")
HERE_STRING_RE = re.compile(r"@(['\"])[ \t]*\r?\n(.*?)\r?\n\1@", re.DOTALL)
HEREDOC_RE = re.compile(r"(?<!<)<<(-?)[ \t]*(['\"]?)([A-Za-z0-9_.\-]+)\2")
USE_M = 'use -m "<subject>" (add more -m for body paragraphs)'
NO_VERIFY = "skips the repo's hooks; drop it and fix what the hooks report"

GLOBAL_FLAGS = {"--no-pager", "-p", "--paginate", "--bare", "--no-replace-objects",
                "--literal-pathspecs", "--exec-path"}
GLOBAL_WITH_VALUE = {"--git-dir", "--work-tree", "--namespace"}
# Commit options whose value is the next word, so the value is not read as a flag.
LONG_WITH_VALUE = {"--author", "--date", "--cleanup", "--template", "--pathspec-from-file"}


class ParseError(Exception):
    pass


def extract_texts(command: str) -> tuple[str, dict[str, tuple[str, str]]]:
    """Replace here-strings and heredocs with placeholder words; return the map to their text."""
    texts: dict[str, tuple[str, str]] = {}

    def keep(kind: str, body: str) -> str:
        token = PLACEHOLDER.format(len(texts))
        texts[token] = (kind, body)
        return token

    command = HERE_STRING_RE.sub(lambda m: keep("herestring", m.group(2)), command)
    lines = command.split("\n")
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        ops = list(HEREDOC_RE.finditer(line))
        if not ops:
            out.append(line)
            i += 1
            continue
        j = i + 1
        bodies: list[str] | None = []
        for op in ops:
            strip_tabs = op.group(1) == "-"
            delim = op.group(3)
            body = []
            while j < len(lines):
                cand = lines[j].rstrip("\r")
                if strip_tabs:
                    cand = cand.lstrip("\t")
                if cand == delim:
                    break
                body.append(cand)
                j += 1
            else:
                bodies = None
                break
            j += 1
            bodies.append("\n".join(body))
        if bodies is None:  # no terminator line: not a real heredoc, leave the text alone
            out.append(line)
            i += 1
            continue
        for op, body in reversed(list(zip(ops, bodies, strict=True))):
            line = line[:op.start()] + keep("heredoc", body) + line[op.end():]
        out.append(line)
        i = j
    return "\n".join(out), texts


def split_segments(command: str, escape: str) -> list[str]:
    """Split on ; && || | and newlines that are outside quotes."""
    segments = []
    current = []
    quote = ""
    i = 0
    n = len(command)
    while i < n:
        ch = command[i]
        if quote:
            current.append(ch)
            if ch == escape and quote == '"' and i + 1 < n:
                current.append(command[i + 1])
                i += 1
            elif ch == quote:
                quote = ""
        elif ch == escape and i + 1 < n:
            current.append(ch + command[i + 1])
            i += 1
        elif ch in "'\"":
            quote = ch
            current.append(ch)
        elif ch in ";\n":
            segments.append("".join(current))
            current = []
        elif command.startswith(("&&", "||"), i):
            segments.append("".join(current))
            current = []
            i += 1
        elif ch == "|":
            segments.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    segments.append("".join(current))
    return [s for s in segments if s.strip()]


def words(segment: str, escape: str) -> list[str]:
    lex = shlex.shlex(segment, posix=True)
    lex.whitespace_split = True
    lex.commenters = ""
    lex.escape = escape
    try:
        return list(lex)
    except ValueError as exc:
        raise ParseError(f"cannot parse {segment.strip()[:60]!r}: {exc}") from exc


def commit_args(argv: list[str]) -> tuple[list[str], str | None] | None:
    """If argv is a git commit, return (words after 'commit', the -C directory or None)."""
    if not argv or re.split(r"[\\/]", argv[0])[-1].lower() not in ("git", "git.exe"):
        return None
    directory = None
    i = 1
    while i < len(argv):
        word = argv[i]
        if word in ("-C", "-c"):
            if i + 1 >= len(argv):
                return None
            if word == "-C":
                value = argv[i + 1]
                directory = value if directory is None else os.path.join(directory, value)
            i += 2
        elif word in GLOBAL_WITH_VALUE:
            i += 2
        elif word in GLOBAL_FLAGS or word.split("=", 1)[0] in GLOBAL_WITH_VALUE | {"--exec-path"}:
            i += 1
        else:
            break
    if i < len(argv) and argv[i] == "commit":
        return argv[i + 1:], directory
    return None


class Commit:
    def __init__(self):
        self.messages: list[str] = []
        self.files: list[str] = []
        self.trailers: list[str] = []
        self.allowed_without_message = False
        self.problems: list[str] = []


def read_flags(args: list[str]) -> Commit:
    c = Commit()

    def value(i: int) -> str:
        return args[i + 1] if i + 1 < len(args) else ""

    i = 0
    while i < len(args):
        word = args[i]
        step = 1
        name, eq, attached = word.partition("=")
        if word == "--":
            break
        if word.startswith("--"):
            if name == "--message":
                c.messages.append(attached if eq else value(i))
                step = 1 if eq else 2
            elif name == "--file":
                c.files.append(attached if eq else value(i))
                step = 1 if eq else 2
            elif name == "--trailer":
                c.trailers.append(attached if eq else value(i))
                step = 1 if eq else 2
            elif name in ("--reuse-message", "--fixup", "--squash"):
                c.allowed_without_message = True
                step = 1 if eq else 2
            elif name == "--no-edit":
                c.allowed_without_message = True
            elif name == "--reedit-message":
                c.problems.append(f"--reedit-message opens an editor; {USE_M}")
                c.allowed_without_message = True
                step = 1 if eq else 2
            elif name == "--no-verify":
                c.problems.append(f"--no-verify {NO_VERIFY}")
            elif name == "--edit":
                c.problems.append(f"--edit opens an editor; {USE_M}")
            elif name in LONG_WITH_VALUE and not eq:
                step = 2
        elif word.startswith("-") and len(word) > 1:
            j = 1
            while j < len(word):
                letter = word[j]
                rest = word[j + 1:]
                if letter in "mFCct":
                    arg = rest if rest else value(i)
                    if not rest:
                        step = 2
                    if letter == "m":
                        c.messages.append(arg)
                    elif letter == "F":
                        c.files.append(arg)
                    elif letter == "C":
                        c.allowed_without_message = True
                    elif letter == "c":
                        c.problems.append(f"-c opens an editor; {USE_M}")
                        c.allowed_without_message = True
                    break
                if letter in "uS":  # optional value attached to the flag
                    break
                if letter == "n":
                    c.problems.append(f"-n (--no-verify) {NO_VERIFY}")
                elif letter == "e":
                    c.problems.append(f"-e opens an editor; {USE_M}")
                j += 1
        i += step
    return c


def resolve(word: str, texts: dict[str, tuple[str, str]]) -> str:
    word = CAT_HEREDOC_RE.sub(lambda m: texts[m.group(1)][1] if m.group(1) in texts
                              else m.group(0), word)
    return PLACEHOLDER_RE.sub(lambda m: texts.get(m.group(0), ("", m.group(0)))[1], word)


def collapse_substitutions(text: str, bash: bool) -> str | None:
    """Replace each $(...) span, and in Bash each `...` span, with a one-word stand-in.

    Their output is known only when the shell runs. None if a span is never closed.
    """
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("$(", i):
            depth = 0
            j = i + 1
            while j < n:
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            else:
                return None
            out.append("$()")
            i = j + 1
        elif bash and text[i] == "`":
            j = text.find("`", i + 1)
            if j < 0:
                return None
            out.append("``")
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def subject_lines(text: str) -> list[str]:
    subject = []
    for line in text.strip("\n").split("\n"):
        if not line.strip():
            if subject:
                break
            continue
        subject.append(line)
    return subject


def text_problems(text: str) -> list[str]:
    """The ASCII rule, which applies to every part of the message, trailers included."""
    bad = sorted({ch for ch in text if ord(ch) > 127})
    if not bad:
        return []
    shown = ", ".join(f"U+{ord(ch):04X}" for ch in bad[:5])
    return [f"the message must be plain ASCII (found {shown}); use '-' and straight quotes"]


def message_problems(message: str, bash: bool) -> list[str]:
    text = message.replace("\r\n", "\n")
    if not text.strip():
        return ['the commit message is empty; use -m "<subject>"']
    found = []
    collapsed = collapse_substitutions(text, bash)
    if collapsed is not None and len(subject_lines(collapsed)) > 1:
        found.append("the subject must be one line; put the rest in a second -m")
    return found + text_problems(text)


def check_commit(args: list[str], directory: str | None, cwd: str,
                 texts: dict[str, tuple[str, str]], notes: list[str], bash: bool) -> list[str]:
    c = read_flags(args)
    problems = list(c.problems)
    parts = [resolve(m, texts) for m in c.messages]
    for name in c.files:
        if name == "-":
            body = next((texts[w][1] for w in args
                         if w in texts and texts[w][0] == "heredoc"), None)
            if body is None:
                notes.append(f"{NAME}: -F - without a heredoc, message not checked")
            else:
                parts.append(body)
            continue
        base = Path(cwd)
        if directory:
            base = base / directory
        try:
            parts.append((base / name).read_bytes().decode("utf-8", errors="replace"))
        except OSError as exc:
            notes.append(f"{NAME}: could not read -F {name}, not checked ({exc.strerror})")
    if not c.messages and not c.files and not c.allowed_without_message:
        problems.append(f"git commit without a message opens an editor and hangs; {USE_M}")
    if parts:
        problems.extend(message_problems("\n\n".join(parts), bash))
    if c.trailers:
        problems.extend(text_problems("\n".join(resolve(t, texts) for t in c.trailers)))
    return problems


def decide(event: dict) -> tuple[int, list[str]]:
    """Return (exit code, stderr lines) for one PreToolUse event."""
    tool = event.get("tool_name")
    if tool and tool not in SHELL_TOOLS:
        return 0, []
    tool_input = event.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or "commit" not in command:
        return 0, []
    escape = "`" if tool == "PowerShell" else "\\"
    cwd = str(event.get("cwd") or ".")
    stripped, texts = extract_texts(command)
    problems: list[str] = []
    notes: list[str] = []
    try:
        for segment in split_segments(stripped, escape):
            if "commit" not in segment:
                continue
            found = commit_args(words(segment, escape))
            if found is not None:
                problems.extend(check_commit(found[0], found[1], cwd, texts, notes,
                                             bash=tool != "PowerShell"))
    except ParseError as exc:
        return 0, [f"{NAME}: skipped, {exc}"]
    if problems:
        unique = list(dict.fromkeys(problems))
        reason = "Commit blocked by the repo's commit rules: " + "; ".join(unique) + "."
        return 2, [reason, *notes]
    return 0, notes


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        if not isinstance(event, dict):
            raise ValueError("hook input is not a JSON object")
        code, lines = decide(event)
    except Exception as exc:  # a broken hook must never block work
        code, lines = 0, [f"{NAME}: skipped, {exc}"]
    if lines:
        sys.stderr.buffer.write(("\n".join(lines) + "\n").encode("utf-8", errors="replace"))
        sys.stderr.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
