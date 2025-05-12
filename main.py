
import telebot
import sqlite3
from datetime import datetime, timedelta
from flask import Flask
from threading import Thread

app = Flask(__name__)
TOKEN = '7510642455:AAGm3VKYK-BJ4FvVdmy6LpxKY8N34lUNtB0'
bot = telebot.TeleBot(TOKEN)

@app.route('/')
def home():
    return "Bot is alive!"

def run_flask():
    app.run(host='0.0.0.0', port=5000)

# إنشاء قاعدة بيانات SQLite
conn = sqlite3.connect('anki_bot.db', check_same_thread=False)
cursor = conn.cursor()

# إنشاء الجداول (cards, tags, reviews)
cursor.execute('''CREATE TABLE IF NOT EXISTS cards (
                    id INTEGER PRIMARY KEY,
                    question TEXT,
                    answer TEXT,
                    created_at TIMESTAMP)''')

cursor.execute('''CREATE TABLE IF NOT EXISTS tags (
                    id INTEGER PRIMARY KEY,
                    card_id INTEGER,
                    tag TEXT,
                    FOREIGN KEY(card_id) REFERENCES cards(id))''')

cursor.execute('''CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY,
                    card_id INTEGER,
                    next_review TIMESTAMP,
                    FOREIGN KEY(card_id) REFERENCES cards(id))''')

# [باقي كود البوت يبقى كما هو...]
@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(message.chat.id, "مرحبًا! أنا بوت لمساعدتك في المراجعة باستخدام الكروت. يمكنك استخدام الأوامر التالية:\n"
                                      "/add_card - إضافة كارت جديد\n"
                                      "/start_review - بدء المراجعة\n"
                                      "/add_tag - إضافة رمز لكارت\n"
                                      "/share_cards - مشاركة الكروت مع الآخرين")

@bot.message_handler(commands=['add_card'])
def add_card(message):
    bot.send_message(message.chat.id, "من فضلك أرسل السؤال:")
    bot.register_next_step_handler(message, save_question)

def save_question(message):
    question = message.text
    bot.send_message(message.chat.id, "من فضلك أرسل الإجابة:")
    bot.register_next_step_handler(message, save_answer, question)

def save_answer(message, question):
    answer = message.text
    cursor.execute("INSERT INTO cards (question, answer, created_at) VALUES (?, ?, ?)", 
                   (question, answer, datetime.now()))
    conn.commit()
    bot.send_message(message.chat.id, "تم إضافة الكارت بنجاح!")

@bot.message_handler(commands=['start_review'])
def start_review(message):
    cursor.execute("SELECT * FROM cards ORDER BY RANDOM() LIMIT 1")
    card = cursor.fetchone()
    question = card[1]
    answer = card[2]
    card_id = card[0]
    bot.send_message(message.chat.id, f"السؤال: {question}")
    bot.register_next_step_handler(message, check_answer, answer, card_id)

def check_answer(message, correct_answer, card_id):
    user_answer = message.text
    if user_answer == correct_answer:
        next_review = datetime.now() + timedelta(days=1)
        cursor.execute("INSERT INTO reviews (card_id, next_review) VALUES (?, ?)", 
                       (card_id, next_review))
        conn.commit()
        bot.send_message(message.chat.id, f"إجابة صحيحة! سيتم عرض الكارت مرة أخرى في يوم {next_review.strftime('%Y-%m-%d')}.")
    else:
        bot.send_message(message.chat.id, f"إجابة خاطئة. الإجابة الصحيحة هي: {correct_answer}")
        next_review = datetime.now() + timedelta(minutes=5)
        cursor.execute("INSERT INTO reviews (card_id, next_review) VALUES (?, ?)", 
                       (card_id, next_review))
        conn.commit()
        bot.send_message(message.chat.id, f"ستتم إعادة المراجعة في غضون 5 دقائق.")

@bot.message_handler(commands=['add_tag'])
def add_tag(message):
    bot.send_message(message.chat.id, "من فضلك أرسل السؤال الخاص بالكارت الذي تريد إضافة رمز له:")
    bot.register_next_step_handler(message, save_tag)

def save_tag(message):
    card_question = message.text
    bot.send_message(message.chat.id, "من فضلك أرسل الرمز (Tag) الذي تريد إضافته:")
    bot.register_next_step_handler(message, link_tag, card_question)

def link_tag(message, card_question):
    tag = message.text
    cursor.execute("SELECT id FROM cards WHERE question=?", (card_question,))
    card = cursor.fetchone()
    if card:
        card_id = card[0]
        cursor.execute("INSERT INTO tags (card_id, tag) VALUES (?, ?)", (card_id, tag))
        conn.commit()
        bot.send_message(message.chat.id, "تم إضافة الرمز بنجاح!")
    else:
        bot.send_message(message.chat.id, "لم أتمكن من العثور على هذا الكارت.")

@bot.message_handler(commands=['share_cards'])
def share_cards(message):
    cursor.execute("SELECT question FROM cards")
    cards = cursor.fetchall()
    if cards:
        card_list = "\n".join([card[0] for card in cards])
        bot.send_message(message.chat.id, f"الكروت المتاحة للمشاركة:\n{card_list}")
    else:
        bot.send_message(message.chat.id, "لا توجد كروت للمشاركة حاليًا.")

# تشغيل الخادم وبوت التليجرام
if __name__ == '__main__':
    print("جاري تشغيل البوت...")
    Thread(target=run_flask).start()
    print("تم تشغيل خادم Flask!")
    try:
        print("تم تشغيل البوت بنجاح! يمكنك الآن استخدام الأوامر.")
        bot.polling(none_stop=True)
    except Exception as e:
        print(f"حدث خطأ: {e}")
