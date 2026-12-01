import unittest,tempfile
from datetime import date,timedelta
from pathlib import Path
from concert_discovery.ticket_destinations import identity,collect,resolve,event_page
from concert_discovery.storage import initialize,connect
class DestinationTests(unittest.TestCase):
 def test_official_card_repairs_only_matching_date_and_preserves_total(self):
  from unittest.mock import patch
  from concert_discovery.prices import url_key
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'catalog.sqlite3';initialize(db)
   first=date.today()+timedelta(days=10)
   second=first+timedelta(days=1)
   with connect(db) as c:
    vid=c.execute("SELECT venue_id FROM venues WHERE name='Third Room'").fetchone()[0]
    for day in (first.isoformat(),second.isoformat()):
     c.execute('INSERT INTO shows(dedupe_key,venue_calendar_url,venue_id,title,performance_start,ticket_url,date_status,last_seen_at) VALUES(?,?,?,?,?,?,?,?)',(day,'https://thirdroom.art/',vid,'Example Band at Third Room',day,'https://thirdroom.art/','scheduled',day))
   dest='https://wl.eventim.us/event/example/123456'
   html='<div class="seetickets-list-event-container"><p class="headliners">Example Band</p><p class="date">' + f'{first:%a %b} {first.day}' + '</p><span class="price">$20-$25</span><a href="'+dest+'">Tickets</a></div>'
   with patch('concert_discovery.prices.load',return_value={url_key(dest):{'min':30,'max':30}}),patch('concert_discovery.prices.save') as saved:
    collect(html,'https://thirdroom.art/',db);saved.assert_not_called()
   with connect(db) as c:
    rows=c.execute('SELECT ticket_url FROM shows ORDER BY performance_start').fetchall()
    self.assertEqual(rows[0][0],dest);self.assertEqual(rows[1][0],'https://thirdroom.art/')
    self.assertEqual([r[0] for r in c.execute('SELECT performance_date FROM venue_date_confirmations')],[first.isoformat()])
 def test_brevard_ticket_link_ignores_global_buy_navigation(self):
  from unittest.mock import patch
  markup='<a href="https://www.brevardmusic.org/events/">Buy Tickets</a><a href="https://secured.brevardmusic.org/1947/1954">Purchase Tickets</a>'
  with patch('concert_discovery.ticket_destinations.connect') as mocked:
   mocked.return_value.__enter__.return_value.execute.return_value.fetchall.return_value=[{'show_id':1}]
   event_page(markup,'https://www.brevardmusic.org/event/django/')
   self.assertEqual(mocked.return_value.__enter__.return_value.execute.call_args[0][1][0],'https://secured.brevardmusic.org/1947/1954')
 def test_generic_refresh_cannot_replace_verified_event_link(self):
  from concert_discovery.ticket_destinations import retain_verified_link,schema
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'catalog.sqlite3';initialize(db)
   with connect(db) as c:
    schema(c);c.execute('INSERT INTO official_ticket_links VALUES(?,?,?,?)',(1,'https://secured.brevardmusic.org/1947/1954','https://www.brevardmusic.org/event/django/','2026-10-14'))
    self.assertEqual(retain_verified_link(c,1,'https://www.brevardmusic.org/events/'),'https://secured.brevardmusic.org/1947/1954')
    self.assertEqual(retain_verified_link(c,1,'https://secured.brevardmusic.org/1947/9999'),'https://secured.brevardmusic.org/1947/9999')
 def test_vendor_identity_not_artist_name(self):
  self.assertEqual(identity('https://prod-nts-api.seeticketsusa.us/v1.0.0/promote/YWZmOlNUVVMtNzA1Mzc4OjE4/clickthru'),'705378')
  self.assertEqual(identity('https://wl.eventim.us/event/anything/705378'),'705378')
  self.assertIsNone(identity('https://example.com/event/705378'))
 def test_etix_affiliate_destination_is_safe_and_reusable(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'catalog.sqlite3';initialize(db)
   with connect(db) as c:
    self.assertEqual(resolve(c,'https://etix.prf.hn/click/camref:x/destination:https://www.etix.com/ticket/p/54321160/band?utm_source=jambase'),'https://www.etix.com/ticket/p/54321160/band')
    unsafe='https://etix.prf.hn/click/destination:https://evil.example/p/54321160'
    self.assertEqual(resolve(c,unsafe),unsafe)
 def test_verified_link_survives_resolving_legacy_clickthrough(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'catalog.sqlite3';initialize(db)
   collect('<a href="https://wl.seetickets.us/event/saturna/705378">Tickets</a>','https://thirdroom.art/',db)
   with connect(db) as c:
    self.assertEqual(resolve(c,'https://prod-nts-api.seeticketsusa.us/v1.0.0/promote/YWZmOlNUVVMtNzA1Mzc4OjE4/clickthru'),'https://wl.eventim.us/event/saturna/705378')

 def test_ticketmaster_artist_page_cannot_regress_verified_event(self):
  from concert_discovery.ticket_destinations import verified_show_link,retain_verified_link
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'catalog.sqlite3';initialize(db)
   with connect(db) as c:
    direct='https://www.ticketmaster.com/event/2D006537C59525AF'
    artist='https://www.ticketmaster.com/southern-conference-tickets/artist/3172401'
    verified_show_link(c,1,direct,direct)
    verified_show_link(c,1,artist,artist)
    self.assertEqual(c.execute('SELECT url FROM official_ticket_links WHERE show_id=1').fetchone()[0],direct)
    self.assertEqual(retain_verified_link(c,1,artist),direct)

 def test_explicit_replacement_requires_matching_event_and_unambiguous_instruction(self):
  from concert_discovery.ticket_destinations import replacement_ticket_link,replacement_matches
  show={'title':'Homemade Spaceship (Peel After Show)','performance_start':'2026-12-16 23:30:00','venue_name':'Asheville Music Hall'}
  html='<add-to-calendar-button name="Homemade Spaceship (Peel After Show)" startdate="2026-12-16" location="Asheville Music Hall"></add-to-calendar-button><div class="description"><p>TICKETS ARE PURCHASED <a href="https://posh.vip/e/example">HERE</a></p></div>'
  self.assertEqual(replacement_ticket_link(html,'https://www.etix.com/ticket/p/12345678/example',show),'https://posh.vip/e/example')
  self.assertIsNone(replacement_ticket_link(html.replace('2026-12-16','2026-12-17'),'https://www.etix.com/ticket/p/12345678/example',show))
  self.assertIsNone(replacement_ticket_link(html.replace('TICKETS ARE PURCHASED','Recommended event'),'https://www.etix.com/ticket/p/12345678/example',show))
  self.assertTrue(replacement_matches('<h1>Homemade Spaceship</h1><h2>Asheville Music Hall</h2><p>Wednesday, December 16th 2026</p>',show))
  self.assertFalse(replacement_matches('<h1>Homemade Spaceship</h1><h2>Asheville Music Hall</h2><p>December 17th 2026</p>',show))
