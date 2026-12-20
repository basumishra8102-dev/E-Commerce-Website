import sqlite3
import json

from app import app, mail, DATABASE
from flask_mail import Message


def send_abandoned_cart_reminders():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        # Find carts abandoned for at least 30 minutes.
        customers = connection.execute("""
            SELECT
                abandoned_carts.id,
                abandoned_carts.customer_id,
                abandoned_carts.cart_data,
                users.name,
                users.email
            FROM abandoned_carts
            JOIN users
                ON users.id = abandoned_carts.customer_id
            WHERE abandoned_carts.status = 'Pending'
              AND abandoned_carts.reminder_sent_at IS NULL
              AND abandoned_carts.last_updated
                  <= datetime('now', '-30 minutes')
              AND users.is_blocked = 0
        """).fetchall()

        sent_count = 0

        for customer in customers:

            try:
                cart = json.loads(customer["cart_data"])

                if not isinstance(cart, list) or not cart:
                    continue

                total = 0
                product_details = []

                for item in cart:
                    name = item["name"]
                    quantity = int(item["quantity"])
                    price = float(item["price"])

                    subtotal = price * quantity
                    total += subtotal

                    product_details.append(
                        f"{name} - Quantity: {quantity} "
                        f"- Subtotal: Rs. {subtotal:.2f}"
                    )

                message = Message(
                    subject="You left some products in your cart!",
                    recipients=[customer["email"]],
                    body=(
                        f"Hello {customer['name']},\n\n"
                        "You have some products waiting in your cart.\n\n"
                        "Your cart details:\n"
                        + "\n".join(product_details)
                        + f"\n\nTotal: Rs. {total:.2f}\n\n"
                        "Visit our website to complete your order.\n\n"
                        "Thank you!"
                    )
                )

                mail.send(message)

                connection.execute("""
                    UPDATE abandoned_carts
                    SET status = 'Email Sent',
                        reminder_sent_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (customer["id"],))

                connection.commit()
                sent_count += 1

                print(
                    f"Reminder sent to {customer['email']}"
                )

            except Exception:
                connection.rollback()
                app.logger.exception(
                    "Failed to send abandoned cart reminder"
                )

        print(f"Total reminders sent: {sent_count}")

    finally:
        connection.close()


if __name__== "__main__":

 with app.app_context():
        send_abandoned_cart_reminders()