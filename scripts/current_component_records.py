"""Stream the verified component-field index without loading its million records."""
import json
from pathlib import Path


class ComponentRecords:
    def __init__(self, path):
        self.path = Path(path)
        self.metadata = None
        self.count = 0

    def selected(self, predicate):
        self.count = 0
        with self.path.open(encoding='utf-8') as stream:
            header = []
            for line in stream:
                if line.strip() == '"objects": [':
                    break
                header.append(line)
            else:
                raise ValueError('Component-field index has no objects array')
            block = None
            selected = False
            for line in stream:
                stripped = line.strip()
                if block is None:
                    if stripped == '{':
                        block = [line]
                        selected = False
                        continue
                    if stripped in ('],', ']'):
                        suffix = (',' if stripped.endswith(',') else '') + stream.read()
                        self.metadata = json.loads(''.join(header) + '"objects": []' + suffix)
                        if not self.metadata.get('completed') or self.metadata.get('unresolved'):
                            raise ValueError('The component-field recovery is incomplete')
                        return
                    raise ValueError('Unexpected component-field array boundary')
                block.append(line)
                if line.startswith('      "type": '):
                    name = json.loads(stripped.partition(':')[2].rstrip(','))
                    selected = predicate(name)
                if line.startswith('    }') and stripped in ('},', '}'):
                    self.count += 1
                    if selected:
                        yield json.loads(''.join(block).rstrip().removesuffix(','))
                    block = None
            raise ValueError('Component-field index is truncated')
