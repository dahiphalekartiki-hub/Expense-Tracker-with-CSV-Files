# Expense Tracker with CSV Files

## Project Description

This is a Python-based Expense Tracker that allows users to add, save, view and calculate their daily expenses. It uses CSV files to store expense records permanently.

## Features

- Add expenses with date, category, amount and note.
- Save expenses in a CSV file.
- Load previously saved expenses.
- Calculate total spending by category.
- Calculate total spending by month.
- Automatically correct common category spelling mistakes.
- Import messy CSV files and report skipped rows.

## Technologies Used

- Python 3
- CSV Module
- Lists and Dictionaries
- File Handling
- VS Code

## How to Run the Project

1. Install Python 3.10 or newer.
2. Open the project folder in VS Code.
3. Open the terminal in the starter folder.
4. Run the following commands:

```bash
python check.py
python tracker.py --import data/python_expenses_messy_v1.csv
python tracker.py --totals
python tracker.py
```

## CSV Import Results

The sample CSV file contains 237 expense records.

- Valid records imported: 217
- Invalid or duplicate records skipped: 20
- Total imported expenses: Rs 236,905

The program reports the reasons for skipped records.

## Screenshots

### Expense Tracker Menu

![Expense Tracker Menu](data/screenshot-menu.png)

### Expense Totals

![Expense Totals](data/screenshot.png)

## Testing

The project was tested using the provided `check.py` script. All 15 checks passed.

Manual testing was also performed by adding expenses, viewing saved records and checking category-wise and monthly totals.

## What I Learned

Through this project, I learned Python file handling, CSV operations, lists, dictionaries, exception handling and data validation. I also learned how to import messy data, identify duplicate records and calculate expense totals.

## Author

Python Development – Task 2

