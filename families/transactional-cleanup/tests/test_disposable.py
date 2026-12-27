from __future__ import annotations

import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from agent_toolbelt_transactional_cleanup.engine import Engine, CleanupError


class DisposableRepositoryTests(unittest.TestCase):
    def setUp(self):
        scratch = os.environ.get('TRANSACTIONAL_CLEANUP_TEST_ROOT')
        self.temp = tempfile.TemporaryDirectory(dir=scratch or ('D:/Temp' if Path('D:/Temp').is_dir() else None))
        self.root = Path(self.temp.name)
        self.work = self.root / 'work'
        self.work.mkdir()
        self.engine = Engine(self.root / 'state')

    def tearDown(self):
        self.temp.cleanup()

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

    def removed(self, path, kind='disposable-repository'):
        """Review and apply one root; returns the exclusion reasons."""
        transaction = self.engine.begin(self.work, [path])['transaction_id']
        self.engine.register(transaction, path, kind, 'spent folder', regenerated=True,
                             allow_disposable_repository=kind == 'disposable-repository')
        review = self.engine.review(transaction)
        items = self.engine.inspect(transaction, limit=1000)['page_items']
        self.engine.apply(self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id'])
        return {item.get('reason') for item in items if item['decision'] == 'excluded'}

    def test_nested_repository_serving_an_outside_worktree_survives_a_disposable_root(self):
        for label, bare in [('bare', True), ('clone', False)]:
            with self.subTest(label=label):
                clone = self.disposable_repository(label + '-task')
                nested = (self.bare_repository(f'{label}-task/origin') if bare
                          else self.disposable_repository(f'{label}-task/origin'))
                linked = self.root / (label + '-linked')
                subprocess.run(['git', '-C', str(nested), 'worktree', 'add', '-b', 'side', str(linked),
                                'kept' if bare else 'HEAD'], check=True, capture_output=True)
                self.assertEqual(self.removed(clone), {'repository_has_external_worktree'})
                subprocess.run(['git', '-C', str(linked), 'fsck'], check=True, capture_output=True)
                self.assertFalse((clone / 'Packs').exists())

    def test_worktree_added_to_a_nested_repository_after_review_keeps_it(self):
        clone = self.disposable_repository('task')
        nested = self.bare_repository('task/origin')
        transaction = self.register_disposable(clone)
        review = self.engine.review(transaction)
        ticket = self.engine.ticket(transaction, review['manifest_sha256'])['ticket_id']
        linked = self.root / 'linked'
        subprocess.run(['git', '-C', str(nested), 'worktree', 'add', str(linked), 'kept'],
                       check=True, capture_output=True)
        self.engine.apply(ticket)
        subprocess.run(['git', '-C', str(linked), 'fsck'], check=True, capture_output=True)

    def test_bare_repository_tracked_by_an_enclosing_clone_is_refused(self):
        clone = self.disposable_repository('task')
        nested = self.bare_repository('task/origin')
        with self.assertRaises(CleanupError) as raised:
            self.register_disposable(nested)
        self.assertEqual(raised.exception.kind, 'disposable_repository_invalid')
        self.assertTrue((nested / 'HEAD').is_file())
        self.assertTrue(clone.exists())

    def test_locked_worktree_that_is_unreachable_still_protects_its_repository(self):
        bare = self.bare_repository()
        linked = self.root / 'linked'
        subprocess.run(['git', '-C', str(bare), 'worktree', 'add', '--lock', str(linked), 'kept'],
                       check=True, capture_output=True)
        linked.rename(self.root / 'unmounted')
        with self.assertRaises(CleanupError) as raised:
            self.register_disposable(bare)
        self.assertEqual(raised.exception.kind, 'disposable_repository_has_external_worktree')
        self.assertEqual(self.removed(bare, 'temporary'), {'repository_has_external_worktree'})
        self.assertTrue((bare / 'HEAD').is_file())


if __name__ == '__main__':
    unittest.main()
