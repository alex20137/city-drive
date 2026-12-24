"""frames.py <run.csv> ...: judges a run of the city loader against the limits of the design."""
import csv, sys


def part(v, q): return sorted(v)[min(len(v) - 1, int(len(v) * q))]


for path in sys.argv[1:]:
    rows = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(open(path))]
    late = [r for r in rows if r['t'] > 5]
    f = [r['frame'] for r in late]
    print(path.split('/')[-1], '%d frames in %.0f s' % (len(late), late[-1]['t'] - 5))
    for k in ('frame', 'game', 'render', 'gpu', 'stream'):
        v = [r[k] for r in late]
        print('  %-7s middle %6.2f  mean %6.2f  95%% %6.2f  99%% %6.2f  worst %7.2f ms' % (k, part(v, .5), sum(v) / len(v), part(v, .95), part(v, .99), max(v)))
    slow = [r for r in late if r['frame'] > 40]
    print('  frames over 40 ms: %d (%.2f%%), over 60: %d, over 100: %d' % (len(slow), 100 * len(slow) / len(late), sum(x > 60 for x in f), sum(x > 100 for x in f)))
    for r in sorted(slow, key=lambda r: -r['frame'])[:8]:
        print('    at %6.1f s: frame %6.1f game %6.1f render %6.1f gpu %5.1f stream %5.2f waiting %d' % tuple(r[k] for k in ('t', 'frame', 'game', 'render', 'gpu', 'stream', 'waiting')))
    # Does putting the city up cost anything? Frames in which something was put up against the calm ones.
    busy, calm = [r for r in late if r['stream'] > .3], [r for r in late if r['stream'] <= .3]
    if busy and calm:
        for k in ('game', 'render', 'gpu', 'frame'):
            print('  %-7s busy frames %6.2f, calm %6.2f: %+.2f ms' % (k, part([r[k] for r in busy], .5), part([r[k] for r in calm], .5), part([r[k] for r in busy], .5) - part([r[k] for r in calm], .5)))
    c = [r['copies'] for r in late]
    print('  copies %d to %d, middle %d; parts up to %d; nearest hole %s m; memory %d to %d MB' % (min(c), max(c), part(c, .5), max(r['parts'] for r in late), min([r['hole'] for r in late if r['hole'] >= 0] or ['none']), min(r['memory'] for r in late), max(r['memory'] for r in late)))
