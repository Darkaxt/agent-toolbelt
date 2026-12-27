from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from agent_toolbelt_transactional_cleanup import filesystem as fs
from agent_toolbelt_transactional_cleanup.engine import Engine, CleanupError
from agent_toolbelt_transactional_cleanup import cli


class CleanupTests(unittest.TestCase):
    def setUp(self):
        scratch = os.environ.get('TRANSACTIONAL_CLEANUP_TEST_ROOT')
        self.temp = tempfile.TemporaryDirectory(dir=scratch or ('D:/Temp' if Path('D:/Temp').is_dir() else None))
        self.root = Path(self.temp.name)
        self.work = self.root / 'work'
        self.work.mkdir()
        self.engine = Engine(self.root / 'state')
        self.transaction = self.engine.begin(self.work, [])['transaction_id']

    def tearDown(self):
        self.temp.cleanup()

    def output(self, path=None):
        path = path or self.work / 'build'
        self.engine.register(self.transaction, path, 'compiler-output', 'test compiler output')
        path.mkdir()
        (path / 'a.bin').write_bytes(b'alpha')
        (path / 'b.bin').write_bytes(b'beta')
        return path

    def disposable_repository(self, name='validation-clone'):
        repository = self.root / name
        repository.mkdir()
        subprocess.run(['git', 'init', str(repository)], check=True, capture_output=True)
        (repository / 'Packs').mkdir()
        (repository / 'Packs' / 'artifact.yml').write_text('name: fixture\n', encoding='utf-8')
        subprocess.run(['git', '-C', str(repository), 'add', '.'], check=True, capture_output=True)
        subprocess.run(['git', '-C', str(repository), '-c', 'user.name=Cleanup Tests',
                        '-c', 'user.email=cleanup@example.invalid', 'commit', '-m', 'fixture'],
                       check=True, capture_output=True)
        return repository

    def test_overlapping_roots_and_ancestor_registration_have_one_signed_row_per_path(self):
        output = self.root / 'out'
        first, second = output / 'first', output / 'second'
        first.mkdir(parents=True); second.mkdir()
        (first / 'a.bin').write_bytes(b'one')
        (second / 'b.bin').write_bytes(b'two')
        transaction = self.engine.begin(self.work, [first, second])['transaction_id']
        registered = self.engine.register(transaction, output, 'compiler-output', 'owned fixture outputs', regenerated=True)
        self.assertIn(str(output), registered['discovery_coverage']['known_or_explicit_roots'])
        self.assertIn(str(output), self.engine.transaction_roots(transaction))
        review = self.engine.review(transaction)
        inspected = self.engine.inspect(transaction, limit=1000)
        paths = [member['path'] for member in inspected['page_items']]
        self.assertEqual(len(paths), len(set(path.casefold() for path in paths)))
        self.assertEqual(set(paths), {str(p) for p in (output, first, second, first/'a.bin', second/'b.bin')})
        self.assertEqual(review['candidate_count'], 5)
        self.assertEqual(review['candidate_bytes'], 6)
        self.assertTrue((first / 'a.bin').is_file())

    def test_directory_enumeration_failure_has_one_excluded_observation(self):
        output = self.output()
        original = os.scandir
        def enumerate_directory(path):
            if Path(path) == output:
                raise PermissionError('fixture directory enumeration denied')
            return original(path)
        with patch.object(os, 'scandir', enumerate_directory):
            review = self.engine.review(self.transaction)
        inspected = self.engine.inspect(self.transaction, limit=1000)
        matches = [member for member in inspected['page_items'] if member['path'] == str(output)]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['decision'], 'excluded')
        self.assertEqual(matches[0]['reason'], 'PermissionError')
        self.assertGreaterEqual(review['excluded_count'], 1)
        self.assertTrue((output / 'a.bin').is_file())

    def ticket(self):
        review = self.engine.review(self.transaction)
        return self.engine.ticket(self.transaction, review['manifest_sha256'])['ticket_id']

    def test_begin_and_review_are_non_destructive(self):
        out = self.output()
        result = self.engine.review(self.transaction)
        self.assertEqual(result['candidate_bytes'], 9)
        self.assertTrue((out / 'a.bin').exists())
        self.assertFalse(result['discovery_coverage']['complete_host_coverage'])
        self.assertEqual(result['discovery_coverage']['usn'], 'unavailable_v2')
        self.assertTrue(Path(result['manifest_path']).is_file())
        self.assertEqual(result['manifest_ref'], f'sqlite:manifest/{self.transaction}')

    @unittest.skipUnless(os.name == 'nt', 'Windows exact-file application')
    def test_disjoint_writer_between_apply_batches_cannot_stale_the_read_snapshot(self):
        out = self.output()
        for number in range(6):
            (out / f'{number}.bin').write_bytes(b'x')
        ticket = self.ticket()
        other = self.root / 'independent'; other.mkdir()
        other_transaction = self.engine.begin(self.work, [other])['transaction_id']
        delete_exact = fs.delete_exact
        calls = 0
        def delete_with_independent_commit(item, dry_run=False, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 3:
                writer = self.engine.connect()
                try:
                    writer.execute('UPDATE transactions SET progress_processed=1 WHERE transaction_id=?',
                                   (other_transaction,))
                    writer.commit()
                finally:
                    writer.close()
            return delete_exact(item, dry_run=dry_run, **kwargs)
        with patch('agent_toolbelt_transactional_cleanup.engine.BATCH_SIZE', 2), \
             patch.object(fs, 'delete_exact', side_effect=delete_with_independent_commit):
            try:
                result = self.engine.apply(ticket)
            except sqlite3.OperationalError as error:
                self.fail(f'Apply retained stale read snapshot: {error.sqlite_errorname} ({error.sqlite_errorcode})')
        self.assertEqual(result['ticket_state'], 'applied')
        self.assertEqual(result['deleted_bytes'], 15)
        self.assertFalse(out.exists())
        self.assertEqual(self.engine.txn(other_transaction)['state'], 'open')

    def test_apply_pages_preserve_exact_child_before_parent_order(self):
        out = self.output()
        nested = out / 'nested' / 'deeper'
        nested.mkdir(parents=True)
        (nested / 'long-name.bin').write_bytes(b'x')
        self.ticket()
        connection = self.engine.connect()
        try:
            expected = [row[0] for row in connection.execute('''SELECT ordinal FROM manifest
                WHERE transaction_id=? AND decision='candidate'
                ORDER BY directory ASC,LENGTH(path) DESC,path''', (self.transaction,))]
            with patch('agent_toolbelt_transactional_cleanup.engine.BATCH_SIZE', 2):
                actual = [row['ordinal'] for row in self.engine._apply_rows(connection, self.transaction)]
            self.assertEqual(actual, expected)
            plan = connection.execute('''EXPLAIN QUERY PLAN SELECT ordinal FROM manifest
                WHERE transaction_id=? AND decision='candidate'
                ORDER BY directory,-LENGTH(path),path LIMIT 2''', (self.transaction,)).fetchall()
            self.assertTrue(any('manifest_apply_order' in row['detail'] for row in plan))
            self.assertFalse(any('TEMP B-TREE' in row['detail'] for row in plan))
        finally:
            connection.close()

    def test_new_page_revalidates_signed_members_before_deleting(self):
        out = self.output()
        for number in range(4):
            (out / f'{number}.bin').write_bytes(b'x')
        ticket = self.ticket()
        connection = self.engine.connect()
        try:
            victim = connection.execute('''SELECT ordinal,path FROM manifest
                WHERE transaction_id=? AND decision='candidate'
                ORDER BY directory,-LENGTH(path),path LIMIT 1 OFFSET 2''', (self.transaction,)).fetchone()
        finally:
            connection.close()
        flush = self.engine._flush_results
        changed = False
        def flush_and_tamper(*args):
            nonlocal changed
            flush(*args)
            if not changed:
                writer = self.engine.connect()
                try:
                    writer.execute('UPDATE manifest SET item_json=? WHERE transaction_id=? AND ordinal=?',
                                   ('{}', self.transaction, victim['ordinal']))
                    writer.commit()
                finally:
                    writer.close()
                changed = True
        with patch('agent_toolbelt_transactional_cleanup.engine.BATCH_SIZE', 2), \
             patch.object(self.engine, '_flush_results', side_effect=flush_and_tamper):
            with self.assertRaises(CleanupError) as raised:
                self.engine.apply(ticket)
        self.assertEqual(raised.exception.kind, 'review_mismatch')
        self.assertTrue(Path(victim['path']).exists())

    def test_membership_removal_during_dry_run_cannot_report_success(self):
        self.output()
        ticket = self.ticket()
        delete_exact = fs.delete_exact
        changed = False
        def check_and_remove_member(item, dry_run=False, **kwargs):
            nonlocal changed
            if not changed:
                writer = self.engine.connect()
                try:
                    writer.execute('''DELETE FROM manifest WHERE transaction_id=? AND ordinal=
                        (SELECT MAX(ordinal) FROM manifest WHERE transaction_id=?)''',
                                   (self.transaction, self.transaction))
                    writer.commit()
                finally:
                    writer.close()
                changed = True
            return delete_exact(item, dry_run=dry_run, **kwargs)
        with patch.object(fs, 'delete_exact', side_effect=check_and_remove_member):
            with self.assertRaises(CleanupError) as raised:
                self.engine.apply(ticket, dry_run=True)
        self.assertEqual(raised.exception.kind, 'review_mismatch')

    def test_cli_sqlite_errors_are_structured_without_automatic_revocation(self):
        for name, number, kind in (('SQLITE_BUSY_SNAPSHOT', 517, 'state_database_busy'),
                                   ('SQLITE_LOCKED', 6, 'state_database_busy'),
                                   ('SQLITE_CORRUPT', 11, 'state_database_error')):
            with self.subTest(name=name):
                error = sqlite3.OperationalError('private internal SQL must not be exposed')
                error.sqlite_errorcode, error.sqlite_errorname = number, name
                output = io.StringIO()
                with patch.object(cli, 'Engine', side_effect=error), redirect_stdout(output):
                    result = cli.main(['status'])
                data = json.loads(output.getvalue())
                self.assertEqual(result, 1)
                self.assertEqual(data['failure_kind'], kind)
                self.assertEqual(data['sqlite_error_name'], name)
                self.assertEqual(data['sqlite_error_code'], number)
                self.assertFalse(data['automatic_revocation'])
                self.assertEqual(data['retry_after_diagnosis'], kind == 'state_database_busy')
                self.assertNotIn('private internal', output.getvalue())

    def test_review_matching_does_not_compare_every_registration_for_each_file(self):
        for index in range(133):
            self.engine.register(self.transaction, self.work / f'build-{index}', 'compiler-output', f'output {index}')
        entries = [{'path': str(self.work / f'build-{i % 133}' / 'obj' / f'{i}.bin'),
                    'excluded': 'synthetic_inventory'} for i in range(500)]
        with patch.object(self.engine, 'scan', return_value=iter(entries)), patch.object(fs, 'within', wraps=fs.within) as within:
            review = self.engine.review(self.transaction)
        self.assertLess(within.call_count, 5000, 'Matching must not rescan all 133 registrations for every entry')
        manifest = self.engine.inspect(self.transaction, limit=500)
        self.assertEqual([item['evidence'] for item in manifest['page_items']],
                         [f'output {i % 133}' for i in range(500)])

    def test_review_matching_preserves_deepest_first_tie_and_component_boundaries(self):
        out = self.output()
        nested = out / 'nested'
        nested.mkdir()
        (nested / 'one.bin').write_bytes(b'x')
        unrelated = self.work / 'building'
        unrelated.mkdir()
        (unrelated / 'source.py').write_text('keep')
        self.engine.register(self.transaction, nested, 'test-output', 'deep first')
        self.engine.register(self.transaction, str(nested).upper(), 'temporary', 'duplicate must not win')
        review = self.engine.review(self.transaction)
        items = {i['path']: i for i in self.engine.inspect(self.transaction, limit=100)['page_items']}
        self.assertEqual(items[str(nested / 'one.bin')]['evidence'], 'deep first')
        self.assertEqual(items[str(out / 'a.bin')]['evidence'], 'test compiler output')
        self.assertEqual(items[str(unrelated / 'source.py')]['decision'], 'excluded')

    def test_explicit_roots_do_not_scan_workspace(self):
        target = self.root / 'target'
        target.mkdir()
        with patch.object(self.engine, 'scan', wraps=self.engine.scan) as scan:
            result = self.engine.begin(self.work, [target])
            self.assertEqual(scan.call_args_list[0].args[0], [str(target)])
        self.assertFalse(result['discovery_coverage']['workspace'])
        self.assertEqual(result['discovery_coverage']['known_or_explicit_roots'], [str(target)])
        self.assertEqual(result['workspace'], str(self.work))
        with self.assertRaises(CleanupError):
            self.engine.register(result['transaction_id'], self.work, 'temporary', 'workspace remains protected', True)

    def test_default_begin_scans_only_workspace(self):
        with patch.object(self.engine, 'scan', wraps=self.engine.scan) as scan:
            result = self.engine.begin(self.work)
            self.assertEqual(scan.call_args_list[0].args[0], [str(self.work)])
        self.assertEqual(result['discovery_coverage']['known_or_explicit_roots'], [str(self.work)])

    def test_known_temp_roots_require_explicit_opt_in(self):
        known = self.root / 'known-temp'
        known.mkdir()
        with patch.object(self.engine, '_known_temp_roots', return_value=[str(known)]):
            result = self.engine.begin(self.work, include_known_temp_roots=True)
        self.assertEqual(result['discovery_coverage']['known_or_explicit_roots'],
                         [str(self.work), str(known)])

    def test_targeted_existing_output_workflow(self):
        target = self.root / 'old-build'
        target.mkdir()
        (target / 'out.bin').write_bytes(b'generated')
        transaction = self.engine.begin(self.work, [target])['transaction_id']
        self.engine.register(transaction, target, 'compiler-output', 'verified disposable fixture', True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['deleted_bytes'], 9)
        self.assertFalse(target.exists())
        self.assertTrue(self.work.exists())

    def test_explicit_broad_temp_root_still_protected(self):
        with patch.object(self.engine, 'scan', return_value={}):
            transaction = self.engine.begin(self.work, ['D:/Temp'])['transaction_id']
        with self.assertRaises(CleanupError):
            self.engine.register(transaction, 'D:/Temp', 'temporary', 'cannot approve a whole Temp root', True)

    def test_installed_helper_metadata_is_protected_with_custom_state(self):
        local = self.root / 'local'
        with patch.dict(os.environ, LOCALAPPDATA=str(local)):
            for relative in ('active.json', 'releases/abc/release.json', 'state/key'):
                target = local / 'Tools/transactional-cleanup' / relative
                with self.assertRaises(CleanupError):
                    self.engine.register(self.transaction, target, 'temporary', 'must not authorize helper files', True)

    def test_external_root_registered_before_creation(self):
        out = self.output(self.root / 'external')
        ticket = self.ticket()
        result = self.engine.apply(ticket)
        self.assertFalse(out.exists())
        self.assertEqual(result['deleted_bytes'], 9)

    def test_preexisting_modified_files_are_protected(self):
        (self.work / 'existing.bin').write_bytes(b'original')
        transaction = self.engine.begin(self.work, [])['transaction_id']
        self.engine.register(transaction, self.work / 'existing.bin', 'temporary', 'registered without replacement authority')
        (self.work / 'existing.bin').write_bytes(b'changed')
        review = self.engine.review(transaction)
        self.assertEqual(review['candidate_count'], 0)
        self.assertIn('preexisting_protected', str(review))

    def test_explicit_existing_generated_registration(self):
        out = self.root / 'old-build'
        out.mkdir()
        (out / 'old.bin').write_bytes(b'old')
        self.engine.register(self.transaction, out, 'explicit-generated-output',
                             'verified previous build output with independently installed runtime', regenerated=True)
        result = self.engine.apply(self.ticket())
        self.assertEqual(result['deleted_bytes'], 3)
        self.assertFalse(out.exists())

    def test_new_unattributed_untracked_source_is_protected(self):
        (self.work / 'feature.py').write_text('source')
        result = self.engine.review(self.transaction)
        self.assertEqual(result['candidate_count'], 0)

    def test_same_identity_modified_file_remains_eligible(self):
        out = self.output()
        ticket = self.ticket()
        before = fs.identity(out / 'a.bin')['identity']
        (out / 'a.bin').write_bytes(b'longer generated content')
        self.assertEqual(before, fs.identity(out / 'a.bin')['identity'])
        result = self.engine.apply(ticket)
        self.assertFalse(out.exists())
        self.assertEqual(result['deleted_bytes'], 28)

    def test_new_files_survive_and_nonempty_directory_can_be_retried(self):
        out = self.output()
        ticket = self.ticket()
        (out / 'new.bin').write_bytes(b'new')
        result = self.engine.apply(ticket)
        self.assertTrue((out / 'new.bin').exists())
        self.assertFalse((out / 'a.bin').exists())
        self.assertEqual(result['ticket_state'], 'partially_applied')
        self.assertEqual(result['result_counts']['not_empty'], 1)
        second = self.engine.apply(ticket)
        self.assertEqual(second['deleted_bytes'], 9)
        self.assertTrue((out / 'new.bin').exists())
        (out / 'new.bin').unlink()
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')

    def _partial(self):
        out = self.output()
        ticket = self.ticket()
        (out / 'new.bin').write_bytes(b'new')
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'partially_applied')
        return out, ticket

    def test_partial_apply_drops_resolved_rows_and_retry_still_verifies(self):
        out, ticket = self._partial()
        with closing(self.engine.connect()) as connection:
            rows = connection.execute('SELECT result,decision FROM manifest WHERE transaction_id=?',
                                      (self.transaction,)).fetchall()
            checkpoint = connection.execute('SELECT compaction_json FROM tickets WHERE ticket_id=?',
                                            (ticket,)).fetchone()[0]
        self.assertTrue(rows)
        self.assertFalse([row for row in rows if row['result'] == 'deleted' or row['decision'] == 'excluded'])
        self.assertTrue(checkpoint)
        self.assertEqual(self.engine.apply(ticket, dry_run=True)['ticket_state'], 'partially_applied')
        again = self.engine.apply(ticket)
        self.assertEqual(again['ticket_state'], 'partially_applied')
        self.assertEqual(again['result_counts']['deleted'], 2)
        (out / 'new.bin').unlink()
        final = self.engine.apply(ticket)
        self.assertEqual(final['ticket_state'], 'applied')
        self.assertEqual(final['result_counts'].get('deleted'), 3)
        self.assertFalse(out.exists())

    def test_tampered_compacted_manifest_is_rejected(self):
        out, ticket = self._partial()
        with closing(self.engine.connect()) as connection:
            connection.execute("UPDATE manifest SET result='deleted' WHERE transaction_id=?", (self.transaction,))
            connection.execute("DELETE FROM manifest WHERE transaction_id=?", (self.transaction,))
            connection.commit()
        with self.assertRaises(CleanupError):
            self.engine.apply(ticket)
        self.assertTrue((out / 'new.bin').exists())

    def test_forged_compaction_checkpoint_is_rejected(self):
        out, ticket = self._partial()
        with closing(self.engine.connect()) as connection:
            raw = json.loads(connection.execute('SELECT compaction_json FROM tickets WHERE ticket_id=?',
                                                (ticket,)).fetchone()[0])
            raw['resolved_candidates'] += 1
            connection.execute('UPDATE tickets SET compaction_json=? WHERE ticket_id=?', (json.dumps(raw), ticket))
            connection.commit()
        with self.assertRaises(CleanupError):
            self.engine.apply(ticket)

    def test_retention_compacts_pre_checkpoint_partial_tickets(self):
        from agent_toolbelt_transactional_cleanup import retention
        out = self.output()
        ticket = self.ticket()
        (out / 'new.bin').write_bytes(b'new')
        with patch.object(Engine, 'compact_resolved', return_value=0):  # emulate pre-0.13.5 state
            self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'partially_applied')
        result = retention.compact_partials(self.engine)
        self.assertGreater(result['removed_rows'], 0)
        self.assertEqual(result['skipped'], [])
        self.assertEqual(retention.compact_partials(self.engine)['removed_rows'], 0)
        (out / 'new.bin').unlink()
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')

    def test_replacement_survives(self):
        out = self.output()
        ticket = self.ticket()
        (out / 'a.bin').rename(self.root / 'original.bin')
        (out / 'a.bin').write_bytes(b'alpha')
        result = self.engine.apply(ticket)
        self.assertEqual(result['result_counts']['replaced_after_scan'], 1)
        self.assertTrue((out / 'a.bin').exists())
        self.assertTrue((self.root / 'original.bin').exists())

    def test_dry_run_does_not_consume_ticket(self):
        out = self.output()
        ticket = self.ticket()
        result = self.engine.apply(ticket, True)
        self.assertTrue((out / 'a.bin').exists())
        self.assertEqual(result['ticket_state'], 'issued')
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')

    def test_missing_file_and_replay(self):
        out = self.output()
        ticket = self.ticket()
        (out / 'a.bin').unlink()
        result = self.engine.apply(ticket)
        self.assertEqual(result['result_counts']['already_missing'], 1)
        with self.assertRaises(CleanupError):
            self.engine.apply(ticket)
        state = self.engine.status(self.transaction)
        self.assertFalse(state['detailed_state_retained'])
        with self.assertRaises(CleanupError):
            self.engine.inspect(self.transaction)
        self.assertNotIn(str(out).encode(), self.engine.db_path.read_bytes())

    def test_tampered_manifest_and_forged_ticket_fail(self):
        self.output()
        ticket = self.ticket()
        connection = self.engine.connect()
        try:
            connection.execute("UPDATE manifest SET item_json='{}' WHERE transaction_id=? AND ordinal=0",
                               (self.transaction,))
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(CleanupError):
            self.engine.apply(ticket)
        with self.assertRaises(CleanupError):
            self.engine.apply('f' * 64)

    def test_ticket_requires_reviewed_hash_and_registration_freezes(self):
        with self.assertRaises(CleanupError):
            self.engine.ticket(self.transaction, 'unknown')
        self.output()
        self.engine.review(self.transaction)
        with self.assertRaises(CleanupError):
            self.engine.ticket(self.transaction, 'unknown')
        with self.assertRaises(CleanupError):
            self.engine.register(self.transaction, self.work / 'later', 'temporary', 'later')

    def test_dangerous_paths_and_state_protected(self):
        for path in (Path(self.work.anchor), Path.home(), self.engine.root, self.work / '.git', self.work):
            with self.subTest(path=path), self.assertRaises(CleanupError):
                self.engine.register(self.transaction, path, 'temporary', 'not sufficient', regenerated=True)

    @unittest.skipUnless(os.name == 'nt', 'Windows exact-file application')
    def test_preexisting_tracked_template_does_not_block_generated_output_cleanup(self):
        subprocess.run(['git', 'init', str(self.work)], check=True, capture_output=True)
        output = self.work / 'build'
        output.mkdir()
        template = output / 'reference-wrapper.properties'
        template.write_text('distributionUrl=retained-template\n', encoding='utf-8')
        subprocess.run(['git', '-C', str(self.work), 'add', '.'], check=True, capture_output=True)
        subprocess.run(['git', '-C', str(self.work), '-c', 'user.name=Cleanup Tests',
                        '-c', 'user.email=cleanup@example.invalid', 'commit', '-m', 'fixture'],
                       check=True, capture_output=True)
        template.write_text('distributionUrl=local-edit-must-survive\n', encoding='utf-8')
        artifact = output / 'generated.bin'
        artifact.write_bytes(b'disposable-build-output')
        transaction = self.engine.begin(self.work, [output])['transaction_id']
        self.engine.register(transaction, output, 'explicit-generated-output',
                             'verified pre-existing build output mixed with tracked template',
                             regenerated=True)
        review = self.engine.review(transaction)
        members = self.engine.inspect(transaction, limit=100)['page_items']
        excluded = next(item for item in members if item['path'] == str(template))
        self.assertEqual(excluded['reason'], 'git_tracked')
        self.assertEqual(excluded['decision'], 'excluded')
        self.assertEqual(review['candidate_bytes'], len(b'disposable-build-output'))
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        result = self.engine.apply(ticket)
        self.assertEqual(result['deleted_bytes'], len(b'disposable-build-output'))
        self.assertFalse(artifact.exists())
        self.assertEqual(template.read_text(encoding='utf-8'),
                         'distributionUrl=local-edit-must-survive\n')
        self.assertTrue((self.work / '.git').is_dir())
        self.assertIn('reference-wrapper.properties', subprocess.run(
            ['git', '-C', str(self.work), 'diff', '--name-only'],
            check=True, capture_output=True, text=True).stdout)

    def test_git_tracked_and_newly_staged_files_survive(self):
        subprocess.run(['git', 'init', str(self.work)], check=True, capture_output=True)
        out = self.output()
        (out / 'tracked.py').write_text('tracked code')
        subprocess.run(['git', '-C', str(self.work), 'add', 'build/tracked.py'], check=True)
        ticket = self.ticket()
        subprocess.run(['git', '-C', str(self.work), 'add', 'build/a.bin'], check=True)
        self.engine.apply(ticket)
        self.assertTrue((out / 'a.bin').exists())
        self.assertTrue((out / 'tracked.py').exists())
        self.assertFalse((out / 'b.bin').exists())

    def test_disposable_repository_requires_explicit_authority(self):
        repository = self.disposable_repository()
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        with self.assertRaises(CleanupError):
            self.engine.register(transaction, repository, 'disposable-repository',
                                 'temporary Demisto validation clone', regenerated=True)

    def test_disposable_repository_removes_tracked_files_and_git_metadata(self):
        repository = self.disposable_repository()
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        self.engine.register(transaction, repository, 'disposable-repository',
                             'temporary Demisto validation clone', regenerated=True,
                             allow_disposable_repository=True)
        review = self.engine.review(transaction)
        manifest = self.engine.inspect(transaction, limit=1000)['page_items']
        self.assertGreater(review['candidate_count'], 3)
        self.assertTrue(any('.git' in Path(item['path']).parts for item in manifest
                            if item['decision'] == 'candidate'))
        self.assertTrue(any(item['git_status'] == 'disposable_repository_authorized'
                            for item in manifest if item['decision'] == 'candidate'))
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        result = self.engine.apply(ticket)
        self.assertEqual(result['ticket_state'], 'applied', result)
        self.assertFalse(repository.exists())

    def bare_repository(self, name='snapshot'):
        """A bare repository with one commit fetched from a fixture clone."""
        source = self.disposable_repository(name + '-source')
        bare = self.root / name
        subprocess.run(['git', 'init', '--bare', str(bare)], check=True, capture_output=True)
        subprocess.run(['git', '-C', str(bare), 'fetch', str(source), 'HEAD:refs/heads/kept'],
                       check=True, capture_output=True)
        return bare

    def register_disposable(self, path):
        transaction = self.engine.begin(self.work, [path])['transaction_id']
        self.engine.register(transaction, path, 'disposable-repository', 'spent snapshot', regenerated=True,
                             allow_disposable_repository=True)
        return transaction

    def test_disposable_repository_removes_a_bare_repository(self):
        bare = self.bare_repository()
        transaction = self.register_disposable(bare)
        review = self.engine.review(transaction)
        self.assertEqual(review['excluded_count'], 0, review)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')
        self.assertFalse(bare.exists())

    def test_folder_that_is_no_repository_is_refused_with_its_own_reason(self):
        for label, names in [('plain', ()), ('no-refs', ('objects',))]:
            folder = self.root / label
            folder.mkdir()
            (folder / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
            for name in names:
                (folder / name).mkdir()
            with self.assertRaises(CleanupError) as raised:
                self.register_disposable(folder)
            self.assertIn('not_a_repository_root', str(raised.exception))

    def test_bare_repository_serving_an_outside_worktree_survives_every_route(self):
        task = self.root / 'task'
        task.mkdir()
        bare = self.bare_repository('task/snapshot')
        linked = self.root / 'linked'
        subprocess.run(['git', '-C', str(bare), 'worktree', 'add', str(linked), 'kept'],
                       check=True, capture_output=True)
        with self.assertRaises(CleanupError) as raised:
            self.register_disposable(bare)
        self.assertEqual(raised.exception.kind, 'disposable_repository_has_external_worktree')
        for target in (bare, task):
            with self.subTest(target=target.name):
                transaction = self.engine.begin(self.work, [target])['transaction_id']
                self.engine.register(transaction, target, 'temporary', 'spent folder', regenerated=True)
                review = self.engine.review(transaction)
                ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
                self.engine.apply(ticket)
                subprocess.run(['git', '-C', str(linked), 'fsck'], check=True, capture_output=True)
                self.assertTrue((bare / 'HEAD').is_file())
        subprocess.run(['git', '-C', str(bare), 'worktree', 'remove', str(linked)],
                       check=True, capture_output=True)
        self.register_disposable(bare)

    def test_bare_repository_and_its_worktree_in_one_folder_go_together(self):
        task = self.root / 'task'
        task.mkdir()
        bare = self.bare_repository('task/snapshot')
        subprocess.run(['git', '-C', str(bare), 'worktree', 'add', str(task / 'linked'), 'kept'],
                       check=True, capture_output=True)
        transaction = self.engine.begin(self.work, [task])['transaction_id']
        self.engine.register(transaction, task, 'temporary', 'spent folder', regenerated=True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied', review)
        self.assertFalse(task.exists())

    def interrupted_clone(self, name='plugins'):
        """A clone killed after fetching its pack: .git holds only objects/pack."""
        clone = self.root / name
        pack = clone / '.git' / 'objects' / 'pack'
        pack.mkdir(parents=True)
        (pack / 'pack-1.pack').write_bytes(b'PACK' + b'\0' * 64)
        (pack / 'pack-1.idx').write_bytes(b'\377tOc' + b'\0' * 32)
        return clone

    def test_disposable_repository_removes_refless_interrupted_clone(self):
        clone = self.interrupted_clone()
        transaction = self.engine.begin(self.work, [clone])['transaction_id']
        self.engine.register(transaction, clone, 'disposable-repository',
                             'interrupted marketplace clone', regenerated=True,
                             allow_disposable_repository=True)
        review = self.engine.review(transaction)
        self.assertEqual(review['excluded_count'], 0, review)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        result = self.engine.apply(ticket)
        self.assertEqual(result['ticket_state'], 'applied', result)
        self.assertFalse(clone.exists())

    def test_interrupted_clone_with_any_reference_stays_protected(self):
        for label, path in [('head', 'HEAD'), ('packed', 'packed-refs'), ('ref', 'refs/heads/main'),
                            ('index', 'index')]:
            with self.subTest(label=label):
                clone = self.interrupted_clone('plugins-' + label)
                (clone / '.git' / path).parent.mkdir(parents=True, exist_ok=True)
                (clone / '.git' / path).write_text('0' * 40 + '\n', encoding='utf-8')
                transaction = self.engine.begin(self.work, [clone])['transaction_id']
                with self.assertRaises(CleanupError):
                    self.engine.register(transaction, clone, 'disposable-repository',
                                         'interrupted marketplace clone', regenerated=True,
                                         allow_disposable_repository=True)
        clone = self.interrupted_clone('plugins-added-ref')
        transaction = self.engine.begin(self.work, [clone])['transaction_id']
        self.engine.register(transaction, clone, 'disposable-repository',
                             'interrupted marketplace clone', regenerated=True,
                             allow_disposable_repository=True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        (clone / '.git' / 'refs' / 'heads').mkdir(parents=True)
        (clone / '.git' / 'refs' / 'heads' / 'main').write_text('0' * 40 + '\n', encoding='utf-8')
        with self.assertRaises(CleanupError):
            self.engine.apply(ticket)
        self.assertTrue((clone / '.git' / 'objects' / 'pack' / 'pack-1.pack').exists())

    def test_disposable_repository_keeps_concurrent_new_file(self):
        repository = self.disposable_repository()
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        self.engine.register(transaction, repository, 'disposable-repository',
                             'temporary Demisto validation clone', regenerated=True,
                             allow_disposable_repository=True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        concurrent = repository / 'arrived-after-review.txt'
        concurrent.write_text('keep', encoding='utf-8')
        result = self.engine.apply(ticket)
        self.assertEqual(result['ticket_state'], 'partially_applied', result)
        self.assertTrue(concurrent.exists())
        self.assertFalse((repository / 'Packs' / 'artifact.yml').exists())

    def test_disposable_repository_requires_exact_temp_scan_root_and_gates(self):
        repository = self.disposable_repository()
        cases = [
            ('wrong-kind', True, 'explicit-generated-output'),
            ('missing-regenerated', False, 'disposable-repository'),
        ]
        for label, regenerated, kind in cases:
            with self.subTest(label=label):
                transaction = self.engine.begin(self.work, [repository])['transaction_id']
                with self.assertRaises(CleanupError):
                    self.engine.register(transaction, repository, kind, 'temporary validation clone',
                                         regenerated=regenerated, allow_disposable_repository=True)
        broad_transaction = self.engine.begin(self.work, [self.root])['transaction_id']
        with self.assertRaises(CleanupError):
            self.engine.register(broad_transaction, repository, 'disposable-repository',
                                 'temporary validation clone', regenerated=True,
                                 allow_disposable_repository=True)

        outside_transaction = self.engine.begin(self.work, [repository])['transaction_id']
        with patch.object(self.engine, '_temp_roots', return_value=[self.root / 'other-temp']):
            with self.assertRaises(CleanupError) as error:
                self.engine.register(outside_transaction, repository, 'disposable-repository',
                                     'repository outside the configured temp boundary', regenerated=True,
                                     allow_disposable_repository=True)
        self.assertEqual(error.exception.kind, 'disposable_repository_location')

    def test_disposable_repository_root_replacement_fails_closed(self):
        repository = self.disposable_repository()
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        self.engine.register(transaction, repository, 'disposable-repository',
                             'temporary Demisto validation clone', regenerated=True,
                             allow_disposable_repository=True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        original = repository.with_name(repository.name + '-original')
        repository.rename(original)
        repository.mkdir()
        subprocess.run(['git', 'init', str(repository)], check=True, capture_output=True)
        with self.assertRaises(CleanupError) as error:
            self.engine.apply(ticket)
        self.assertEqual(error.exception.kind, 'disposable_repository_replaced')
        self.assertTrue(repository.exists())
        self.assertTrue((original / 'Packs' / 'artifact.yml').exists())

    def test_repository_with_external_linked_worktree_is_refused(self):
        repository = self.disposable_repository('main-checkout')
        linked = self.root / 'linked-elsewhere'
        subprocess.run(['git', '-C', str(repository), 'worktree', 'add', '-q', '-b', 'side', str(linked)],
                       check=True, capture_output=True)
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        with self.assertRaises(CleanupError) as error:
            self.engine.register(transaction, repository, 'disposable-repository',
                                 'main repository whose linked worktree lives elsewhere', regenerated=True,
                                 allow_disposable_repository=True)
        self.assertEqual(error.exception.kind, 'disposable_repository_has_external_worktree')
        self.assertTrue((repository / '.git' / 'HEAD').exists())

        # Once the worktree is removed, the repository is disposable again.
        subprocess.run(['git', '-C', str(repository), 'worktree', 'remove', str(linked)],
                       check=True, capture_output=True)
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        self.engine.register(transaction, repository, 'disposable-repository',
                             'main repository after its worktree was removed', regenerated=True,
                             allow_disposable_repository=True)

    def test_external_worktree_added_after_ticket_blocks_apply(self):
        repository = self.disposable_repository('late-worktree')
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        self.engine.register(transaction, repository, 'disposable-repository',
                             'temporary validation clone', regenerated=True,
                             allow_disposable_repository=True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        subprocess.run(['git', '-C', str(repository), 'worktree', 'add', '-q', '-b', 'late',
                        str(self.root / 'late-linked')], check=True, capture_output=True)
        with self.assertRaises(CleanupError) as error:
            self.engine.apply(ticket)
        self.assertEqual(error.exception.kind, 'disposable_repository_has_external_worktree')
        self.assertTrue((repository / '.git' / 'HEAD').exists())

    def test_stale_external_worktree_registration_does_not_block(self):
        repository = self.disposable_repository('stale-worktree')
        linked = self.root / 'stale-linked'
        subprocess.run(['git', '-C', str(repository), 'worktree', 'add', '-q', '-b', 'stale', str(linked)],
                       check=True, capture_output=True)
        shutil.rmtree(linked)
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        self.engine.register(transaction, repository, 'disposable-repository',
                             'clone whose worktree folder is already gone', regenerated=True,
                             allow_disposable_repository=True)

    def test_linked_worktree_marker_is_not_disposable_repository(self):
        repository = self.root / 'linked-worktree'
        repository.mkdir()
        (repository / '.git').write_text('gitdir: D:/outside/worktrees/fixture\n', encoding='utf-8')
        transaction = self.engine.begin(self.work, [repository])['transaction_id']
        with self.assertRaises(CleanupError):
            self.engine.register(transaction, repository, 'disposable-repository',
                                 'linked worktree must remain protected', regenerated=True,
                                 allow_disposable_repository=True)

    def test_hardlinked_file_protected(self):
        out = self.output()
        os.link(out / 'a.bin', self.root / 'other-link')
        result = self.engine.apply(self.ticket())
        self.assertTrue((out / 'a.bin').exists())
        self.assertTrue((self.root / 'other-link').exists())
        self.assertFalse((out / 'b.bin').exists())

    def test_explicit_hardlink_authority_deletes_only_ticketed_name(self):
        external = self.root / 'external-link.bin'
        out = self.work / 'build'
        self.engine.register(self.transaction, out, 'compiler-output', 'hard-linked build output',
                             allow_hardlinks=True)
        out.mkdir()
        target = out / 'native.obj'
        target.write_bytes(b'native')
        os.link(target, external)
        result = self.engine.apply(self.ticket())
        self.assertEqual(result['ticket_state'], 'applied', result)
        self.assertFalse(target.exists())
        self.assertEqual(external.read_bytes(), b'native')

    @unittest.skipUnless(os.name == 'nt', 'Windows junctions')
    def test_readonly_dangling_junction_and_directory_are_removed(self):
        import _winapi
        import ctypes
        out = self.work / 'build'
        self.engine.register(self.transaction, out, 'compiler-output', 'linked build output',
                             allow_leaf_reparse=True)
        out.mkdir()
        target = self.root / 'gone'
        target.mkdir()
        link = out / 'dangling'
        _winapi.CreateJunction(str(target), str(link))
        target.rmdir()
        readonly_directory = out / 'readonly'
        readonly_directory.mkdir()
        set_attributes = ctypes.windll.kernel32.SetFileAttributesW
        for path in (link, readonly_directory):
            self.assertTrue(set_attributes(str(path), 0x1))
        self.assertTrue(os.lstat(link).st_file_attributes & 0x1)
        result = self.engine.apply(self.ticket())
        self.assertEqual(result['ticket_state'], 'applied', result)
        self.assertFalse(os.path.lexists(link))
        self.assertFalse(out.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows junctions')
    def test_explicit_leaf_reparse_authority_removes_link_not_target(self):
        import _winapi
        out = self.work / 'build'
        target = self.root / 'target'
        target.mkdir()
        (target / 'keep.bin').write_bytes(b'keep')
        self.engine.register(self.transaction, out, 'compiler-output', 'linked build output',
                             allow_leaf_reparse=True)
        out.mkdir()
        link = out / 'linked'
        _winapi.CreateJunction(str(target), str(link))
        result = self.engine.apply(self.ticket())
        self.assertEqual(result['ticket_state'], 'applied', result)
        self.assertFalse(os.path.lexists(link))
        self.assertEqual((target / 'keep.bin').read_bytes(), b'keep')

    def test_revoke_preserves_files_and_rejects_apply(self):
        out = self.output()
        ticket = self.ticket()
        self.engine.revoke(ticket)
        with self.assertRaises(CleanupError):
            self.engine.apply(ticket)
        self.assertTrue((out / 'a.bin').exists())

    def test_lock_failure_does_not_prevent_other_files_and_retry(self):
        out = self.output()
        ticket = self.ticket()
        if os.name != 'nt':
            self.skipTest('Windows file sharing test')
        with fs.handle(out / 'a.bin', ancestor=True):
            result = self.engine.apply(ticket)
            self.assertEqual(result['result_counts'].get('locked'), 1, result)
            self.assertFalse((out / 'b.bin').exists())
        result = self.engine.apply(ticket)
        self.assertEqual(result['ticket_state'], 'applied')
        self.assertEqual(result['deleted_bytes'], 9)

    def test_cli_json_contains_no_source_content(self):
        (self.work / 'private.txt').write_text('SECRET_SOURCE_MARKER')
        output = io.StringIO()
        with redirect_stdout(output):
            code = cli.main(['--state-root', str(self.root / 'cli-state'), 'begin',
                             '--workspace', str(self.work), '--scan-root', str(self.work)])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(output.getvalue())['ok'])
        self.assertNotIn('SECRET_SOURCE_MARKER', output.getvalue())

    def test_host_binding_and_unsupported_platform(self):
        self.output()
        ticket = self.ticket()
        with patch('agent_toolbelt_transactional_cleanup.engine.host', return_value='other'):
            with self.assertRaises(CleanupError):
                self.engine.apply(ticket)

    @unittest.skipUnless(os.name == 'nt', 'Windows junctions')
    def test_junction_in_generated_directory_is_not_followed(self):
        import _winapi
        out = self.output()
        target = self.root / 'keep'
        target.mkdir()
        (target / 'important.bin').write_bytes(b'keep')
        link = out / 'linked'
        _winapi.CreateJunction(str(target), str(link))
        try:
            review = self.engine.review(self.transaction)
            self.assertIn('reparse_point', str(review))
            ticket = self.engine.ticket(self.transaction, review['manifest_sha256'])['ticket_id']
            self.engine.apply(ticket)
            self.assertEqual((target / 'important.bin').read_bytes(), b'keep')
        finally:
            link.rmdir()

    @unittest.skipUnless(os.name == 'nt', 'Windows junctions')
    def test_parent_replaced_by_junction_after_review(self):
        import _winapi
        out = self.output()
        ticket = self.ticket()
        moved = self.root / 'moved'
        out.rename(moved)
        _winapi.CreateJunction(str(moved), str(out))
        try:
            result = self.engine.apply(ticket)
            self.assertEqual(result['result_counts']['protected'], 3)
            self.assertTrue((moved / 'a.bin').exists())
        finally:
            out.rmdir()

    @unittest.skipUnless(os.name == 'nt', 'Windows handle sharing')
    def test_held_ancestor_cannot_be_swapped_during_apply(self):
        out = self.output()
        ticket = self.ticket()
        delete_exact = fs.delete_exact
        attempts = []

        def swap_after_first_delete(item, dry_run=False, **kwargs):
            result = delete_exact(item, dry_run=dry_run, **kwargs)
            if not attempts and not item['directory']:
                try:
                    out.rename(self.root / 'moved')
                    attempts.append('renamed')
                except PermissionError:
                    attempts.append('refused')
            return result

        with patch.object(fs, 'delete_exact', side_effect=swap_after_first_delete):
            result = self.engine.apply(ticket)
        self.assertEqual(attempts, ['refused'])
        self.assertEqual(result['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_nested_tree_releases_held_ancestors_before_removing_them(self):
        out = self.output()
        for name in ('x/y/z', 'x/w', 'v'):
            (out / name).mkdir(parents=True)
            (out / name / 'f.bin').write_bytes(b'nested')
        result = self.engine.apply(self.ticket())
        self.assertEqual(result['ticket_state'], 'applied')
        self.assertEqual(result['result_counts'], {'deleted': 11})
        self.assertFalse(out.exists())

    def test_hardlink_added_after_review_is_protected(self):
        out = self.output()
        ticket = self.ticket()
        os.link(out / 'a.bin', self.root / 'alias')
        self.engine.apply(ticket)
        self.assertTrue((out / 'a.bin').exists())

    def test_interrupted_apply_replays_only_original_snapshot(self):
        out = self.output()
        ticket = self.ticket()
        with patch.object(self.engine, '_flush_results', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.engine.apply(ticket)
        out.mkdir(exist_ok=True)
        (out / 'concurrent.bin').write_bytes(b'keep')
        fresh = Engine(self.root / 'state')
        result = fresh.apply(ticket)
        self.assertEqual(result['deleted_bytes'], 0)
        self.assertTrue((out / 'concurrent.bin').exists())
        counts = fresh.status(self.transaction)['result_counts']
        self.assertEqual(counts['already_missing'], 2)
        self.assertEqual(counts['replaced_after_scan'], 1)

    def test_state_lock_is_process_owned_and_released(self):
        code = '''import sys
from pathlib import Path
from agent_toolbelt_transactional_cleanup.engine import Engine, CleanupError
try:
    with Engine(Path(sys.argv[1])).locked(): pass
except CleanupError as error:
    print(error.kind)
'''
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
        with self.engine.locked():
            result = subprocess.run([sys.executable, '-B', '-c', code, str(self.root / 'state')],
                                    capture_output=True, text=True, env=environment, check=True)
        self.assertIn('state_busy', result.stdout)
        with self.engine.locked():
            pass

    def test_disjoint_root_locks_can_run_concurrently_but_overlaps_are_rejected(self):
        first = self.root / 'first'
        second = self.root / 'second'
        nested = first / 'nested'
        first.mkdir()
        second.mkdir()
        code = '''import sys
from pathlib import Path
from agent_toolbelt_transactional_cleanup.engine import Engine
with Engine(Path(sys.argv[1])).locked([Path(sys.argv[2])], operation='review', transaction='child'):
    print('locked', flush=True)
    sys.stdin.readline()
'''
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
        process = subprocess.Popen([sys.executable, '-B', '-c', code, str(self.root / 'state'), str(first)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, env=environment)
        try:
            self.assertEqual(process.stdout.readline().strip(), 'locked')
            with self.engine.locked([second], operation='review', transaction='parent'):
                pass
            with self.assertRaises(CleanupError) as raised:
                with self.engine.locked([nested], operation='apply', transaction='overlap'):
                    pass
            self.assertEqual(raised.exception.kind, 'target_busy')
        finally:
            process.stdin.write('\n')
            process.stdin.flush()
            process.wait(timeout=10)
        stderr = process.stderr.read()
        process.stdin.close(); process.stdout.close(); process.stderr.close()
        self.assertEqual(process.returncode, 0, stderr)

    def test_dead_process_claim_is_reclaimed(self):
        target = self.root / 'target'
        target.mkdir()
        code = '''import sys
from pathlib import Path
from agent_toolbelt_transactional_cleanup.engine import Engine
with Engine(Path(sys.argv[1])).locked([Path(sys.argv[2])], operation='review', transaction='child'):
    print('locked', flush=True)
    sys.stdin.readline()
'''
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
        process = subprocess.Popen([sys.executable, '-B', '-c', code, str(self.root / 'state'), str(target)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, env=environment)
        self.assertEqual(process.stdout.readline().strip(), 'locked')
        process.kill()
        process.wait(timeout=10)
        process.stdin.close(); process.stdout.close(); process.stderr.close()
        with self.engine.locked([target], operation='review', transaction='replacement'):
            pass
        self.assertEqual(list((self.root / 'state' / 'claims').iterdir()), [])

    def test_reviewed_manifest_hash_is_recoverable_without_a_second_review(self):
        out = self.output()
        review = self.engine.review(self.transaction)
        self.assertEqual(self.engine.status(self.transaction)['manifest_sha256'],
                         review['manifest_sha256'])
        self.assertEqual(self.engine.inspect(self.transaction)['manifest_sha256'],
                         review['manifest_sha256'])
        recovered = self.engine.status(self.transaction)['manifest_sha256']
        self.engine.apply(self.engine.ticket(self.transaction, recovered)['ticket_id'])
        self.assertFalse(out.exists())

    def test_status_reports_no_manifest_hash_before_review(self):
        self.output()
        self.assertIsNone(self.engine.status(self.transaction)['manifest_sha256'])

    def test_status_is_lock_free_and_reports_progress(self):
        connection = self.engine.connect()
        try:
            self.engine._set_progress(connection, self.transaction, 'review', 'inventory', 256, None, 4096)
            connection.commit()
        finally:
            connection.close()
        with self.engine.locked():
            result = self.engine.status(self.transaction)
        self.assertEqual(result['progress']['operation'], 'review')
        self.assertEqual(result['progress']['processed_items'], 256)
        self.assertEqual(result['progress']['processed_bytes'], 4096)

    def test_begin_progress_is_visible_during_streaming_inventory(self):
        observed = []
        def inventory(_roots):
            for index in range(300):
                if index == 1:
                    observed.append(self.engine.status())
                yield {'path': str(self.work / f'synthetic-{index}'), 'excluded': 'synthetic'}
        with patch.object(self.engine, 'scan', side_effect=inventory):
            self.engine.begin(self.work)
        self.assertEqual(observed[0]['progress']['operation'], 'begin')
        self.assertEqual(observed[0]['progress']['phase'], 'inventory')

    def test_apply_commits_results_in_bounded_batches_not_per_item(self):
        out = self.output()
        for index in range(513):
            (out / f'{index}.bin').write_bytes(b'x')
        ticket = self.ticket()
        with patch.object(self.engine, '_flush_results', wraps=self.engine._flush_results) as flush:
            result = self.engine.apply(ticket)
        self.assertEqual(result['ticket_state'], 'applied')
        self.assertEqual(flush.call_count, 3)

    def test_cli_accepts_explicit_link_authorities_and_manifest_paging(self):
        registered = cli.parser().parse_args([
            'register', '--transaction', 'a' * 32, '--path', str(self.work / 'build'),
            '--kind', 'compiler-output', '--evidence', 'fixture',
            '--allow-hardlinks', '--allow-leaf-reparse'])
        self.assertTrue(registered.allow_hardlinks)
        self.assertTrue(registered.allow_leaf_reparse)
        disposable = cli.parser().parse_args([
            'register', '--transaction', 'a' * 32, '--path', str(self.work / 'clone'),
            '--kind', 'disposable-repository', '--evidence', 'validation clone',
            '--regenerated', '--allow-disposable-repository'])
        self.assertTrue(disposable.allow_disposable_repository)
        inspected = cli.parser().parse_args([
            'inspect', '--transaction', 'a' * 32, '--offset', '20', '--limit', '50',
            '--decision', 'candidate'])
        self.assertEqual((inspected.offset, inspected.limit, inspected.decision), (20, 50, 'candidate'))

    def test_non_ntfs_entries_protected_without_fallback_deletion(self):
        out = self.output()
        original = fs.identity
        def fat_identity(path, **kwargs):
            return {**original(path, **kwargs), 'filesystem': 'FAT32'}
        with patch.object(fs, 'identity', side_effect=fat_identity):
            review = self.engine.review(self.transaction)
        self.assertEqual(review['candidate_count'], 0)
        self.assertTrue((out / 'a.bin').exists())

    def test_same_snapshot_scale_and_terminal_detail_cleanup(self):
        out = self.output()
        for index in range(200):
            (out / f'{index}.bin').write_bytes(b'x')
        ticket = self.ticket()
        result = self.engine.apply(ticket)
        self.assertEqual(result['deleted_bytes'], 209)
        self.assertTrue(result['diagnostics_truncated'])
        self.assertLessEqual(len(result['diagnostics']), 100)
        self.assertFalse(out.exists())
        self.assertLess(self.engine.db_path.stat().st_size, 2 * 1024 * 1024)

    def test_interrupted_terminal_cleanup_recovers_through_status(self):
        out = self.output()
        ticket = self.ticket()
        with patch.object(self.engine, 'finish', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.engine.apply(ticket)
        self.assertFalse(out.exists())
        result = self.engine.status(self.transaction)
        self.assertTrue(result['detailed_state_retained'])
        self.assertEqual(result['deleted_bytes'], 9)
        self.assertEqual(result['result_counts']['deleted'], 3)
        self.assertEqual(result['progress']['phase'], 'interrupted')

    def test_uncommitted_result_batch_is_recovered(self):
        out = self.output()
        ticket = self.ticket()
        with patch.object(self.engine, '_flush_results', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.engine.apply(ticket)
        result = self.engine.apply(ticket)
        self.assertEqual(result['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_audit_retention_is_bounded(self):
        connection = self.engine.connect()
        try:
            template = connection.execute('SELECT * FROM transactions WHERE transaction_id=?',
                                          (self.transaction,)).fetchone()
            columns = list(template.keys())
            values = [template[column] for column in columns]
            for index in range(101):
                values[columns.index('transaction_id')] = f'{index + 1000:032x}'
                values[columns.index('completed_at')] = f'2026-01-01T00:00:{index:03d}Z'
                connection.execute(f"INSERT INTO transactions ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                                   values)
            connection.execute('DELETE FROM transactions WHERE transaction_id=?', (self.transaction,))
            old = [row[0] for row in connection.execute('''SELECT transaction_id FROM transactions
                WHERE completed_at IS NOT NULL ORDER BY completed_at DESC LIMIT -1 OFFSET 100''')]
            connection.executemany('DELETE FROM transactions WHERE transaction_id=?', [(value,) for value in old])
            connection.commit()
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM transactions').fetchone()[0], 100)
        finally:
            connection.close()

    def test_git_failure_protects_registered_outputs(self):
        subprocess.run(['git', 'init', str(self.work)], check=True, capture_output=True)
        self.output()
        with patch('agent_toolbelt_transactional_cleanup.engine.subprocess.run', side_effect=OSError):
            result = self.engine.review(self.transaction)
        self.assertEqual(result['candidate_count'], 0)

    def test_empty_git_marker_does_not_block_explicit_non_repository_output(self):
        (self.work / '.git').mkdir()
        out = self.work / '.codex-temp' / 'go-build-cache'
        out.mkdir(parents=True)
        (out / 'cache.bin').write_bytes(b'generated')
        transaction = self.engine.begin(self.work, [out])['transaction_id']
        self.engine.register(transaction, out, 'explicit-generated-output',
                             'verified disposable Go build cache', regenerated=True)
        result = self.engine.review(transaction)
        self.assertEqual(result['candidate_bytes'], 9)
        self.assertEqual(result['candidate_count'], 2)

    def test_empty_git_files_in_generated_output_are_ticketed(self):
        out = self.work / 'cache'
        out.mkdir()
        (out / '.git').touch()
        (out / '.gitignore').touch()
        transaction = self.engine.begin(self.work, [out])['transaction_id']
        self.engine.register(transaction, out, 'explicit-generated-output',
                             'test-owned disposable cache', regenerated=True)
        result = self.engine.review(transaction)
        self.assertEqual(result['candidate_count'], 3)
        ticket = self.engine.ticket(transaction, result['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_empty_git_directory_in_generated_output_is_ticketed(self):
        out = self.work / 'cache'
        (out / '.git').mkdir(parents=True)
        transaction = self.engine.begin(self.work, [out])['transaction_id']
        self.engine.register(transaction, out, 'explicit-generated-output',
                             'test-owned disposable cache', regenerated=True)
        review = self.engine.review(transaction)
        self.assertEqual(review['candidate_count'], 2)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_nonempty_git_marker_remains_protected(self):
        out = self.work / 'cache'
        out.mkdir()
        real = self.work / 'real-repository'
        subprocess.run(['git', 'init', str(real)], check=True, capture_output=True)
        (real / '.git' / 'objects' / 'ab').mkdir(exist_ok=True)
        (real / '.git' / 'objects' / 'ab' / 'cd').write_bytes(b'object')
        (out / '.git').write_text('gitdir: ../real-repository/.git', encoding='utf-8')
        transaction = self.engine.begin(self.work, [out])['transaction_id']
        with self.assertRaises(CleanupError):
            self.engine.register(transaction, out, 'explicit-generated-output',
                                 'test-owned cache', regenerated=True)

    def test_linked_empty_git_marker_is_not_exempt(self):
        marker = self.work / '.git'
        marker.touch()
        with patch.object(fs, 'check_chain', side_effect=ValueError('linked ancestor')):
            self.assertFalse(self.engine._empty_git_marker(marker))

    def test_empty_marker_nested_inside_repository_metadata_stays_protected(self):
        marker = self.work / '.git' / 'objects' / '.git'
        marker.parent.mkdir(parents=True)
        marker.touch()
        self.assertEqual(self.engine.protection(marker), 'filesystem_or_repository_metadata')

    def test_generated_package_recovery_directory_uses_normal_ticket_checks(self):
        out = self.output()
        recovery = out / 'dist' / 'javascript' / 'recovery'
        recovery.mkdir(parents=True)
        source = b'export const recovered = true;'
        (recovery / 'RecoveryFiles.js').write_bytes(source)
        review = self.engine.review(self.transaction)
        self.assertEqual(review['candidate_bytes'], 9 + len(source))
        ticket = self.engine.ticket(self.transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_volume_recovery_and_windows_recovery_remain_protected(self):
        for relative in ('Recovery', 'rEcOvErY/WindowsRE'):
            with self.subTest(relative=relative):
                path = Path(self.root.anchor) / relative
                self.assertEqual(self.engine.protection(path), 'filesystem_or_repository_metadata')
        if os.environ.get('SystemRoot'):
            path = Path(os.environ['SystemRoot']) / 'System32' / 'Recovery'
            self.assertEqual(self.engine.protection(path), 'protected_root')

    def test_nested_volume_metadata_names_use_normal_ticket_checks(self):
        out = self.output()
        source = b'{"verified": true}\n'
        for name in ('$RECYCLE.BIN', 'System Volume Information', '$Extend'):
            folder = out / 'Archive-Evidence' / name
            folder.mkdir(parents=True)
            (folder / 'state.json').write_bytes(source)
        review = self.engine.review(self.transaction)
        self.assertEqual(review['candidate_bytes'], 9 + 3 * len(source))
        ticket = self.engine.ticket(self.transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_volume_root_metadata_remains_protected(self):
        for relative in ('$RECYCLE.BIN', '$recycle.bin/S-1-5-21', 'System Volume Information',
                         '$Extend/$UsnJrnl'):
            with self.subTest(relative=relative):
                path = Path(self.root.anchor) / relative
                self.assertEqual(self.engine.protection(path), 'filesystem_or_repository_metadata')

    def test_attributed_package_boot_directory_uses_normal_ticket_checks(self):
        out = self.output()
        boot = out / 'go-modules' / 'example.org' / 'module@v1' / 'boot'
        boot.mkdir(parents=True)
        source = b'package boot\n'
        (boot / 'boot.go').write_bytes(source)
        review = self.engine.review(self.transaction)
        self.assertEqual(review['candidate_bytes'], 9 + len(source))
        ticket = self.engine.ticket(self.transaction, review['manifest_sha256'])['ticket_id']
        self.assertEqual(self.engine.apply(ticket)['ticket_state'], 'applied')
        self.assertFalse(out.exists())

    def test_volume_boot_efi_and_windows_boot_remain_protected(self):
        for relative in ('Boot', 'bOoT/BCD', 'EFI', 'eFi/Microsoft/Boot'):
            with self.subTest(relative=relative):
                path = Path(self.root.anchor) / relative
                self.assertEqual(self.engine.protection(path), 'filesystem_or_repository_metadata')
        if os.environ.get('SystemRoot'):
            path = Path(os.environ['SystemRoot']) / 'Boot'
            self.assertEqual(self.engine.protection(path), 'protected_root')

    def test_unattributed_preexisting_package_boot_remains_excluded(self):
        boot = self.work / 'boot'
        boot.mkdir()
        source = boot / 'notes.txt'
        source.write_text('preserve user notes', encoding='utf-8')
        transaction = self.engine.begin(self.work, [boot])['transaction_id']
        review = self.engine.review(transaction)
        self.assertEqual(review['candidate_count'], 0)
        self.assertTrue(source.exists())

    def test_unattributed_preexisting_recovery_content_remains_excluded(self):
        recovery = self.work / 'recovery'
        recovery.mkdir()
        source = recovery / 'notes.txt'
        source.write_text('preserve user notes', encoding='utf-8')
        transaction = self.engine.begin(self.work, [recovery])['transaction_id']
        review = self.engine.review(transaction)
        self.assertEqual(review['candidate_count'], 0)
        self.assertTrue(source.exists())

    def test_marker_that_gains_repository_content_is_not_deleted(self):
        out = self.work / 'cache'
        out.mkdir()
        marker = out / '.git'
        marker.touch()
        transaction = self.engine.begin(self.work, [out])['transaction_id']
        self.engine.register(transaction, out, 'explicit-generated-output',
                             'test-owned cache', regenerated=True)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        marker.write_text('gitdir: ../real-repository', encoding='utf-8')
        self.engine.apply(ticket)
        self.assertTrue(marker.exists())

    def test_empty_marker_inside_real_repository_does_not_bypass_tracking(self):
        subprocess.run(['git', 'init', str(self.work)], check=True, capture_output=True)
        out = self.work / 'cache'
        out.mkdir()
        (out / '.git').touch()
        (out / '.gitignore').touch()
        subprocess.run(['git', '-C', str(self.work), 'add', 'cache/.gitignore'],
                       check=True, capture_output=True)
        self.assertEqual(self.engine.git_reason(out / '.gitignore'), 'git_tracked')

    def test_review_root_cannot_become_authority_for_all_temp(self):
        for path in (Path(self.work.anchor), Path('D:/Temp')):
            with self.subTest(path=path), self.assertRaises(CleanupError):
                self.engine.register(self.transaction, path, 'temporary', 'bad root', True)
        scan = self.root / 'known-temp'
        scan.mkdir()
        with patch.dict(os.environ, TEMP=str(scan)):
            transaction = self.engine.begin(self.work, [scan])['transaction_id']
            with self.assertRaises(CleanupError):
                self.engine.register(transaction, scan, 'temporary', 'entire configured Temp root', True)


if __name__ == '__main__':
    unittest.main()
