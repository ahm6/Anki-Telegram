import telebot
import datetime
import random
from collections import defaultdict

# استبدل هذا بالتوكن الخاص بك
API_TOKEN = '7510642455:AAGm3VKYK-BJ4FvVdmy6LpxKY8N34lUNtB0'
bot = telebot.TeleBot(API_TOKEN)

# قاعدة بيانات في الذاكرة لتخزين الأسئلة والأجوبة
questions_db = defaultdict(list)
review_db = defaultdict(list)

# القيم المبدئية للتصنيفات
difficulty_levels = ['إعادة', 'صعب', 'متوسط', 'سهل']

# الدالة لإضافة سؤال مع التصنيف
@bot.message_handler(commands=['add_card'])
def add_card(message):
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('إعادة', 'صعب', 'متوسط', 'سهل')

    bot.send_message(message.chat.id, "أرسل السؤال أولاً.", reply_markup=markup)

    # حفظ المستوى والانتظار للإجابة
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
    difficulty = difficulty_levels[0]  # يمكن إضافة منطق لاختيار المستوى هنا

    # إضافة الكارت في القسم
    question_data = {'question': question, 'answer': answer, 'difficulty': difficulty, 'section': section}
    questions_db[section].append(question_data)

    bot.send_message(message.chat.id, f"تم إضافة السؤال إلى قسم {section} بنجاح.")

# الدالة لبدء المراجعة
@bot.message_handler(commands=['start_review'])
def start_review(message):
    today = datetime.date.today().strftime("%Y-%m-%d")
    questions_for_today = []

    # استعراض الأسئلة التي تحتاج للمراجعة اليوم
    for section, questions in questions_db.items():
        for q in questions:
            if today in q.get('difficulty', []):  # تعديل هذا حسب المراجعة
                questions_for_today.append(q)

    if not questions_for_today:
        bot.send_message(message.chat.id, "لا توجد أسئلة للمراجعة اليوم.")
        return

    # إرسال سؤال تلو الآخر
    for q in questions_for_today:
        bot.send_message(message.chat.id, f"سؤال: {q['question']}\nأجب عليه الآن.")
        bot.register_next_step_handler(message, receive_answer_review, q)

def receive_answer_review(message, question_data):
    # هنا سيقوم البوت بمقارنة الإجابة، ويمكنك تعديل هذه الجزئية لتناسب احتياجاتك
    if message.text == question_data['answer']:
        bot.send_message(message.chat.id, "إجابتك صحيحة!")
    else:
        bot.send_message(message.chat.id, f"إجابتك خاطئة. الإجابة الصحيحة هي: {question_data['answer']}")

    # إرسال السؤال التالي أو إنهاء المراجعة
    if len(questions_for_today) > 1:
        next_question = questions_for_today.pop(0)
        bot.send_message(message.chat.id, f"السؤال التالي: {next_question['question']}")
    else:
        bot.send_message(message.chat.id, "تمت المراجعة لهذا اليوم.")

# الدالة لإضافة سؤال واحد أو أكثر من رسالة واحدة
@bot.message_handler(commands=['add_bulk_cards'])
def add_bulk_cards(message):
    bot.send_message(message.chat.id, "أرسل لي الأسئلة بتنسيق 'سؤال: ....... جواب: .......'.")
    bot.register_next_step_handler(message, receive_bulk_questions)

def receive_bulk_questions(message):
    bulk_data = message.text.split("\n")
    for data in bulk_data:
        question, answer = data.split("جواب: ")
        section = "عام"  # سيتم إضافة تحديد القسم لاحقًا
        question_data = {'question': question, 'answer': answer, 'difficulty': "سهل", 'section': section}
        questions_db[section].append(question_data)
    bot.send_message(message.chat.id, "تم إضافة الأسئلة بنجاح.")

# الدالة لمشاركة الأسئلة
@bot.message_handler(commands=['share_cards'])
def share_cards(message):
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('تفسير', 'فقه', 'حديث')
    bot.send_message(message.chat.id, "أي قسم تريد أن تشارك منه الأسئلة؟", reply_markup=markup)
    bot.register_next_step_handler(message, send_shared_questions)

def send_shared_questions(message):
    section = message.text
    if section not in questions_db:
        bot.send_message(message.chat.id, "لا توجد أسئلة في هذا القسم.")
        return

    for q in questions_db[section]:
        bot.send_message(message.chat.id, f"سؤال: {q['question']}\nجواب: {q['answer']}")

from flask import Flask
from threading import Thread
import os

app = Flask('')

@app.route('/')
def home():
    return "Bot is running!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# بدء البوت
if __name__ == '__main__':
    print("جاري تشغيل البوت...")
    keep_alive()
    print("تم تشغيل خادم Flask!")
    try:
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
        print("تم تشغيل البوت بنجاح! يمكنك الآن استخدام الأوامر.")
    except Exception as e:
        print(f"حدث خطأ: {e}")
