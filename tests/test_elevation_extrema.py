import unittest

from archive.elevation import correct_spikes, extrema, profile


class ElevationExtremaTest(unittest.TestCase):
    def test_isolated_jumps_in_both_directions(self):
        run = [(0,100), (.01,180), (.02,101), (.03,-20), (.04,99)]
        clean,count = correct_spikes(run)
        self.assertEqual(extrema([clean],count),dict(low=99,low_km=.04,high=101,high_km=.02,excluded=2))

    def test_keep_spaced_or_supported_peaks_and_endpoints(self):
        for run in [[(0,100),(.06,150),(.12,100)],
                    [(0,100),(.01,150),(.02,150),(.03,100)],
                    [(0,100),(.01,150),(.02,120)],
                    [(0,150),(.01,100)],[(0,150)]]:
            clean,count = correct_spikes(run)
            self.assertEqual(extrema([clean],count)['high'],150)
            self.assertEqual(extrema([clean],count)['excluded'],0)

    def test_no_check_across_gaps(self):
        raw = b'<gpx><trk><trkseg><trkpt lat="0" lon="0"><ele>100</ele></trkpt>' \
              b'<trkpt lat="0" lon="0"/><trkpt lat="0" lon="0"><ele>180</ele></trkpt>' \
              b'</trkseg><trkseg><trkpt lat="0" lon="0"><ele>100</ele></trkpt></trkseg></trk></gpx>'
        self.assertEqual(profile(raw)['extrema']['high'],180)

    def test_interpolation_uses_distance_without_changing_original(self):
        run = [(0,100),(.005,180),(.020,104)]
        self.assertEqual(correct_spikes(run), ([(0,100),(.005,101),(.020,104)],1))
        self.assertEqual(run[1],(.005,180))
        self.assertEqual(correct_spikes([(0,100),(0,-70),(0,104)])[0][1],(0,102))

    def test_ambiguous_neighbours_are_not_used_for_correction(self):
        run = [(0,100),(.01,160),(.02,100),(.03,160)]
        self.assertEqual(correct_spikes(run),(run,0))

    def test_interior_spikes_do_not_change_smoothed_curve_or_totals(self):
        def track(a,b):
            heights = [0,50,100,a,100,150,200,200,150,100,b,100,50,0]
            points = ''.join(f'<trkpt lat="0" lon="{i/10000}"><ele>{z}</ele></trkpt>'
                             for i,z in enumerate(heights))
            return f'<gpx><trk><trkseg>{points}</trkseg></trk></gpx>'.encode()
        for window in (5,50,100):
            noisy = profile(track(170,30),window)
            clean = profile(track(100,100),window)
            self.assertEqual(noisy['extrema']['excluded'],2)
            self.assertEqual(clean['extrema']['excluded'],0)
            for key in ('low','high','up','down','runs'):
                self.assertEqual(noisy[key],clean[key])
            self.assertEqual(noisy['comparison']['up'],340)
            self.assertEqual(noisy['comparison']['down'],340)

    def test_original_values_remain_available_without_smoothing(self):
        points = ''.join(f'<trkpt lat="0" lon="{i/10000}"><ele>{z}</ele></trkpt>'
                         for i,z in enumerate([20,22,25,24,21,100,21,19,19,21]))
        raw = f'<gpx><trk><trkseg>{points}</trkseg></trk></gpx>'.encode()
        for window in (10,50,100):
            filtered = profile(raw,window)
            original = profile(raw,window,enabled=False)
            self.assertEqual(filtered['extrema'],original['extrema'])
            self.assertEqual(filtered['extrema']['high'],25)
            self.assertEqual(filtered['extrema']['low'],19)
            self.assertEqual(original['high'],100)
            self.assertEqual(original['up'],86)
            for key in ('low','high','up','down','runs'):
                self.assertEqual(filtered[key],original['comparison'][key])

    def test_suspicious_ranges_in_both_directions(self):
        from archive.elevation import suspicious_ranges
        run = [(i*.02,h) for i,h in enumerate([60]*4+[35,37]+[60]*4+[84,85]+[60]*4)]
        self.assertEqual(list(suspicious_ranges(run)),[
            dict(start=run[3][0],end=run[6][0]),dict(start=run[9][0],end=run[12][0])])

    def test_no_warning_for_single_spike_gradual_change_or_long_valley(self):
        from archive.elevation import suspicious_ranges
        for heights in ([60]*4+[15]+[60]*4,[60]*4+[39,41]+[60]*4,
                        [60]*4+[20]*14+[60]*4,[60]*4+[30,30]+[70]*4,
                        [60,50,45,40,30,20,20,30,40,45,50,60]):
            run = [(i*.02,h) for i,h in enumerate(heights)]
            self.assertEqual(list(suspicious_ranges(run)),[])

    def test_warning_is_advisory_and_does_not_cross_gaps(self):
        from unittest.mock import patch
        def raw(gap):
            points = [f'<trkpt lat="0" lon="{i/10000}"><ele>{z}</ele></trkpt>'
                      for i,z in enumerate([60]*4+[30,30]+[60]*4)]
            points.insert(5,gap)
            return ('<gpx><trk><trkseg>'+''.join(points)+'</trkseg></trk></gpx>').encode()
        for gap in ['</trkseg><trkseg>','<trkpt lat="0" lon="0.00045"/>']:
            self.assertEqual(profile(raw(gap))['warnings'],[])
        for enabled in (True,False):
            data = profile(raw(''),enabled=enabled)
            self.assertEqual(len(data.pop('warnings')),1)
            self.assertEqual(data['extrema']['low'],30)
            self.assertEqual(data['extrema']['excluded'],0)
            with patch('archive.elevation.suspicious_ranges',return_value=[]):
                baseline = profile(raw(''),enabled=enabled)
                baseline.pop('warnings')
                self.assertEqual(data,baseline)

    def test_map_indices_preserve_empty_segments_and_height_gaps(self):
        points = ''.join(f'<trkpt lat="0" lon="{i/10000}"><ele>{z}</ele></trkpt>'
                         for i,z in enumerate(['',100,200,104,'']+[60]*4+[35,30]+[60]*4))
        raw = ('<gpx><trk><trkseg/><trkseg><trkpt lat="30" lon="0"><ele>200</ele></trkpt>'
               '</trkseg><trkseg>'+points+'</trkseg></trk></gpx>').encode()
        for enabled in (True,False):
            data = profile(raw,100,enabled=enabled)
            point, = data['corrections']
            self.assertEqual((point['segment'],point['point'],point['original']),(1,2,200))
            self.assertAlmostEqual(point['height'],102)
            self.assertAlmostEqual(point['km'],0.022239,places=5)
            span, = data['warnings']
            self.assertEqual((span['segment'],span['first'],span['last'],span['point']),(1,8,11,10))
            self.assertEqual(span['height'],30)
            self.assertLess(span['start'],span['km'])
            self.assertLess(span['km'],span['end'])

    def test_individual_locations_survive_chart_reduction(self):
        points = ''.join(f'<trkpt lat="0" lon="{i/100000}"><ele>{z}</ele></trkpt>'
                         for i,z in enumerate([20]*901+[85,20,20,-30]+[20]*903))
        data = profile(f'<gpx><trk><trkseg>{points}</trkseg></trk></gpx>'.encode())
        self.assertLess(len(data['runs'][0]),1808)
        self.assertEqual([p['point'] for p in data['corrections']],[901,904])
        self.assertEqual([p['height'] for p in data['corrections']],[20,20])
