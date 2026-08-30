# Library Management System

A Flask-based library application that stores its catalogue, members, loans, and reservations in JSON files.

## Run the project

1. Install Flask: `pip install flask`
2. From this project folder, run: `python app.py`
3. Open `http://127.0.0.1:5000` in a browser.

## Demo administrator account

- Username: `admin`
- Password: `library123`

## Features

- Add and search books by title, author, ISBN, or category
- Track total and available copies, and prevent duplicate ISBNs
- Register members (with duplicate email prevention)
- Issue and return books with due dates
- Identify overdue loans and calculate fines at ₹10 per day
- Display active loans, transaction history, and most-borrowed books
- Create reservations when all copies are unavailable
- Handle missing or invalid JSON data files safely

The JSON files are stored in the `data` folder. `reservations.json` is created automatically the first time a reservation is saved.
