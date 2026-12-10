from __future__ import annotations

import csv
import math
from datetime import datetime
from pathlib import Path

FIELDS = ['date', 'category', 'amount', 'note']        # the columns of every expenses file, in this order

CATEGORIES = ['Bills', 'Entertainment', 'Food', 'Groceries', 'Health', 'Rent', 'Shopping', 'Travel']

# Spellings found in the messy practice file, and the category each one means. Keys are lowercase.
CATEGORY_FIXES = {
    'bill': 'Bills', 'utilities': 'Bills',
    'entertainmnt': 'Entertainment',
    'fod': 'Food',
    'grocery': 'Groceries', 'grocries': 'Groceries',
    'medical': 'Health',
    'shoping': 'Shopping',
    'transport': 'Travel', 'travl': 'Travel',
}

DATE_FORMATS = ['%Y-%m-%d', '%d/%m/%Y', '%d %b %Y']      # 2026-08-05, 05/08/2026 (day first), 5 Aug 2026


# ------------------------------------------------------------------------------ TODO 1: amounts


def parse_amount(text: str) -> float:
    original = str(text or '').strip()

    if not original:
        raise ValueError("amount is blank")

    value = original

    # Remove currency prefix
    upper_value = value.upper()

    if upper_value.startswith("INR"):
        value = value[3:].strip()

    elif upper_value.startswith("RS"):
        value = value[2:].strip()

    # Remove commas
    value = value.replace(",", "")

    # Convert into float
    try:
        amount = float(value)
    except ValueError:
        raise ValueError(
            f"amount {original!r} is not a number"
        )

    # Validate amount
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("amount must be more than 0")

    return amount




# ------------------------------------------------------------------------------ TODO 2: dates

def parse_date(text: str) -> str:
    original = (text or '').strip()

    for date_format in DATE_FORMATS:
        try:
            date = datetime.strptime(original, date_format)
            return date.strftime('%Y-%m-%d')
        except ValueError:
            continue

    raise ValueError(
        f"date {original!r} is not a date in a known format"
    )


# ------------------------------------------------------------------------------ TODO 3: categories

def clean_category(text: str) -> str:
    category = (text or '').strip()

    # Check the correct category names
    for name in CATEGORIES:
        if category.lower() == name.lower():
            return name

    # Correct common spelling mistakes
    fixed_category = CATEGORY_FIXES.get(category.lower())

    if fixed_category:
        return fixed_category

    # Reject unknown categories
    raise ValueError(
        f"category {category!r} is not one of the categories"
    )



def check_row(row: dict) -> dict:
    """One row as csv.DictReader gives it (every value is text) -> a clean expense. Done for you.
    The first problem found raises ValueError, so a row is either fully clean or not used at all."""
    return {'date': parse_date(row.get('date')),
            'category': clean_category(row.get('category')),
            'amount': parse_amount(row.get('amount')),
            'note': (row.get('note') or '').strip()}


def copy_key(expense: dict) -> tuple:
    """What makes two expenses the same: date, category, amount and note. Done for you."""
    return expense['date'], expense['category'], round(expense['amount'], 2), expense['note'].lower()


# ------------------------------------------------------------------------------ TODO 4: the expenses file

def save_expense(path: Path, expense: dict):
    # Check whether the file is new or empty
    write_header = not path.exists() or path.stat().st_size == 0

    # Open the CSV file in append mode
    with path.open('a', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)

        # Write the header only once
        if write_header:
            writer.writeheader()

        # Write the expense with two decimal places
        row = expense.copy()
        row['amount'] = f"{expense['amount']:.2f}"
        writer.writerow(row)



def load_expenses(path: Path) -> list[dict]:
    # If the file does not exist, return an empty list
    if not path.exists():
        return []

    expenses = []

    # Open and read the CSV file
    with path.open('r', newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)

        for row in reader:
            expense = {
                'date': row['date'],
                'category': row['category'],
                'amount': float(row['amount']),
                'note': row['note']
            }

            expenses.append(expense)

    return expenses



# ------------------------------------------------------------------------------ TODO 5: totals

def totals_by_category(expenses: list[dict]) -> dict[str, float]:
    totals = {}

    # Add amounts category-wise
    for expense in expenses:
        category = expense['category']
        amount = expense['amount']

        totals[category] = totals.get(category, 0) + amount

    # Round amounts to 2 decimal places
    totals = {
        category: round(amount, 2)
        for category, amount in totals.items()
    }

    # Sort from highest spending to lowest
    totals = dict(
        sorted(totals.items(), key=lambda item: item[1], reverse=True)
    )

    return totals



def totals_by_month(expenses: list[dict]) -> dict[str, float]:
    totals = {}

    # Add amounts month-wise
    for expense in expenses:
        month = expense['date'][:7]
        amount = expense['amount']

        totals[month] = totals.get(month, 0) + amount

    # Round amounts to 2 decimal places
    totals = {
        month: round(amount, 2)
        for month, amount in totals.items()
    }

    # Sort months from oldest to newest
    totals = dict(sorted(totals.items()))

    return totals



# ------------------------------------------------------------------------------ TODO 6: importing a messy file

def import_rows(path: Path, existing: list[dict]) -> tuple[list[dict], list[tuple[int, str]]]:
    new = []
    skipped = []

    # Store existing expense keys to prevent re-importing
    existing_keys = {copy_key(expense) for expense in existing}

    # Store keys found in this import file
    seen_keys = set()

    # Open and read the messy CSV file
    with path.open('r', newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)

        for row in reader:
            try:
                expense = check_row(row)
            except ValueError as err:
                skipped.append((reader.line_num, str(err)))
                continue

            key = copy_key(expense)

            # Check if expense already exists
            if key in existing_keys:
                skipped.append(
                    (reader.line_num, 'already in the expenses file')
                )
                continue

            # Check for duplicate rows in this file
            if key in seen_keys:
                skipped.append(
                    (reader.line_num, 'copy of an earlier row')
                )
                continue

            # Keep the valid new expense
            seen_keys.add(key)
            new.append(expense)

    return new, skipped
