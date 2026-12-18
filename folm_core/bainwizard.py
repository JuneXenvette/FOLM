"""bainwizard - run a BAIN package's wizard.txt (Wrye Bash's installer script language).

A BAIN package is a set of numbered sub-package folders ("00 Core", "10 Option"). Its optional wizard.txt
asks questions and picks the sub-packages and plugins to install. This implements the commands FNV mods
use, following Wrye Bash's wizard documentation:

  SelectOne / SelectMany "question", "option", "description", "image", ... with Case / Default / Break /
      EndSelect ("|option" = the default answer)
  SelectSubPackage, DeSelectSubPackage, SelectAll, DeSelectAll, SelectEspm, DeSelectEspm,
      SelectAllEspms, DeSelectAllEspms, RenameEspm, ResetEspmName, ResetAllEspmNames
  If / Elif / Else / EndIf, While / EndWhile, For x from a to b [by s] / For x in SubPackages /
      For x in SubPackage "name" / EndFor, Continue, Break, Return, Cancel, Exec
  Note, RequireVersions, EditINI, DisableINILine, variables and assignments (= += -= *= /= ^= ++ --)
  operators + - * / % ^, == != < > <= >= in (and the case-insensitive ==: !=: <: >: <=: >=: in:),
      and & or | not !, indexing and slices
  functions: CompareGameVersion, CompareSEVersion, CompareGEVersion, CompareWBVersion, CompareObVersion,
      DataFileExists, GetEspmStatus, str, int, float, len, lower, startswith, endswith, find, rfind,
      GetFilename, GetFolder

It runs no programs and touches no files: it returns what to install. The caller asks the questions
(`chooser`, the same one FOMOD installers use) and checks the game (`env`).
"""

import os
import re


class WizardError(Exception):
    pass


class WizardCancel(Exception):
    pass


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


class _Return(Exception):
    pass


# ------------------------------------------------------------------ reading the script
TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<num>\d+\.\d*|\.\d+|\d+)
  | (?P<op>==:|!=:|>=:|<=:|>:|<:|==|!=|>=|<=|\+=|-=|\*=|/=|\^=|\+\+|--|[-+*/%^=<>!&|(),\[\]:])
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*:?)
""", re.X)
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}


def _unquote(s):
    body, out, i = s[1:-1], [], 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            out.append(ESCAPES.get(nxt, "\\" + nxt))      # other backslashes stay: Windows paths
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def tokenize(line, lineno=0):
    out, pos = [], 0
    while pos < len(line):
        if line[pos] == ";":                               # comment to the end of the line
            break
        m = TOKEN.match(line, pos)
        if not m:
            raise WizardError(f"line {lineno}: can't read {line[pos:pos + 20]!r}")
        pos = m.end()
        kind = m.lastgroup
        if kind == "ws":
            continue
        text = m.group()
        if kind == "name" and text.endswith(":") and text[:-1].lower() != "in":
            out.append(("name", text[:-1]))                # "a:" is a name and a colon (slices)
            out.append(("op", ":"))
            continue
        if kind == "str":
            out.append(("str", _unquote(text)))
        elif kind == "num":
            out.append(("num", float(text) if "." in text else int(text)))
        elif kind == "name" and text.lower() in ("in:",):
            out.append(("op", "in:"))
        elif kind == "name" and text.lower() in ("and", "or", "not", "in"):
            out.append(("op", text.lower()))
        else:
            out.append((kind, text))
    return out


def lines_of(text):
    """[(line number, tokens)], with "\\" line continuations joined and blank/comment lines dropped."""
    out, buf, start = [], "", 0
    for n, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = raw.rstrip()
        if not buf:
            if line.lstrip().startswith(";"):            # a comment line: never continued, even if it ends in \
                continue
            start = n
        if line.endswith("\\") and not line.endswith("\\\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        out.extend(_tokens_or_bad(buf, start))
        buf = ""
    if buf.strip():
        out.extend(_tokens_or_bad(buf, start))
    return out


def _tokens_or_bad(line, n):
    """A line's tokens; a line FOLM can't read becomes a "bad" statement that fails only if the wizard
    reaches it (Wrye Bash reads lines as it runs them, so a broken line in an unused branch is harmless)."""
    try:
        toks = tokenize(line, n)
    except WizardError as e:
        return [(n, [("bad", str(e))])]
    return [(n, toks)] if toks else []


# ------------------------------------------------------------------ expressions
BINARY = [("or", "|"), ("and", "&"),
          ("==", "!=", "<", ">", "<=", ">=", "in", "==:", "!=:", "<:", ">:", "<=:", ">=:", "in:"),
          ("+", "-"), ("*", "/", "%"), ("^",)]


class Expr:
    """A small recursive-descent parser over one line's tokens; evaluates as it parses."""

    def __init__(self, wiz, toks, lineno):
        self.w, self.t, self.i, self.n = wiz, toks, 0, lineno

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else (None, None)

    def take(self, text=None):
        tok = self.peek()
        if tok[0] is None or (text is not None and tok[1] != text):
            raise WizardError(f"line {self.n}: expected {text or 'more'}")
        self.i += 1
        return tok

    def at_end(self):
        return self.i >= len(self.t)

    def args(self):
        """A comma-separated list to the end of the line. Commands may also be written like calls,
        EditINI('a.ini', 'General', 'key', 0): parentheses around the whole list are dropped."""
        if self.t and self.t[0] == ("op", "(") and self.t[-1] == ("op", ")"):
            depth = 0
            for k, (kind, text) in enumerate(self.t):
                depth += (text == "(") - (text == ")") if kind == "op" else 0
                if depth == 0:
                    break
            if k == len(self.t) - 1:                      # the first "(" closes at the very end
                self.t = self.t[1:-1]
        out = [] if self.at_end() else [self.expr()]
        while not self.at_end() and self.peek()[1] == ",":
            self.take(",")
            out.append(self.expr())
        if not self.at_end():
            raise WizardError(f"line {self.n}: unexpected {self.peek()[1]!r}")
        return out

    def expr(self, level=0):
        if level == len(BINARY):
            return self.unary()
        left = self.expr(level + 1)
        while self.peek()[0] == "op" and self.peek()[1] in BINARY[level]:
            op = self.take()[1]
            right = self.expr(level + 1)
            left = self.binop(op, left, right)
        return left

    def binop(self, op, a, b):
        fold = lambda x: x.lower() if isinstance(x, str) else x
        try:
            if op in ("or", "|"):
                return bool(a) or bool(b)
            if op in ("and", "&"):
                return bool(a) and bool(b)
            if op.endswith(":") and op != ":":             # the case-insensitive forms
                op, a = op[:-1], fold(a)
                b = [fold(x) for x in b] if isinstance(b, (list, tuple)) else fold(b)
            if op == "in":
                return a in b if isinstance(b, (list, tuple)) else str(a) in str(b)
            if op == "+" and (isinstance(a, str) or isinstance(b, str)):
                return str(a) + str(b)
            return {"==": lambda: a == b, "!=": lambda: a != b, "<": lambda: a < b, ">": lambda: a > b,
                    "<=": lambda: a <= b, ">=": lambda: a >= b, "+": lambda: a + b, "-": lambda: a - b,
                    "*": lambda: a * b, "/": lambda: a / b if isinstance(a, float) or isinstance(b, float)
                    or a % b else a // b, "%": lambda: a % b, "^": lambda: a ** b}[op]()
        except (TypeError, ZeroDivisionError) as e:
            raise WizardError(f"line {self.n}: {op}: {e}")

    def unary(self):
        tok = self.peek()
        if tok[0] == "op" and tok[1] in ("not", "!"):
            self.take()
            return not self.unary()
        if tok[0] == "op" and tok[1] == "-":
            self.take()
            v = self.unary()
            if not isinstance(v, (int, float)):
                raise WizardError(f"line {self.n}: - needs a number")
            return -v
        return self.postfix(self.atom())

    def postfix(self, v):
        while self.peek()[1] == "[":
            self.take("[")
            parts, cur = [], None
            while self.peek()[1] != "]":
                if self.peek()[1] == ":":
                    self.take(":")
                    parts.append(cur)
                    cur = None
                else:
                    cur = self.expr()
            self.take("]")
            parts.append(cur)
            try:
                v = v[parts[0]] if len(parts) == 1 else v[slice(*parts)]
            except (IndexError, TypeError) as e:
                raise WizardError(f"line {self.n}: {e}")
        return v

    def atom(self):
        kind, text = self.take()
        if kind in ("str", "num"):
            return text
        if text == "(":
            v = self.expr()
            self.take(")")
            return v
        if kind == "name":
            low = text.lower()
            if low in ("true", "false"):
                return low == "true"
            if self.peek()[1] == "(":
                self.take("(")
                args = []
                while self.peek()[1] != ")":
                    args.append(self.expr())
                    if self.peek()[1] == ",":
                        self.take(",")
                self.take(")")
                return self.w.call(text, args, self.n)
            if low == "subpackages":
                return list(self.w.packages)
            if low in self.w.vars:
                return self.w.vars[low]
            return ""                                     # never set: empty, as Wrye Bash runs such scripts
        raise WizardError(f"line {self.n}: unexpected {text!r}")


# ------------------------------------------------------------------ the program
def _cmd(toks):
    return toks[0][1].lower() if toks and toks[0][0] == "name" else None


def parse_block(lines, i, stop):
    """Statements from lines[i] up to a line whose command is in `stop`. Returns (block, i at that line)."""
    block = []
    while i < len(lines):
        n, toks = lines[i]
        c = _cmd(toks)
        if c in stop:
            return block, i
        if c == "if":
            branches, i = [], i
            cond = toks[1:]
            while True:
                body, i = parse_block(lines, i + 1, {"elif", "else", "endif"})
                if i >= len(lines):
                    raise WizardError(f"line {n}: If without EndIf")
                branches.append((cond, body))
                c2 = _cmd(lines[i][1])
                if c2 == "elif":
                    cond = lines[i][1][1:]
                elif c2 == "else":
                    cond = None
                else:
                    break
            block.append(("if", n, branches))
        elif c in ("while", "for"):
            end = "end" + c
            body, j = parse_block(lines, i + 1, {end})
            if j >= len(lines):
                raise WizardError(f"line {n}: {toks[0][1]} without {end}")
            block.append((c, n, toks[1:], body))
            i = j
        elif c in ("selectone", "selectmany"):
            body, j = parse_block(lines, i + 1, {"endselect"})
            if j >= len(lines):
                raise WizardError(f"line {n}: {toks[0][1]} without EndSelect")
            block.append(("select", n, c, toks[1:], body))
            i = j
        elif c in ("case", "default"):
            block.append((c, n, toks[1:]))
        else:
            block.append(("do", n, toks))
        i += 1
    return block, i


class Result:
    def __init__(self, packages):
        self.selected = {p: False for p in packages}     # sub-package -> on
        self.espms_off = set()                            # lowercase plugin names not to install
        self.renames = {}                                 # lowercase original -> new name
        self.notes = []
        self.ini_edits = []                               # (file, section, key, value or None = disable)
        self.choices = {}                                 # "Wizard/<question>" -> [options], for replays

    def packages(self):
        return [p for p, on in self.selected.items() if on]


class Wizard:
    """Run one wizard.txt.

    packages: sub-package names in install order; espms: {sub-package: [plugin file names]};
    chooser(step, group) -> [indices], as for FOMOD; env: data_file_exists(path) -> bool,
    espm_status(name) -> -1 missing / 0 off / 2 active, versions {"game", "se", "ge", "wb"};
    image_root: folder the script's image paths are relative to."""

    MAX_STEPS = 200000                                    # a runaway While stops here

    def __init__(self, text, packages, espms, chooser, env=None, image_root=None):
        self.lines = lines_of(text)
        self.program, end = parse_block(self.lines, 0, set())
        self.packages = list(packages)
        self.pkg_by_low = {p.lower(): p for p in self.packages}
        self.espms = {p: list(espms.get(p, [])) for p in self.packages}
        self.all_espms = {e.lower(): e for p in self.packages for e in self.espms[p]}
        self.chooser = chooser
        self.env = env or {}
        self.image_root = image_root
        self.vars = {}
        self.steps = 0
        self.r = Result(self.packages)

    # ---------------------------------------------------------- running
    def run(self):
        try:
            self.block(self.program)
        except _Return:
            pass
        except (_Break, _Continue):
            raise WizardError("Break or Continue outside a loop or Select")
        return self.r

    def block(self, stmts):
        for st in stmts:
            self.steps += 1
            if self.steps > self.MAX_STEPS:
                raise WizardError(f"line {st[1]}: the wizard keeps looping")
            getattr(self, "s_" + st[0])(*st[1:])

    def ev(self, toks, n):
        e = Expr(self, toks, n)
        v = e.expr()
        if not e.at_end():
            raise WizardError(f"line {n}: unexpected {e.peek()[1]!r}")
        return v

    def args(self, toks, n):
        return Expr(self, toks, n).args()

    def s_if(self, n, branches):
        for cond, body in branches:
            if cond is None or self.ev(cond, n):
                self.block(body)
                return

    def tick(self, n):
        self.steps += 1
        if self.steps > self.MAX_STEPS:
            raise WizardError(f"line {n}: the wizard keeps looping")

    def s_while(self, n, cond, body):
        while self.ev(cond, n):
            self.tick(n)
            try:
                self.block(body)
            except _Continue:
                continue
            except _Break:
                break

    def s_for(self, n, head, body):
        if not head or head[0][0] != "name":
            raise WizardError(f"line {n}: For needs a variable")
        var = head[0][1].lower()
        rest = head[1:]
        word = rest[0][1].lower() if rest else ""
        if word == "from":
            toks = rest[1:]
            word_at = lambda w: next((k for k, t in enumerate(toks) if t[0] == "name" and t[1].lower() == w), None)
            to, by = word_at("to"), word_at("by")
            if to is None:
                raise WizardError(f"line {n}: For ... from ... to ...")
            start = self.ev(toks[:to], n)
            stop = self.ev(toks[to + 1:by] if by else toks[to + 1:], n)
            step = self.ev(toks[by + 1:], n) if by else 1
            if not step:
                raise WizardError(f"line {n}: For ... by 0")
            items, v = [], start
            while (v <= stop) if step > 0 else (v >= stop):
                self.tick(n)
                items.append(v)
                v += step
        elif word == "in":
            src = rest[1:]
            if src and src[0][0] == "name" and src[0][1].lower() == "subpackage":
                pkg = self.package(self.ev(src[1:], n), n)
                items = list(self.espms.get(pkg, [])) + list(self.env.get("files", {}).get(pkg, []))
                items = list(dict.fromkeys(items))
            else:
                items = self.ev(src, n)
        else:
            raise WizardError(f"line {n}: For needs 'from' or 'in'")
        for v in list(items):
            self.tick(n)
            self.vars[var] = v
            try:
                self.block(body)
            except _Continue:
                continue
            except _Break:
                break

    def s_select(self, n, kind, head, body):
        a = self.args(head, n)
        if not a or (len(a) - 1) % 3:
            raise WizardError(f"line {n}: Select needs a question, then option, description, image")
        question, opts = str(a[0]), []
        for k in range(1, len(a), 3):
            name, desc, img = str(a[k]), str(a[k + 1]), str(a[k + 2])
            default = name.startswith("|")
            opts.append({"name": name[1:] if default else name, "description": desc,
                         "image": self.image(img), "type": "Recommended" if default else "Optional"})
        group = {"name": question, "type": "SelectExactlyOne" if kind == "selectone" else "SelectAny",
                 "plugins": opts}
        picked = self.chooser("Wizard", group)
        if picked is None:
            raise WizardCancel("install cancelled")
        chosen = [opts[i]["name"] for i in sorted(set(picked))]
        if kind == "selectone" and len(chosen) != 1:
            raise WizardError(f"line {n}: pick exactly one answer")
        self.r.choices[f"Wizard/{question}"] = chosen
        want = {c.lower() for c in chosen}
        running = matched = False
        for st in body:
            if st[0] == "case":
                if not running and str(self.ev(st[2], st[1])).lower() in want:
                    running = matched = True
                continue
            if st[0] == "default":
                if not running and not matched:
                    running = matched = True
                continue
            if running:
                try:
                    self.block([st])
                except _Break:
                    running = False

    def s_case(self, n, toks):
        raise WizardError(f"line {n}: Case outside a Select")

    s_default = s_case

    def image(self, rel):
        if not rel or not self.image_root:
            return None
        p = os.path.join(self.image_root, *re.split(r"[\\/]+", rel))
        if os.path.isfile(p):
            return p
        d = self.image_root                               # case-insensitive, as on Windows
        for part in re.split(r"[\\/]+", rel):
            try:
                hit = next((f for f in os.listdir(d) if f.lower() == part.lower()), None)
            except OSError:
                return None
            if hit is None:
                return None
            d = os.path.join(d, hit)
        return d if os.path.isfile(d) else None

    def package(self, name, n):
        p = self.pkg_by_low.get(str(name).lower())
        if p is None:
            raise WizardError(f"line {n}: there's no sub-package called {name!r} in this package")
        return p

    def espm(self, name, n):
        low = str(name).lower()
        if low not in self.all_espms:
            raise WizardError(f"line {n}: no plugin called {name!r} in this package")
        return low

    # ---------------------------------------------------------- plain statements
    def s_do(self, n, toks):
        if toks[0][0] == "bad":
            raise WizardError(toks[0][1])
        c = _cmd(toks)
        rest = toks[1:]
        if c in ("break", "continue", "return"):
            raise {"break": _Break, "continue": _Continue, "return": _Return}[c]()
        if c == "cancel":
            a = self.args(rest, n)
            raise WizardCancel(str(a[0]) if a else "the wizard cancelled the install")
        handler = getattr(self, "c_" + c, None) if c else None
        if handler and not (rest and rest[0][0] == "op" and rest[0][1] in ("=", "+=", "-=", "*=", "/=", "^=",
                                                                              "++", "--")):
            return handler(self.args(rest, n), n)
        # assignment, ++/--, or a bare expression (a function call)
        if len(toks) >= 2 and toks[0][0] == "name" and toks[1][0] == "op":
            var, op = toks[0][1].lower(), toks[1][1]
            if op in ("++", "--") and len(toks) == 2:
                self.vars[var] = self.vars.get(var, 0) + (1 if op == "++" else -1)
                return
            if op in ("=", "+=", "-=", "*=", "/=", "^="):
                v = self.ev(toks[2:], n)
                if op != "=":
                    if var not in self.vars:
                        raise WizardError(f"line {n}: {toks[0][1]} isn't set")
                    v = Expr(self, [], n).binop(op[0], self.vars[var], v)
                self.vars[var] = v
                return
        if len(toks) == 2 and toks[0][0] == "op" and toks[0][1] in ("++", "--") and toks[1][0] == "name":
            var = toks[1][1].lower()
            self.vars[var] = self.vars.get(var, 0) + (1 if toks[0][1] == "++" else -1)
            return
        if c and toks[0][0] == "name" and len(toks) > 1 and toks[1][1] == "(":
            self.ev(toks, n)
            return
        raise WizardError(f"line {n}: don't know {toks[0][1]!r}")

    def c_selectsubpackage(self, a, n):
        """As in Wrye Bash, a sub-package's plugins are selected (or deselected) with it."""
        p = self.package(a[0], n)
        self.r.selected[p] = True
        self.r.espms_off -= {e.lower() for e in self.espms[p]}

    def c_deselectsubpackage(self, a, n):
        p = self.package(a[0], n)
        self.r.selected[p] = False
        self.r.espms_off |= {e.lower() for e in self.espms[p]}

    def c_selectall(self, a, n):
        for p in self.packages:
            self.r.selected[p] = True
        self.r.espms_off.clear()

    def c_deselectall(self, a, n):
        for p in self.packages:
            self.r.selected[p] = False
        self.r.espms_off = set(self.all_espms)

    def c_selectespm(self, a, n):
        self.r.espms_off.discard(self.espm(a[0], n))

    def c_deselectespm(self, a, n):
        self.r.espms_off.add(self.espm(a[0], n))

    def c_selectallespms(self, a, n):
        self.r.espms_off.clear()

    def c_deselectallespms(self, a, n):
        self.r.espms_off = set(self.all_espms)

    def c_renameespm(self, a, n):
        if len(a) != 2:
            raise WizardError(f"line {n}: RenameEspm needs the plugin and its new name")
        new = str(a[1]).strip()
        if not new or "/" in new or "\\" in new or new in (".", ".."):
            raise WizardError(f"line {n}: RenameEspm's new name {new!r} can't hold a folder")
        if not new.lower().endswith((".esp", ".esm")):
            new += os.path.splitext(str(a[0]))[1]
        self.r.renames[self.espm(a[0], n)] = new

    def c_resetespmname(self, a, n):
        self.r.renames.pop(self.espm(a[0], n), None)

    def c_resetallespmnames(self, a, n):
        self.r.renames.clear()

    def c_note(self, a, n):
        self.r.notes.append(" ".join(str(x) for x in a))

    def c_requireversions(self, a, n):
        names = ("game", "se", "ge", "wb")
        for want, key in zip(a, names):
            want = str(want)
            have = self.env.get("versions", {}).get(key)
            if want and have is not None and _vercmp(have, want) < 0:
                self.r.notes.append(f"This mod wants {key.upper() if key != 'game' else 'the game'} "
                                    f"{want} or newer (found {have}).")

    def c_editini(self, a, n):
        if len(a) < 4:
            raise WizardError(f"line {n}: EditINI needs file, section, setting, value")
        self.r.ini_edits.append((str(a[0]), str(a[1]), str(a[2]), str(a[3])))

    def c_disableiniline(self, a, n):
        if len(a) < 3:
            raise WizardError(f"line {n}: DisableINILine needs file, section, setting")
        self.r.ini_edits.append((str(a[0]), str(a[1]), str(a[2]), None))

    def c_exec(self, a, n):
        lines = lines_of("\n".join(str(x) for x in a))
        block, _ = parse_block(lines, 0, set())
        self.block(block)

    # ---------------------------------------------------------- functions
    def call(self, name, a, n):
        low = name.lower()
        versions = self.env.get("versions", {})
        cmp_key = {"comparegameversion": "game", "compareobversion": "game", "comparesversion": "se",
                   "compareseversion": "se", "comparegeversion": "ge", "comparewbversion": "wb",
                   # each game's own names, as wizards written for it use them
                   "comparefoversion": "game", "comparefnvversion": "game", "comparenvversion": "game",
                   "compareobseversion": "se", "comparefoseversion": "se", "comparenvseversion": "se",
                   "compareskseversion": "se", "compareobgeversion": "ge", "comparefogeversion": "ge"}
        try:
            if low in cmp_key:
                have = versions.get(cmp_key[low])
                return -1 if have is None else _vercmp(have, str(a[0]))
            if low == "datafileexists":
                check = self.env.get("data_file_exists", lambda p: False)
                return all(check(str(x)) for x in a)
            if low == "getespmstatus":
                return self.env.get("espm_status", lambda p: -1)(str(a[0]))
            if low == "str":
                return str(a[0])
            if low in ("int", "float"):                   # Wrye Bash: 0 when it isn't a number
                try:
                    v = float(a[0])
                except (TypeError, ValueError):
                    v = 0.0
                return int(v) if low == "int" else v
            if low == "len":
                return len(a[0])
            if low == "lower":
                return str(a[0]).lower()
            if low in ("startswith", "endswith"):
                return any(getattr(str(a[0]), low)(str(x)) for x in a[1:])
            if low in ("find", "rfind"):
                return getattr(str(a[0]), low)(str(a[1]), *[int(x) for x in a[2:4]])
            if low == "getfilename":
                return re.split(r"[\\/]", str(a[0]))[-1]
            if low == "getfolder":
                parts = re.split(r"[\\/]", str(a[0]))
                return "\\".join(parts[:-1])
        except (IndexError, ValueError, TypeError) as e:
            raise WizardError(f"line {n}: {name}(): {e}")
        raise WizardError(f"line {n}: unknown function {name}()")


def _vercmp(a, b):
    """-1 / 0 / 1 for dotted versions ("1.4.0.525")."""
    pa = [int(x) for x in re.findall(r"\d+", str(a))]
    pb = [int(x) for x in re.findall(r"\d+", str(b))]
    n = max(len(pa), len(pb))
    pa += [0] * (n - len(pa))
    pb += [0] * (n - len(pb))
    return (pa > pb) - (pa < pb)


def run(text, packages, espms, chooser, env=None, image_root=None):
    """Run a wizard; returns a Result. Raises WizardError (a broken script) or WizardCancel."""
    return Wizard(text, packages, espms, chooser, env, image_root).run()
