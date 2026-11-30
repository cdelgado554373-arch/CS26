# finalproject.py
# Coffee Shop POS System - run this file to start the program.

# ===== PART 1: DATA, CALCULATIONS, RECEIPT, AND FILE HANDLING =====

import json
import datetime

SALES_FILE = "sales.json"

# Tuples: values that never change
SIZES = ("Small", "Medium", "Large")
RECORD_FIELDS = ("order_no", "date", "items", "total", "payment", "change")

# Dictionaries: prices and menu
SIZE_SURCHARGE = {"Small": 0, "Medium": 10, "Large": 20}
ADD_ONS = {"Extra Shot": 25, "Syrup": 15, "Whipped Cream": 15}
MENU = {
    "D01": {"name": "Americano", "category": "drink", "price": 80},
    "D02": {"name": "Cafe Latte", "category": "drink", "price": 110},
    "D03": {"name": "Caramel Macchiato", "category": "drink", "price": 130},
    "P01": {"name": "Butter Croissant", "category": "pastry", "price": 75},
    "P02": {"name": "Blueberry Muffin", "category": "pastry", "price": 65},
}


def add_to_order(order, code, quantity, size, addons):
    """Check one order line and add it to the order list."""
    if code not in MENU:
        raise ValueError("Item code not found")
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")

    item = MENU[code]
    unit_price = item["price"]

    if item["category"] == "drink":
        if size not in SIZES:
            raise ValueError("Size must be Small, Medium, or Large")
        unit_price = unit_price + SIZE_SURCHARGE[size]
        for addon in addons:
            if addon not in ADD_ONS:
                raise ValueError("Unknown add-on: " + addon)
            unit_price = unit_price + ADD_ONS[addon]
    else:
        # pastries have no size or add-ons
        if size != "" or len(addons) > 0:
            raise ValueError("Pastries have no size or add-ons")

    line = {
        "code": code,
        "name": item["name"],
        "size": size,
        "addons": addons,
        "quantity": quantity,
        "unit_price": unit_price,
    }
    order.append(line)


def order_total(order):
    """Add up (quantity x unit price) for every line in the order."""
    total = 0
    for line in order:
        total = total + line["quantity"] * line["unit_price"]
    return total


def compute_change(total, payment):
    """Return the change. A payment smaller than the total is not allowed."""
    if payment < total:
        raise ValueError("Payment is insufficient")
    return round(payment - total, 2)


def record_sale(sales, order, payment, change):
    """Build one sale record and add it to the sales list."""
    record = {
        "order_no": len(sales) + 1,
        "date": str(datetime.date.today()),
        "items": order,
        "total": order_total(order),
        "payment": payment,
        "change": change,
    }
    sales.append(record)
    return record


def sales_total(sales):
    """Add up the total of every saved sale."""
    total = 0
    for record in sales:
        total = total + record["total"]
    return total


def print_receipt(record):
    """Print the itemized receipt for one sale."""
    print("========================================")
    print("          COFFEE SHOP POS RECEIPT")
    print("========================================")
    print("Order No:", record["order_no"])
    print("Date:", record["date"])
    print("----------------------------------------")
    for line in record["items"]:
        name = line["name"]
        if line["size"] != "":
            name = name + " (" + line["size"] + ")"
        amount = line["quantity"] * line["unit_price"]
        print(f"{line['quantity']} x {name} - {amount:.2f}")
        if len(line["addons"]) > 0:
            print("    + " + ", ".join(line["addons"]))
    print("----------------------------------------")
    print(f"TOTAL:  {record['total']:.2f}")
    print(f"CASH:   {record['payment']:.2f}")
    print(f"CHANGE: {record['change']:.2f}")
    print("========================================")
    print("Thank you! Please come again.")


def print_sales_record(sales):
    """Print every saved sale and the running total."""
    if len(sales) == 0:
        print("No sales recorded yet.")
        return
    print("--- SALES RECORD ---")
    for record in sales:
        print(f"Order {record['order_no']} | {record['date']} | PHP {record['total']:.2f}")
    print(f"Orders: {len(sales)} | Total sales: PHP {sales_total(sales):.2f}")


def save_sales(sales):
    """Write all sales to the JSON text file."""
    file = open(SALES_FILE, "w")
    json.dump(sales, file, indent=2)
    file.close()


def load_sales():
    """Read the saved sales. A missing file gives an empty list."""
    try:
        file = open(SALES_FILE, "r")
    except FileNotFoundError:
        return []
    text = file.read()
    file.close()

    # A damaged file makes json.loads raise an error (a kind of ValueError)
    records = json.loads(text)

    if type(records) != list:
        raise ValueError("Sales file must contain a list")
    for record in records:
        for field in RECORD_FIELDS:
            if field not in record:
                raise ValueError("A record is missing: " + field)
    return records

# ===== PART 2: USER INTERFACE (MENUS AND ORDERS) =====
def show_menu():
    print()
    print("--- MENU ---")
    for code in MENU:
        item = MENU[code]
        print(f"{code}  {item['name']}  PHP {item['price']:.2f}  ({item['category']})")
    print("Sizes (drinks only):")
    for size in SIZES:
        print(f"  {size} (+{SIZE_SURCHARGE[size]})")
    print("Add-ons (drinks only):")
    for addon in ADD_ONS:
        print(f"  {addon} (+{ADD_ONS[addon]})")


def take_order():
    """Ask for items until the cashier presses Enter on an empty code."""
    order = []
    while True:
        code = input("Item code (press Enter to finish): ").strip().upper()
        if code == "":
            break
        if code not in MENU:
            print("Invalid entry: item code not found")
            continue

        try:
            quantity = int(input("Quantity: "))
        except ValueError:
            print("Invalid entry: quantity must be a whole number")
            continue

        size = ""
        addons = []
        if MENU[code]["category"] == "drink":
            size = input("Size (Small/Medium/Large): ").strip().title()
            raw = input("Add-ons, separated by commas (Enter for none): ")
            if raw.strip() != "":
                for text in raw.split(","):
                    addons.append(text.strip().title())

        try:
            add_to_order(order, code, quantity, size, addons)
            print("Added.")
        except ValueError as error:
            print("Invalid entry:", error)
    return order


def checkout(order, sales):
    """Ask for payment, print the receipt, and save the sale."""
    total = order_total(order)
    print(f"Total due: PHP {total:.2f}")

    while True:
        raw = input("Cash received (press Enter to cancel): ").strip()
        if raw == "":
            print("Order cancelled.")
            return
        try:
            payment = float(raw)
        except ValueError:
            print("Invalid entry: cash must be a number")
            continue
        try:
            change = compute_change(total, payment)
            break
        except ValueError as error:
            print("Invalid entry:", error)

    record = record_sale(sales, order, payment, change)
    print_receipt(record)
    save_sales(sales)
    print(f"Running total: {len(sales)} order(s), PHP {sales_total(sales):.2f}")


def main():
    try:
        sales = load_sales()
    except ValueError as error:
        print("Could not read the sales file:", error)
        print("Fix or delete sales.json, then run the program again.")
        return

    while True:
        print()
        print("1. View menu")
        print("2. New order")
        print("3. View sales record")
        print("4. Exit")
        choice = input("Choose: ").strip()

        if choice == "1":
            show_menu()
        elif choice == "2":
            order = take_order()
            if len(order) > 0:
                checkout(order, sales)
            else:
                print("No items ordered.")
        elif choice == "3":
            print_sales_record(sales)
        elif choice == "4":
            print("Goodbye!")
            break
        else:
            print("Please choose 1-4.")


main()

#need to add:

#must have discounts; such as senior citizen discounts, student discounts, pwd discounts, and VAT 12%
#transaction (calculating the price)
#new order method; it must show the previous order and the new order that will be added, then the total and can proceed to the payment or maybe still add order.
#view sales record, must show graphs or whatever, to track the daily's (order in a day or specific range of time) 

