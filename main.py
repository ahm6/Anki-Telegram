
import telebot
import datetime
from collections import defaultdict
from flask import Flask
from threading import Thread
import os

# إعداد Flask للـ keep-alive
app = Flask('')

@app.route('/')
def home():
    return "Bot is running!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# إعداد البوت
API_TOKEN = '7510642455:AAGm3VKYK-BJ4FvVdmy6LpxKY8N34lUNtB0'
bot = telebot.TeleBot(API_TOKEN)

# قاعدة بيانات في الذاكرة لتخزين الأسئلة والأجوبة
questions_db = defaultdict(list)
difficulty_levels = ['إعادة', 'صعب', 'متوسط', 'سهل']

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "مرحباً! أنا بوت المراجعة. استخدم /add_card لإضافة بطاقة جديدة أو /start_review لبدء المراجعة.")

@bot.message_handler(commands=['add_card'])
def add_card(message):
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('إعادة', 'صعب', 'متوسط', 'سهل')
    bot.send_message(message.chat.id, "أرسل السؤال أولاً.", reply_markup=markup)
    bot.register_next_step_handler(message, receive_question, difficulty_levels)

def receive_question(message, difficulty_levels):
    question = message.text
    bot.send_message(message.chat.id, "أرسل الجواب.")
    bot.register_next_step_handler(message, receive_answer, question, difficulty_levels)

def receive_answer(message, question, difficulty_levels):
    answer = message.text
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('تفسير', 'فقه', 'حديث')
    bot.send_message(message.chat.id, "أرسل القسم الذي تريد إضافة السؤال إليه.", reply_markup=markup)
    bot.register_next_step_handler(message, save_question, question, answer, difficulty_levels)

def save_question(message, question, answer, difficulty_levels):
    section = message.text
    difficulty = difficulty_levels[0]
    question_data = {'question': question, 'answer': answer, 'difficulty': difficulty, 'section': section}
    questions_db[section].append(question_data)
    bot.send_message(message.chat.id, f"تم إضافة السؤال إلى قسم {section} بنجاح.")

@bot.message_handler(commands=['start_review'])
def start_review(message):
    if not any(questions_db.values()):
        bot.send_message(message.chat.id, "لا توجد أسئلة للمراجعة. أضف بعض الأسئلة أولاً باستخدام /add_card")
        return

    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    for section in questions_db.keys():
        markup.add(section)
    bot.send_message(message.chat.id, "اختر القسم الذي تريد مراجعته:", reply_markup=markup)
    bot.register_next_step_handler(message, show_section_questions)

def show_section_questions(message):
    section = message.text
    if section not in questions_db or not questions_db[section]:
        bot.send_message(message.chat.id, "لا توجد أسئلة في هذا القسم.")
        return

    for q in questions_db[section]:
        bot.send_message(message.chat.id, f"سؤال: {q['question']}\nجواب: {q['answer']}")

# بدء البوت
if __name__ == '__main__':
    print("جاري تشغيل البوت...")
    keep_alive()
    print("تم تشغيل خادم Flask!")
    try:
        print("تم تشغيل البوت! يمكنك الآن استخدام الأوامر.")
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"حدث خطأ: {e}")
