
from __future__ import annotations

import builtins
import contextlib
import getpass
import importlib
import io
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True          # no __pycache__ folders from the checks
OUT = sys.stdout                         # the terminal: your code's own prints are hidden during a check
LIMIT = 30                               # seconds one check may take
CHECKS: list[tuple[str, object]] = []
results: list[bool] = []


def no_typing(*args, **kwargs):
    raise EOFError('check.py cannot type into input() or getpass(): call them only inside main()')


builtins.input = no_typing
getpass.getpass = no_typing


class Skip(Exception):
    pass


class TooSlow(Exception):
    """A check ran past LIMIT (not Python's TimeoutError, which your own code may raise)."""


def check(name: str):
    """Register a check. Checks run in the order they are written."""
    def register(fn):
        CHECKS.append((name, fn))
        return fn
    return register


def expect(condition, message: str):
    if not condition:
        raise AssertionError(message)


def needs(value, what: str):
    if value is None:
        raise Skip(f'skipped: {what} did not work, so this cannot be tested yet')
    return value


def load(name: str):
    """Import one of your files fresh, so every check sees your latest code."""
    for loaded in [m for m in sys.modules if m == name or m.startswith(name + '.')]:
        del sys.modules[loaded]
    importlib.invalidate_caches()
    return importlib.import_module(name)


def workdir() -> Path:
    """A fresh temporary folder with a copy of data/, for checks that write files."""
    folder = Path(tempfile.mkdtemp(prefix='check-'))
    if (HERE / 'data').is_dir():
        shutil.copytree(HERE / 'data', folder / 'data')
    return folder


def short(value, size: int = 70) -> str:
    text = repr(value)
    return text if len(text) <= size else text[:size - 3] + '...'


def not_installed(err: BaseException) -> bool:
    """True when err is a missing package that requirements.txt lists (so pip install is the fix)."""
    path = HERE / 'requirements.txt'
    if not isinstance(err, ModuleNotFoundError) or not err.name or not path.exists():
        return False
    listed = {re.split(r'[<>=!~;\[\s]', line.strip(), maxsplit=1)[0].lower().replace('-', '_')
              for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and line[0] != '#'}
    return err.name.split('.')[0].lower() in listed


def explain(err: BaseException) -> str:
    if isinstance(err, NotImplementedError):
        return f'not written yet: {err}' if str(err) else 'not written yet'
    if isinstance(err, (AssertionError, Skip, TooSlow)):
        return str(err)
    if not_installed(err):
        return f'{err}: turn on .venv, then run pip install -r requirements.txt'
    if isinstance(err, SyntaxError) and err.filename:
        return f'SyntaxError: {err.msg} ({Path(err.filename).name}, line {err.lineno})'
    frames = [f for f in traceback.extract_tb(err.__traceback__)
              if Path(f.filename).resolve().parent == HERE and Path(f.filename).name != 'check.py']
    where = f' ({Path(frames[-1].filename).name}, line {frames[-1].lineno})' if frames else ''
    return f'{type(err).__name__}: {err}{where}'


def run_one(fn) -> BaseException | None:
    """Run one check with a time limit."""
    outcome: list[BaseException | None] = []

    def target():
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                fn()
            outcome.append(None)
        except BaseException as err:  # noqa: BLE001  (a check reports every kind of error)
            outcome.append(err)

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(LIMIT)
    if worker.is_alive():
        return TooSlow(f'still running after {LIMIT} seconds: look for a loop that never ends')
    return outcome[0]


def say(text: str = ''):
    OUT.write(text + '\n')


# ---------------------------------------------------------------- the checks for this task
# The checks for Task 2: the expense tracker. They call your functions in expenses.py with values worked
# out by hand, and import the messy practice file in a temporary copy, so your own expenses.csv is never touched.
import csv

MESSY = 'python_expenses_messy_v1.csv'


def x():
    return load('expenses')


def raises(fn, value, *words):
    try:
        got = fn(value)
    except ValueError as err:
        for word in words:
            expect(word in str(err), f'{fn.__name__}({value!r}): the message should contain {word!r}, got '
                   f'{str(err)!r}')
        return
    raise AssertionError(f'{fn.__name__}({value!r}) should raise ValueError, but returned {short(got)}')


def first_import():
    folder = workdir()
    new, skipped = x().import_rows(folder / 'data' / MESSY, [])
    return folder, new, skipped


@check('The messy practice file is there: 237 rows with date, category, amount and note')
def _():
    with open(HERE / 'data' / MESSY, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    expect(len(rows) == 237, f'expected 237 rows, found {len(rows)}: use the file that came with the kit')
    expect(list(rows[0]) == ['date', 'category', 'amount', 'note'], f'unexpected columns {list(rows[0])}')


@check('Every misspelling in CATEGORY_FIXES leads to a real category (done for you)')
def _():
    m = x()
    for wrong, right in m.CATEGORY_FIXES.items():
        expect(wrong == wrong.lower() and right in m.CATEGORIES, f'CATEGORY_FIXES[{wrong!r}] = {right!r}: keys '
               'must be lowercase and values must be in CATEGORIES')


@check('TODO 1: parse_amount() reads plain numbers, Rs in front, and commas')
def _():
    m = x()
    for text, want in [('1580', 1580.0), ('Rs 1580', 1580.0), ('Rs 1,580', 1580.0), (' 1,355 ', 1355.0),
                       ('95.50', 95.5), ('INR 200', 200.0)]:
        got = m.parse_amount(text)
        expect(isinstance(got, float) and abs(got - want) < 1e-9, f'parse_amount({text!r}) should give {want}, '
               f'got {short(got)}')


@check('TODO 1: parse_amount() gives a clear reason for blanks, words, zero and minus amounts')
def _():
    m = x()
    raises(m.parse_amount, '', 'blank')
    raises(m.parse_amount, '   ', 'blank')
    raises(m.parse_amount, None, 'blank')
    raises(m.parse_amount, 'N/A', "'N/A'", 'not a number')
    raises(m.parse_amount, 'twenty', "'twenty'", 'not a number')
    raises(m.parse_amount, '0', 'more than 0')
    raises(m.parse_amount, '-250', 'more than 0')
    raises(m.parse_amount, 'nan', 'more than 0')


@check('TODO 2: parse_date() reads 2026-08-05, 05/08/2026 and 5 Aug 2026 as the same date')
def _():
    m = x()
    for text, want in [('2026-08-05', '2026-08-05'), ('05/08/2026', '2026-08-05'), ('5 Aug 2026', '2026-08-05'),
                       (' 24 Oct 2026 ', '2026-10-24'), ('17/11/2026', '2026-11-17')]:
        got = m.parse_date(text)
        expect(got == want, f'parse_date({text!r}) should give {want!r}, got {short(got)}')


@check('TODO 2: parse_date() refuses dates that do not exist and unknown formats')
def _():
    m = x()
    for text in ('31/02/2026', '2026-13-01', '2026/08/05', 'yesterday', ''):
        raises(m.parse_date, text, 'date')


@check('TODO 3: clean_category() fixes case, spaces and misspellings')
def _():
    m = x()
    for text, want in [('Food', 'Food'), ('food', 'Food'), ('FOOD', 'Food'), ('Food ', 'Food'), ('Fod', 'Food'),
                       ('travl', 'Travel'), ('Transport', 'Travel'), ('Utilities', 'Bills'),
                       ('Medical', 'Health'), (' grocery ', 'Groceries')]:
        got = m.clean_category(text)
        expect(got == want, f'clean_category({text!r}) should give {want!r}, got {short(got)}')


@check('TODO 3: clean_category() refuses names that are not a category')
def _():
    m = x()
    for text in ('Pets', '', 'Foods and drinks'):
        raises(m.clean_category, text, 'category')


@check('TODO 4: save_expense() writes the header once, then one row per expense')
def _():
    m = x()
    path = workdir() / 'expenses.csv'
    m.save_expense(path, {'date': '2026-08-01', 'category': 'Bills', 'amount': 1580.0, 'note': 'Gas cylinder'})
    m.save_expense(path, {'date': '2026-08-02', 'category': 'Food', 'amount': 95.5, 'note': 'Tea, snacks'})
    lines = path.read_text(encoding='utf-8').splitlines()
    expect(lines[0] == 'date,category,amount,note', f'the first line should be the header, got {short(lines[0])}')
    expect(len(lines) == 3, f'expected the header and 2 rows, found {len(lines)} lines: {short(lines, 150)}')
    expect(lines[1] == '2026-08-01,Bills,1580.00,Gas cylinder', f'line 2 should be '
           f'2026-08-01,Bills,1580.00,Gas cylinder, got {short(lines[1])}')
    expect(lines[2] == '2026-08-02,Food,95.50,"Tea, snacks"', 'a note with a comma must be in quotes (the csv '
           f'module does this for you), got {short(lines[2])}')


@check('TODO 4: load_expenses() reads the file back, amounts as numbers, and a missing file as no expenses')
def _():
    m = x()
    folder = workdir()
    expect(m.load_expenses(folder / 'nothing-here.csv') == [], 'a file that does not exist should give []')
    path = folder / 'expenses.csv'
    for e in ({'date': '2026-08-01', 'category': 'Bills', 'amount': 1580.0, 'note': 'Gas cylinder'},
              {'date': '2026-08-02', 'category': 'Food', 'amount': 95.5, 'note': 'Tea, snacks'}):
        m.save_expense(path, e)
    got = m.load_expenses(path)
    expect(len(got) == 2 and got[1]['note'] == 'Tea, snacks', f'expected the two expenses back, got {short(got, 150)}')
    expect(got[0]['amount'] == 1580.0 and isinstance(got[0]['amount'], float), 'each amount should come back as '
           f'a float, got {short(got[0]["amount"])}')


@check('TODO 5: totals_by_category() adds up each category, biggest first')
def _():
    m = x()
    rows = [{'date': '2026-08-01', 'category': 'Food', 'amount': 100.0, 'note': ''},
            {'date': '2026-08-15', 'category': 'Rent', 'amount': 9000.0, 'note': ''},
            {'date': '2026-09-02', 'category': 'Food', 'amount': 250.5, 'note': ''},
            {'date': '2026-09-03', 'category': 'Travel', 'amount': 0.1, 'note': ''},
            {'date': '2026-09-04', 'category': 'Travel', 'amount': 0.2, 'note': ''}]
    got = m.totals_by_category(rows)
    expect(got == {'Rent': 9000.0, 'Food': 350.5, 'Travel': 0.3}, f'expected Rent 9000.0, Food 350.5, Travel 0.3, '
           f'got {short(got, 120)}')
    expect(list(got) == ['Rent', 'Food', 'Travel'], f'biggest first: Rent, Food, Travel; got {list(got)}')
    expect(m.totals_by_category([]) == {}, 'no expenses should give {}')


@check('TODO 5: totals_by_month() adds up each month, oldest first')
def _():
    m = x()
    rows = [{'date': '2026-09-02', 'category': 'Food', 'amount': 250.0, 'note': ''},
            {'date': '2026-08-01', 'category': 'Food', 'amount': 100.0, 'note': ''},
            {'date': '2026-08-31', 'category': 'Rent', 'amount': 9000.0, 'note': ''}]
    got = m.totals_by_month(rows)
    expect(got == {'2026-08': 9100.0, '2026-09': 250.0}, f'expected 2026-08: 9100.0 and 2026-09: 250.0, got '
           f'{short(got, 120)}')
    expect(list(got) == ['2026-08', '2026-09'], f'oldest month first, got {list(got)}')


@check('TODO 6: import_rows() keeps 217 of the 237 messy rows and says why each other one was left out')
def _():
    _, new, skipped = first_import()
    expect(len(new) == 217, f'expected 217 clean expenses, got {len(new)}')
    expect(len(skipped) == 20, f'expected 20 skipped rows, got {len(skipped)}: {short(skipped, 150)}')
    reasons = {}
    for line, reason in skipped:
        reasons.setdefault(reason, []).append(line)
    expect(reasons.get('amount is blank', [])[:3] == [15, 16, 19], 'rows with a blank amount should be skipped '
           f"with the reason 'amount is blank', first lines 15, 16 and 19; got {short(reasons, 150)}")
    expect(reasons.get("amount 'N/A' is not a number") == [48, 76, 82, 85, 100], 'the five N/A amounts (lines 48, '
           '76, 82, 85, 100) should be skipped')
    expect(reasons.get('copy of an earlier row') == [18, 27, 105, 196], 'the copies on lines 18, 27, 105 and 196 '
           f"should be skipped as 'copy of an earlier row'; got {short(reasons.get('copy of an earlier row'))}")


@check('TODO 6: the imported rows are clean, and their totals add up to Rs 236,905')
def _():
    m = x()
    _, new, _ = first_import()
    expect(all(e['category'] in m.CATEGORIES for e in new), 'every imported category should be one of CATEGORIES')
    expect(all(len(e['date']) == 10 and e['date'][4] == '-' for e in new), 'every imported date should be '
           'YYYY-MM-DD')
    total = round(sum(e['amount'] for e in new), 2)
    expect(total == 236905.0, f'the 217 amounts should add up to 236905.0, got {total}')
    by_month = m.totals_by_month(new)
    expect(by_month == {'2026-08': 61250.0, '2026-09': 54635.0, '2026-10': 59320.0, '2026-11': 61700.0},
           f'monthly totals: expected Aug 61250, Sep 54635, Oct 59320, Nov 61700; got {short(by_month, 120)}')


@check('TODO 6: importing the same file again adds nothing')
def _():
    m = x()
    folder, new, _ = first_import()
    store = folder / 'expenses.csv'
    for e in new:
        m.save_expense(store, e)
    again, skipped = m.import_rows(folder / 'data' / MESSY, m.load_expenses(store))
    expect(again == [], f'a second import should add 0 expenses, got {len(again)}')
    already = sum(1 for _, reason in skipped if reason == 'already in the expenses file')
    expect(already == 221, f"221 rows (217 imported and 4 copies) should be 'already in the expenses file', got "
           f'{already}')

# ---------------------------------------------------------------- run them
if __name__ == '__main__':
    say('Checking your code\n')
    for name, fn in CHECKS:
        err = run_one(fn)
        results.append(err is None)
        say(f'  {"PASS" if err is None else "FAIL"}  {name}')
        if err is not None:
            say(f'        {explain(err)}')
    passed = sum(results)
    say(f'\n{passed} of {len(results)} checks passed.')
    if passed == len(results):
        say('Your code does everything the checker tests. Now work through the test plan in the guide.')
    OUT.flush()
    os._exit(0 if passed == len(results) else 1)
