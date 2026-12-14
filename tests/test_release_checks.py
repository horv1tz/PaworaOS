import hashlib
from pathlib import Path
import tempfile
import unittest

from scripts.release_checks import audit, candidate, template


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for live in ('gnome', 'kde'):
            image = self.directory / f'paworaos-{live}-test-x86_64.iso'
            image.write_bytes(live.encode())
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            Path(str(image) + '.sha256').write_text(f'{digest}  {image.name}\n')
        self.identity = candidate(self.directory, 'revision')
        self.record = template(self.identity)

    def test_requires_physical_checks_and_review(self):
        self.assertEqual(len(self.record['vm']), 10)
        self.assertIn('kde/hardware/file_recovery', list(audit(self.record, self.identity)))
        for run in self.record['vm'].values():
            run.update(passed=True, evidence='test log')
        for pc in self.record['hardware'].values():
            pc.update(model='fixture', tester='test', date='2020-01-01', firmware='uefi', evidence='test log')
            pc['checks'] = dict.fromkeys(pc['checks'], True)
        self.record['blockers_reviewed'] = True
        self.assertEqual(list(audit(self.record, self.identity)), [])
        self.record['open_blockers'].append('boot failure')
        self.assertIn('blocker review', list(audit(self.record, self.identity)))

    def test_changed_candidate(self):
        with self.assertRaises(ValueError):
            list(audit(self.record, dict(self.identity, commit='other')))
        next(self.directory.glob('*.iso')).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            candidate(self.directory, 'revision')

    def test_bad_hardware_dates_and_unreviewed_tests(self):
        for value in ('2026-02-30', '9999-12-31', 'yesterday', None):
            self.record['hardware']['gnome']['date'] = value
            self.assertIn('gnome/hardware/date', list(audit(self.record, self.identity)))
        self.record['vm']['extra'] = dict(passed=False, evidence='')
        self.assertIn('vm/unexpected or missing entries', list(audit(self.record, self.identity)))

    def test_checksum_file_must_be_a_single_regular_record(self):
        path = next(self.directory.glob('*.sha256'))
        original = path.read_bytes()
        path.write_bytes(original + b'\n')
        with self.assertRaises(ValueError):
            candidate(self.directory, 'revision')
        moved = path.with_suffix('.original')
        path.rename(moved)
        moved.write_bytes(original)
        path.symlink_to(moved)
        with self.assertRaises(ValueError):
            candidate(self.directory, 'revision')
