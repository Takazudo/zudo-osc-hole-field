import unittest
from refresh_pins import reason_error

SRC='design/partition/partition.json'


class Reason(unittest.TestCase):
    def test_placeholders_and_empty_are_refused(self):
        for r in (None,'','TBD','refreshed','unchanged.','hash refresh'):
            self.assertIsNotNone(reason_error({'source':SRC,'reason':r}),r)

    def test_reason_must_name_the_source_or_a_commit(self):
        self.assertIsNotNone(reason_error({'source':SRC,'reason':'the content that this record reads did not change at all'}))
        self.assertIsNone(reason_error({'source':SRC,'reason':'partition.json changed only in the layers of JR, JL and K'}))
        self.assertIsNone(reason_error({'source':SRC,'reason':'stage 1 (5158b789) added rows above the cited lines'}))


if __name__=='__main__':unittest.main()
