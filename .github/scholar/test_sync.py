from datetime import date
from pathlib import Path
import json
import unittest
from sync import PROFILE, due, parse, render


class SyncTest(unittest.TestCase):
    def test_dates(self):
        for year, month, end in [(2027,2,28),(2028,2,29),(2027,4,30),(2026,12,31)]:
            start = date(year,month,1)
            self.assertTrue(due(date(year,month,end), start))
            self.assertFalse(due(date(year,month,end-1), start))
            self.assertFalse(due(date(year,month,end), date(year,month,end)))
        self.assertTrue(due(date(2027,1,1),date(2026,12,20)))
        self.assertTrue(due(date(2027,1,2),date(2026,12,20)))
        self.assertFalse(due(date(2027,1,2),date(2026,12,31)))
        self.assertFalse(due(date(2027,1,2),date(2027,1,1)))
        self.assertFalse(due(date(2027,1,3),date(2026,12,20)))

    def setUp(self):
        self.stats = json.loads(Path(__file__).with_name('scholar.json').read_text())
        self.day = date.fromisoformat(self.stats['date'])
        self.html = Path('index.html').read_text()
        self.pid = next(iter(self.stats['papers']))
        self.body = '<div id="gsc_prf_in">Song Zhang</div>'
        for metric in ('citations','h','i10'):
            n = self.stats[metric] + (metric == 'citations')
            self.body += f'<td class="gsc_rsb_std">{n:,}</td><td class="gsc_rsb_std">0</td>'
        for y,n in self.stats['years'].items():
            self.body += f'<span class="gsc_g_t">{y}</span><span class="gsc_g_al">{n}</span>'
        for pid,row in reversed(list(self.stats['papers'].items())):
            self.body += f"""<tr class="gsc_a_tr"><td><a class="gsc_a_at" href="?citation_for_view={PROFILE}%3A{pid}">Title</a></td>
            <td><a href="?cites={row['cites']}" class="gsc_a_ac gs_ibl">{row['count']+(pid==self.pid)}</a></td></tr>"""

    def test_render(self):
        new = parse(self.body,self.stats,self.day)
        self.assertEqual(new['citations'], self.stats['citations']+1)
        for pid, row in new['papers'].items():
            self.assertEqual(row['count'],self.stats['papers'][pid]['count']+(pid==self.pid))
        updated = render(self.html,new)
        self.assertNotEqual(updated,self.html)
        self.assertEqual(render(updated,self.stats),self.html)

    def test_reject_bad_sources(self):
        for bad in ('<html>CAPTCHA</html>',self.body.replace(PROFILE,'Other'),
                    self.body.replace(self.pid,'Other'),self.body.replace('gsc_g_al','missing',1),
                    self.body.replace('gsc_a_ac','missing',1),self.body.replace('gsc_rsb_std','missing',1)):
            with self.assertRaises(ValueError):
                parse(bad,self.stats,self.day)
        with self.assertRaises(ValueError):
            render(self.html.replace('Cited by','Missing',1), self.stats)


if __name__ == '__main__':
    unittest.main()
