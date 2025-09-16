import os
import re
import asyncio
from collections import defaultdict
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

# ======= CONFIGURA AQUÍ =======
BOT_TOKEN = 8336016175:AAGSJ6JJPWPS-0eW-cAo-Y1ipUYpnjKnE9M  # Token desde Secrets de Replit
CANAL_ID = -1003038149800  # Reemplaza con tu canal ID real
RESUME_DELAY = 600  # Tiempo en segundos antes del resumen
# ==============================

# Diccionario para acumular alertas temporalmente
instances = defaultdict(list)
pending_summary = False

# Expresión regular para capturar instancia y estado
regex_alerta = re.compile(r"\[(.*?)\]\s*\[(.*?)\]")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global pending_summary

    # Si viene de canal privado → channel_post
    if update.channel_post:
        texto = update.channel_post.text
    elif update.message:
        texto = update.message.text
    else:
        return

    if not texto:
        return

    match = regex_alerta.search(texto)
    if not match:
        return

    instancia, estado = match.groups()
    instances[instancia].append(estado)

    # Marcar que hay un resumen pendiente
    if not pending_summary:
        pending_summary = True
        asyncio.create_task(schedule_summary(context))


async def schedule_summary(context: ContextTypes.DEFAULT_TYPE):
    global pending_summary
    await asyncio.sleep(RESUME_DELAY)

    resumen = generar_resumen()
    if resumen:
        await context.bot.send_message(chat_id=CANAL_ID, text=resumen)

    # Limpiar estados
    instances.clear()
    pending_summary = False


def generar_resumen():
    if not instances:
        return None

    total = len(instances)
    levantadas = sum(1 for estados in instances.values()
                     if any("Up" in e for e in estados))
    caidas = total - levantadas

    return (f"📊 Resumen automático:\n"
            f"- Total de instancias: {total}\n"
            f"- ✅ Levantadas: {levantadas}\n"
            f"- ❌ Faltan por levantar: {caidas}")


if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # Escuchar mensajes en el canal
    app.add_handler(
        MessageHandler(filters.Chat(CANAL_ID) & filters.TEXT, handle_message))
    app.add_handler(
        MessageHandler(filters.UpdateType.CHANNEL_POST, handle_message))

    print("🤖 Bot escuchando...")
    app.run_polling()
