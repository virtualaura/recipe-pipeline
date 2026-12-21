"""B34: --domains must skip domains already fix_saved / fix_rejected unless --force."""
import unittest

import fix_round as fr


class AlreadyDone(unittest.TestCase):
    def test_saved_and_rejected_are_done(self):
        st = {'_fix': {
            'a.com': {'status': 'fix_saved'},
            'b.com': {'status': 'fix_rejected'},
            'c.com': {'status': 'fix_failed'},
            'd.com': {'status': 'running'},
        }}
        self.assertTrue(fr.already_done(st, 'a.com'))
        self.assertTrue(fr.already_done(st, 'b.com'))
        self.assertFalse(fr.already_done(st, 'c.com'))
        self.assertFalse(fr.already_done(st, 'd.com'))
        self.assertFalse(fr.already_done(st, 'missing.com'))
        self.assertFalse(fr.already_done({}, 'a.com'))


if __name__ == '__main__':
    unittest.main()
