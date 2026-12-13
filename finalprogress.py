"""
Coffee Shop POS - GUI version (PyQt5 + SQLite)

Features:
  * Menu list (drinks and pastries) loaded from the database
  * Sizes (Small / Medium / Large) and add-ons for drinks
  * Order table with automatic calculation
  * Discounts: Student, PWD, Senior Citizen (20%)
  * Receipt window with a full purchase breakdown
  * Sales Dashboard: today vs yesterday, best-selling products,
    date ranges, transactions list, and the menu database

"""

import os
import sys
import random
import sqlite3
from datetime import datetime, date, timedelta

from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QDialog, QVBoxLayout, QHBoxLayout,
    QGridLayout, QGroupBox, QLabel, QPushButton, QComboBox, QSpinBox,
    QDoubleSpinBox, QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox, QTextEdit, QTabWidget, QDateEdit,
    QLineEdit
)

# ----------------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------------
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "coffee_shop.db")
SHOP_NAME = "BREW & BITE COFFEE SHOP"
PESO = "\u20b1"

SIZE_EXTRA = {"Small": 0.0, "Medium": 10.0, "Large": 20.0}

ADDONS = [
    ("Extra Shot", 25.0),
    ("Whipped Cream", 15.0),
    ("Caramel Syrup", 15.0),
    ("Oat Milk", 30.0),
]

DISCOUNTS = {
    "No Discount": 0.0,
    "Student (20%)": 0.20,
    "PWD (20%)": 0.20,
    "Senior Citizen (20%)": 0.20,
}

DEFAULT_MENU = [
    ("Espresso", "Drink", 80.0),
    ("Americano", "Drink", 90.0),
    ("Cappuccino", "Drink", 110.0),
    ("Cafe Latte", "Drink", 120.0),
    ("Caramel Macchiato", "Drink", 140.0),
    ("Mocha", "Drink", 130.0),
    ("Iced Coffee", "Drink", 100.0),
    ("Matcha Latte", "Drink", 135.0),
    ("Hot Chocolate", "Drink", 110.0),
    ("Butter Croissant", "Pastry", 85.0),
    ("Chocolate Muffin", "Pastry", 75.0),
    ("Cinnamon Roll", "Pastry", 95.0),
    ("Blueberry Cheesecake", "Pastry", 140.0),
    ("Ham and Cheese Sandwich", "Pastry", 120.0),
]


def money(value):
    return f"{value:,.2f}"


# ----------------------------------------------------------------------
# DATABASE
# ----------------------------------------------------------------------
def get_conn():
    return sqlite3.connect(DB_FILE)


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE IF NOT EXISTS menu ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "name TEXT UNIQUE NOT NULL, "
        "category TEXT NOT NULL, "
        "price REAL NOT NULL)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS sales ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "sale_date TEXT NOT NULL, "
        "sale_time TEXT NOT NULL, "
        "customer_type TEXT NOT NULL, "
        "subtotal REAL NOT NULL, "
        "discount REAL NOT NULL, "
        "total REAL NOT NULL)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS sale_items ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "sale_id INTEGER NOT NULL, "
        "product TEXT NOT NULL, "
        "size TEXT NOT NULL, "
        "addons TEXT NOT NULL, "
        "qty INTEGER NOT NULL, "
        "unit_price REAL NOT NULL, "
        "line_total REAL NOT NULL)"
    )
    cur.execute("SELECT COUNT(*) FROM menu")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO menu (name, category, price) VALUES (?, ?, ?)",
            DEFAULT_MENU,
        )
    conn.commit()
    conn.close()


def save_sale(order, customer_type, subtotal, discount, total, when=None):
    """Save one transaction and its items. Returns (sale_id, datetime)."""
    if when is None:
        when = datetime.now()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sales (sale_date, sale_time, customer_type, subtotal, "
        "discount, total) VALUES (?, ?, ?, ?, ?, ?)",
        (when.strftime("%Y-%m-%d"), when.strftime("%H:%M:%S"),
         customer_type, subtotal, discount, total),
    )
    sale_id = cur.lastrowid
    for item in order:
        cur.execute(
            "INSERT INTO sale_items (sale_id, product, size, addons, qty, "
            "unit_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sale_id, item["product"], item["size"],
             ", ".join(item["addons"]), item["qty"], item["unit_price"],
             item["line_total"]),
        )
    conn.commit()
    conn.close()
    return sale_id, when


def compute_totals(subtotal, rate):
    discount = round(subtotal * rate, 2)
    total = round(subtotal - discount, 2)
    return discount, total


# ----------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------
def fill_table(table, headers, rows):
    """Fill a QTableWidget with a list of row tuples (read-only)."""
    table.clear()
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if isinstance(value, float):
                text = money(value)
            else:
                text = str(value)
            item = QTableWidgetItem(text)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            if isinstance(value, (int, float)):
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            table.setItem(r, c, item)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)


def setup_table(table):
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)


def build_receipt(sale_id, when, customer_type, order, subtotal, discount,
                  total, cash, change):
    width = 44

    def line(left, right):
        space = width - len(right)
        return left[:space - 1].ljust(space) + right

    out = []
    out.append(SHOP_NAME.center(width))
    out.append("OFFICIAL RECEIPT".center(width))
    out.append("=" * width)
    out.append(f"Receipt No. : {sale_id:05d}")
    out.append(f"Date        : {when.strftime('%Y-%m-%d')}")
    out.append(f"Time        : {when.strftime('%H:%M:%S')}")
    out.append(f"Customer    : {customer_type}")
    out.append("-" * width)
    out.append(line("ITEM", "AMOUNT"))
    out.append("-" * width)
    for item in order:
        out.append(line(f"{item['qty']}x {item['product']} ({item['size']})",
                        money(item["line_total"])))
        if item["addons"]:
            out.append("    + " + ", ".join(item["addons"]))
        out.append(f"    @ {money(item['unit_price'])} each")
    out.append("-" * width)
    out.append(line("Subtotal", money(subtotal)))
    out.append(line("Discount (" + customer_type.split(" (")[0] + " 20%)"
                        if discount > 0 else "Discount", "-" + money(discount)))
    out.append("=" * width)
    out.append(line("TOTAL", money(total)))
    out.append(line("Cash", money(cash)))
    out.append(line("Change", money(change)))
    out.append("=" * width)
    out.append("Thank you! Please come again.".center(width))
    return "\n".join(out)


# ----------------------------------------------------------------------
# RECEIPT WINDOW
# ----------------------------------------------------------------------
class ReceiptDialog(QDialog):
    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Receipt")
        self.resize(430, 560)
        layout = QVBoxLayout(self)
        box = QTextEdit()
        box.setReadOnly(True)
        box.setFont(QFont("Courier New", 10))
        box.setPlainText(text)
        layout.addWidget(box)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


# ----------------------------------------------------------------------
# SALES DASHBOARD (DATABASE WINDOW)
# ----------------------------------------------------------------------
class DashboardDialog(QDialog):
    def __init__(self, on_menu_changed, parent=None):
        super().__init__(parent)
        self.on_menu_changed = on_menu_changed
        self.setWindowTitle("Sales Dashboard - Owner View")
        self.resize(900, 650)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.build_overview_tab()
        self.build_transactions_tab()
        self.build_menu_tab()

        bottom = QHBoxLayout()
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_all)
        sample_btn = QPushButton("Load Sample Sales Data")
        sample_btn.clicked.connect(self.load_sample_data)
        clear_btn = QPushButton("Clear All Sales")
        clear_btn.clicked.connect(self.clear_sales)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(refresh_btn)
        bottom.addWidget(sample_btn)
        bottom.addWidget(clear_btn)
        bottom.addStretch()
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

        self.apply_preset()
        self.refresh_all()

    # ---------------- Overview tab ----------------
    def build_overview_tab(self):
        tab = QWidget()
        v = QVBoxLayout(tab)

        big = QFont()
        big.setPointSize(13)
        big.setBold(True)

        daily = QGroupBox("Today vs Yesterday")
        g = QGridLayout(daily)
        self.today_title = QLabel("Today")
        self.today_sales = QLabel("-")
        self.today_sales.setFont(big)
        self.today_count = QLabel("-")
        self.yest_title = QLabel("Yesterday")
        self.yest_sales = QLabel("-")
        self.yest_sales.setFont(big)
        self.yest_count = QLabel("-")
        self.diff_label = QLabel("-")
        g.addWidget(self.today_title, 0, 0)
        g.addWidget(self.today_sales, 0, 1)
        g.addWidget(self.today_count, 0, 2)
        g.addWidget(self.yest_title, 1, 0)
        g.addWidget(self.yest_sales, 1, 1)
        g.addWidget(self.yest_count, 1, 2)
        g.addWidget(QLabel("Change"), 2, 0)
        g.addWidget(self.diff_label, 2, 1, 1, 2)
        v.addWidget(daily)

        best = QGroupBox("Best-Selling Product (All Time)")
        b = QVBoxLayout(best)
        self.best_all_label = QLabel("-")
        self.best_all_label.setFont(big)
        b.addWidget(self.best_all_label)
        v.addWidget(best)

        rng = QGroupBox("Sales by Date Range")
        r = QVBoxLayout(rng)
        controls = QHBoxLayout()
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(
            ["Today", "Yesterday", "Last 7 Days", "This Month", "Custom"])
        self.preset_combo.setCurrentText("Last 7 Days")
        self.preset_combo.currentIndexChanged.connect(self.on_preset_changed)
        self.from_edit = QDateEdit()
        self.to_edit = QDateEdit()
        for edit in (self.from_edit, self.to_edit):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
        self.from_edit.dateChanged.connect(self.on_date_edited)
        self.to_edit.dateChanged.connect(self.on_date_edited)
        controls.addWidget(QLabel("Range:"))
        controls.addWidget(self.preset_combo)
        controls.addWidget(QLabel("From:"))
        controls.addWidget(self.from_edit)
        controls.addWidget(QLabel("To:"))
        controls.addWidget(self.to_edit)
        controls.addStretch()
        r.addLayout(controls)

        self.range_summary = QLabel("-")
        self.range_summary.setFont(big)
        r.addWidget(self.range_summary)

        self.best_table = QTableWidget()
        setup_table(self.best_table)
        r.addWidget(self.best_table)
        v.addWidget(rng)

        self.tabs.addTab(tab, "Overview")

    # ---------------- Transactions tab ----------------
    def build_transactions_tab(self):
        tab = QWidget()
        v = QVBoxLayout(tab)
        self.trans_note = QLabel("Transactions in the selected date range")
        v.addWidget(self.trans_note)
        self.trans_table = QTableWidget()
        setup_table(self.trans_table)
        v.addWidget(self.trans_table)
        self.tabs.addTab(tab, "Transactions")

    # ---------------- Menu database tab ----------------
    def build_menu_tab(self):
        tab = QWidget()
        v = QVBoxLayout(tab)
        self.menu_table = QTableWidget()
        setup_table(self.menu_table)
        v.addWidget(self.menu_table)

        form = QHBoxLayout()
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("Item name")
        self.new_category = QComboBox()
        self.new_category.addItems(["Drink", "Pastry"])
        self.new_price = QDoubleSpinBox()
        self.new_price.setRange(1, 100000)
        self.new_price.setDecimals(2)
        self.new_price.setValue(100)
        self.new_price.setPrefix(PESO + " ")
        add_btn = QPushButton("Add Item")
        add_btn.clicked.connect(self.add_menu_item)
        del_btn = QPushButton("Delete Selected Item")
        del_btn.clicked.connect(self.delete_menu_item)
        form.addWidget(self.new_name)
        form.addWidget(self.new_category)
        form.addWidget(self.new_price)
        form.addWidget(add_btn)
        form.addWidget(del_btn)
        v.addLayout(form)

        self.tabs.addTab(tab, "Menu Database")

    # ---------------- Date range logic ----------------
    def apply_preset(self):
        today = date.today()
        choice = self.preset_combo.currentText()
        if choice == "Custom":
            return
        if choice == "Today":
            start, end = today, today
        elif choice == "Yesterday":
            start = end = today - timedelta(days=1)
        elif choice == "Last 7 Days":
            start, end = today - timedelta(days=6), today
        else:  # This Month
            start, end = today.replace(day=1), today
        self.from_edit.blockSignals(True)
        self.to_edit.blockSignals(True)
        self.from_edit.setDate(QDate(start.year, start.month, start.day))
        self.to_edit.setDate(QDate(end.year, end.month, end.day))
        self.from_edit.blockSignals(False)
        self.to_edit.blockSignals(False)

    def on_preset_changed(self):
        self.apply_preset()
        self.refresh_all()

    def on_date_edited(self):
        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentText("Custom")
        self.preset_combo.blockSignals(False)
        self.refresh_all()

    def get_range(self):
        start = self.from_edit.date().toString("yyyy-MM-dd")
        end = self.to_edit.date().toString("yyyy-MM-dd")
        if start > end:
            start, end = end, start
        return start, end

    # ---------------- Refresh ----------------
    def day_totals(self, conn, day):
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*), SUM(total) FROM sales WHERE sale_date = ?",
            (day.strftime("%Y-%m-%d"),),
        )
        count, total = cur.fetchone()
        return count or 0, total or 0.0

    def refresh_all(self):
        conn = get_conn()
        cur = conn.cursor()

        today = date.today()
        yesterday = today - timedelta(days=1)
        t_count, t_total = self.day_totals(conn, today)
        y_count, y_total = self.day_totals(conn, yesterday)

        self.today_title.setText(f"Today ({today.strftime('%Y-%m-%d')})")
        self.today_sales.setText(f"{PESO} {money(t_total)}")
        self.today_count.setText(f"{t_count} transaction(s)")
        self.yest_title.setText(f"Yesterday ({yesterday.strftime('%Y-%m-%d')})")
        self.yest_sales.setText(f"{PESO} {money(y_total)}")
        self.yest_count.setText(f"{y_count} transaction(s)")
        diff = t_total - y_total
        if diff > 0:
            self.diff_label.setText(f"Up {PESO} {money(diff)} compared to yesterday")
        elif diff < 0:
            self.diff_label.setText(f"Down {PESO} {money(-diff)} compared to yesterday")
        else:
            self.diff_label.setText("Same as yesterday")

        # Best seller of all time
        cur.execute(
            "SELECT product, SUM(qty) FROM sale_items "
            "GROUP BY product ORDER BY SUM(qty) DESC LIMIT 1"
        )
        row = cur.fetchone()
        if row:
            self.best_all_label.setText(f"{row[0]}  ({row[1]} sold)")
        else:
            self.best_all_label.setText("No sales yet")

        # Selected date range
        start, end = self.get_range()
        cur.execute(
            "SELECT COUNT(*), SUM(total) FROM sales "
            "WHERE sale_date BETWEEN ? AND ?",
            (start, end),
        )
        count, total = cur.fetchone()
        self.range_summary.setText(
            f"{start} to {end}:  {PESO} {money(total or 0.0)}  "
            f"({count or 0} transaction(s))"
        )

        cur.execute(
            "SELECT product, SUM(qty), SUM(line_total) FROM sale_items "
            "WHERE sale_id IN (SELECT id FROM sales "
            "WHERE sale_date BETWEEN ? AND ?) "
            "GROUP BY product ORDER BY SUM(qty) DESC",
            (start, end),
        )
        best_rows = []
        rank = 1
        for product, qty, revenue in cur.fetchall():
            best_rows.append((rank, product, int(qty), float(revenue)))
            rank += 1
        fill_table(self.best_table,
                   ["Rank", "Product", "Qty Sold", "Sales (before discount)"],
                   best_rows)

        # Transactions
        cur.execute(
            "SELECT id, sale_date, sale_time, customer_type, subtotal, "
            "discount, total FROM sales "
            "WHERE sale_date BETWEEN ? AND ? ORDER BY id DESC",
            (start, end),
        )
        trans_rows = []
        for sid, sdate, stime, ctype, sub, disc, tot in cur.fetchall():
            trans_rows.append((f"{sid:05d}", sdate, stime, ctype,
                               float(sub), float(disc), float(tot)))
        fill_table(self.trans_table,
                   ["Receipt No.", "Date", "Time", "Customer", "Subtotal",
                    "Discount", "Total"],
                   trans_rows)
        self.trans_note.setText(f"Transactions from {start} to {end}")

        # Menu database
        cur.execute("SELECT id, name, category, price FROM menu "
                    "ORDER BY category, name")
        menu_rows = [(r[0], r[1], r[2], float(r[3])) for r in cur.fetchall()]
        fill_table(self.menu_table, ["ID", "Name", "Category", "Price"],
                   menu_rows)
        conn.close()

    # ---------------- Menu editing ----------------
    def add_menu_item(self):
        name = self.new_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing name", "Enter an item name.")
            return
        conn = get_conn()
        try:
            conn.execute(
                "INSERT INTO menu (name, category, price) VALUES (?, ?, ?)",
                (name, self.new_category.currentText(),
                 self.new_price.value()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Duplicate", "That item already exists.")
            conn.close()
            return
        conn.close()
        self.new_name.clear()
        self.refresh_all()
        self.on_menu_changed()

    def delete_menu_item(self):
        row = self.menu_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select item",
                                    "Select a menu item to delete.")
            return
        item_id = int(self.menu_table.item(row, 0).text())
        name = self.menu_table.item(row, 1).text()
        answer = QMessageBox.question(
            self, "Delete item", f"Delete '{name}' from the menu?")
        if answer != QMessageBox.Yes:
            return
        conn = get_conn()
        conn.execute("DELETE FROM menu WHERE id = ?", (item_id,))
        conn.commit()
        conn.close()
        self.refresh_all()
        self.on_menu_changed()

    # ---------------- Sample / clear data ----------------
    def load_sample_data(self):
        answer = QMessageBox.question(
            self, "Load sample data",
            "Add sample sales for the last 7 days (for demo/testing)?")
        if answer != QMessageBox.Yes:
            return
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT name, category, price FROM menu")
        menu = cur.fetchall()
        conn.close()
        if not menu:
            QMessageBox.warning(self, "Empty menu", "The menu is empty.")
            return

        rng = random.Random()
        customer_types = list(DISCOUNTS.keys())
        for days_ago in range(7):
            for _ in range(rng.randint(4, 9)):
                when = datetime.now().replace(hour=rng.randint(7, 20),
                                              minute=rng.randint(0, 59),
                                              second=rng.randint(0, 59),
                                              microsecond=0)
                when = when - timedelta(days=days_ago)
                order = []
                for _ in range(rng.randint(1, 3)):
                    name, category, price = rng.choice(menu)
                    qty = rng.randint(1, 3)
                    if category == "Drink":
                        size = rng.choice(list(SIZE_EXTRA.keys()))
                        unit = price + SIZE_EXTRA[size]
                    else:
                        size = "Regular"
                        unit = price
                    order.append({
                        "product": name, "size": size, "addons": [],
                        "qty": qty, "unit_price": unit,
                        "line_total": unit * qty,
                    })
                ctype = rng.choice(customer_types)
                subtotal = sum(o["line_total"] for o in order)
                discount, total = compute_totals(subtotal, DISCOUNTS[ctype])
                save_sale(order, ctype, subtotal, discount, total, when)
        self.refresh_all()

    def clear_sales(self):
        answer = QMessageBox.question(
            self, "Clear sales",
            "This permanently deletes ALL sales records. Continue?")
        if answer != QMessageBox.Yes:
            return
        conn = get_conn()
        conn.execute("DELETE FROM sale_items")
        conn.execute("DELETE FROM sales")
        conn.commit()
        conn.close()
        self.refresh_all()


# ----------------------------------------------------------------------
# MAIN WINDOW (POINT OF SALE)
# ----------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Coffee Shop POS")
        self.resize(1200, 720)

        self.order = []
        self.menu_rows = []
        self.subtotal = 0.0
        self.discount = 0.0
        self.total = 0.0

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # Header
        header = QHBoxLayout()
        title = QLabel(SHOP_NAME)
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        header.addWidget(title)
        header.addStretch()
        dash_btn = QPushButton("Sales Dashboard")
        dash_btn.clicked.connect(self.open_dashboard)
        header.addWidget(dash_btn)
        root.addLayout(header)

        body = QHBoxLayout()
        root.addLayout(body)
        body.addWidget(self.build_menu_panel(), 5)
        body.addWidget(self.build_order_panel(), 6)

        self.load_menu()
        self.update_totals()

    # ---------------- Left: menu ----------------
    def build_menu_panel(self):
        box = QGroupBox("Menu")
        v = QVBoxLayout(box)

        top = QHBoxLayout()
        top.addWidget(QLabel("Category:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(["All", "Drink", "Pastry"])
        self.category_combo.currentIndexChanged.connect(self.load_menu)
        top.addWidget(self.category_combo)
        top.addStretch()
        v.addLayout(top)

        self.menu_table = QTableWidget()
        setup_table(self.menu_table)
        self.menu_table.itemSelectionChanged.connect(self.on_menu_select)
        v.addWidget(self.menu_table)

        options = QGroupBox("Customize")
        g = QGridLayout(options)
        g.addWidget(QLabel("Size:"), 0, 0)
        self.size_combo = QComboBox()
        for size, extra in SIZE_EXTRA.items():
            self.size_combo.addItem(size)
        g.addWidget(self.size_combo, 0, 1)
        g.addWidget(QLabel("Quantity:"), 0, 2)
        self.qty_spin = QSpinBox()
        self.qty_spin.setRange(1, 50)
        g.addWidget(self.qty_spin, 0, 3)

        self.addon_checks = []
        for i, (name, price) in enumerate(ADDONS):
            cb = QCheckBox(f"{name} (+{PESO}{price:.0f})")
            self.addon_checks.append(cb)
            g.addWidget(cb, 1 + i // 2, (i % 2) * 2, 1, 2)
        v.addWidget(options)

        size_info = QLabel(
            "Size prices: Small +0, Medium +" + f"{SIZE_EXTRA['Medium']:.0f}"
            + ", Large +" + f"{SIZE_EXTRA['Large']:.0f}"
            + "  (pastries have no size or add-ons)")
        size_info.setWordWrap(True)
        v.addWidget(size_info)

        add_btn = QPushButton("Add to Order")
        add_btn.setMinimumHeight(36)
        add_btn.clicked.connect(self.add_to_order)
        v.addWidget(add_btn)
        return box

    # ---------------- Right: order ----------------
    def build_order_panel(self):
        box = QGroupBox("Current Order")
        v = QVBoxLayout(box)

        self.order_table = QTableWidget()
        setup_table(self.order_table)
        v.addWidget(self.order_table)

        btns = QHBoxLayout()
        remove_btn = QPushButton("Remove Selected")
        remove_btn.clicked.connect(self.remove_selected)
        clear_btn = QPushButton("Clear Order")
        clear_btn.clicked.connect(self.clear_order)
        btns.addWidget(remove_btn)
        btns.addWidget(clear_btn)
        btns.addStretch()
        v.addLayout(btns)

        pay = QGridLayout()
        pay.addWidget(QLabel("Customer / Discount:"), 0, 0)
        self.discount_combo = QComboBox()
        self.discount_combo.addItems(list(DISCOUNTS.keys()))
        self.discount_combo.currentIndexChanged.connect(self.update_totals)
        pay.addWidget(self.discount_combo, 0, 1)

        big = QFont()
        big.setPointSize(12)
        big.setBold(True)

        pay.addWidget(QLabel("Subtotal:"), 1, 0)
        self.subtotal_label = QLabel()
        self.subtotal_label.setAlignment(Qt.AlignRight)
        pay.addWidget(self.subtotal_label, 1, 1)

        pay.addWidget(QLabel("Discount:"), 2, 0)
        self.discount_label = QLabel()
        self.discount_label.setAlignment(Qt.AlignRight)
        pay.addWidget(self.discount_label, 2, 1)

        total_title = QLabel("TOTAL:")
        total_title.setFont(big)
        self.total_label = QLabel()
        self.total_label.setFont(big)
        self.total_label.setAlignment(Qt.AlignRight)
        pay.addWidget(total_title, 3, 0)
        pay.addWidget(self.total_label, 3, 1)

        pay.addWidget(QLabel("Cash Received:"), 4, 0)
        self.cash_spin = QDoubleSpinBox()
        self.cash_spin.setRange(0, 1000000)
        self.cash_spin.setDecimals(2)
        self.cash_spin.setPrefix(PESO + " ")
        pay.addWidget(self.cash_spin, 4, 1)
        v.addLayout(pay)

        checkout_btn = QPushButton("Checkout and Print Receipt")
        checkout_btn.setMinimumHeight(40)
        checkout_btn.clicked.connect(self.checkout)
        v.addWidget(checkout_btn)

        self.refresh_order_table()
        return box

    # ---------------- Menu logic ----------------
    def load_menu(self):
        category = self.category_combo.currentText()
        conn = get_conn()
        cur = conn.cursor()
        if category == "All":
            cur.execute("SELECT id, name, category, price FROM menu "
                        "ORDER BY category, name")
        else:
            cur.execute("SELECT id, name, category, price FROM menu "
                        "WHERE category = ? ORDER BY name", (category,))
        self.menu_rows = cur.fetchall()
        conn.close()
        fill_table(self.menu_table, ["Item", "Category", "Price"],
           [(r[1], r[2], PESO + " " + money(float(r[3]))) for r in self.menu_rows])
        self.on_menu_select()

    def on_menu_select(self):
        row = self.menu_table.currentRow()
        is_drink = False
        if 0 <= row < len(self.menu_rows):
            is_drink = self.menu_rows[row][2] == "Drink"
        self.size_combo.setEnabled(is_drink)
        for cb in self.addon_checks:
            cb.setEnabled(is_drink)
            if not is_drink:
                cb.setChecked(False)

    # ---------------- Order logic ----------------
    def add_to_order(self):
        row = self.menu_table.currentRow()
        if row < 0 or row >= len(self.menu_rows):
            QMessageBox.information(self, "Select an item",
                                    "Please select an item from the menu.")
            return
        _, name, category, price = self.menu_rows[row]
        qty = self.qty_spin.value()

        if category == "Drink":
            size = self.size_combo.currentText()
            unit = float(price) + SIZE_EXTRA[size]
            addons = []
            for cb, (addon_name, addon_price) in zip(self.addon_checks, ADDONS):
                if cb.isChecked():
                    addons.append(addon_name)
                    unit += addon_price
        else:
            size = "Regular"
            addons = []
            unit = float(price)

        # Merge with an identical line if one exists
        for item in self.order:
            if (item["product"] == name and item["size"] == size
                    and item["addons"] == addons):
                item["qty"] += qty
                item["line_total"] = item["qty"] * item["unit_price"]
                break
        else:
            self.order.append({
                "product": name, "size": size, "addons": addons,
                "qty": qty, "unit_price": unit, "line_total": unit * qty,
            })

        self.qty_spin.setValue(1)
        for cb in self.addon_checks:
            cb.setChecked(False)
        self.refresh_order_table()

    def refresh_order_table(self):
        rows = []
        for item in self.order:
            rows.append((item["product"], item["size"],
                         ", ".join(item["addons"]) if item["addons"] else "-",
                         item["qty"], float(item["unit_price"]),
                         float(item["line_total"])))
        fill_table(self.order_table,
                   ["Item", "Size", "Add-ons", "Qty", "Unit Price", "Total"],
                   rows)
        self.update_totals()

    def remove_selected(self):
        row = self.order_table.currentRow()
        if row < 0 or row >= len(self.order):
            QMessageBox.information(self, "Select a line",
                                    "Select an order line to remove.")
            return
        del self.order[row]
        self.refresh_order_table()

    def clear_order(self):
        self.order = []
        self.cash_spin.setValue(0)
        self.refresh_order_table()

    def update_totals(self):
        self.subtotal = round(sum(i["line_total"] for i in self.order), 2)
        rate = DISCOUNTS[self.discount_combo.currentText()]
        self.discount, self.total = compute_totals(self.subtotal, rate)
        self.subtotal_label.setText(f"{PESO} {money(self.subtotal)}")
        self.discount_label.setText(f"- {PESO} {money(self.discount)}")
        self.total_label.setText(f"{PESO} {money(self.total)}")

    # ---------------- Checkout ----------------
    def checkout(self):
        if not self.order:
            QMessageBox.warning(self, "Empty order",
                                "Add at least one item before checkout.")
            return
        cash = self.cash_spin.value()
        if cash < self.total:
            QMessageBox.warning(
                self, "Not enough cash",
                f"Cash received must be at least {PESO} {money(self.total)}.")
            return
        change = round(cash - self.total, 2)
        customer = self.discount_combo.currentText()

        try:
            sale_id, when = save_sale(self.order, customer, self.subtotal,
                                      self.discount, self.total)
        except sqlite3.Error as err:
            QMessageBox.critical(self, "Database error",
                                 f"Could not save the sale:\n{err}")
            return

        text = build_receipt(sale_id, when, customer, self.order,
                             self.subtotal, self.discount, self.total,
                             cash, change)
        ReceiptDialog(text, self).exec_()
        self.clear_order()
        self.discount_combo.setCurrentIndex(0)

    # ---------------- Dashboard ----------------
    def open_dashboard(self):
        dlg = DashboardDialog(self.load_menu, self)
        dlg.exec_()


# ----------------------------------------------------------------------
# PROGRAM START
# ----------------------------------------------------------------------
def main():
    init_db()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()