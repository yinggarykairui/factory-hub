"use strict";

// Integration tests: drive the real ./mdtable executable the way a user does.
// Run: node --test tests/

const test = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");
const os = require("node:os");

const BIN = path.join(__dirname, "..", "mdtable");

function runCli(args, input) {
  return spawnSync(process.execPath, [BIN, ...args], {
    input: input == null ? "" : input,
    encoding: "utf8",
  });
}

test("stdin and a file argument give identical output", () => {
  const csv = "name,score\nAda,97\nGrace,88\n";
  const tmp = path.join(os.tmpdir(), "mdtable-test-" + process.pid + ".csv");
  fs.writeFileSync(tmp, csv);
  try {
    const viaStdin = runCli([], csv);
    const viaFile = runCli([tmp], "");
    assert.equal(viaStdin.status, 0);
    assert.equal(viaFile.status, 0);
    assert.equal(viaStdin.stdout, viaFile.stdout);
    assert.match(viaStdin.stdout, /\| :---/);
  } finally {
    fs.unlinkSync(tmp);
  }
});

test("--help exits 0 and documents every flag", () => {
  const r = runCli(["--help"], "");
  assert.equal(r.status, 0);
  for (const flag of ["--from-md", "--tsv", "--delimiter", "--no-header", "--align", "--version"]) {
    assert.ok(r.stdout.includes(flag), `help should mention ${flag}`);
  }
});

test("--version prints the version and exits 0", () => {
  const r = runCli(["--version"], "");
  assert.equal(r.status, 0);
  assert.match(r.stdout.trim(), /^\d+\.\d+\.\d+$/);
});

test("empty input exits 0 with empty output", () => {
  const r = runCli([], "");
  assert.equal(r.status, 0);
  assert.equal(r.stdout, "");
});

test("binary / garbage input never crashes", () => {
  const junk = Buffer.from([0, 1, 2, 255, 254, 10, 66, 124, 67, 9, 68, 10]).toString("latin1");
  const r = runCli([], junk);
  assert.equal(r.status, 0);
});

test("unknown flag exits 2; missing file exits 1", () => {
  assert.equal(runCli(["--bogus"], "").status, 2);
  assert.equal(runCli(["/no/such/path/here.csv"], "").status, 1);
});

test("round trip through the real binary is stable", () => {
  const csv = "name,score\nAda,97\nGrace,88\n";
  const md = runCli([], csv).stdout;
  const back = runCli(["--from-md"], md).stdout;
  const md2 = runCli([], back).stdout;
  assert.equal(md, md2);
});

test("--tsv on output of --from-md emits tabs", () => {
  const md = "| a | b |\n|---|---|\n| 1 | 2 |\n";
  const r = runCli(["--from-md", "--tsv"], md);
  assert.equal(r.status, 0);
  assert.ok(r.stdout.includes("a\tb"));
});

test("a stray ESC in a cell is neutralized, not passed through", () => {
  const r = runCli([], "h\nvalue\u001b[31mX\n");
  assert.equal(r.status, 0);
  assert.ok(!r.stdout.includes("\u001b"));
});
