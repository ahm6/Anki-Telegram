import telebot
import datetime
import random
import json
import os
import pytz
from collections import defaultdict
from flask import Flask, request
from threading import Thread
import time
import schedule

# إعداد Flask للـ keep-alive
app = Flask('')


@app.route('/')
def home():
    uptime = "Bot is running! Status: OK"
    return uptime, 200, {'Content-Type': 'text/plain; charset=utf-8'}


def run():
    app.run(host='0.0.0.0', port=8080)


def keep_alive():
    t = Thread(target=run)
    t.start()


# إعداد البوت
API_TOKEN = '7510642455:AAGm3VKYK-BJ4FvVdmy6LpxKY8N34lUNtB0'
bot = telebot.TeleBot(API_TOKEN)

# تحديد توقيت مكة المكرمة
makkah_tz = pytz.timezone('Asia/Riyadh')

# قاعدة البيانات
try:
    with open('database.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
        user_questions = data.get('user_questions', defaultdict(dict))
        user_stats = data.get('user_stats', {})
        user_alarms = data.get('user_alarms', {})
        shared_decks = data.get('shared_decks', {})
except (FileNotFoundError, json.JSONDecodeError):
    user_questions = defaultdict(dict)
    user_stats = defaultdict(dict)
    user_alarms = defaultdict(dict)
    shared_decks = {}


# مستويات الصعوبة وتكرار المراجعة
def get_next_review_interval(card, difficulty):
    review_count = card.get('review_count', 0)

    # للبطاقات الجديدة (المراجعة الأولى)
    if review_count == 0:
        intervals = {
            'سهل': datetime.timedelta(days=4),
            'متوسط': datetime.timedelta(days=1),
            'صعب': datetime.timedelta(minutes=10),
            'إعادة': datetime.timedelta(minutes=1)
        }
        return datetime.datetime.now(makkah_tz) + intervals[difficulty]

    # للبطاقات التي تمت مراجعتها سابقاً
    current_interval = (datetime.datetime.now(makkah_tz) -
                        datetime.datetime.strptime(
                            card['last_reviewed'],
                            '%Y-%m-%d %H:%M:%S').replace(tzinfo=makkah_tz))

    if difficulty == 'إعادة':
        return datetime.datetime.now(makkah_tz) + datetime.timedelta(days=1)
    elif difficulty == 'صعب':
        return datetime.datetime.now(makkah_tz) + current_interval * 1.2
    elif difficulty == 'متوسط':
        return datetime.datetime.now(makkah_tz) + current_interval * 2
    else:  # سهل
        return datetime.datetime.now(makkah_tz) + current_interval * 2.5


def save_data():
    data = {
        'user_questions': dict(user_questions),
        'user_stats': user_stats,
        'user_alarms': user_alarms,
        'shared_decks': shared_decks
    }
    with open('database.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def show_answer_then_difficulty(message, user_id, review_cards, index, section,
                                card):
    # إظهار الإجابة
    bot.send_message(message.chat.id, f"الإجابة:\n{card['answer']}")

    # عرض خيارات التقييم
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('سهل', 'متوسط', 'صعب', 'إعادة')
    msg = bot.send_message(message.chat.id,
                           "كيف كانت صعوبة السؤال؟",
                           reply_markup=markup)
    bot.register_next_step_handler(msg, process_response, user_id,
                                   review_cards, index, section, card)


def process_response(message, user_id, review_cards, index, section, card):
    response = message.text
    valid_responses = ['سهل', 'متوسط', 'صعب', 'إعادة']

    if response not in valid_responses:
        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
        markup.add('سهل', 'متوسط', 'صعب', 'إعادة')
        msg = bot.send_message(message.chat.id,
                               "كيف كانت صعوبة السؤال؟",
                               reply_markup=markup)
        bot.register_next_step_handler(msg, process_response, user_id,
                                       review_cards, index, section, card)
        return

    now = datetime.datetime.now(makkah_tz)
    user_stats[user_id]['total_reviews'] = user_stats[user_id].get(
        'total_reviews', 0) + 1

    if response in ['صحيح', 'سهل']:
        user_stats[user_id]['correct_answers'] = user_stats[user_id].get(
            'correct_answers', 0) + 1

    card['difficulty'] = response
    next_review = get_next_review_interval(card, response)
    card['next_review'] = next_review.strftime('%Y-%m-%d %H:%M:%S')
    card['review_count'] = card.get('review_count', 0) + 1
    card['last_reviewed'] = now.strftime('%Y-%m-%d %H:%M:%S')

    show_next_card(message, user_id, review_cards, index + 1)


def show_next_card(message, user_id, review_cards, index=0):
    if index >= len(review_cards):
        bot.send_message(message.chat.id,
                         "أحسنت! لقد أنهيت جميع المراجعات الان. 🎉")
        save_data()
        return

    section, card = review_cards[index]

    if user_id not in user_stats:
        user_stats[user_id] = {'total_reviews': 0, 'correct_answers': 0}

    # إرسال السؤال وانتظار رد المستخدم
    bot.send_message(
        message.chat.id,
        f"السؤال ({index+1}/{len(review_cards)}):\n{card['question']}")

    # إضافة زر لإظهار الإجابة
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('عرض الإجابة')
    msg = bot.send_message(message.chat.id,
                           "اضغط على 'عرض الإجابة' عندما تكون جاهزاً",
                           reply_markup=markup)
    bot.register_next_step_handler(msg, show_answer_then_difficulty, user_id,
                                   review_cards, index, section, card)


@bot.message_handler(commands=['start'])
def send_welcome(message):
    welcome_msg = """
مرحباً! أنا بوت المراجعة الذكية. إليك الأوامر المتاحة:
/add_card - إضافة بطاقات جديدة
/review - بدء المراجعة اليومية
/review_all - مراجعة شاملة لجميع البطاقات في قسم معين
/stats - عرض إحصائياتك
/alarm - ضبط منبه للتذكير
/share - مشاركة مجموعة بطاقات
/import - استيراد مجموعة بطاقات
"""
    bot.reply_to(message, welcome_msg)


@bot.message_handler(commands=['add_card'])
def add_card(message):
    user_id = str(message.from_user.id)
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('سؤال واحد', 'دفعة واحدة')
    bot.send_message(message.chat.id,
                     "كيف تريد إضافة البطاقات؟",
                     reply_markup=markup)
    bot.register_next_step_handler(message, choose_add_mode, user_id)


def choose_add_mode(message, user_id):
    mode = message.text
    if mode == 'سؤال واحد':
        sections = list(user_questions.get(user_id, {}).keys())
        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
        for section in sections:
            markup.add(section)
        markup.add('قسم جديد')
        bot.send_message(message.chat.id,
                         "اختر القسم أو أنشئ قسمًا جديدًا:",
                         reply_markup=markup)
        bot.register_next_step_handler(message, receive_section_for_single,
                                       user_id)
    elif mode == 'دفعة واحدة':
        bot.send_message(
            message.chat.id,
            "أرسل البطاقات بهذا الشكل:\nالسؤال: نص السؤال\nالجواب: نص الجواب\n\nمثال:\nالسؤال: ما هي عاصمة فرنسا؟\nالجواب: باريس\n\nيمكنك إرسال عدة بطاقات بفاصل سطرين بين كل بطاقة."
        )
        bot.register_next_step_handler(message, process_batch_cards, user_id)


def receive_section_for_single(message, user_id):
    section = message.text
    if section == 'قسم جديد':
        bot.send_message(message.chat.id, "أدخل اسم القسم الجديد:")
        bot.register_next_step_handler(message, create_new_section, user_id)
    else:
        bot.send_message(message.chat.id, f"أدخل السؤال للقسم {section}:")
        bot.register_next_step_handler(message, receive_question, user_id,
                                       section)


def create_new_section(message, user_id):
    new_section = message.text
    if user_id not in user_questions:
        user_questions[user_id] = {}
    if new_section not in user_questions[user_id]:
        user_questions[user_id][new_section] = []
    bot.send_message(message.chat.id,
                     f"تم إنشاء القسم {new_section}. الآن أدخل السؤال:")
    bot.register_next_step_handler(message, receive_question, user_id,
                                   new_section)


def receive_question(message, user_id, section):
    question = message.text
    bot.send_message(message.chat.id, "أدخل الجواب:")
    bot.register_next_step_handler(message, receive_answer, user_id, section,
                                   question)


def receive_answer(message, user_id, section, question):
    answer = message.text
    user_questions[user_id][section].append({
        'question':
        question,
        'answer':
        answer,
        'next_review':
        datetime.datetime.now(makkah_tz).strftime('%Y-%m-%d'),
        'difficulty':
        'متوسط',
        'review_count':
        0,
        'correct_count':
        0,
        'last_reviewed':
        None
    })
    save_data()
    bot.send_message(message.chat.id,
                     f"تمت إضافة البطاقة إلى قسم {section} بنجاح!")


def process_batch_cards(message, user_id):
    cards_text = message.text
    sections = list(user_questions.get(user_id, {}).keys())

    if not sections:
        bot.send_message(message.chat.id,
                         "لا يوجد أقسام بعد. يرجى إنشاء قسم أولاً.")
        return

    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    for section in sections:
        markup.add(section)
    markup.add('قسم جديد')
    bot.send_message(message.chat.id,
                     "اختر القسم لإضافة البطاقات إليه:",
                     reply_markup=markup)
    bot.register_next_step_handler(message, process_batch_to_section, user_id,
                                   cards_text)


def process_batch_to_section(message, user_id, cards_text):
    section = message.text
    if section == 'قسم جديد':
        bot.send_message(message.chat.id, "أدخل اسم القسم الجديد:")
        bot.register_next_step_handler(message, create_new_section_for_batch,
                                       user_id, cards_text)
    else:
        added_count = add_cards_to_section(user_id, section, cards_text)
        bot.send_message(
            message.chat.id,
            f"تمت إضافة {added_count} بطاقة إلى قسم {section} بنجاح!")


def create_new_section_for_batch(message, user_id, cards_text):
    new_section = message.text
    if user_id not in user_questions:
        user_questions[user_id] = {}
    user_questions[user_id][new_section] = []
    added_count = add_cards_to_section(user_id, new_section, cards_text)
    bot.send_message(
        message.chat.id,
        f"تم إنشاء قسم {new_section} وإضافة {added_count} بطاقة بنجاح!")


def add_cards_to_section(user_id, section, cards_text):
    card_entries = cards_text.split('\n\n')
    added_count = 0

    for entry in card_entries:
        try:
            parts = [p.strip() for p in entry.split('\n') if p.strip()]
            if len(parts) >= 2:
                question = parts[0].replace('السؤال:',
                                            '').replace('سؤال:', '').strip()
                answer = parts[1].replace('الجواب:', '').replace('جواب:',
                                                                 '').strip()

                if question and answer:
                    user_questions[user_id][section].append({
                        'question':
                        question,
                        'answer':
                        answer,
                        'next_review':
                        datetime.datetime.now(makkah_tz).strftime('%Y-%m-%d'),
                        'difficulty':
                        'متوسط',
                        'review_count':
                        0,
                        'correct_count':
                        0,
                        'last_reviewed':
                        None
                    })
                    added_count += 1
        except Exception as e:
            print(f"Error processing card: {e}")
            continue

    save_data()
    return added_count


@bot.message_handler(commands=['review'])
def start_review(message):
    user_id = str(message.from_user.id)
    today = datetime.datetime.now(makkah_tz).strftime('%Y-%m-%d')

    if user_id not in user_questions or not any(
            user_questions[user_id].values()):
        bot.send_message(
            message.chat.id,
            "لا توجد بطاقات للمراجعة! استخدم /add_card لإضافة بطاقات جديدة.")
        return

    review_cards = []
    for section, cards in user_questions[user_id].items():
        for card in cards:
            if card['next_review'] <= today:
                review_cards.append((section, card))

    if not review_cards:
        bot.send_message(message.chat.id, "لا توجد بطاقات للمراجعة اليوم! 🎉")
        return

    random.shuffle(review_cards)
    bot.send_message(message.chat.id,
                     f"لديك {len(review_cards)} بطاقة للمراجعة اليوم. لنبدأ!")
    show_next_card(message, user_id, review_cards)


@bot.message_handler(commands=['stats'])
def show_stats(message):
    user_id = str(message.from_user.id)
    if user_id not in user_stats or user_stats[user_id].get(
            'total_reviews', 0) == 0:
        bot.send_message(
            message.chat.id,
            "لا توجد إحصائيات بعد. ابدأ المراجعة باستخدام /review")
        return

    stats = user_stats[user_id]
    total = stats['total_reviews']
    correct = stats['correct_answers']
    accuracy = (correct / total) * 100 if total > 0 else 0

    difficulty_counts = {'سهل': 0, 'متوسط': 0, 'صعب': 0, 'إعادة': 0}
    if user_id in user_questions:
        for section in user_questions[user_id].values():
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


@bot.message_handler(commands=['alarm'])
def set_alarm(message):
    user_id = str(message.from_user.id)
    now_makkah = datetime.datetime.now(makkah_tz)
    current_time = now_makkah.strftime("%H:%M")
    bot.send_message(
        message.chat.id, f"⏰ أدخل وقت المنبه بالتنسيق 24 ساعة (مثال: 18:30)\n"
        f"التوقيت الحالي في مكة المكرمة: {current_time}\n\n"
        f"سيتم إرسال تذكير يومي في هذا الوقت إذا كان لديك بطاقات تحتاج مراجعة."
    )
    bot.register_next_step_handler(message, save_alarm, user_id)


def save_alarm(message, user_id):
    try:
        time_str = message.text.strip()
        # التحقق من صيغة الوقت
        datetime.datetime.strptime(time_str, '%H:%M')
        user_alarms[user_id] = time_str
        save_data()

        # إرسال تأكيد مع مثال على وقت التذكير
        example_time = datetime.datetime.now(makkah_tz).replace(
            hour=int(time_str.split(':')[0]),
            minute=int(time_str.split(':')[1]))
        formatted_time = example_time.strftime(
            "%I:%M %p")  # تنسيق 12 ساعة مع AM/PM

        bot.send_message(
            message.chat.id,
            f"✅ تم ضبط المنبه على الساعة {time_str} بتوقيت مكة المكرمة\n"
            f"({formatted_time})\n\n"
            "سيصلك تذكير يومي عندما يكون لديك بطاقات تحتاج مراجعة.")

        # زر لإيقاف المنبه
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(
            telebot.types.InlineKeyboardButton("إيقاف المنبه",
                                               callback_data="stop_alarm"))
        bot.send_message(message.chat.id,
                         "يمكنك إيقاف المنبه في أي وقت:",
                         reply_markup=markup)

        # إرسال رسالة تجريبية للتأكد من عمل المنبه
        bot.send_message(message.chat.id, "⚠️ جاري اختبار المنبه...")
        check_and_send_alarm(user_id, test_mode=True)

    except ValueError:
        bot.send_message(
            message.chat.id,
            "⛔ صيغة الوقت غير صحيحة. يرجى استخدام الصيغة HH:MM مثل 18:30")


def check_and_send_alarm(user_id, test_mode=False):
    try:
        if user_id not in user_alarms:
            return

        now_makkah = datetime.datetime.now(makkah_tz)
        current_time = now_makkah.strftime('%H:%M')
        current_date = now_makkah.strftime('%Y-%m-%d')

        # في وضع الاختبار، نرسل التنبيه فوراً
        if test_mode:
            alarm_time = user_alarms[user_id]
            msg = f"🔔 هذا اختبار للمنبه:\nتم ضبط المنبه على الساعة {alarm_time} بتوقيت مكة المكرمة"
            bot.send_message(user_id, msg)
            return

        # التحقق من وقت المنبه
        if user_alarms[user_id] == current_time:
            has_reviews = False

            if user_id in user_questions:
                for section in user_questions[user_id].values():
                    for card in section:
                        if card['next_review'] <= current_date:
                            has_reviews = True
                            break
                    if has_reviews:
                        break

            if has_reviews:
                review_msg = (f"⏰ وقت المراجعة اليومية!\n"
                              f"لديك بطاقات تحتاج مراجعة.\n"
                              f"التاريخ: {current_date}\n"
                              f"الوقت: {current_time}\n\n"
                              f"استخدم /review لبدء المراجعة.")
                bot.send_message(user_id, review_msg)
            else:
                no_review_msg = (f"⏰ وقت المراجعة اليومية!\n"
                                 f"لا توجد بطاقات تحتاج مراجعة اليوم. 🎉\n"
                                 f"التاريخ: {current_date}\n"
                                 f"الوقت: {current_time}")
                bot.send_message(user_id, no_review_msg)

    except Exception as e:
        print(f"Error in alarm for user {user_id}: {e}")


@bot.message_handler(commands=['review_all'])
def review_all(message):
    user_id = str(message.from_user.id)
    if user_id not in user_questions or not any(
            user_questions[user_id].values()):
        bot.send_message(
            message.chat.id,
            "لا توجد بطاقات للمراجعة! استخدم /add_card لإضافة بطاقات جديدة.")
        return

    sections = list(user_questions[user_id].keys())
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    for section in sections:
        markup.add(section)
    msg = bot.send_message(message.chat.id,
                           "اختر القسم الذي تريد مراجعته:",
                           reply_markup=markup)
    bot.register_next_step_handler(msg, start_comprehensive_review, user_id)


def show_next_comprehensive_card(message, review_cards, index=0):
    if index >= len(review_cards):
        bot.send_message(message.chat.id,
                         "أحسنت! لقد أنهيت المراجعة الشاملة. 🎉")
        return

    section, card = review_cards[index]
    # إرسال السؤال
    bot.send_message(
        message.chat.id,
        f"السؤال ({index+1}/{len(review_cards)}):\n{card['question']}")

    # إضافة زر لإظهار الإجابة
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    markup.add('عرض الإجابة')
    msg = bot.send_message(message.chat.id,
                           "اضغط على 'عرض الإجابة' عندما تكون جاهزاً",
                           reply_markup=markup)
    bot.register_next_step_handler(msg, show_comprehensive_answer,
                                   review_cards, index)


def show_comprehensive_answer(message, review_cards, index):
    section, card = review_cards[index]
    # إظهار الإجابة
    bot.send_message(message.chat.id, f"الإجابة:\n{card['answer']}")

    # الانتقال إلى البطاقة التالية
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    if index < len(review_cards) - 1:
        markup.add('التالي')
        msg = bot.send_message(message.chat.id,
                               "اضغط 'التالي' للانتقال إلى البطاقة التالية",
                               reply_markup=markup)
        bot.register_next_step_handler(
            msg,
            lambda m: show_next_comprehensive_card(m, review_cards, index + 1))
    else:
        bot.send_message(message.chat.id,
                         "أحسنت! لقد أنهيت المراجعة الشاملة. 🎉")


def start_comprehensive_review(message, user_id):
    section = message.text
    if section not in user_questions[user_id]:
        bot.send_message(message.chat.id, "القسم غير موجود!")
        return

    review_cards = [(section, card)
                    for card in user_questions[user_id][section]]
    if not review_cards:
        bot.send_message(message.chat.id, "لا توجد بطاقات في هذا القسم!")
        return

    random.shuffle(review_cards)
    bot.send_message(
        message.chat.id,
        f"سنراجع {len(review_cards)} بطاقة من قسم {section}. لنبدأ!")
    show_next_comprehensive_card(message, review_cards)


@bot.message_handler(commands=['share'])
def share_deck(message):
    user_id = str(message.from_user.id)
    if user_id not in user_questions or not user_questions[user_id]:
        bot.send_message(message.chat.id, "لا يوجد أقسام لمشاركتها بعد.")
        return

    sections = list(user_questions[user_id].keys())
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
    for section in sections:
        markup.add(section)
    msg = bot.send_message(message.chat.id,
                           "اختر القسم الذي تريد مشاركته:",
                           reply_markup=markup)
    bot.register_next_step_handler(msg, process_deck_sharing, user_id)


def process_deck_sharing(message, user_id):
    section = message.text
    if user_id not in user_questions or section not in user_questions[user_id]:
        bot.send_message(message.chat.id, "القسم المحدد غير موجود.")
        return

    original_cards = []
    for card in user_questions[user_id][section]:
        original_cards.append({
            'question': card['question'],
            'answer': card['answer']
        })

    deck_id = str(abs(
        hash(f"{user_id}_{section}_{datetime.datetime.now()}")))[:8]
    shared_decks[deck_id] = {
        'name': section,
        'cards': original_cards,
        'owner': user_id,
        'date': datetime.datetime.now().strftime('%Y-%m-%d')
    }
    save_data()

    share_link = f"https://t.me/{bot.get_me().username}?start=import_{deck_id}"
    bot.send_message(
        message.chat.id,
        f"تم إنشاء رابط المشاركة:\n{share_link}\n\nيمكنك مشاركة هذا الرابط مع الآخرين."
    )


@bot.message_handler(commands=['import'])
def import_deck(message):
    bot.send_message(message.chat.id,
                     "أدخل رابط مجموعة البطاقات التي تريد استيرادها:")
    bot.register_next_step_handler(message, process_import,
                                   str(message.from_user.id))


def process_import(message, user_id):
    text = message.text
    if 'import_' not in text:
        bot.send_message(message.chat.id,
                         "الرابط غير صالح. يرجى استخدام رابط مشاركة صحيح.")
        return

    deck_id = text.split('import_')[-1]
    if deck_id not in shared_decks:
        bot.send_message(message.chat.id,
                         "مجموعة البطاقات غير موجودة أو تم حذفها.")
        return

    deck = shared_decks[deck_id]
    section_name = deck['name']

    if user_id not in user_questions:
        user_questions[user_id] = {}

    if section_name in user_questions[user_id]:
        section_name += f" (مستورد {datetime.datetime.now().strftime('%Y-%m-%d')})"

    user_questions[user_id][section_name] = []
    for card in deck['cards']:
        user_questions[user_id][section_name].append({
            'question':
            card['question'],
            'answer':
            card['answer'],
            'next_review':
            datetime.datetime.now(makkah_tz).strftime('%Y-%m-%d'),
            'difficulty':
            'متوسط',
            'review_count':
            0,
            'correct_count':
            0,
            'last_reviewed':
            None
        })

    save_data()
    bot.send_message(
        message.chat.id,
        f"تم استيراد مجموعة البطاقات بنجاح تحت قسم: {section_name}")


def send_alarms():
    now_makkah = datetime.datetime.now(makkah_tz)
    current_time = now_makkah.strftime('%H:%M')
    current_date = now_makkah.strftime('%Y-%m-%d')

    for user_id, alarm_time in user_alarms.items():
        if alarm_time == current_time:
            try:
                has_reviews = False

                if user_id in user_questions:
                    for section in user_questions[user_id].values():
                        for card in section:
                            if card['next_review'] <= current_date:
                                has_reviews = True
                                break
                        if has_reviews:
                            break

                if has_reviews:
                    bot.send_message(
                        user_id,
                        f"⏰ وقت المراجعة اليومية! لديك بطاقات تحتاج مراجعة.\nالتاريخ: {current_date}\nاستخدم /review لبدء المراجعة."
                    )
                else:
                    bot.send_message(
                        user_id,
                        f"⏰ وقت المراجعة اليومية! لا توجد بطاقات تحتاج مراجعة اليوم. 🎉\nالتاريخ: {current_date}"
                    )
            except Exception as e:
                print(f"Error sending alarm to {user_id}: {e}")


def schedule_alarms():
    schedule.every().minute.do(send_alarms)
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == '__main__':
    print("جاري تشغيل البوت...")
    keep_alive()
    print("تم تشغيل خادم Flask!")

    alarm_thread = Thread(target=schedule_alarms)
    alarm_thread.daemon = True
    alarm_thread.start()

    try:
        print("تم تشغيل البوت! يمكنك الآن استخدام الأوامر.")
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"حدث خطأ: {e}")
