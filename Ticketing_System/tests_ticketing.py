import os
import tempfile
import unittest

import ticketing


class TicketingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False)
        self.tmp.close()
        ticketing.DB_PATH = self.tmp.name
        if os.path.exists(ticketing.DB_PATH):
            os.remove(ticketing.DB_PATH)

    def tearDown(self):
        try:
            if os.path.exists(ticketing.DB_PATH):
                os.remove(ticketing.DB_PATH)
            os.remove(self.tmp.name)
        except Exception:
            pass

    def test_create_and_view_ticket(self):
        tid = ticketing.create_ticket("A", "B", "high", "alex")
        self.assertIsInstance(tid, int)
        t, comments = ticketing.view_ticket(tid)
        self.assertEqual(t["title"], "A")
        self.assertEqual(t["description"], "B")
        self.assertEqual(t["priority"], "high")
        self.assertEqual(t["status"], "open")
        self.assertEqual(t["assignee"], "alex")
        self.assertEqual(comments, [])

    def test_list_filter(self):
        ticketing.create_ticket("a1", "", "low", None)
        ticketing.create_ticket("a2", "", "medium", "sam")
        rows = ticketing.list_tickets(None, None, None)
        self.assertGreaterEqual(len(rows), 2)
        rows2 = ticketing.list_tickets(None, "sam", None)
        self.assertTrue(all(r["assignee"] == "sam" for r in rows2))
        rows3 = ticketing.list_tickets(None, None, "a2")
        self.assertTrue(any(r["title"] == "a2" for r in rows3))

    def test_update_status_and_assignee(self):
        tid = ticketing.create_ticket("X", "", "medium", None)
        ok1 = ticketing.update_ticket(tid, None, None, None, "in_progress", "dev1")
        self.assertTrue(ok1)
        t, _ = ticketing.view_ticket(tid)
        self.assertEqual(t["status"], "in_progress")
        self.assertEqual(t["assignee"], "dev1")
        ok2 = ticketing.set_status(tid, "closed")
        self.assertTrue(ok2)
        t2, _ = ticketing.view_ticket(tid)
        self.assertEqual(t2["status"], "closed")

    def test_comment_addition(self):
        tid = ticketing.create_ticket("Y", "", "low", None)
        cid = ticketing.add_comment(tid, "c1", "ana")
        self.assertIsInstance(cid, int)
        t, comments = ticketing.view_ticket(tid)
        self.assertEqual(len(comments), 1)
        self.assertEqual(comments[0]["body"], "c1")
        self.assertEqual(comments[0]["author"], "ana")

    def test_delete_ticket(self):
        tid = ticketing.create_ticket("Z", "", "medium", None)
        ok = ticketing.delete_ticket(tid)
        self.assertTrue(ok)
        t, _ = ticketing.view_ticket(tid)
        self.assertIsNone(t)

    def test_stats(self):
        tid1 = ticketing.create_ticket("S1", "", "low", None)
        tid2 = ticketing.create_ticket("S2", "", "low", None)
        ticketing.set_status(tid2, "resolved")
        rows = ticketing.stats()
        kinds = {r["status"] for r in rows}
        self.assertIn("open", kinds)
        self.assertIn("resolved", kinds)


if __name__ == "__main__":
    unittest.main()
