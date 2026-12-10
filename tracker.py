
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from expenses import (CATEGORIES, clean_category, import_rows, load_expenses, parse_amount, parse_date,
                      save_expense, totals_by_category, totals_by_month)

BAR = 24                   # the width of the longest bar in a totals table


def money(amount: float) -> str:
    return f'Rs {amount:,.2f}'


def month_name(month: str) -> str:
    return datetime.strptime(month, '%Y-%m').strftime('%b %Y')


def show_totals(title: str, totals: dict[str, float], label=str):
    """A totals table with each row's share of the whole and a bar."""
    if not totals:
        print(f'{title}: no expenses yet.')
        return
    whole, biggest = sum(totals.values()), max(totals.values())
    width = len(money(whole))
    print(f'{title}')
    for key, total in totals.items():
        bar = '#' * max(1, round(total / biggest * BAR))
        print(f'  {label(key):<14} {money(total):>{width}}  {total / whole:6.1%}  {bar}')
    print(f'  {"All":<14} {money(whole):>{width}}')


def report(expenses: list[dict]):
    if expenses:
        months = sorted(e['date'][:7] for e in expenses)
        span = f'{month_name(months[0])} to {month_name(months[-1])}'
        print(f'{len(expenses)} expenses, {span}\n')
    show_totals('Spending by category', totals_by_category(expenses))
    print()
    show_totals('Spending by month', totals_by_month(expenses), month_name)


def import_file(source: Path, store: Path):
    existing = load_expenses(store)
    new, skipped = import_rows(source, existing)
    for expense in new:
        save_expense(store, expense)
    total = len(new) + len(skipped)
    print(f'Imported {len(new)} of {total} rows from {source.as_posix()} into {store.as_posix()}.')
    if not skipped:
        return
    by_reason: dict[str, list[int]] = defaultdict(list)
    for line, reason in skipped:
        by_reason[reason].append(line)
    print(f'Skipped {len(skipped)} rows:')
    for reason, lines in sorted(by_reason.items(), key=lambda kv: -len(kv[1])):
        shown = ', '.join(map(str, lines[:6])) + (f' and {len(lines) - 6} more' if len(lines) > 6 else '')
        print(f'  {len(lines):>3}  {reason:<30} lines {shown}')


# ------------------------------------------------------------------------------ the menu
def ask_until_valid(prompt: str, read, empty=None):
    """Ask until read(answer) works; Enter alone gives empty when it is not None."""
    while True:
        answer = input(prompt).strip()
        if not answer and empty is not None:
            return empty
        try:
            return read(answer)
        except ValueError as err:
            print(f'  {err}: please try again.')


def add_expense(store: Path):
    today = date.today().isoformat()
    expense = {
        'date': ask_until_valid(f'Date (Enter for today, {today}): ', parse_date, empty=today),
        'category': ask_until_valid(f'Category ({", ".join(CATEGORIES)}): ', clean_category),
        'amount': ask_until_valid('Amount in Rs: ', parse_amount),
        'note': input('Note (optional): ').strip(),
    }
    save_expense(store, expense)
    print(f'  Saved: {expense["date"]}  {expense["category"]}  {money(expense["amount"])}  {expense["note"]}')


def show_last(expenses: list[dict], count: int = 10):
    if not expenses:
        print('No expenses yet.')
    for e in expenses[-count:]:
        print(f'  {e["date"]}  {e["category"]:<13} {money(e["amount"]):>13}  {e["note"]}')


def menu(store: Path):
    while True:
        expenses = load_expenses(store)
        print(f'\nExpense tracker: {len(expenses)} expenses in {store}')
        print('  1  Add an expense\n  2  Show the last 10 expenses\n  3  Totals by category\n'
              '  4  Totals by month\n  5  Import a messy CSV file\n  0  Quit')
        try:
            choice = input('Choose: ').strip()
            if choice == '1':
                add_expense(store)
            elif choice == '2':
                show_last(expenses)
            elif choice == '3':
                show_totals('Spending by category', totals_by_category(expenses))
            elif choice == '4':
                show_totals('Spending by month', totals_by_month(expenses), month_name)
            elif choice == '5':
                source = Path(input('CSV file to import: ').strip().strip('"'))
                if source.is_file():
                    import_file(source, store)
                else:
                    print(f'  There is no file called {source}.')
            elif choice in ('0', 'q'):
                break
            else:
                print('  Please choose a number from the menu.')
        except (EOFError, KeyboardInterrupt):
            print()
            break


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description='Track expenses in a CSV file.')
    parser.add_argument('--file', default='expenses.csv', help='the expenses file (default: expenses.csv)')
    parser.add_argument('--import', dest='source', metavar='CSV', help='import a messy CSV file, then report')
    parser.add_argument('--totals', action='store_true', help='show the totals by category and by month')
    args = parser.parse_args(argv)
    store = Path(args.file)
    if args.source:
        import_file(Path(args.source), store)
    if args.totals:
        if args.source:
            print()
        report(load_expenses(store))
    if not (args.source or args.totals):
        menu(store)


if __name__ == '__main__':
    main()
