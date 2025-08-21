#!/usr/bin/env python3
import io
import logging
import os
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from google.oauth2 import service_account
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (Updater, CommandHandler, CallbackQueryHandler,
                          MessageHandler, Filters, CallbackContext)

# -------- CONFIG ----------
BOT_TOKEN = "7769688076:AAG5FIt7LE0lvGWA6MXcSoCGTU7PeKAJgl0"  # أو ضع مباشرة "123:ABC..." لكن الأفضل استعمال متغير بيئة
SERVICE_ACCOUNT_FILE = os.environ.get("GOOGLE_SA_FILE", "service_account.json")

# خريطة المواد -> folderId
SUBJECT_FOLDER = {
    "اشارات وأنظمة خطية عملي": "1_qqhrqIWo3fyC_sJ4i8ljEyxPQG17uox",
    "نظم قواعد بيانات": "1uP7QBu-shmI5EQ7lTJaAnmaOgt1FKdGZ",
    "نظرية احتمالات و احصاء": "1Pv49MFS_K_ZCR7dynCahnvjoHpSdv92l",
    "منهجية بحث علمي": "1l0JhjKWi8hkKiNod0il0Hmnfu5ZKQcP7",
    "مقدمة في الهندسة": "1UICfFHFCgsNIvUxUc-08zJbWRs8Nr5fd",
    "مقدمة في الحاسبات": "1vXidP57b_mERu-76C0i-1jNhJpjqptN9",
    "معادلات تفاضلية عادية": "1DTI94sWR7gxwisnlC8hikF7scFLEC92E",
    "لغة انجليزية تقنية": "1e42E1dJqidTFFEeWdH0vppUx8NDy6J5f",
    "كيمياء عامة": "1zjG0QKhOJ-LBUuAoi3k3AUSLIndH74OI",
    "فيزيا عامة عملية أ": "1yhXGAI4UZeRiLYScyea1y9YzjzVCMNSK",
    "فيزيا عامة ب": "1BvAbuRYmjAmVLCl9LWt3qx5DOBNUnHXm",
    "فيزيا عامة أ": "1CpP940pxezgi0-mKaUKJCtAmHP5eCRSY",
    "عمارة حاسبات": "1qSn5NSMqJsXOARrMTC_Ricgaenxn7tgM",
    "رياضيات متقطعة": "11677gLMUHKPN-2cN8qNGZc_O_DeBJOZI",
    "دوائر كهربائية 1 عملي": "117EUrzh6E0EIuGB0qz0-VlTr7OMFYZXY",
    "دوائر كهربائية": "1BgVjmRtLh8AhjhFO_0eBaggFAtNID9jN",
    "جبر خطي": "1eyKSxMieDpj1lKoI_Plsu2iGq2_2nyeC",
    "تقنية ورش": "1yDbzvZBbHDDaIzVlqOCiih_pXpsaYXO_",
    "تفاضل وتكامل ب": "13Bqq2hyuTCB9H_emuGqCE9R9eRDMDCnF",
    "تفاضل وتكامل أ": "10Lf87oMFhlZdeh7yxnICkvts6GFWlh1k",
    "تصميم رقمي تجميعي": "1o5jcSrN2TpOmv1n4uh7vD9TuJqWpm-rd",
    "تصميم رقمي تتابعي": "1wwtK1p9ozqsG_hgz6XTbvPRNNet65ZGv",
    "تراكيب بيانات و خوارزميات": "1WD1VBnjmWQAFOnQAE7AHOxKiLZhhoY1y",
    "برمجة حاسوب 2": "1YQ-G8bBjH1ES80zO_buso-A0MgW_ThsV",
    "برمجة حاسوب 1": "1GNa-oFs3IK-THHUP25nap6I2MZAte-JL",
    "أنظمة التحكم الخطية عملي": "1RBfDOKZ2u8K1YyIw7gMVKVT2VN4w4h-J",
    "أنظمة التحكم الخطية": "1fb5GsKApjrjezCskeuGMiRPRslNFY4Rg",
    "الكترونيات رقمية 1 عملي": "1I5vPwLZUDy6Pe2DOvW5QYtdP47EMiHYO",
    "الكترونيات رقمية": "1aECN5wuWmox8k-I1STbvlQIhLXFT6HXm",
    "الكترونيات 1 عملي": "1e6egGz6Mh5xrM6hG0u2CrIbeL9wAEZXS",
    "الكترونيات 1": "1wX4rys7s46I8N4l80ScIFCIeBcPIuTOG",
    "اشارات وأنظمة خطية": "1BUjHxfA0eF-h6L5duo-Lf8GrsG5GUsWb"
}

# لتخزين حالة المستخدم مؤقتًا: chat_id -> selected_folder_id
USER_STATE = {}

# ----------------- logging -----------------
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    level=logging.INFO)
logger = logging.getLogger(__name__)

# ----------------- Google Drive setup -----------------
SCOPES = ['https://www.googleapis.com/auth/drive.file']
creds = service_account.Credentials.from_service_account_file(
    SERVICE_ACCOUNT_FILE, scopes=SCOPES)
drive_service = build('drive', 'v3', credentials=creds)

# ----------------- Helper: upload file bytes to Drive -------------
def upload_bytes_to_drive(file_bytes: bytes, filename: str, folder_id: str, mime_type: str = None):
    bio = io.BytesIO(file_bytes)
    bio.seek(0)
    media = MediaIoBaseUpload(bio, mimetype=(mime_type or 'application/octet-stream'), resumable=False)
    file_metadata = {
        'name': filename,
        'parents': [folder_id]
    }
    created = drive_service.files().create(body=file_metadata, media_body=media, fields='id,webViewLink').execute()
    return created  # contains 'id' and optionally 'webViewLink'

# ----------------- Telegram handlers -----------------
def start(update: Update, context: CallbackContext):
    keyboard = []
    # نقسم الأزرار في صفوف كل صف يحتوي 2 زر لعرض أنيق
    row = []
    count = 0
    for subject in SUBJECT_FOLDER.keys():
        row.append(InlineKeyboardButton(subject, callback_data=f"sub|{subject}"))
        count += 1
        if count % 2 == 0:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    reply_markup = InlineKeyboardMarkup(keyboard)
    update.message.reply_text("أختر المادة ثم أرسل الصور الخاصة بها. اضغط على اسم المادة للبدء:", reply_markup=reply_markup)

def button_handler(update: Update, context: CallbackContext):
    query = update.callback_query
    query.answer()
    data = query.data
    if data.startswith("sub|"):
        subject = data.split("|",1)[1]
        folder_id = SUBJECT_FOLDER.get(subject)
        USER_STATE[query.message.chat_id] = folder_id
        query.message.reply_text(f"تم اختيار: *{subject}*\nالآن أرسل الصور. يمكن إرسال صورة واحدة أو مجموعة صور (كل صورة كـ 'photo' أو كـ file).", parse_mode='Markdown')

def photos_handler(update: Update, context: CallbackContext):
    chat_id = update.message.chat_id
    selected_folder = USER_STATE.get(chat_id)
    if not selected_folder:
        update.message.reply_text("رجاءً أولًا اختر المادة من /start ثم أرسل الصور.")
        return

    # Telegram قد يرسل عدة صور كمجموعة photo (sizes) أو كـ multiple messages.
    # إذا كانت رسالة تحتوي على more than one photo، توجد في update.message.photo كقائمة من أحجام؛ نأخذ أكبر حجم لكل صورة.
    photos = update.message.photo
    # أيضاً المستخدم قد يرسل الملف كوثيقة (document) وليس photo (مثلاً PNG) => نتعامل معها
    docs = [update.message.document] if update.message.document else []

    uploaded = []
    failed = []
    # process photos (photo => pick last element as highest resolution)
    if photos:
        file_obj = photos[-1].get_file()
        # عند استقبال مجموعة صور في رسالة واحدة، تكون كل صورة في photo list ؟
        # لكن عادة قائمة photo هي sizes لنفس صورة؛ لذا هنا نأخذ الصورة المرسلة الحالية
        # لتحمل حالات إرسال كـ album (multiple messages) نحتاج handler آخر لتكرار كل رسالة على حدة.
        bio = io.BytesIO()
        file_obj.download(out=bio)
        bio.seek(0)
        content = bio.read()
        # اسم افتراضي للملف
        filename = f"photo_{update.message.message_id}.jpg"
        try:
            result = upload_bytes_to_drive(content, filename, selected_folder, mime_type='image/jpeg')
            uploaded.append(result.get('id'))
        except Exception as e:
            logger.exception("Upload failed")
            failed.append(str(e))

    # process documents (png, pdf, etc.)
    for doc in docs:
        file_obj = doc.get_file()
        bio = io.BytesIO()
        file_obj.download(out=bio)
        bio.seek(0)
        content = bio.read()
        filename = doc.file_name or f"file_{doc.file_id}"
        mime = doc.mime_type
        try:
            result = upload_bytes_to_drive(content, filename, selected_folder, mime_type=mime)
            uploaded.append(result.get('id'))
        except Exception as e:
            logger.exception("Upload failed")
            failed.append(str(e))

    # رد للمستخدم
    if uploaded and not failed:
        update.message.reply_text(f"تم رفع {len(uploaded)} ملف بنجاح ✅")
    elif uploaded and failed:
        update.message.reply_text(f"تم رفع {len(uploaded)} ملف، وفشلت {len(failed)} ملفات. حاول مرة أخرى.")
    else:
        update.message.reply_text("لم يتم رفع أي ملفات. تأكد أنك أرسلت صور بصيغة مدعومة.")

def error_handler(update: object, context: CallbackContext):
    logger.error(msg="Exception while handling an update:", exc_info=context.error)

def main():
    if not BOT_TOKEN:
        print("ERROR: BOT_TOKEN not set. ضع متغير البيئة BOT_TOKEN أو حرر الكود بوضع التوكن مباشرة.")
        return
    updater = Updater(BOT_TOKEN, use_context=True)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CallbackQueryHandler(button_handler))
    dp.add_handler(MessageHandler(Filters.photo | Filters.document, photos_handler))
    dp.add_error_handler(error_handler)

    print("Bot started. Press Ctrl+C to stop.")
    updater.start_polling()
    updater.idle()

if __name__ == "__main__":
    main()
