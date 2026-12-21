from datetime import date
from pathlib import Path
import json
import os
import subprocess
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from sync import PROFILE, due, parse, parse_serpapi, refresh, render, serpapi_profile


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
        silent = patch("sync.print")
        silent.start()
        self.addCleanup(silent.stop)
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

    def api_data(self):
        return {
            'search_metadata': {'status':'Success'},
            'search_parameters': {'engine':'google_scholar_author','author_id':PROFILE},
            'author': {'name':'Song Zhang'},
            'cited_by': {
                'table': [{'i10_index':{'all':self.stats['i10']}},
                          {'citations':{'all':self.stats['citations']+1, 'since_2021':0}},
                          {'h_index':{'all':self.stats['h']}}],
                'graph':[{'year':int(y),'citations':str(n)} for y,n in self.stats['years'].items()]},
            'articles':[
                {'citation_id':PROFILE+':'+pid,
                 'cited_by':{'link':'https://scholar.google.com/scholar?hl=en&cites='+row['cites'],
                             'value':row['count']+(pid==self.pid)}}
                for pid,row in reversed(list(self.stats['papers'].items()))]}

    def test_provider_equivalence(self):
        expected = parse(self.body,self.stats,self.day)
        data = self.api_data()
        data['articles'].append({'citation_id': PROFILE+':newArticle'})
        self.assertEqual(parse_serpapi(data,self.stats,self.day),expected)
        data['cited_by']['table'][0] = {'indice_i10':{'all':self.stats['i10']}}
        data['cited_by']['table'][2] = {'indice_h':{'all':self.stats['h']}}
        self.assertEqual(parse_serpapi(data,self.stats,self.day),expected)

    @patch.dict(os.environ, SERPAPI_API_KEY='test-only')
    @patch('sync.HTTPSConnection')
    @patch('sync.subprocess.check_output',side_effect=subprocess.CalledProcessError(22,'curl'))
    def test_403_then_single_api_request(self, direct, connection):
        conn = connection.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(self.api_data()).encode()
        actual = refresh(self.stats,self.day)
        self.assertEqual(render(self.html,actual),render(self.html,parse(self.body,self.stats,self.day)))
        conn.request.assert_called_once()
        query = parse_qs(urlsplit(conn.request.call_args[0][1]).query)
        self.assertEqual(query['author_id'],[PROFILE])
        self.assertEqual(query['num'],['100'])
        self.assertEqual(query['engine'],['google_scholar_author'])
        self.assertNotIn('SERPAPI_API_KEY',os.environ)

    @patch('sync.serpapi_profile')
    @patch('sync.subprocess.check_output')
    def test_skip_api(self, direct, api):
        with patch.dict(os.environ,SERPAPI_API_KEY='test-only'):
            direct.return_value = self.body.encode()
            self.assertEqual(refresh(self.stats,self.day),parse(self.body,self.stats,self.day))
        with patch.dict(os.environ,SERPAPI_API_KEY=''):
            direct.return_value = b'Verification required'
            with self.assertRaisesRegex(RuntimeError,'SERPAPI_API_KEY'):
                refresh(self.stats,self.day)
        api.assert_not_called()

    @patch('sync.subprocess.check_output',return_value=b'<html>incomplete</html>')
    @patch('sync.serpapi_profile')
    def test_reject_api_data(self, api, direct):
        for change in (lambda d:d['articles'].pop(),lambda d:d['articles'].append(d['articles'][0]),
                       lambda d:d['search_parameters'].update(author_id='wrong'),
                       lambda d:d['cited_by']['graph'].pop(0),
                       lambda d:d['articles'][0]['cited_by'].update(value=-1),
                       lambda d:d.update(error='Bad key')):
            data = self.api_data()
            change(data)
            api.return_value = data
            with patch.dict(os.environ,SERPAPI_API_KEY='test-only'), self.assertRaisesRegex(RuntimeError,'retained'):
                refresh(self.stats,self.day)

    @patch('sync.HTTPSConnection')
    def test_http_errors(self, connection):
        for status in (301,401,429,500):
            connection.return_value.getresponse.return_value.status = status
            with self.assertRaises(RuntimeError) as exc:
                serpapi_profile('test-only')
            self.assertIn(str(status),str(exc.exception))
            self.assertNotIn('test-only',str(exc.exception))


if __name__ == '__main__':
    unittest.main()
