
import os
import csv
import json
import asyncio

from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)


# ---------------- CONFIGURATION ----------------

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

MODEL = "openai/gpt-oss-20b"

BAKERY_FILE = BASE_DIR / "bakery.csv"
ORDERS_FILE = BASE_DIR / "orders.csv"

print(BAKERY_FILE)


# ---------------- LANGCHAIN MODEL ----------------

llm = ChatGroq(
    model=MODEL,
    api_key=GROQ_API_KEY,
    temperature=0.2
)

parser = JsonOutputParser()


# ---------------- CSV OPERATIONS ----------------

def load_bakery():

    with open(
        BAKERY_FILE,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


def save_order(order):

    fieldnames = [
        "order_id",
        "telegram_user_id",
        "product",
        "quantity",
        "unit",
        "total",
        "status",
        "created_at"
    ]

    file_exists = ORDERS_FILE.exists()

    with open(
        ORDERS_FILE,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        if not file_exists or ORDERS_FILE.stat().st_size == 0:
            writer.writeheader()

        writer.writerow(order)


def load_orders():

    if not ORDERS_FILE.exists():
        return []

    with open(
        ORDERS_FILE,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


# ---------------- BAKERY OPERATIONS ----------------

def format_menu():

    products = load_bakery()

    result = "SWEET CRAVINGS BAKERY\n"
    result += "Our Available Products\n\n"

    for product in products:

        if product["available"].lower() == "true":

            result += (
                f"{product['name']}\n"
                f"Category: {product['category']}\n"
                f"Price: ₹{product['price']} "
                f"per {product['unit']}\n\n"
            )

    return result


def place_order(product_name, quantity, user_id):

    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, int)
        or not 1 <= quantity <= 100
    ):
        return "Please provide a quantity between 1 and 100."

    if not isinstance(product_name, str) or not product_name.strip():
        return "Please specify a valid product."

    products = load_bakery()

    product = next(
        (
            item for item in products
            if item["name"].strip().lower()
            == product_name.strip().lower()
        ),
        None
    )

    if not product:
        return "Sorry, this product is not available."

    if product["available"].lower() != "true":
        return "Sorry, this product is currently unavailable."

    price = float(product["price"])
    total = price * quantity

    existing_orders = load_orders()

    order_id = max(
        (
            int(order["order_id"])
            for order in existing_orders
        ),
        default=0
    ) + 1

    order = {
        "order_id": order_id,
        "telegram_user_id": user_id,
        "product": product["name"],
        "quantity": quantity,
        "unit": product["unit"],
        "total": f"{total:.2f}",
        "status": "pending",
        "created_at": datetime.now().isoformat()
    }

    save_order(order)

    return (
        "ORDER PLACED SUCCESSFULLY!\n\n"
        f"Order ID: {order_id}\n"
        f"Product: {product['name']}\n"
        f"Quantity: {quantity} {product['unit']}\n"
        f"Price: ₹{price}\n"
        f"Total: ₹{total:.2f}\n"
        "Status: Pending"
    )


# ---------------- LANGCHAIN PROMPT ----------------

prompt = ChatPromptTemplate.from_messages([

    (
        "system",
        """
        You are an intelligent bakery assistant
        for Sweet Cravings Bakery.

        Available products:
        {products}

        Your responsibilities:

        1. Answer questions about bakery products.
        2. Explain product prices.
        3. Help customers select products.
        4. Understand customer order requests.
        5. Never invent product names or prices.
        6. Never confirm an order yourself.
        7. Never claim an order was saved.
        8. Ask for clarification if information is missing.

        Return a JSON object with this structure:

        {{
            "intent": "chat",
            "product": null,
            "quantity": 0,
            "message": "Your response"
        }}

        Supported intents:

        chat:
            Normal conversations and questions.

        menu:
            When the customer asks for the menu.

        place_order:
            When the customer clearly requests an order.

        For place_order:
            - Extract the exact product name.
            - Extract quantity as an integer.
            - If product or quantity is unclear,
              ask the customer for clarification.
            - Never assume missing quantities.

        Return only valid JSON.
        """
    ),

    (
        "human",
        "{user_message}"
    )

])


# ---------------- LANGCHAIN CHAIN ----------------

bakery_chain = prompt | llm | parser


def get_ai_response(user_message):

    products = load_bakery()

    available_products = [
        product for product in products
        if product["available"].lower() == "true"
    ]

    result = bakery_chain.invoke({

        "products": json.dumps(
            available_products,
            indent=2
        ),

        "user_message": user_message

    })

    return result


# ---------------- TELEGRAM COMMANDS ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    message = (
        "Welcome to Sweet Cravings Bakery!\n\n"
        "I am your AI bakery assistant.\n\n"
        "You can ask me about our products, "
        "check prices and place orders.\n\n"
        "Commands:\n"
        "/start - Start the bot\n"
        "/menu - View bakery menu\n"
        "/help - Help information\n"
        "/myorders - View your orders"
    )

    await update.message.reply_text(message)


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(format_menu())


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    message = (
        "How can I help you?\n\n"
        "Examples:\n"
        "1. What cakes are available?\n"
        "2. What is the price of chocolate cake?\n"
        "3. I want 2 chocolate brownies.\n"
        "4. Show me your bakery menu.\n\n"
        "Use /menu to view all products."
    )

    await update.message.reply_text(message)


async def my_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = str(update.effective_user.id)

    orders = load_orders()

    user_orders = [
        order for order in orders
        if order["telegram_user_id"] == user_id
    ]

    if not user_orders:

        await update.message.reply_text(
            "You haven't placed any orders yet."
        )

        return

    result = "YOUR ORDERS\n\n"

    for order in user_orders:

        result += (
            f"Order ID: {order['order_id']}\n"
            f"Product: {order['product']}\n"
            f"Quantity: {order['quantity']}\n"
            f"Total: ₹{order['total']}\n"
            f"Status: {order['status']}\n\n"
        )

    await update.message.reply_text(result)


# ---------------- MESSAGE HANDLER ----------------

async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_message = update.message.text

    user_id = update.effective_user.id

    await update.message.reply_text(
        "Let me check that for you..."
    )

    try:

        result = await asyncio.to_thread(
            get_ai_response,
            user_message
        )

        intent = result.get("intent")

        message = result.get(
            "message",
            "How can I help you?"
        )

        if intent == "menu":

            response = format_menu()

            await update.message.reply_text(response)

        elif intent == "place_order":

            product = result.get("product")

            quantity = result.get("quantity")

            if (
                not isinstance(product, str)
                or not product.strip()
                or isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity <= 0
            ):

                await update.message.reply_text(message)

                return

            response = await asyncio.to_thread(
                place_order,
                product,
                quantity,
                user_id
            )

            await update.message.reply_text(response)

        else:

            await update.message.reply_text(message)

    except Exception as error:

        print("Error:", error)

        await update.message.reply_text(
            "Something went wrong. Please try again."
        )


# ---------------- MAIN APPLICATION ----------------

def main():

    if not TELEGRAM_TOKEN or not GROQ_API_KEY:

        raise ValueError(
            "Missing TELEGRAM_BOT_TOKEN or GROQ_API_KEY in .env"
        )

    if not BAKERY_FILE.exists():

        raise FileNotFoundError("bakery.csv not found.")

    app = Application.builder().token(
        TELEGRAM_TOKEN
    ).build()

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("menu", menu)
    )

    app.add_handler(
        CommandHandler("help", help_command)
    )

    app.add_handler(
        CommandHandler("myorders", my_orders)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    print("Sweet Cravings LangChain Bakery Bot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()
