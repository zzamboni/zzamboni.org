from datetime import datetime, timezone
import unittest

from scripts.scheduled_feed import queue


HEADER = "kind,section,draft,publishDate,title,permalink,path\n"
NOW = datetime(2026, 12, 21, tzinfo=timezone.utc)


class ScheduleTest(unittest.TestCase):
    def test_public_fields_and_absolute_order(self):
        result = queue(HEADER + """page,post,false,2026-12-22T07:00:00Z,Later,/post/b/,private
page,post,false,2026-12-22T08:30:00+02:00,"A, ü",https://zzamboni.org/post/a/,private
""", NOW)
        self.assertEqual(result["posts"], [
            {"title": "A, ü", "publishDate": "2026-12-22T06:30:00+00:00", "permalink": "/post/a/"},
            {"title": "Later", "publishDate": "2026-12-22T07:00:00+00:00", "permalink": "/post/b/"},
        ])

    def test_exclusions(self):
        self.assertEqual(queue(HEADER + """page,post,true,2027-01-01T00:00:00Z,Draft,/draft/,x
page,post,false,2026-12-21T01:00:00+01:00,Due,/due/,x
page,post,false,2020-01-01T00:00:00Z,Old,/old/,x
page,other,false,2027-01-01T00:00:00Z,Other,/other/,x
section,post,false,2027-01-01T00:00:00Z,List,/post/,x
""", NOW)["posts"], [])

    def test_invalid_inventory(self):
        with self.assertRaises(ValueError):
            queue("", NOW)
