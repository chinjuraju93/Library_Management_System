from datetime import date, datetime
import json
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.config["SECRET_KEY"] = "library-management-demo-secret"
DATA_DIR = Path(__file__).resolve().parent / "data"
BOOKS_FILE, MEMBERS_FILE = DATA_DIR / "books.json", DATA_DIR / "members.json"
TRANSACTIONS_FILE, RESERVATIONS_FILE = DATA_DIR / "transactions.json", DATA_DIR / "reservations.json"
FINE_PER_DAY = 10

def load(path):
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []

def save(path, data):
    DATA_DIR.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8") as f: json.dump(data, f, indent=2, ensure_ascii=False)

def new_id(items): return max((x.get("id", 0) for x in items), default=0) + 1

def books():
    data = load(BOOKS_FILE)
    for b in data: # supports the original assignment data format
        b.setdefault("isbn", f"LEGACY-{b.get('id', 0)}")
        b.setdefault("copies_total", 1)
        b.setdefault("copies_available", 1 if b.get("available", True) else 0)
        b["available"] = b["copies_available"] > 0
    return data

def as_date(value):
    try: return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError): return None

def fine(due_date):
    due = as_date(due_date)
    days = max(0, (date.today() - due).days) if due else 0
    return days, days * FINE_PER_DAY

def require_admin():
    if not session.get("admin"):
        flash("Please sign in as administrator first.", "error")
        return False
    return True

@app.route("/")
def home():
    book_list, members, transactions, reservations = books(), load(MEMBERS_FILE), load(TRANSACTIONS_FILE), load(RESERVATIONS_FILE)
    for t in transactions:
        if t.get("status") == "Issued": t["overdue_days"], t["current_fine"] = fine(t.get("due_date"))
    borrowed = [t for t in transactions if t.get("status") == "Issued"]
    counts = {}
    for t in transactions: counts[t.get("book_title", "Unknown")] = counts.get(t.get("book_title", "Unknown"), 0) + 1
    return render_template("index.html", books=book_list, members=members, transactions=transactions, reservations=reservations,
        borrowed=borrowed, overdue=[t for t in borrowed if t["overdue_days"]], popular_books=sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:5],
        today=date.today().isoformat(), fine_per_day=FINE_PER_DAY)

@app.route("/login", methods=["POST"])
def login():
    if request.form.get("username") == "admin" and request.form.get("password") == "library123":
        session["admin"] = True; flash("Administrator session started.", "success")
    else: flash("Invalid administrator credentials.", "error")
    return redirect(url_for("home"))

@app.route("/logout", methods=["POST"])
def logout():
    session.pop("admin", None); flash("You have been signed out.", "success")
    return redirect(url_for("home"))

@app.route("/add_book", methods=["POST"])
def add_book():
    if not require_admin(): return redirect(url_for("home"))
    data, isbn = books(), request.form.get("isbn", "").strip()
    try: copies = int(request.form.get("copies", 0))
    except ValueError: copies = 0
    if any(b.get("isbn", "").lower() == isbn.lower() for b in data): flash("A book with this ISBN already exists.", "error")
    elif copies < 1: flash("Copies must be a positive whole number.", "error")
    else:
        data.append({"id":new_id(data), "title":request.form["title"].strip(), "author":request.form["author"].strip(), "category":request.form["category"].strip(), "isbn":isbn, "copies_total":copies, "copies_available":copies, "available":True})
        save(BOOKS_FILE, data); flash("Book added successfully.", "success")
    return redirect(url_for("home"))

@app.route("/add_member", methods=["POST"])
def add_member():
    if not require_admin(): return redirect(url_for("home"))
    data, email = load(MEMBERS_FILE), request.form["email"].strip().lower()
    if any(m.get("email", "").lower() == email for m in data): flash("A member with this email is already registered.", "error")
    else:
        data.append({"id":new_id(data), "name":request.form["name"].strip(), "email":email, "phone":request.form["phone"].strip()})
        save(MEMBERS_FILE, data); flash("Member registered successfully.", "success")
    return redirect(url_for("home"))

@app.route("/issue_book", methods=["POST"])
def issue_book():
    if not require_admin(): return redirect(url_for("home"))
    data, members, transactions = books(), load(MEMBERS_FILE), load(TRANSACTIONS_FILE)
    try: book_id, member_id = int(request.form["book_id"]), int(request.form["member_id"])
    except (KeyError, ValueError): book_id = member_id = -1
    book, member, due = next((b for b in data if b["id"] == book_id), None), next((m for m in members if m["id"] == member_id), None), as_date(request.form.get("due_date"))
    if not book or not member or not due or due < date.today(): flash("Choose a valid book, member, and due date.", "error")
    elif not book["copies_available"]: flash("No copies are available; reserve the book instead.", "error")
    else:
        book["copies_available"] -= 1; book["available"] = book["copies_available"] > 0
        transactions.append({"id":new_id(transactions), "book_id":book_id, "book_title":book["title"], "member_id":member_id, "member_name":member["name"], "issue_date":date.today().isoformat(), "due_date":due.isoformat(), "status":"Issued"})
        save(BOOKS_FILE,data); save(TRANSACTIONS_FILE,transactions); flash("Book issued successfully.", "success")
    return redirect(url_for("home"))

@app.route("/return_book", methods=["POST"])
def return_book():
    if not require_admin(): return redirect(url_for("home"))
    data, transactions = books(), load(TRANSACTIONS_FILE)
    try: book_id = int(request.form["book_id"])
    except (KeyError, ValueError): book_id = -1
    book = next((b for b in data if b["id"] == book_id), None)
    transaction = next((t for t in reversed(transactions) if t.get("book_id") == book_id and t.get("status") == "Issued"), None)
    if not book or not transaction: flash("No active loan found for this book.", "error")
    else:
        _, amount = fine(transaction.get("due_date")); transaction.update(status="Returned", return_date=date.today().isoformat(), fine=amount)
        book["copies_available"] = min(book["copies_total"], book["copies_available"] + 1); book["available"] = True
        save(BOOKS_FILE,data); save(TRANSACTIONS_FILE,transactions); flash(f"Book returned. Fine: ₹{amount}.", "success")
    return redirect(url_for("home"))

@app.route("/reserve_book", methods=["POST"])
def reserve_book():
    if not require_admin(): return redirect(url_for("home"))
    data, members, reservations = books(), load(MEMBERS_FILE), load(RESERVATIONS_FILE)
    try: book_id, member_id = int(request.form["book_id"]), int(request.form["member_id"])
    except (KeyError, ValueError): book_id = member_id = -1
    book, member = next((b for b in data if b["id"] == book_id), None), next((m for m in members if m["id"] == member_id), None)
    if not book or not member: flash("Book or member not found.", "error")
    elif book["copies_available"]: flash("This book can be issued now; no reservation is needed.", "error")
    elif any(r["book_id"] == book_id and r["member_id"] == member_id and r["status"] == "Active" for r in reservations): flash("This reservation already exists.", "error")
    else:
        reservations.append({"id":new_id(reservations), "book_id":book_id, "book_title":book["title"], "member_id":member_id, "member_name":member["name"], "reserved_on":date.today().isoformat(), "status":"Active"})
        save(RESERVATIONS_FILE,reservations); flash("Reservation placed successfully.", "success")
    return redirect(url_for("home"))

if __name__ == "__main__": app.run(debug=True)
