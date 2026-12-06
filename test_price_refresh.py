import tempfile,unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock,patch
from concert_discovery.price_refresh import refresh
from concert_discovery.storage import connect,utc_now
from concert_discovery.source_links import schema,encode_markup

class PriceRefreshTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'test.sqlite3'
 def tearDown(self):self.tmp.cleanup()
 def shows(self):
  return [{'ticket_url':'https://www.etix.com/ticket/p/'+str(i),'performance_start':date.today().isoformat(),'sources':[]} for i in range(4)]
 def test_blocked_provider_stops_after_one_request_and_is_cached(self):
  with patch('concert_discovery.source_links.requests.get',return_value=Mock(status_code=202,is_redirect=False,text='')) as request:
   result=refresh(self.db,shows=self.shows())
   self.assertEqual(request.call_count,1);self.assertEqual(result['price_providers_blocked'],['etix.com'])
   refresh(self.db,shows=self.shows()[:1]);self.assertEqual(request.call_count,1)
 def test_budget_is_shared_across_pages(self):
  with patch('concert_discovery.source_links.requests.get',return_value=Mock(status_code=200,is_redirect=False,text='<p>No tickets listed</p>')) as request:
   result=refresh(self.db,limit=2,shows=self.shows())
   self.assertEqual(request.call_count,2);self.assertEqual(result['price_page_requests'],2)
 def test_cached_markup_requires_no_request(self):
  with connect(self.db) as c:
   schema(c);c.execute('INSERT INTO identity_page_cache VALUES(?,?,?,?)',(self.shows()[0]['ticket_url'],encode_markup('<p>No tickets listed</p>'),200,utc_now()))
  with patch('concert_discovery.source_links.requests.get') as request:
   result=refresh(self.db,limit=0,shows=self.shows()[:1])
   request.assert_not_called();self.assertEqual(result['price_pages_checked'],1)

 def test_success_check_with_missing_price_cache_is_repaired(self):
  from concert_discovery.price_refresh import schema as checks
  url=self.shows()[0]['ticket_url']
  from concert_discovery.prices import url_key
  with connect(self.db) as c:
   checks(c);c.execute('INSERT INTO ticket_price_checks VALUES(?,?,?,?,?,?)',(url_key(url),url,utc_now(),'priced',200,'Previously collected'))
  with patch('concert_discovery.price_refresh.load',return_value={}),patch('concert_discovery.price_refresh.save') as save,patch('concert_discovery.prices.save'),patch('concert_discovery.source_links.requests.get',return_value=Mock(status_code=200,is_redirect=False,text='<div role="combobox" aria-label="Adult, Price: $25"></div>')) as request:
   result=refresh(self.db,shows=self.shows()[:1]);self.assertEqual(request.call_count,1);self.assertEqual(result['price_pages_priced'],1);self.assertTrue(save.called)

 def test_provider_block_expires_after_one_day(self):
  from datetime import datetime,timezone,timedelta
  from concert_discovery.price_refresh import schema as checks
  old=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
  with connect(self.db) as c:
   checks(c);c.execute('INSERT INTO ticket_price_checks VALUES(?,?,?,?,?,?)',('etix.com/ticket/p/old','https://www.etix.com/ticket/p/old',old,'blocked',403,'Blocked'))
  with patch('concert_discovery.source_links.requests.get',return_value=Mock(status_code=200,is_redirect=False,text='<p>No tickets listed</p>')) as request:
   refresh(self.db,limit=1,shows=self.shows()[:1]);self.assertEqual(request.call_count,1)

 def test_browser_stops_repeat_navigation_failures_and_checks_other_providers(self):
  from types import ModuleType
  from unittest.mock import MagicMock
  from concert_discovery.browser_prices import refresh as render
  page = Mock()
  def navigate(url, **options):
   page.url = url
   if 'etix.com' in url:
    raise TimeoutError()
   return Mock(status=403)
  page.goto.side_effect = navigate
  playwright = ModuleType('playwright.sync_api')
  playwright.TimeoutError = TimeoutError
  playwright.sync_playwright = MagicMock()
  browser = playwright.sync_playwright.return_value.__enter__.return_value.chromium.launch.return_value
  browser.new_page.return_value = page
  shows = self.shows()
  shows.append(dict(shows[0],ticket_url='https://www.tixr.com/groups/venue/events/band-123'))
  with patch.dict('sys.modules',{'playwright.sync_api':playwright}), patch('concert_discovery.browser_prices.load',return_value={}):
   result = render(self.db,shows=shows,backend='ordinary')
   render(self.db,shows=[],backend='ordinary')
  self.assertEqual([c.args[0] for c in page.goto.call_args_list],[s['ticket_url'] for s in shows[:2]+shows[-1:]])
  self.assertEqual(result['rendered_providers_navigation_failed'],['etix.com'])
  self.assertEqual(result['rendered_providers_refused'],['tixr.com'])
  playwright.sync_playwright.assert_called_once()

 def test_hosted_browser_opens_and_reserves_a_session_per_domain(self):
  from types import ModuleType
  from unittest.mock import MagicMock
  from concert_discovery.browser_prices import refresh as render
  playwright = ModuleType('playwright.sync_api')
  playwright.TimeoutError = TimeoutError
  playwright.sync_playwright = MagicMock()
  chromium = playwright.sync_playwright.return_value.__enter__.return_value.chromium
  etix_browser, tixr_browser = Mock(), Mock()
  chromium.connect_over_cdp.side_effect = [etix_browser, tixr_browser]
  etix_browser.new_page.return_value.goto.return_value = Mock(status=500)
  tixr_page = tixr_browser.new_page.return_value
  tixr_page.url = 'https://www.tixr.com/groups/venue/events/band-123'
  tixr_page.goto.return_value = Mock(status=403)
  shows = self.shows()[:2]
  shows.append(dict(shows[0],ticket_url=tixr_page.url))
  config = {'BRIGHTDATA_BROWSER_USERNAME':'example','BRIGHTDATA_BROWSER_PASSWORD':'test'}
  with patch.dict('sys.modules',{'playwright.sync_api':playwright}), patch.dict('os.environ',config), \
       patch('concert_discovery.browser_prices.load',return_value={}), \
       patch('concert_discovery.brightdata_prices.reserve',return_value=True) as reserve:
   result = render(self.db,shows=shows,backend='remote')
  self.assertEqual(chromium.connect_over_cdp.call_count,2)
  self.assertEqual(reserve.call_count,2)
  self.assertEqual(etix_browser.new_page.return_value.goto.call_count,2)
  tixr_page.goto.assert_called_once()
  etix_browser.close.assert_called_once()
  tixr_browser.close.assert_called_once()
  self.assertEqual(result['rendered_providers_refused'],['tixr.com'])
