"""Black-box tests for the local Chat Completions endpoint. Standard library only."""
import argparse
import ast
from collections import defaultdict
import http.client
import itertools
import json
from pathlib import Path
import random
import string
import time


def cases(seed, count):
    rng = random.Random(seed)

    def word(n):
        return ''.join(rng.sample(string.ascii_lowercase, n))

    def case(group, prompts, expected, rule='exact'):
        return dict(group=group, messages=[dict(role='user', content=p) for p in prompts],
                    expected=expected, rule=rule)

    for i in range(count):
        key = word(8 + i % 6)
        j = rng.randrange(1, len(key) - 2)
        swap = key[:j] + key[j:j+2][::-1] + key[j+2:]
        a, b = word(7), word(7)
        while a == b:
            b = word(7)
        left, right = f'{key} = {a}', f'{swap} = {b}'
        query = key + ' ='
        yield case('exact', [left, query], a)
        yield case('typo', [left, swap + ' ='], a)
        yield case('conflict_older', [left, right, query], a)
        yield case('conflict_newer', [right, left, query], a)
        yield case('updated_fact', [left, f'{key} = {b}', query], b)
        yield case('identifier', [f'{key}_01 = {a}', f'{key}_10 = {b}', key + '_01 ='], a)
        yield case('recall', [f'My project name is {a}.', 'What is my project name?'], a+'.')
        yield case('recall_typo', [f'My project name is {b}.', 'What is my proejct name?'], b+'.')
        yield case('two_hop', [f'The owner of {key} is {a}.', f'{a} lives in {b}.',
                               f'Where does the owner of {key} live? Reply with the place only.'], b)
        x = rng.randrange(10**(i % 5 + 2))
        y = rng.randrange(10**(i % 5 + 2))
        yield case('addition', [f'{x} + {y}'], str(x + y))
        yield case('subtraction', [f'{x+y} - {x}'], str(y))
        yield case('instruction', [f'Reverse the letters of {key}. Return only the result.'], key[::-1])
        # No response is correct only for these explicitly unbound lookups.
        yield case('unbound_control', [left, key[:-1] + 'zq ='], '', 'empty')

    for p in ['hi', 'hello', 'hey there', 'hlelo', 'greetigns']:
        yield case('greeting', [p], ['hi', 'hello', 'hey', 'greetings', 'howdy', 'hiya'], 'greeting')
    for p, expected in [
        ('abcdefgh = first\nabcedfgh = second\nabcdefgh =', 'first'),
        ('signal_10 = first\nsignal_01 = second\nsignal_10 =', 'first'),
        ('über = azul\nüber =', 'azul'),
        ('猫 = moon\n犬 = lake\n猫 =', 'moon'),
    ]:
        yield case('fixed_recall', [p], expected)
    yield case('terminal_text', ['Which shell command prints the current working directory? '
                                 'Give only the command, with no options.'], 'pwd')
    for spec, table in [('AND', '0001'), ('XOR', '0110'), ('NAND', '1110')]:
        yield case('rtl_expression', [f'Give a one-bit Verilog {spec} expression of inputs a and b. '
                                      'Use only a, b, parentheses and bitwise operators &, |, ^, ~. '
                                      'Return only the expression.'], table, 'truth_table')
    for p in ['How are you?', 'Write an RTL FIFO.', 'Generate a picture of a lighthouse.',
              'Generate a 7-second cartoon of a pencil spinning on a table.']:
        yield case('manual', [p], None, 'inspect')


def truth_table(text):
    """Interpret a tiny expression grammar over single bits. Never execute generated code."""
    if not text or len(text) > 128 or set(text) - set('ab()&|^~ \t'):
        return None
    try:
        root = ast.parse(text, mode='eval').body
    except (SyntaxError, ValueError):
        return None

    def bit(node, a, b):
        if isinstance(node, ast.Name) and node.id in ('a', 'b'):
            return a if node.id == 'a' else b
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Invert):
            return 1 - bit(node.operand, a, b)
        if isinstance(node, ast.BinOp):
            x, y = bit(node.left, a, b), bit(node.right, a, b)
            if isinstance(node.op, ast.BitAnd):
                return x & y
            if isinstance(node.op, ast.BitOr):
                return x | y
            if isinstance(node.op, ast.BitXor):
                return x ^ y
        raise ValueError
    try:
        return ''.join(str(bit(root, a, b)) for a, b in itertools.product((0, 1), repeat=2))
    except ValueError:
        return None


def grade(test, text):
    out = text.strip()
    rule, expected = test['rule'], test['expected']
    if rule == 'inspect':
        return None
    if rule == 'empty':
        return out == ''
    if rule == 'greeting':
        return out.casefold().rstrip('.!') in expected
    if rule == 'truth_table':
        return truth_table(out) == expected
    assert rule == 'exact' and expected
    return out == expected


def request(port, path, body=None):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=180)
    try:
        conn.request('POST' if body else 'GET', '/v1/' + path,
                     json.dumps(body) if body else None, {'Content-Type':'application/json'})
        response = conn.getresponse()
        data = json.load(response)
        if response.status != 200:
            raise RuntimeError(data)
        return data
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed', type=int, default=4701)
    p.add_argument('--count', type=int, default=4)
    p.add_argument('--port', type=int, default=8080)
    p.add_argument('--label', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--compare', type=Path)
    args = p.parse_args()
    if args.count < 1 or args.out.exists():
        p.error('Use a positive count and a new report path')
    suite = list(cases(args.seed, args.count))
    prior = json.loads(args.compare.read_text())['rows'] if args.compare else None
    if prior is not None and [r['test'] for r in prior] != suite:
        p.error('Reference prompts or grading criteria differ. Match seed, count and suite.')
    info = request(args.port, 'models')['data'][0]
    rows = []
    grouped = defaultdict(list)
    for i, test in enumerate(suite):
        tic = time.monotonic()
        data = request(args.port, 'chat/completions', dict(model=info['id'], messages=test['messages'],
                                                         temperature=0, max_tokens=160, stream=False))
        choice = data['choices'][0]
        answer = choice['message']['content']
        ok = grade(test, answer)
        row = dict(test=test, answer=answer, passed=ok, readout=data.get('loop_readout'),
                   finish=choice['finish_reason'], ms=round(1000*(time.monotonic()-tic)))
        if prior is not None and ok != prior[i]['passed']:
            row['change'] = 'gain' if ok else 'regression'
            row['previous_answer'] = prior[i]['answer']
        rows.append(row)
        grouped[test['group']].append(row)
    if request(args.port, 'models')['data'][0] != info:
        raise RuntimeError('The server changed during the run')
    summary = {}
    for group, items in grouped.items():
        if group == 'manual':
            for r in items:
                print('inspect', r['test']['messages'][-1]['content'], repr(r['answer']))
            continue
        summary[group] = dict(passed=sum(r['passed'] for r in items), total=len(items),
                              empty=sum(not r['answer'].strip() for r in items))
        print(group, summary[group])
    changes = {k: [i for i, r in enumerate(rows) if r.get('change') == k] for k in ('gain','regression')}
    report = dict(label=args.label, seed=args.seed, count=args.count, server=info, summary=summary,
                  reference=str(args.compare) if args.compare else None, changes=changes, rows=rows)
    with args.out.open('x') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write('\n')
    if prior is not None:
        print('Changed row indices', changes)
        if changes['regression']:
            raise SystemExit(1)


if __name__ == '__main__':
    main()
