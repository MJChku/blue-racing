"""Bidirectional translation check. Each API call contains only the source and instruction."""
import argparse
import csv
import json
from pathlib import Path
import re
import unicodedata
from collections import Counter
from bench import request


def cases(split):
    with Path(__file__).with_name('translations.tsv').open(encoding='utf-8') as f:
        for item in csv.DictReader(f, delimiter='\t'):
            if item['split'] != split:
                continue
            en = item['english'].split('|')
            zh = item['chinese'].split('|')
            for direction, source, refs, instruction in [
                ('en-zh', en[0], zh, 'Translate into Simplified Chinese. Return only the translation.'),
                ('zh-en', zh[0], en, '请翻译成英语。只输出译文。')
            ]:
                yield dict(direction=direction, skill=item['skill'], source=source, refs=refs,
                           prompt=instruction+'\n'+source)


def normalize(text, zh):
    text = unicodedata.normalize('NFKC', text).casefold().replace('’', "'")
    text = text.strip(' \n\t“”"').rstrip('.?!。').strip()
    return ('' if zh else ' ').join(text.split())


def grade(case, text):
    zh = case['direction'] == 'en-zh'
    answer = normalize(text, zh)
    if not text.strip():
        return 'empty'
    if answer in {normalize(ref, zh) for ref in case['refs']}:
        return 'match'
    if answer == normalize(case['source'], zh):
        return 'echo'
    if not re.search('[一-鿿]' if zh else '[a-z]', answer):
        return 'wrong_script'
    return 'review'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', type=int, default=8080)
    p.add_argument('--split', choices=['dev','test'], default='dev')
    p.add_argument('--label', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--compare', type=Path)
    args = p.parse_args()
    suite = list(cases(args.split))
    if args.out.exists() or not suite:
        p.error('Use a new report path and a nonempty split')
    old = json.loads(args.compare.read_text())['rows'] if args.compare else None
    if old is not None and [r['test'] for r in old] != suite:
        p.error('Reference suite differs')
    info = request(args.port, 'models')['data'][0]
    rows = []
    gains, losses = [], []
    for i, test in enumerate(suite):
        payload = dict(model=info['id'], messages=[dict(role='user', content=test['prompt'])],
                       temperature=0, max_tokens=160, stream=False)
        response = request(args.port, 'chat/completions', payload)
        answer = response['choices'][0]['message']['content']
        status = grade(test, answer)
        if old is not None and (old[i]['status']=='match') != (status=='match'):
            (gains if status=='match' else losses).append(i)
        rows.append(dict(test=test, answer=answer, status=status, readout=response.get('loop_readout')))
        if status == 'review':
            print('Review', test['source'], repr(answer))
    if request(args.port, 'models')['data'][0] != info:
        raise RuntimeError('The server changed during the run')
    summary = {}
    for direction in ('en-zh','zh-en'):
        totals = Counter(r['status'] for r in rows if r['test']['direction']==direction)
        summary[direction] = dict(total=sum(totals.values()), **{k:totals[k] for k in
                                  ('match','empty','echo','wrong_script','review')})
        print(direction, summary[direction])
    with args.out.open('x',encoding='utf-8') as f:
        json.dump(dict(label=args.label, split=args.split, server=info, summary=summary,
                       reference=str(args.compare) if args.compare else None,
                       gains=gains, regressions=losses, rows=rows),f,ensure_ascii=False,indent=2)
        f.write('\n')
    if losses:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
