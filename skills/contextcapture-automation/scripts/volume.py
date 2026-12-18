"""Cut/fill for non-overlapping cells with matched mean elevations in metres."""
import csv
import json
import math
import sys


def quantities(rows):
    ids = set()
    cut = fill = area = 0.0
    for i, row in enumerate(rows, 2):
        key = row['cell'].strip()
        if not key or key in ids:
            raise ValueError('Missing or duplicate cell at line %d' % i)
        ids.add(key)
        size, ground, design = [float(row[k]) for k in ('area_m2', 'ground_m', 'design_m')]
        if not all(map(math.isfinite, (size, ground, design))) or size <= 0:
            raise ValueError('Invalid area or elevation at line %d' % i)
        delta = size * (ground - design)
        area += size
        cut += max(delta, 0)
        fill += max(-delta, 0)
    if not ids or not all(map(math.isfinite, (cut, fill, area))):
        raise ValueError('Empty or invalid grid')
    return dict(cells=len(ids), area_m2=area, cut_m3=cut, fill_m3=fill, net_cut_m3=cut-fill)


if __name__ == '__main__':
    try:
        with open(sys.argv[1], encoding='utf-8-sig', newline='') as f:
            print(json.dumps(quantities(csv.DictReader(f))))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, csv.Error) as exc:
        print(json.dumps(dict(error=str(exc))))
        sys.exit(1)
