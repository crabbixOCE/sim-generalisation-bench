"""Summarize native BoxingGym episode records without copying transcripts."""
import argparse
from collections import Counter, defaultdict
from csv import DictWriter
import json
from pathlib import Path
from statistics import mean


def write_csv(path, fields, rows):
    with path.open('w', newline='') as stream:
        writer = DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('episodes', type=Path)
    parser.add_argument('--output', type=Path, help='Default to the episode directory')
    args = parser.parse_args()
    output = args.output or args.episodes
    output.mkdir(parents=True, exist_ok=True)
    checkpoints, usage = defaultdict(list), defaultdict(Counter)
    fields = ('model', 'environment', 'variant', 'track', 'include_prior', 'experiments', 'metric')
    usage_fields = ('model', 'track', 'include_prior')
    token_fields = ('calls', 'incomplete_calls', 'uncached_input_tokens', 'cached_input_tokens',
                    'output_tokens', 'reasoning_tokens')
    completed = 0
    for path in sorted(args.episodes.glob('gpt-*.json')):
        if path.name.endswith('.failed.json'):
            continue
        record = json.loads(path.read_text())
        metric = 'mse' if record['environment'] == 'dugongs' else 'accuracy'
        key = tuple(record[name] for name in fields[:5])
        for step, result in zip(record['schedule'], record['evaluations'], strict=True):
            checkpoints[(*key, step, metric)].append(result['scores'][0])
        meter = usage[tuple(record[name] for name in usage_fields)]
        for call in record['calls']:
            tokens = call['usage']
            cached = (tokens.get('input_tokens_details') or {}).get('cached_tokens') or 0
            meter['calls'] += 1
            meter['incomplete_calls'] += call['status'] != 'completed'
            meter['uncached_input_tokens'] += (tokens.get('input_tokens') or 0) - cached
            meter['cached_input_tokens'] += cached
            meter['output_tokens'] += tokens.get('output_tokens') or 0
            meter['reasoning_tokens'] += (tokens.get('output_tokens_details') or {}).get('reasoning_tokens') or 0
        completed += 1
    write_csv(output / 'native-checkpoints.csv', (*fields, 'n', 'mean'),
              [dict(zip(fields, key), n=len(scores), mean=mean(scores))
               for key, scores in sorted(checkpoints.items())])
    write_csv(output / 'native-usage.csv', (*usage_fields, *token_fields),
              [dict(zip(usage_fields, key), **{field: meter[field] for field in token_fields})
               for key, meter in sorted(usage.items())])
    print(f'Summarized {completed} completed episodes')


if __name__ == '__main__':
    main()
