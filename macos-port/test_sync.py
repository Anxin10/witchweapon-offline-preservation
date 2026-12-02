import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import sync

class SaveSafety(unittest.TestCase):
    def fixture(self, root, name='player', revision=1):
        for rel, value in [(sync.CORE, dict(version=1,name=name,roleCreated=True,saveRevision=revision,legacyRoleId=123,offlineStarterMaterialsGranted=True)),(sync.PROFILE,dict(version=1,name=name))]:
            p=root/rel; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(value))
        p=root/sync.PREFS; p.parent.mkdir(parents=True,exist_ok=True); p.write_text('i UnityGraphicsQuality 2\n')
    def test_corrupt_source_preserves_destination(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'dst'); self.fixture(r/'src')
            before=(r/'dst'/sync.CORE).read_bytes(); (r/'src'/sync.CORE).write_text('{broken')
            with self.assertRaises(ValueError): sync.install_local(r/'src',r/'dst',r/'backup')
            self.assertEqual(before,(r/'dst'/sync.CORE).read_bytes())
    def test_backup_keeps_exact_previous_progress(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'dst',revision=1); self.fixture(r/'src',revision=2)
            before=(r/'dst'/sync.CORE).read_bytes()
            sync.install_local(r/'src',r/'dst',r/'backup')
            self.assertEqual(before,(r/'backup'/sync.CORE).read_bytes())
            self.assertEqual(2,json.loads((r/'dst'/sync.CORE).read_text())['saveRevision'])
    def test_partial_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'src'); p=r/'dst'/sync.PROFILE
            p.parent.mkdir(parents=True); p.write_text('original partial profile')
            with self.assertRaises(ValueError): sync.install_local(r/'src',r/'dst',r/'backup')
            self.assertEqual('original partial profile',p.read_text())

    def test_phone_file_set_difference_is_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'phone'); self.fixture(r/'mac')
            p=r/'phone/files/embedded-gameplay/data/extra.json'; p.write_text('{}')
            with self.assertRaises(ValueError): sync.require_same_files(r/'phone',r/'mac')

    def test_interrupted_phone_recovery_is_verified(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'backup',revision=1); self.fixture(r/'remote',revision=2)
            sync.phone_journal(r,r/'backup')
            def upload(c,src):
                import shutil
                shutil.rmtree(r/'remote'); sync.copy_parts(src,r/'remote')
            def download(c,dst): sync.copy_parts(r/'remote',dst)
            with patch.object(sync,'busy',return_value=False),patch.object(sync,'upload',side_effect=upload),patch.object(sync,'download',side_effect=download):
                sync.recover_phone({},r)
            self.assertEqual(1,sync.validate(r/'remote')['saveRevision'])
            self.assertFalse((r/'pending-phone-sync.json').exists())

    def test_truncated_phone_snapshot_can_be_recovered(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'backup',revision=1); self.fixture(r/'remote',revision=2)
            (r/'remote'/sync.CORE).write_text('{truncated')
            sync.phone_journal(r,r/'backup')
            def upload(c,src):
                import shutil
                shutil.rmtree(r/'remote'); sync.copy_parts(src,r/'remote')
            def download(c,dst):
                sync.copy_parts(r/'remote',dst); sync.validate(dst)
            with patch.object(sync,'busy',return_value=False),patch.object(sync,'upload',side_effect=upload),patch.object(sync,'download',side_effect=download):
                sync.recover_phone({},r)
            self.assertEqual(1,sync.validate(r/'remote')['saveRevision'])

    def test_failed_phone_restore_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'backup',revision=1); self.fixture(r/'remote',revision=2)
            sync.phone_journal(r,r/'backup')
            with patch.object(sync,'busy',return_value=False),patch.object(sync,'upload'),patch.object(sync,'download',side_effect=lambda c,d:sync.copy_parts(r/'remote',d)):
                with self.assertRaises(RuntimeError): sync.recover_phone({},r)
            self.assertTrue((r/'pending-phone-sync.json').exists())

    def test_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'src'); p=r/'src'/sync.PREFS; p.unlink(); p.symlink_to('/etc/hosts')
            with self.assertRaises(ValueError): sync.validate(r/'src')
    def test_refuses_incomplete_save(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError): sync.validate(Path(t))

    def test_interrupted_transfer_recovers_previous_save(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); self.fixture(r/'dst',revision=1); self.fixture(r/'src',revision=2)
            original=sync.os.replace
            def interrupt(source,target):
                if str(target).endswith(sync.PROFILE) and 'save-stage-' in str(source): raise KeyboardInterrupt()
                return original(source,target)
            with patch.object(sync.os,'replace',side_effect=interrupt):
                with self.assertRaises(KeyboardInterrupt): sync.install_local(r/'src',r/'dst',r/'backup')
            sync.recover_local(r/'dst')
            self.assertEqual(1,sync.validate(r/'dst')['saveRevision'])

if __name__=='__main__': unittest.main()
