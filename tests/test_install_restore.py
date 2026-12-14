"""Exercise generated launchers in a temporary fixture with mocked car interfaces."""
import base64
import fcntl
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
NAME = 'fawvw-3001-tencentmycar-fix'
H = lambda data: hashlib.sha256(data).hexdigest()
STOCK_HASH = '51225cb0b8400c066df28cccd219df72ffae63d777d5fd12787cd2835acdc72b'
UNPACKED_HASH = 'c8131447c127b73fcb5dfd519cf8b23a2f5fd569d0c349ec3c2fad04a7fbabb6'
REPAIR_HASH = '5ca5566dc3eb0231aa8c97970534ebcf515506fe6a0427ff4b43a7bf66b9ecfc'
UPX_HASH = 'd07ae3136e54eb25c5681e78a3bc206d7858570338dec8e741149f983663b7de'
PROTOCOL_HASH = 'd9865f804b664d6408b458c9ec935925b0ad993da2beb6f5602f12c7fa87f673'
SDK_HASH = 'bbf26f38735bf4bbeb5e4dbfb57bb651833394e3aa376fdca2d59c42a6ff9b73'


class TestCarFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='fawvw-fixture-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / 'data/lge/navi'
        self.stock = self.root / 'lge/app_ro/navi/naviengine/package/vw/cn'
        self.bin = self.root / 'mockbin'
        self.deployed = self.data / NAME
        self.selector = self.data / 'navicore'
        for folder in (self.data, self.stock/'MXNavi', self.bin, self.root/'run',
                       self.root/'proc/7', self.root/'proc/8',
                       self.root/'navi_data', self.root/'usr/bin'):
            folder.mkdir(parents=True)
        self.env = dict(os.environ, PATH=f'{self.bin}:/usr/bin:/bin',
                        FIXTURE=str(self.root), STOCK=str(self.stock), NAME=NAME)
        self.mock('id', 'echo 0')
        self.mock('uname', 'echo aarch64')
        self.mock('findmnt', 'echo ro')
        self.mock('sleep', 'exit 0')
        self.mock('loader', 'test "$1" = --verify && test -f "$2"')
        self.mock('systemd-run', 'touch "$FIXTURE/run/armed"')
        self.mock('systemctl', r'''
[ "$1" != --no-block ] || shift
verb=$1; shift
case "$verb" in
    is-active)
        [ "$1" != --quiet ] || shift
        case "$1" in
            *.timer) test -f "$FIXTURE/run/armed" ;;
            naviengine.service|vw-hmi.service) exit 0 ;;
            *) exit 1 ;;
        esac ;;
    stop) rm -f "$FIXTURE/run/armed" ;;
    show) cat "$FIXTURE/run/pid" ;;
    restart)
        [ "$1" != --no-block ] || shift
        test "$1" = naviengine.service
        target=$(readlink "$FIXTURE/data/lge/navi/navicore")
        if [ "$target" = "$STOCK" ]; then
            echo 7 > "$FIXTURE/run/pid"
            ln -sfn "$STOCK/MXNavi/MXNavi" "$FIXTURE/proc/7/exe"
        else
            [ "${FAIL_START:-0}" = 0 ] || exit 0
            echo 8 > "$FIXTURE/run/pid"
            ln -sfn "$target/payload/MXNavi" "$FIXTURE/proc/8/exe"
        fi ;;
    *) exit 1 ;;
esac''')
        self.fixed = self.stock/'MXNavi/MXNavi'
        self.fixed.write_bytes(b'stock executable fixture\n')
        self.fixed.chmod(0o755)
        (self.stock/'MXNavi/libMXProtocol.so').write_bytes(b'protocol')
        (self.stock/'MXNavi/libSDKBusinessIF.so').write_bytes(b'sdk')
        for p in (self.stock/'navi_version', self.root/'navi_data/navi_version'):
            p.write_text('fixture version\n')
        (self.root/'usr/bin/bashbug').write_text('EVENT_3001.01_251202/build_icas3cn/')
        self.selector.symlink_to(self.stock)
        (self.root/'proc/7/exe').symlink_to(self.fixed)
        (self.root/'run/pid').write_text('7\n')
        # Supply fixture bytes at the same size and offset, never run vehicle binaries.
        raw = b'\0' * (0x789fac + 32)
        (self.root/'unpacked').write_bytes(raw)
        hook = b'#!/bin/sh\nset -eu\ntest "$1" = -d && test "$2" = -o\ncp "$FIXTURE/unpacked" "$3"\n'
        patched = bytes.fromhex('00781f121f100071e0130054c40500b084a01291')
        fixed = raw[:0x789fac] + patched + raw[0x789fac+len(patched):]
        self.hashes = {STOCK_HASH: H(self.fixed.read_bytes()), UNPACKED_HASH: H(raw),
                       REPAIR_HASH: H(fixed), UPX_HASH: H(hook),
                       PROTOCOL_HASH: H(b'protocol'), SDK_HASH: H(b'sdk')}
        for name in ('install-fix.run', 'restore-stock.run'):
            src = (PROJECT/name).read_text()
            if name.startswith('install'):
                payload = base64.b64encode(hook).decode()
                src, count = re.subn(r"(<<'UPX_ARM64_PAYLOAD'\n).*?\nUPX_ARM64_PAYLOAD",
                                    lambda m: m[1]+payload+'\nUPX_ARM64_PAYLOAD', src,
                                    count=1, flags=re.S)
                self.assertEqual(count, 1)
            for pattern in ('/data/lge/navi', '/lge/app_ro', '/run/fawvw-', '/proc/',
                            '/navi_data/', '/usr/bin/bashbug'):
                src = src.replace(pattern, str(self.root)+pattern)
            src = src.replace('/lib/ld-linux-aarch64.so.1', str(self.bin/'loader'))
            for before, after in self.hashes.items():
                src = src.replace(before, after)
            zero = '# SHA256: ' + '0'*64
            src = re.sub(r'^# SHA256: [0-9a-f]{64}$', zero, src, count=1, flags=re.M)
            src = src.replace(zero, '# SHA256: '+H(src.encode()), 1)
            (self.root/name).write_text(src)

    def mock(self, name, script):
        p = self.bin/name
        p.write_text('#!/bin/sh\nset -eu\n'+script+'\n')
        p.chmod(0o755)

    def launch(self, name, code, **env):
        result = subprocess.run(['/bin/sh', str(self.root/(name+'.run'))],
                                env=dict(self.env, **env), capture_output=True,
                                text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stdout+result.stderr)
        return result.stdout+result.stderr

    def test_install_restore_and_repeat(self):
        self.launch('install-fix', 0)
        self.assertEqual(self.selector.readlink(), self.deployed)
        self.assertTrue((self.deployed/'.fawvw-popup-r1').is_file())
        self.assertEqual(H((self.deployed/'payload/MXNavi').read_bytes()), self.hashes[REPAIR_HASH])
        self.assertFalse((self.root/'run/armed').exists())
        self.launch('restore-stock', 0)
        self.assertEqual(self.selector.readlink(), self.stock)
        self.assertFalse(self.deployed.exists())
        self.launch('restore-stock', 0)

    def test_failed_start_rolls_back(self):
        self.assertIn('未在时限内启动', self.launch('install-fix', 1, FAIL_START='1'))
        self.assertEqual(self.selector.readlink(), self.stock)
        self.assertFalse(self.deployed.exists())

    def test_unknown_stage_does_not_block_restore(self):
        self.launch('install-fix', 0)
        leftover = self.data/'.fawvw-popup-stage.abrupt'
        leftover.mkdir()
        self.assertIn(str(leftover), self.launch('restore-stock', 2))
        self.assertEqual(self.selector.readlink(), self.stock)
        self.assertTrue(leftover.is_dir())
        self.assertFalse(self.deployed.exists())

    def test_invalid_backup_preserved(self):
        self.launch('install-fix', 0)
        (self.deployed/'navicore.target').write_text('incomplete\n')
        self.launch('restore-stock', 2)
        self.assertEqual(self.selector.readlink(), self.stock)
        self.assertTrue(self.deployed.exists())

    def test_incompatible_build_is_not_success(self):
        (self.root/'usr/bin/bashbug').write_text('different build\n')
        self.launch('install-fix', 1)
        self.assertEqual(self.selector.readlink(), self.stock)

    def test_active_lock_blocks_and_killed_process_releases(self):
        path = self.root/'run/fawvw-3001-popup-operation.lock'
        with path.open('a') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertIn('正在执行', self.launch('install-fix', 1))
            self.assertIn('正在执行', self.launch('restore-stock', 1))
        holder = subprocess.Popen(['python3', '-c',
            'import fcntl,sys,time; f=open(sys.argv[1],"a"); '
            'fcntl.flock(f,fcntl.LOCK_EX); print("locked",flush=True); time.sleep(60)',
            str(path)], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), 'locked')
            self.launch('restore-stock', 1)
        finally:
            holder.kill()
            holder.communicate(timeout=5)
        self.assertTrue(path.is_file())
        self.launch('restore-stock', 0)

    def test_old_install_left_untouched(self):
        old = self.data/'favw-3001-tencentmycar-fix'
        old.mkdir()
        self.selector.unlink()
        self.selector.symlink_to(old)
        self.launch('restore-stock', 1)
        self.assertEqual(self.selector.readlink(), old)
        self.assertTrue(old.is_dir())


if __name__ == '__main__':
    unittest.main(verbosity=2)
