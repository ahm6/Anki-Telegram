import telebot
import datetime
import random
import json
import os
from collections import defaultdict
from flask import Flask, request
from threading import Thread
import time
import schedule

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

# قاعدة البيانات
try:
    with open('database.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
        questions_db = defaultdict(list, data.get('questions', {}))
        user_stats = data.get('stats', {})
        user_settings = data.get('settings', {})
        shared_decks = data.get('shared', {})
except (FileNotFoundError, json.JSONDecodeError):
    questions_db = defaultdict(list)
    user_stats = defaultdict(dict)
    user_settings = defaultdict(dict)
    shared_decks = {}

# مستويات الصعوبة وتكرار المراجعة
DIFFICULTY_LEVELS = {
    'سهل': 4,  # أيام
    'متوسط': 2,
    'صعب': 1,
    'إعادة': 0.5  # نصف يوم
}

# وظيفة لحفظ البيانات
def save_data():
    data = {
        'questions': dict(questions_db),
        'stats': user_stats,
        'settings': user_settings,
        'shared': shared_decks
    }
    with open('database.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# أوامر البوت
@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = str(message.from_user.id)
    if user_id not in user_settings:
        user_settings[user_id] = {'review_time': '18:00', 'active_decks': []}

    welcome_msg = """
مرحباً! أنا بوت المراجعة الذكية. إليك الأوامر المتاحة:
/add_card - إضافة بطاقات جديدة
/review - بدء المراجعة اليومية
/stats - عرض إحصائياتك
/settings - ضبط الإعدادات
/share - مشاركة مجموعة بطاقات
/import - استيراد مجموعة بطاقات
"""
    bot.reply_to(message, welcome_msg)

@bot.message_handler(commands=['add_card'])
def add_card(message):
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('سؤال واحد', 'دفعة واحدة')
    bot.send_message(message.chat.id, "كيف تريد إضافة البطاقات؟", reply_markup=markup)
    bot.register_next_step_handler(message, choose_add_mode)

def choose_add_mode(message):
    mode = message.text
    if mode == 'سؤال واحد':
        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
        for section in questions_db.keys():
            markup.add(section)
        markup.add('قسم جديد')
        bot.send_message(message.chat.id, "اختر القسم أو أنشئ قسمًا جديدًا:", reply_markup=markup)
        bot.register_next_step_handler(message, receive_section_for_single)
    elif mode == 'دفعة واحدة':
        bot.send_message(message.chat.id, "أرسل البطاقات بهذا الشكل:\nالسؤال: نص السؤال\nالجواب: نص الجواب\n\nيمكنك إرسال عدة بطاقات بفاصل سطرين بين كل بطاقة.")
        bot.register_next_step_handler(message, process_batch_cards)

def receive_section_for_single(message):
    section = message.text
    if section == 'قسم جديد':
        bot.send_message(message.chat.id, "أدخل اسم القسم الجديد:")
        bot.register_next_step_handler(message, create_new_section)
    else:
        bot.send_message(message.chat.id, f"أدخل السؤال للقسم {section}:")
        bot.register_next_step_handler(message, receive_question, section)

def create_new_section(message):
    new_section = message.text
    questions_db[new_section] = []
    bot.send_message(message.chat.id, f"تم إنشاء القسم {new_section}. الآن أدخل السؤال:")
    bot.register_next_step_handler(message, receive_question, new_section)

def receive_question(message, section):
    question = message.text
    bot.send_message(message.chat.id, "أدخل الجواب:")
    bot.register_next_step_handler(message, receive_answer, question, section)

def receive_answer(message, question, section):
    answer = message.text
    questions_db[section].append({
        'question': question,
        'answer': answer,
        'next_review': datetime.datetime.now().strftime('%Y-%m-%d'),
        'difficulty': 'متوسط',
        'review_count': 0,
        'correct_count': 0
    })
    save_data()
    bot.send_message(message.chat.id, f"تمت إضافة البطاقة إلى قسم {section} بنجاح!")

def process_batch_cards(message):
    cards_text = message.text
    sections = list(questions_db.keys())
    if not sections:
        bot.send_message(message.chat.id, "لا يوجد أقسام بعد. يرجى إنشاء قسم أولاً باستخدام /add_card واختيار 'سؤال واحد'")
        return

    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    for section in sections:
        markup.add(section)
    bot.send_message(message.chat.id, "اختر القسم لإضافة البطاقات إليه:", reply_markup=markup)
    bot.register_next_step_handler(message, process_batch_to_section, cards_text)

def process_batch_to_section(message, cards_text):
    section = message.text
    card_entries = cards_text.split('\n\n')
    added_count = 0

    for entry in card_entries:
        try:
            parts = [p.strip() for p in entry.split('\n') if p.strip()]
            if len(parts) >= 2:
                question = parts[0].replace('السؤال:', '').strip()
                answer = parts[1].replace('الجواب:', '').strip()

                questions_db[section].append({
                    'question': question,
                    'answer': answer,
                    'next_review': datetime.datetime.now().strftime('%Y-%m-%d'),
                    'difficulty': 'متوسط',
                    'review_count': 0,
                    'correct_count': 0
                })
                added_count += 1
        except:
            continue

    save_data()
    bot.send_message(message.chat.id, f"تمت إضافة {added_count} بطاقة إلى قسم {section} بنجاح!")

@bot.message_handler(commands=['review'])
def start_review(message):
    user_id = str(message.from_user.id)
    today = datetime.datetime.now().strftime('%Y-%m-%d')

    # إنشاء قائمة بالبطاقات المطلوب مراجعتها اليوم
    review_cards = []
    for section, cards in questions_db.items():
        for card in cards:
            if card['next_review'] <= today:
                review_cards.append((section, card))

    if not review_cards:
        bot.send_message(message.chat.id, "لا توجد بطاقات للمراجعة اليوم! 🎉")
        return

    random.shuffle(review_cards)
    bot.send_message(message.chat.id, f"لديك {len(review_cards)} بطاقة للمراجعة اليوم. لنبدأ!")
    show_next_card(message, review_cards)

def show_next_card(message, review_cards, index=0):
    if index >= len(review_cards):
        bot.send_message(message.chat.id, "أحسنت! لقد أنهيت جميع المراجعات لليوم. 🎉")
        save_data()
        return

    section, card = review_cards[index]
    user_id = str(message.from_user.id)

    # تحديث الإحصائيات
    if user_id not in user_stats:
        user_stats[user_id] = {'total_reviews': 0, 'correct_answers': 0}

    msg = bot.send_message(message.chat.id, f"السؤال ({index+1}/{len(review_cards)}):\n{card['question']}\n\nأرسل 'إظهار' لرؤية الجواب.")
    bot.register_next_step_handler(msg, show_answer, review_cards, index, section, card)

def show_answer(message, review_cards, index, section, card):
    if message.text.lower() != 'إظهار':
        show_next_card(message, review_cards, index)
        return

    bot.send_message(message.chat.id, f"الجواب:\n{card['answer']}")

    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('صحيح', 'خطأ', 'سهل', 'صعب')
    msg = bot.send_message(message.chat.id, "كيف كانت إجابتك؟", reply_markup=markup)
    bot.register_next_step_handler(msg, process_response, review_cards, index, section, card)

def process_response(message, review_cards, index, section, card):
    response = message.text
    user_id = str(message.from_user.id)

    # تحديث إحصائيات المستخدم
    user_stats[user_id]['total_reviews'] = user_stats[user_id].get('total_reviews', 0) + 1

    if response in ['صحيح', 'سهل']:
        user_stats[user_id]['correct_answers'] = user_stats[user_id].get('correct_answers', 0) + 1

    # تحديث صعوبة البطاقة وتاريخ المراجعة التالية
    if response == 'سهل':
        card['difficulty'] = 'سهل'
        days = DIFFICULTY_LEVELS['سهل']
    elif response == 'صحيح':
        card['difficulty'] = 'متوسط'
        days = DIFFICULTY_LEVELS['متوسط']
    elif response == 'صعب':
        card['difficulty'] = 'صعب'
        days = DIFFICULTY_LEVELS['صعب']
    else:  # خطأ
        card['difficulty'] = 'إعادة'
        days = DIFFICULTY_LEVELS['إعادة']

    next_review = datetime.datetime.now() + datetime.timedelta(days=days)
    card['next_review'] = next_review.strftime('%Y-%m-%d')
    card['review_count'] = card.get('review_count', 0) + 1

    if response in ['صحيح', 'سهل']:
        card['correct_count'] = card.get('correct_count', 0) + 1

    # المتابعة إلى البطاقة التالية
    show_next_card(message, review_cards, index+1)

@bot.message_handler(commands=['stats'])
def show_stats(message):
    user_id = str(message.from_user.id)
    if user_id not in user_stats or user_stats[user_id].get('total_reviews', 0) == 0:
        bot.send_message(message.chat.id, "لا توجد إحصائيات بعد. ابدأ المراجعة باستخدام /review")
        return

    stats = user_stats[user_id]
    total = stats['total_reviews']
    correct = stats['correct_answers']
    accuracy = (correct / total) * 100 if total > 0 else 0

    # حساب عدد البطاقات لكل مستوى صعوبة
    difficulty_counts = {'سهل': 0, 'متوسط': 0, 'صعب': 0, 'إعادة': 0}
    for section in questions_db.values():
        for card in section:
            difficulty_counts[card['difficulty']] += 1

    stats_msg = f"""
📊 إحصائياتك:
- عدد المراجعات: {total}
- الإجابات الصحيحة: {correct}
- الدقة: {accuracy:.1f}%

📚 توزيع البطاقات:
- سهلة: {difficulty_counts['سهل']}
- متوسطة: {difficulty_counts['متوسط']}
- صعبة: {difficulty_counts['صعب']}
- تحتاج إعادة: {difficulty_counts['إعادة']}
"""
    bot.send_message(message.chat.id, stats_msg)

@bot.message_handler(commands=['settings'])
def show_settings(message):
    user_id = str(message.from_user.id)
    if user_id not in user_settings:
        user_settings[user_id] = {'review_time': '18:00', 'active_decks': []}

    settings = user_settings[user_id]
    active_decks = ", ".join(settings['active_decks']) if settings['active_decks'] else "جميع الأقسام"

    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('تغيير وقت المراجعة', 'اختيار الأقسام النشطة', 'رجوع')

    msg = bot.send_message(message.chat.id, 
                         f"⚙️ الإعدادات الحالية:\n"
                         f"- وقت المراجعة: {settings['review_time']}\n"
                         f"- الأقسام النشطة: {active_decks}\n\n"
                         f"اختر ما تريد تعديله:", reply_markup=markup)
    bot.register_next_step_handler(msg, process_settings_choice)

def process_settings_choice(message):
    choice = message.text
    user_id = str(message.from_user.id)

    if choice == 'تغيير وقت المراجعة':
        bot.send_message(message.chat.id, "أدخل وقت المراجعة الجديد (مثال: 18:30):")
        bot.register_next_step_handler(message, set_review_time)
    elif choice == 'اختيار الأقسام النشطة':
        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
        for section in questions_db.keys():
            markup.add(section)
        markup.add('الكل')
        msg = bot.send_message(message.chat.id, "اختر الأقسام التي تريد تفعيلها:", reply_markup=markup)
        bot.register_next_step_handler(msg, set_active_decks)
    else:
        bot.send_message(message.chat.id, "تم الرجوع إلى القائمة الرئيسية.")

def set_review_time(message):
    user_id = str(message.from_user.id)
    try:
        time_str = message.text
        # التحقق من صيغة الوقت
        datetime.datetime.strptime(time_str, '%H:%M')
        user_settings[user_id]['review_time'] = time_str
        save_data()
        bot.send_message(message.chat.id, f"تم تعيين وقت المراجعة إلى {time_str} بنجاح!")
    except ValueError:
        bot.send_message(message.chat.id, "صيغة الوقت غير صحيحة. يرجى استخدام الصيغة HH:MM")

def set_active_decks(message):
    user_id = str(message.from_user.id)
    choice = message.text

    if choice == 'الكل':
        user_settings[user_id]['active_decks'] = []
    else:
        if choice in questions_db:
            if choice in user_settings[user_id]['active_decks']:
                user_settings[user_id]['active_decks'].remove(choice)
            else:
                user_settings[user_id]['active_decks'].append(choice)

    save_data()
    active_decks = user_settings[user_id]['active_decks']
    if not active_decks:
        bot.send_message(message.chat.id, "تم تفعيل جميع الأقسام.")
    else:
        bot.send_message(message.chat.id, f"الأقسام النشطة: {', '.join(active_decks)}")

@bot.message_handler(commands=['share'])
def share_deck(message):
    sections = list(questions_db.keys())
    if not sections:
        bot.send_message(message.chat.id, "لا يوجد أقسام لمشاركتها بعد.")
        return

    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    for section in sections:
        markup.add(section)
    msg = bot.send_message(message.chat.id, "اختر القسم الذي تريد مشاركته:", reply_markup=markup)
    bot.register_next_step_handler(msg, process_deck_sharing)

def process_deck_sharing(message):
    section = message.text
    if section not in questions_db:
        bot.send_message(message.chat.id, "القسم المحدد غير موجود.")
        return

    # إنشاء رمز فريد للمجموعة
    deck_id = str(abs(hash(section)))[:8]
    shared_decks[deck_id] = {
        'name': section,
        'cards': questions_db[section],
        'owner': message.from_user.id,
        'date': datetime.datetime.now().strftime('%Y-%m-%d')
    }
    save_data()

    share_link = f"https://t.me/{bot.get_me().username}?start=import_{deck_id}"
    bot.send_message(message.chat.id, f"تم إنشاء رابط المشاركة:\n{share_link}\n\nيمكنك مشاركة هذا الرابط مع الآخرين.")

@bot.message_handler(commands=['import'])
def import_deck(message):
    bot.send_message(message.chat.id, "أدخل رابط مجموعة البطاقات التي تريد استيرادها:")
    bot.register_next_step_handler(message, process_import)

def process_import(message):
    text = message.text
    if 'import_' not in text:
        bot.send_message(message.chat.id, "الرابط غير صالح. يرجى استخدام رابط مشاركة صحيح.")
        return

    deck_id = text.split('import_')[-1]
    if deck_id not in shared_decks:
        bot.send_message(message.chat.id, "مجموعة البطاقات غير موجودة أو تم حذفها.")
        return

    deck = shared_decks[deck_id]
    section_name = deck['name']

    # تجنب التكرار في أسماء الأقسام
    if section_name in questions_db:
        section_name += f" (مستورد {datetime.datetime.now().strftime('%Y-%m-%d')})"

    questions_db[section_name] = deck['cards']
    save_data()
    bot.send_message(message.chat.id, f"تم استيراد مجموعة البطاقات بنجاح تحت قسم: {section_name}")

# جدولة التذكيرات
def send_reminders():
    now = datetime.datetime.now().strftime('%H:%M')
    for user_id, settings in user_settings.items():
        if settings.get('review_time') == now:
            try:
                bot.send_message(user_id, "⏰ وقت المراجعة اليومية! استخدم /review لبدء المراجعة.")
            except:
                continue

# تشغيل الجدولة
def schedule_reminders():
    schedule.every().minute.do(send_reminders)
    while True:
        schedule.run_pending()
        time.sleep(1)

# بدء البوت
if __name__ == '__main__':
    print("جاري تشغيل البوت...")
    keep_alive()
    print("تم تشغيل خادم Flask!")

    # بدء thread للتذكيرات
    reminder_thread = Thread(target=schedule_reminders)
    reminder_thread.daemon = True
    reminder_thread.start()

    try:
        print("تم تشغيل البوت! يمكنك الآن استخدام الأوامر.")
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"حدث خطأ: {e}")