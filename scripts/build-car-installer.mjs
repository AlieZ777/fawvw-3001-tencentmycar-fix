import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { chmodSync, readFileSync, writeFileSync } from 'node:fs';

const [decoder, option, ...extra] = process.argv.slice(2);
assert(decoder && extra.length === 0 && (option === undefined || option === '--check'),
  'Usage: node scripts/build-car-installer.mjs path/to/linux-arm64/upx [--check]');
const upx = readFileSync(decoder);
const sha256 = contents => createHash('sha256').update(contents).digest('hex');
assert.equal(sha256(upx), 'd07ae3136e54eb25c5681e78a3bc206d7858570338dec8e741149f983663b7de');
assert.equal(upx.readUInt16LE(18), 183);

function readTemplate(name) {
  return readFileSync(new URL(name, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
}

const prelude = readTemplate('./verify-run.sh.in').trimEnd();
const digestPlaceholder = `# SHA256: ${'0'.repeat(64)}\n`;
assert.equal(prelude.split('\n')[1] + '\n', digestPlaceholder);

const template = readTemplate('./install-fix.sh.in');
const payload = upx.toString('base64').match(/.{1,76}/g).join('\n');
assert.equal(template.split('@@UPX_PAYLOAD@@').length, 2);

const [shebang, checksum, ...verifier] = prelude.split('\n');
const body = script => script.replace(/^#!\/bin\/sh\n/, '').trimEnd();
const unsigned = [
  [shebang, checksum].join('\n'),
  readTemplate('./dispatch.sh.in').trimEnd(),
  verifier.join('\n').trimStart(),
  'install_fix() {\n' + body(template.replace('@@UPX_PAYLOAD@@', payload)) + '\n}',
  'restore_stock() {\n' + body(readTemplate('./restore-stock.sh.in')) + '\n}',
  'case "$1" in\n    install) install_fix ;;\n    restore) restore_stock ;;\nesac',
].join('\n\n') + '\n';
const contents = unsigned.replace(digestPlaceholder, '# SHA256: ' + sha256(unsigned) + '\n');
const programs = [['fawvw-3001-tencentmycar-fix.sh', contents]];
const checksums = programs.map(([name, contents]) => [name, sha256(contents)]);
const manifest = checksums.map(([name, sum]) => `${sum}  ${name}\n`).join('');
const begin = '<!-- BEGIN GENERATED CHECKSUMS -->';
const end = '<!-- END GENERATED CHECKSUMS -->';
const readme = readTemplate('../README.md');
assert.equal(readme.split(begin).length, 2, 'Expected one README checksum block start');
assert.equal(readme.split(end).length, 2, 'Expected one README checksum block end');
const first = readme.indexOf(begin);
const last = readme.indexOf(end);
assert(first < last, 'README checksum block is out of order');
const table = [
  begin,
  '| 下载文件 | SHA-256 |',
  '| --- | --- |',
  ...checksums.map(([name, sum]) => '| `' + name + '` | `' + sum + '` |'),
  end,
].join('\n');
const outputs = [...programs, ['SHA256SUMS', manifest],
  ['README.md', readme.slice(0, first) + table + readme.slice(last + end.length)]];
for (const [name, contents] of outputs) {
  const file = new URL(`../${name}`, import.meta.url);
  if (option === '--check') {
    assert(readFileSync(file).equals(Buffer.from(contents)), `${name} is out of sync; rebuild the release.`);
  } else {
    writeFileSync(file, contents);
    if (name.endsWith('.sh')) chmodSync(file, 0o755);
  }
}
