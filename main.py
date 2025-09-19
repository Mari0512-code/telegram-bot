import os
import re
import json
import asyncio
import threading
from collections import defaultdict
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

# ======= CONFIGURA AQUÍ =======
BOT_TOKEN = os.environ["BOT_TOKEN"]  # Token desde Replit Secrets
CANAL_ID = -1003038149800  # Reemplaza con tu canal ID real
RESUME_DELAY = 600  # Tiempo en segundos antes del resumen
INSTANCIAS_FILE = "instancias.json"  # Archivo donde se guardan todas las instancias vistas
# ==============================

instances = defaultdict(list)
pending_summary = False
regex_alerta = re.compile(r"\[(.*?)\]\s*\[(.*?)\]")

# ============================== Flask server ==============================
app_flask = Flask(__name__)


@app_flask.route("/")
def home():
    return "🤖 Bot de monitoreo activo!"


def run_flask():
    port = int(os.environ.get(
        "PORT", 8080))  # Replit asigna la URL pública usando esta variable
    app_flask.run(host="0.0.0.0", port=port)


# ============================== Instancias ==============================
def load_known_instances():
    if not os.path.exists(INSTANCIAS_FILE):
        return set()
    with open(INSTANCIAS_FILE, "r") as f:
        return set(json.load(f))


def save_known_instances(instancias):
    with open(INSTANCIAS_FILE, "w") as f:
        json.dump(sorted(list(instancias)), f, indent=2)


known_instances = load_known_instances()


# ============================== Handlers ==============================
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global pending_summary, known_instances

    texto = None
    if update.channel_post:
        texto = update.channel_post.text
    elif update.message:
        texto = update.message.text

    if not texto:
        return

    match = regex_alerta.search(texto)
    if not match:
        return

    instancia, estado = match.groups()
    instances[instancia].append(estado)

    if instancia not in known_instances:
        known_instances.add(instancia)
        save_known_instances(known_instances)

    if not pending_summary:
        pending_summary = True
        asyncio.create_task(schedule_summary(context))


async def schedule_summary(context: ContextTypes.DEFAULT_TYPE):
    global pending_summary
    await asyncio.sleep(RESUME_DELAY)

    resumen = generar_resumen()
    if resumen:
        await context.bot.send_message(chat_id=CANAL_ID, text=resumen)

    instances.clear()
    pending_summary = False


def generar_resumen():
    if not known_instances:
        return None

    total = len(known_instances)
    levantadas = sum(1 for inst in known_instances
                     if inst in instances and any("Up" in e
                                                  for e in instances[inst]))
    caidas = total - levantadas

    return (f"📊 Resumen automático:\n"
            f"- Total de instancias conocidas: {total}\n"
            f"- ✅ Levantadas ahora: {levantadas}\n"
            f"- ❌ Faltan por levantar: {caidas}")


# ============================== Main ==============================
if __name__ == "__main__":
    # Hilo separado para Flask
    threading.Thread(target=run_flask).start()

    # Bot de Telegram
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(
        MessageHandler(filters.Chat(CANAL_ID) & filters.TEXT, handle_message))
    app.add_handler(
        MessageHandler(filters.UpdateType.CHANNEL_POST, handle_message))

    print("🤖 Bot escuchando y Flask corriendo en /")
    app.run_polling()
