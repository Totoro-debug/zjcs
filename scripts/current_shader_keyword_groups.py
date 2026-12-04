"""Preserve complete one-choice GPU domains as Unity keyword groups."""
import re


def normalize_exclusive_groups(raw):
    newline = b'\r\n' if b'\r\n' in raw else b'\n'
    text = raw.decode('utf8').replace('\r\n', '\n')
    groups = []

    def normalize(block):
        body = block[2]
        declarations = list(re.finditer(
            r'(?m)^#pragma (multi_compile(?:_local)?) __ (\w+)[ \t]*$', body))
        names = sorted(match[2] for match in declarations)
        if len(names) < 2 or len(names) != len(set(names)):
            return block[0]
        # Fixed defines, platform tests and partial domains must not acquire
        # additional default programs through declaration normalization.
        depth, choices = 0, []
        for directive, expression in re.findall(
                r'(?m)^\s*#(if|ifdef|ifndef|elif|else|endif)\b([^\r\n]*)', body):
            selects = directive == 'if' and depth == 0 or directive == 'elif' and depth == 1
            if directive == 'else' and depth == 1:
                return block[0]
            if directive in ('if', 'ifdef', 'ifndef'):
                depth += 1
            elif directive == 'endif':
                depth -= 1
            if not selects:
                continue
            terms = re.findall(r'(!?)defined\((\w+)\)', expression.strip())
            if (' && '.join(negative + 'defined(' + name + ')' for negative, name in terms)
                    != expression.strip() or sorted(name for _, name in terms) != names):
                return block[0]
            choice = [name for negative, name in terms if not negative]
            if len(choice) != 1:
                return block[0]
            choices.append(choice[0])
        scopes = {match[1] for match in declarations}
        if depth or sorted(choices) != names or len(scopes) != 1:
            return block[0]
        # Follow the executable table order; only pragma lines change.
        declaration = '#pragma ' + declarations[0][1] + ' ' + ' '.join(choices)
        first = declarations[0].start()
        for match in reversed(declarations):
            replacement = declaration if match.start() == first else ''
            end = match.end() + (body[match.end():match.end() + 1] == '\n')
            body = body[:match.start()] + replacement + ('\n' if replacement else '') + body[end:]
        groups.append(dict(dialect=block[1], keywords=choices, scope=declarations[0][1]))
        return block[1] + '\n' + body + 'END' + ('CG' if block[1] == 'CGPROGRAM' else 'HLSL')

    text = re.sub(r'\b(CGPROGRAM|HLSLPROGRAM)\s*\n(.*?)END(?:CG|HLSL)', normalize, text, flags=re.S)
    return text.encode('utf8').replace(b'\n', newline), groups
