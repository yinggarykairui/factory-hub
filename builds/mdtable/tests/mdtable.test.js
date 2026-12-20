"use strict";

// Unit + behavior tests for mdtable. Run: node --test tests/
// Integration tests (tests/test_cli.js) drive the real executable; this file
// exercises the exported pieces directly.

const test = require("node:test");
const assert = require("node:assert/strict");
const m = require("../mdtable");

// --- CSV parsing (RFC 4180) --------------------------------------------

test("quoted fields: embedded delimiter, quote, and newline", () => {
  const recs = m.parseDelimited('a,b\n"x,y","line1\nline2"\n"she said ""hi""",z\n', ",");
  assert.deepEqual(recs, [
    ["a", "b"],
    ["x,y", "line1\nline2"],
    ['she said "hi"', "z"],
  ]);
});

test("leading BOM is stripped", () => {
  const recs = m.parseDelimited("\uFEFFa,b\n1,2\n", ",");
  assert.deepEqual(recs[0], ["a", "b"]);
});

test("empty input is zero records; a trailing newline makes no phantom row", () => {
  assert.deepEqual(m.parseDelimited("", ","), []);
  assert.deepEqual(m.parseDelimited("a,b\n", ","), [["a", "b"]]);
  assert.deepEqual(m.parseDelimited("a,b", ","), [["a", "b"]]);
});

test("CRLF and lone CR both end a record", () => {
  assert.deepEqual(m.parseDelimited("a,b\r\n1,2\r3,4\n", ","), [
    ["a", "b"],
    ["1", "2"],
    ["3", "4"],
  ]);
});

test("tab delimiter", () => {
  assert.deepEqual(m.parseDelimited("x\ty\n1\t2\n", "\t"), [["x", "y"], ["1", "2"]]);
});

// --- delimiter detection -----------------------------------------------

test("detectDelimiter: tabs win when present, else comma", () => {
  assert.equal(m.detectDelimiter("a\tb\tc\n1\t2\t3\n"), "\t");
  assert.equal(m.detectDelimiter("a,b,c\n1,2,3\n"), ",");
  assert.equal(m.detectDelimiter("just one column\n"), ",");
});

// --- number detection --------------------------------------------------

test("isNumeric: ints, decimals, signs, thousands, exponent, percent", () => {
  for (const s of ["0", "42", "-7", "+3", "3.14", "-0.5", ".5", "1,234", "1,234.56", "1e9", "-2.5E-3", "88%", "100.0%"]) {
    assert.ok(m.isNumeric(s), `${s} should be numeric`);
  }
  for (const s of ["", "abc", "1,23", "1.2.3", "12px", "$5", "--3", "0x1f", "NaN"]) {
    assert.ok(!m.isNumeric(s), `${s} should NOT be numeric`);
  }
});

// --- cell sanitizing ---------------------------------------------------

test("sanitizeCell: pipe escaped, newline -> <br>, tab -> space, controls dropped", () => {
  assert.equal(m.sanitizeCell("a|b"), "a\\|b");
  assert.equal(m.sanitizeCell("line1\nline2"), "line1<br>line2");
  assert.equal(m.sanitizeCell("line1\r\nline2"), "line1<br>line2");
  assert.equal(m.sanitizeCell("a\tb"), "a b");
  assert.equal(m.sanitizeCell("a\u001bb"), "ab"); // ESC dropped
  assert.equal(m.sanitizeCell("  padded  "), "padded");
});

// --- display width (padding) -------------------------------------------

test("displayWidth: CJK is 2, combining marks 0, ascii 1", () => {
  assert.equal(m.displayWidth("abc"), 3);
  assert.equal(m.displayWidth("中文"), 4);
  assert.equal(m.displayWidth("e\u0301"), 1); // e + combining acute
});

// --- forward: toMarkdown -----------------------------------------------

test("auto-alignment: numeric column right, text left; valid delimiter row", () => {
  const md = m.toMarkdown(
    [
      ["name", "score", "city"],
      ["Ada", "97", "London"],
      ["Grace", "88", "NYC"],
    ],
    {}
  );
  const lines = md.trimEnd().split("\n");
  assert.equal(lines.length, 4);
  assert.match(lines[1], /:---/); // name: left
  assert.match(lines[1], /---:/); // score: right
  // every row has the same number of pipes -> valid GFM
  const pipes = lines.map((l) => (l.match(/\|/g) || []).length);
  assert.ok(pipes.every((p) => p === pipes[0]));
});

test("--no-header synthesizes col1.. and keeps every row as data", () => {
  const md = m.toMarkdown([["1", "2"], ["3", "4"]], { noHeader: true });
  const lines = md.trimEnd().split("\n");
  assert.match(lines[0], /col1/);
  assert.match(lines[0], /col2/);
  assert.equal(lines.length, 4); // header + delim + 2 data rows
});

test("--align override: compact lrc", () => {
  const md = m.toMarkdown([["a", "b", "c"], ["x", "y", "z"]], { align: "lrc" });
  const delim = md.trimEnd().split("\n")[1];
  assert.match(delim, /:--.*--:.*:-:/s);
});

test("ragged rows widen the table; short rows pad, long rows keep all cells", () => {
  const md = m.toMarkdown([["a", "b", "c"], ["1", "2"], ["3", "4", "5", "6"]], {});
  const lines = md.trimEnd().split("\n");
  const pipes = lines.map((l) => (l.match(/\|/g) || []).length);
  assert.ok(pipes.every((p) => p === pipes[0])); // all rows share width (4 cols)
  assert.equal(pipes[0], 5); // 4 columns -> 5 pipes
});

test("empty records -> empty output", () => {
  assert.equal(m.toMarkdown([], {}), "");
});

// --- reverse: fromMarkdown ---------------------------------------------

test("fromMarkdown: drops the delimiter row, unescapes \\| and <br>", () => {
  const recs = m.fromMarkdown(
    "| cmd | desc |\n|---|---|\n| ls | a\\|b |\n| x | line1<br>line2 |\n"
  );
  assert.deepEqual(recs, [
    ["cmd", "desc"],
    ["ls", "a|b"],
    ["x", "line1\nline2"],
  ]);
});

test("fromMarkdown: outer pipes optional", () => {
  const recs = m.fromMarkdown("a | b\n---|---\n1 | 2\n");
  assert.deepEqual(recs, [["a", "b"], ["1", "2"]]);
});

test("isDelimiterRow recognizes alignment rows", () => {
  assert.ok(m.isDelimiterRow([":---", "---:", ":-:", "---"]));
  assert.ok(!m.isDelimiterRow(["a", "b"]));
  assert.ok(!m.isDelimiterRow(["--", "x"]));
});

test("fromMarkdown drops ONLY the header separator, keeps a dash body row", () => {
  // a body row of "-" cells (a common N/A marker) looks like a separator but
  // is data; it must survive, or the round trip silently loses rows.
  const recs = m.fromMarkdown(
    "| item | q1 | q2 |\n| :--- | :-- | :-- |\n| - | - | - |\n| gadget | 5 | 3 |\n"
  );
  assert.deepEqual(recs, [
    ["item", "q1", "q2"],
    ["-", "-", "-"],
    ["gadget", "5", "3"],
  ]);
});

test("round trip is stable for a table containing an all-dash row", () => {
  const src = [["item", "q1", "q2"], ["-", "-", "-"], ["gadget", "5", "3"]];
  const md1 = m.toMarkdown(src, {});
  const md2 = m.toMarkdown(m.fromMarkdown(md1), {});
  assert.equal(md1, md2);
  // and the dash row is still present after the loop
  assert.ok(md2.includes("| -"));
});

// --- CSV quoting -------------------------------------------------------

test("csvCell quotes when needed and doubles internal quotes", () => {
  assert.equal(m.csvCell("plain", ","), "plain");
  assert.equal(m.csvCell("a,b", ","), '"a,b"');
  assert.equal(m.csvCell('say "hi"', ","), '"say ""hi"""');
  assert.equal(m.csvCell("l1\nl2", ","), '"l1\nl2"');
  assert.equal(m.csvCell("a;b", "\t"), "a;b"); // delimiter is tab, so ; is safe
});

// --- round trip --------------------------------------------------------

test("forward -> reverse -> forward is stable for clean input", () => {
  const src = [["name", "score"], ["Ada", "97"], ["Grace", "88"]];
  const md1 = m.toMarkdown(src, {});
  const recs = m.fromMarkdown(md1);
  const md2 = m.toMarkdown(recs, {});
  assert.equal(md1, md2);
});

test("a value with a pipe survives a full CSV->MD->CSV round trip", () => {
  const md = m.toMarkdown([["cmd", "desc"], ["ls", "a|b"]], {});
  const recs = m.fromMarkdown(md);
  assert.deepEqual(recs, [["cmd", "desc"], ["ls", "a|b"]]);
});

// --- arg parsing -------------------------------------------------------

test("parseArgs: flags, values, = forms, and a positional file", () => {
  const o = m.parseArgs(["--from-md", "-t", "--align=right", "-d", ";", "data.md"]);
  assert.equal(o.fromMd, true);
  assert.equal(o.tsv, true);
  assert.equal(o.align, "right");
  assert.equal(o.delimiter, ";");
  assert.equal(o.file, "data.md");
});

test("parseArgs: --delimiter '\\t' means a tab", () => {
  assert.equal(m.parseArgs(["-d", "\\t"]).delimiter, "\t");
});

test("parseArgs: unknown flag throws", () => {
  assert.throws(() => m.parseArgs(["--nope"]), /unknown option/);
});

test("parseArgs: a multi-char or empty --delimiter is rejected", () => {
  assert.throws(() => m.parseArgs(["-d", "::"]), /single character/);
  assert.throws(() => m.parseArgs(["--delimiter="]), /single character/);
  assert.equal(m.parseArgs(["-d", ";"]).delimiter, ";");
});

test("parseArgs: a second positional is rejected", () => {
  assert.throws(() => m.parseArgs(["a.csv", "b.csv"]), /extra argument/);
});
