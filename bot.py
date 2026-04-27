import logging
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ConversationHandler,
    ContextTypes,
)
import database
import config
from datetime import datetime

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Seller Registration States
REGISTER_NAME, REGISTER_PHONE = range(2)

# Order States
ORDER_FRONT, ORDER_BACK, ORDER_QR, ORDER_OPERATOR, ORDER_LOCATION = range(2, 7)

# Custom decorator to check admin
def admin_only(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        if update.effective_user.id != config.ADMIN_ID:
            await update.message.reply_text("⛔ Bu buyruq faqat admin uchun.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapper

def init():
    database.init_db()

# ==================== SELLER COMMANDS ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.message.from_user.id
    seller = database.get_seller_by_tg_id(user_id)
    
    if seller:
        await update.message.reply_text(
            f"👋 Assalomu alaykum, {seller['full_name']}! (Sotuvchi ID: {seller['seller_id']})\n"
            "Yangi SIM karta ulash uchun /yangi buyrug'ini bering yoki 'Yangi SIM' deb yozing."
        )
        return ConversationHandler.END
    
    await update.message.reply_text(
        "👋 Assalomu alaykum! SIM karta registratsiya botiga xush kelibsiz.\n\n"
        "Iltimos, ism va familiyangizni kiriting:"
    )
    return REGISTER_NAME

async def register_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['full_name'] = update.message.text
    
    contact_keyboard = KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)
    custom_keyboard = [[contact_keyboard]]
    reply_markup = ReplyKeyboardMarkup(custom_keyboard, resize_keyboard=True, one_time_keyboard=True)
    
    await update.message.reply_text(
        "Rahmat! Endi telefon raqamingizni yuboring (yoki pastdagi tugmani bosing):",
        reply_markup=reply_markup
    )
    return REGISTER_PHONE

async def register_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.contact:
        phone = update.message.contact.phone_number
    else:
        phone = update.message.text

    full_name = context.user_data.get('full_name', 'Unknown')
    user_id = update.message.from_user.id
    
    seller_id = database.create_seller(user_id, full_name, phone)
    
    await update.message.reply_text(
        f"✅ Siz muvaffaqiyatli ro'yxatdan o'tdingiz!\n\n"
        f"Sizning ID raqamingiz: <b>{seller_id}</b>\n\n"
        f"Yangi SIM karta buyurtma qilish uchun /yangi buyrug'ini ishlating.",
        parse_mode='HTML',
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Amal bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END

async def new_order_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.message.from_user.id
    seller = database.get_seller_by_tg_id(user_id)
    
    if not seller:
        await update.message.reply_text("⚠️ Siz ro'yxatdan o'tmagansiz. Iltimos, /start buyrug'ini bering.")
        return ConversationHandler.END
        
    await update.message.reply_text(
        "Yangi buyurtma boshlandi.\n\n"
        "Mijoz pasportining <b>OLD</b> tomonini rasm qilib yuboring 📸",
        parse_mode='HTML'
    )
    return ORDER_FRONT

async def order_front(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.photo:
        context.user_data['passport_front'] = f"photo:{update.message.photo[-1].file_id}"
    elif update.message.document:
        context.user_data['passport_front'] = f"document:{update.message.document.file_id}"
    else:
        await update.message.reply_text("Iltimos, pasportning OLD tomoni rasmini yoki faylini yuboring.")
        return ORDER_FRONT
        
    await update.message.reply_text("✅ Qabul qilindi. Saqlandi.\n\nEndi pasportning <b>ORQA</b> tomonini yuboring 📸 (yoki PDF)", parse_mode='HTML')
    return ORDER_BACK

async def order_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.photo:
        context.user_data['passport_back'] = f"photo:{update.message.photo[-1].file_id}"
    elif update.message.document:
        context.user_data['passport_back'] = f"document:{update.message.document.file_id}"
    else:
        await update.message.reply_text("Iltimos, pasportning ORQA tomoni rasmini yoki faylini yuboring.")
        return ORDER_BACK
        
    await update.message.reply_text("✅ Qabul qilindi. Saqlandi.\n\nSIM kartaning <b>QR kodini (shtrix kodini)</b> yuboring 📸 (yoki PDF)", parse_mode='HTML')
    return ORDER_QR

async def order_qr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.photo:
        context.user_data['sim_qr'] = f"photo:{update.message.photo[-1].file_id}"
    elif update.message.document:
        context.user_data['sim_qr'] = f"document:{update.message.document.file_id}"
    else:
        await update.message.reply_text("Iltimos, SIM kartaning QR kodi rasmini yoki faylini yuboring.")
        return ORDER_QR
        
    context.user_data['sim_qr_saved'] = True
    
    keyboard = [
        [KeyboardButton("Beeline"), KeyboardButton("Ucell")],
        [KeyboardButton("Uzmobile"), KeyboardButton("Mobiuz")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
    
    await update.message.reply_text("✅ Qabul qilindi. Saqlandi.\n\nQaysi operator? (Beeline/Ucell/Uzmobile/Mobiuz)", reply_markup=reply_markup)
    return ORDER_OPERATOR

async def order_operator(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    operator = update.message.text
    valid_operators = ["Beeline", "Ucell", "Uzmobile", "Mobiuz"]
    
    if operator not in valid_operators:
        await update.message.reply_text("Iltimos, quyidagilardan birini tanlang: Beeline, Ucell, Uzmobile, Mobiuz.")
        return ORDER_OPERATOR
        
    context.user_data['operator'] = operator
    
    # Prompt for location
    location_btn = KeyboardButton(text="📍 Lokatsiyani yuborish", request_location=True)
    reply_markup = ReplyKeyboardMarkup([[location_btn]], resize_keyboard=True, one_time_keyboard=True)
    
    await update.message.reply_text(
        "✅ Qabul qilindi. Saqlandi.\n\n"
        "Oxirgi qadam: SIM karta ulangan do'kon manzili (lokatsiyasi) yoki nomini yuboring. "
        "(Tugmani bosib lokatsiya yuborishingiz yoki matn ko'rinishida yozishingiz mumkin)",
        reply_markup=reply_markup
    )
    return ORDER_LOCATION

async def order_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.location:
        location = f"{update.message.location.latitude},{update.message.location.longitude}"
    else:
        location = update.message.text

    operator = context.user_data['operator']
    user_id = update.message.from_user.id
    
    # Save to db
    order_number = database.create_order(
        seller_tg_id=user_id,
        passport_front=context.user_data['passport_front'],
        passport_back=context.user_data['passport_back'],
        sim_qr=context.user_data['sim_qr'],
        operator=operator,
        location=location
    )
    
    if not order_number:
        await update.message.reply_text("⚠️ Xatolik yuz berdi. Iltimos qaytadan urinib ko'ring.", reply_markup=ReplyKeyboardRemove())
        return ConversationHandler.END
        
    price = database.get_price()
    date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    await update.message.reply_text(
        f"✅ Buyurtma <b>{order_number}</b> qabul qilindi!\n"
        f"📋 Operator: {operator}\n"
        f"📅 Sana: {date_str}\n"
        f"💰 Narx: {price} so'm\n\n"
        "Paynetchi tekshirib, tasdiqlaydi.",
        parse_mode='HTML',
        reply_markup=ReplyKeyboardRemove()
    )
    
    # Notify Admin
    if config.ADMIN_ID:
        admin_text = (
            f"🆕 <b>YANGI BUYURTMA: {order_number}</b>\n"
            f"Operator: {operator}\n"
            f"Manzil/Lokatsiya: {location}\n"
            f"Narxi: {price} so'm\n"
            f"Tasdiqlash uchun: <code>/tasdiqlash {order_number}</code>\n"
            f"Rad etish uchun: <code>/rad {order_number} [sabab]</code>"
        )
        try:
            # Send photos/documents to admin
            for key, caption in [('passport_front', 'Pasport OLD'), ('passport_back', 'Pasport ORQA'), ('sim_qr', 'SIM QR')]:
                f_data = context.user_data[key]
                f_type, f_id = f_data.split(':', 1)
                if f_type == 'photo':
                    await context.bot.send_photo(chat_id=config.ADMIN_ID, photo=f_id, caption=caption)
                else:
                    await context.bot.send_document(chat_id=config.ADMIN_ID, document=f_id, caption=caption)
            await context.bot.send_message(chat_id=config.ADMIN_ID, text=admin_text, parse_mode='HTML')
        except Exception as e:
            logger.error(f"Failed to notify admin: {e}")

    context.user_data.clear()
    return ConversationHandler.END

async def statistika(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    seller = database.get_seller_by_tg_id(user_id)
    
    if not seller:
        await update.message.reply_text("Siz ro'yxatdan o'tmagansiz.")
        return
        
    stats = database.get_seller_statistics(user_id)
    if not stats:
        await update.message.reply_text("Statistika mavjud emas.")
        return
        
    price = database.get_price()
    month_name = datetime.now().strftime("%B %Y")
    
    text = (
        f"📊 Sizning <b>{month_name}</b> statistikangiz:\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"📱 Jami ulangan SIM kartalar: {stats['total']}\n"
        f"✅ Tasdiqlangan: {stats['approved']}\n"
        f"❌ Rad etilgan: {stats['rejected']}\n"
        f"⏳ Kutilmoqda: {stats['pending']}\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Har bir SIM karta narxi: {price} so'm\n"
        f"💵 Jami daromad: {stats['total_earned']} so'm\n"
        f"━━━━━━━━━━━━━━━━━━━"
    )
    await update.message.reply_text(text, parse_mode='HTML')

async def yordam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📖 <b>Buyruqlar:</b>\n"
        "/start — Ro'yxatdan o'tish\n"
        "/yangi — Yangi SIM karta buyurtmasi\n"
        "/statistika — Mening oylik statistikam\n"
        "/yordam — Yordam"
    )
    await update.message.reply_text(text, parse_mode='HTML')

# ==================== ADMIN COMMANDS ====================

@admin_only
async def set_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = int(context.args[0])
        database.set_price(price)
        await update.message.reply_text(f"✅ Bitta SIM karta narxi {price} so'm qilib belgilandi.")
    except (IndexError, ValueError):
        await update.message.reply_text("Iltimos, narxni to'g'ri kiriting: /narx 15000")

@admin_only
async def tasdiqlash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        order_number = context.args[0]
        if not order_number.startswith("#"):
            order_number = "#" + order_number
    except IndexError:
        await update.message.reply_text("Iltimos, buyurtma raqamini kiriting: /tasdiqlash #0001")
        return
        
    order = database.get_order_by_number(order_number)
    if not order:
        await update.message.reply_text("Bunday buyurtma topilmadi.")
        return
        
    if order['status'] != 'pending':
        await update.message.reply_text(f"Bu buyurtma allaqachon {order['status']} bo'lgan.")
        return
        
    database.update_order_status(order_number, 'approved')
    await update.message.reply_text(f"✅ Buyurtma {order_number} tasdiqlandi!")
    
    # Notify seller
    try:
        await context.bot.send_message(
            chat_id=order['seller_tg_id'],
            text=f"✅ Buyurtma <b>{order_number}</b> tasdiqlandi! SIM karta muvaffaqiyatli ulandi.",
            parse_mode='HTML'
        )
    except Exception as e:
        logger.error(f"Failed to notify seller: {e}")

@admin_only
async def rad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        order_number = context.args[0]
        if not order_number.startswith("#"):
            order_number = "#" + order_number
        reason = " ".join(context.args[1:])
        if not reason:
            reason = "Sabab ko'rsatilmagan"
    except IndexError:
        await update.message.reply_text("Iltimos, raqam va sababni kiriting: /rad #0001 Rasm xira")
        return
        
    order = database.get_order_by_number(order_number)
    if not order:
        await update.message.reply_text("Bunday buyurtma topilmadi.")
        return
        
    if order['status'] != 'pending':
        await update.message.reply_text(f"Bu buyurtma allaqachon {order['status']} bo'lgan.")
        return
        
    database.update_order_status(order_number, 'rejected', reason)
    await update.message.reply_text(f"❌ Buyurtma {order_number} rad etildi.")
    
    # Notify seller
    try:
        await context.bot.send_message(
            chat_id=order['seller_tg_id'],
            text=f"❌ Buyurtma <b>{order_number}</b> rad etildi.\nSabab: {reason}. Qaytadan yuboring.",
            parse_mode='HTML'
        )
    except Exception as e:
        logger.error(f"Failed to notify seller: {e}")

@admin_only
async def hisobot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    overall, sellers_stats = database.get_admin_statistics()
    month_name = datetime.now().strftime("%B %Y")
    
    text = (
        f"📊 <b>OYLIK UMUMIY HISOBOT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📅 Davr: {month_name}\n"
        f"📱 Jami buyurtmalar: {overall['total']}\n"
        f"✅ Tasdiqlangan: {overall['approved']}\n"
        f"❌ Rad etilgan: {overall['rejected']}\n\n"
        f"👥 <b>SOTUVCHILAR BO'YICHA:</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
    )
    
    for idx, row in enumerate(sellers_stats, 1):
        text += (
            f"{idx}. {row['full_name']} (ID: {row['seller_id']})\n"
            f"   📱 SIM kartalar: {row['total_sims']}\n"
            f"   💵 To'lov: {row['to_pay']} so'm\n\n"
        )
        
    text += f"━━━━━━━━━━━━━━━━━━━━━━\n💰 JAMI TO'LOV: {overall['total_payout']} so'm"
    
    await update.message.reply_text(text, parse_mode='HTML')

@admin_only
async def buyurtmalar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    orders = database.get_pending_orders()
    if not orders:
        await update.message.reply_text("Kutilayotgan yangi buyurtmalar yo'q.")
        return
        
    text = "🆕 <b>YANGI BUYURTMALAR:</b>\n\n"
    for o in orders:
        text += f"▪️ <b>{o['order_number']}</b> - Sotuvchi: {o['full_name']} ({o['seller_id']}) - Operator: {o['operator']} - Manzil: {o['location']}\n"
        
    await update.message.reply_text(text, parse_mode='HTML')

@admin_only
async def tozalash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    database.clear_month()
    await update.message.reply_text("✅ Oylik hisob yangilandi. Eski buyurtmalar arxivlandi.")

def main() -> None:
    if not config.BOT_TOKEN:
        print("Error: BOT_TOKEN is missing in environment variables.")
        return
        
    init()
    
    application = Application.builder().token(config.BOT_TOKEN).build()

    # Seller Registration Handler
    reg_conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            REGISTER_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, register_name)],
            REGISTER_PHONE: [MessageHandler(filters.CONTACT | (filters.TEXT & ~filters.COMMAND), register_phone)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Order Handler
    order_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("yangi", new_order_start),
            MessageHandler(filters.Regex("^Yangi SIM$"), new_order_start)
        ],
        states={
            ORDER_FRONT: [MessageHandler(filters.ALL & ~filters.COMMAND, order_front)],
            ORDER_BACK: [MessageHandler(filters.ALL & ~filters.COMMAND, order_back)],
            ORDER_QR: [MessageHandler(filters.ALL & ~filters.COMMAND, order_qr)],
            ORDER_OPERATOR: [MessageHandler(filters.TEXT & ~filters.COMMAND, order_operator)],
            ORDER_LOCATION: [MessageHandler(filters.LOCATION | (filters.TEXT & ~filters.COMMAND), order_location)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(reg_conv_handler)
    application.add_handler(order_conv_handler)
    
    # Commands
    application.add_handler(CommandHandler("statistika", statistika))
    application.add_handler(CommandHandler("yordam", yordam))
    
    # Admin commands
    application.add_handler(CommandHandler("narx", set_price))
    application.add_handler(CommandHandler("tasdiqlash", tasdiqlash))
    application.add_handler(CommandHandler("rad", rad))
    application.add_handler(CommandHandler("hisobot", hisobot))
    application.add_handler(CommandHandler("buyurtmalar", buyurtmalar))
    application.add_handler(CommandHandler("tozalash", tozalash))

    print("Bot is running...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
