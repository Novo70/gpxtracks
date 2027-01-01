"""Elevation from recorded GPX samples, with gaps preserved."""
from bisect import bisect_right
from dataclasses import dataclass
import math
import xml.etree.ElementTree as ET
from .core import arc, coord, R


def smooth(run, window):
    """Average interpolated metre samples without allocating a point per metre."""
    if len(run)<3:
        return run
    distances = [(km-run[0][0])*1000 for km,_ in run]
    heights = [h for _,h in run]
    # Prefix sums at segment boundaries. Each linear piece is an arithmetic series.
    prefix = [0.0]
    def partial(i,stop):
        start = math.ceil(distances[i])
        count = stop-start
        if count<=0:
            return 0.0
        slope = (heights[i+1]-heights[i])/(distances[i+1]-distances[i])
        return count*(heights[i]+slope*(start-distances[i]+(count-1)/2))

    for i,end in enumerate(distances[1:]):
        prefix.append(prefix[-1]+partial(i,math.ceil(end)))

    def before(stop):
        if not stop:
            return 0.0
        i = bisect_right(distances,stop-1)-1
        return prefix[i]+partial(i,stop)

    result = run.copy()
    for i in range(1,len(run)-1):
        left = max(0,int(distances[i]-window/2))
        right = min(math.ceil(distances[-1]),int(distances[i]+window/2)+1)
        if right>left:
            result[i] = (run[i][0],(before(right)-before(left))/(right-left))
    return result


def turns(run,threshold):
    """Keep the last extreme until the opposite movement reaches the threshold."""
    peak = run[0][1]
    yield peak
    direction = 0
    for _,height in run[1:]:
        delta = height-peak
        if direction and direction*delta>=0:
            peak = height
        elif abs(delta)>=threshold:
            if direction:
                yield peak
            direction = 1 if delta>0 else -1
            peak = height
    if direction:
        yield peak
    yield run[-1][1]


def summary(runs,threshold=0):
    up = down = 0.0
    low, high = math.inf, -math.inf
    for run in runs:
        low = min(low,min(h for _,h in run))
        high = max(high,max(h for _,h in run))
        previous = run[0][1]
        for height in turns(run,threshold):
            up += max(0,height-previous)
            down += max(0,previous-height)
            previous = height
    return dict(low=low,high=high,up=up,down=down)


def correct_spikes(run):
    """Interpolate isolated jumps, judging both neighbours from the original run."""
    candidates = set()
    for i in range(1,len(run)-1):
        left, a = run[i-1]
        km, height = run[i]
        right, b = run[i+1]
        if (abs(a-b) <= 5
            and abs(height-a) > max(20, (km-left)*1000)
            and abs(height-b) > max(20, (right-km)*1000)):
            candidates.add(i)
    if not candidates:
        return run, 0
    result = run.copy()
    count = 0
    for i in candidates:
        # Alternating jumps have no reliable pair of neighbours.
        if i-1 in candidates or i+1 in candidates:
            continue
        left, a = run[i-1]
        right, b = run[i+1]
        km = run[i][0]
        fraction = (km-left)/(right-left) if right>left else 0.5
        result[i] = (km, a+(b-a)*fraction)
        count += 1
    return result, count


@dataclass
class _Shoulder:
    km: float
    index: int
    height: float
    low: float = math.inf
    high: float = -math.inf


def suspicious_ranges(run, origin=None):
    """Report brief excursions between stable sections without modifying samples."""
    starts = {}
    for i in range(len(run)-3):
        km, height = run[i]
        while starts and km-next(iter(starts.values())).km > 0.250:
            del starts[next(iter(starts))]
        # Track the strongest consecutive pair strictly inside each interval.
        if starts and i >= 3:
            pair_low, pair_high = sorted((run[i-2][1],run[i-1][1]))
            for start in starts.values():
                if i-start.index >= 3:
                    start.low = min(start.low,pair_high)
                    start.high = max(start.high,pair_low)
        heights = [h for _,h in run[i:i+4]]
        if max(heights)-min(heights) > 5:
            continue
        for start in reversed(starts.values()):
            if abs(start.height-height) > 3:
                continue
            if start.low <= min(start.height,height)-20 or start.high >= max(start.height,height)+20:
                span = dict(start=start.km,end=km)
                if origin is not None:
                    segment, offset = origin
                    baseline = (start.height+height)/2
                    peak = max(range(start.index+1,i),key=lambda j: abs(run[j][1]-baseline))
                    span.update(segment=segment,first=offset+start.index,last=offset+i,
                                point=offset+peak,km=run[peak][0],height=run[peak][1])
                yield span
                starts.clear()
                break
        # The last point of a stable section may start the next interval.
        # Keep the latest start per metre to bound work for dense recordings.
        end, base = run[i+3]
        starts[int(end*1000)] = _Shoulder(end,i+3,base)


def extrema(runs, excluded):
    low = high = None
    for run in runs:
        for point in run:
            if low is None or point[1] < low[1]:
                low = point
            if high is None or point[1] > high[1]:
                high = point
    return dict(low=low[1],low_km=low[0],high=high[1],high_km=high[0],excluded=excluded)


def samples(raw, origins=None, times=None, on_segment=None):
    distance = 0.0
    runs = []
    missing = 0
    segment_id = -1
    for segment in ET.fromstring(raw).findall('./{*}trk/{*}trkseg'):
        last = previous = None
        points = segment.findall('{*}trkpt')
        if not points:
            continue
        # The geometry API omits empty segments but includes points without height.
        segment_id += 1
        if times is not None or on_segment:
            stamps = [(p.findtext('{*}time') or '').strip() or None for p in points]
            if times is not None:
                times.append(stamps)
        if on_segment:
            coords, lengths = [], []
        for index, point in enumerate(points):
            here = coord(point.get('lat'), point.get('lon'))
            if on_segment:
                coords.append(here)
            if last is not None:
                leg = R * arc(last, here)
                distance += leg
                if on_segment:
                    lengths.append(1000 * leg)
            last = here
            try:
                height = float(point.findtext('{*}ele', ''))
                if not math.isfinite(height) or abs(height) > 100000:
                    raise ValueError()
            except ValueError:
                previous = None
                missing += 1
                continue
            if previous is None:
                runs.append([])
                if origins is not None:
                    origins.append((segment_id,index))
            previous = height
            runs[-1].append((distance, height))
        if on_segment:
            on_segment(segment_id, coords, stamps, lengths)
    return runs, distance, missing


def inspect_runs(runs, origins=None):
    corrected = []
    excluded = 0
    for run in runs:
        clean, count = correct_spikes(run)
        corrected.append(clean)
        excluded += count
    warnings = [span for n,run in enumerate(corrected)
                for span in suspicious_ranges(run,origins[n] if origins is not None else None)]
    return corrected, excluded, warnings


def profile(raw,window=50,threshold=3,enabled=True, *, timeline=False):
    origins = []
    times = [] if timeline else None
    runs, distance, missing = samples(raw, origins, times)
    if not runs:
        return None
    # Retain extremes for display; statistics are calculated before display reduction.
    width = max(1, sum(map(len, runs)) // 600)
    def reduce_run(run):
        if width <= 2:
            return run
        keep = {0, len(run)-1}
        for start in range(0, len(run), width):
            ids = range(start, min(start + width, len(run)))
            keep.update((min(ids, key=lambda i: run[i][1]), max(ids, key=lambda i: run[i][1])))
        return [run[i] for i in sorted(keep)]
    corrected, excluded, warnings = inspect_runs(runs, origins)
    corrections = []
    for (segment,offset), source, clean in zip(origins,runs,corrected):
        if source is clean:
            continue
        for index, ((km,original_height),(_,new_height)) in enumerate(zip(source,clean)):
            if original_height != new_height:
                corrections.append(dict(km=km,segment=segment,point=offset+index,
                                        original=original_height,height=new_height))
    extremes = extrema(corrected, excluded)
    filtered = [smooth(run,window) for run in corrected]
    original = dict(summary(runs),runs=[reduce_run(run) for run in runs])
    adjusted = dict(summary(filtered,threshold),runs=[reduce_run(run) for run in filtered])
    active = adjusted if enabled else original
    if timeline:
        active.update(times=times, run_segments=[segment for segment, _ in origins])
    return dict(active,extrema=extremes,warnings=warnings,corrections=corrections,km=distance,missing=missing,enabled=enabled,window=window,threshold=threshold,
                comparison=original if enabled else adjusted)
