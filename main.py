                import telebot
                import datetime
                import random
                import json
                import os
                import pytz  # إضافة مكتبة pytz للتعامل مع التوقيتات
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

                # تحديد توقيت مكة المكرمة
                makkah_tz = pytz.timezone('Asia/Riyadh')  # توقيت المملكة العربية السعودية (مكة المكرمة)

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
                DIFFICULTY_LEVELS = {
                    'سهل': 4,  # أيام
                    'متوسط': 2,
                    'صعب': 1,
                    'إعادة': 1  # يوم واحد
                }

                # وظيفة لحفظ البيانات
                def save_data():
                    data = {
                        'user_questions': dict(user_questions),
                        'user_stats': user_stats,
                        'user_alarms': user_alarms,
                        'shared_decks': shared_decks
                    }
                    with open('database.json', 'w', encoding='utf-8') as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)

                # أوامر البوت
                @bot.message_handler(commands=['start'])
                def send_welcome(message):
                    user_id = str(message.from_user.id)

                    welcome_msg = """
                مرحباً! أنا بوت المراجعة الذكية. إليك الأوامر المتاحة:
                /add_card - إضافة بطاقات جديدة
                /review - بدء المراجعة اليومية
                /stats - عرض إحصائياتك
                /alarm - ضبط منبه للتذكير
                /share - مشاركة مجموعة بطاقات
                /import - استيراد مجموعة بطاقات
                """
                    bot.reply_to(message, welcome_msg)

                # ... (ابقاء جميع الدوال الأخرى كما هي حتى دالة process_deck_sharing)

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
                    msg = bot.send_message(message.chat.id, "اختر القسم الذي تريد مشاركته:", reply_markup=markup)
                    bot.register_next_step_handler(msg, process_deck_sharing, user_id)

                def process_deck_sharing(message, user_id):
                    section = message.text
                    if user_id not in user_questions or section not in user_questions[user_id]:
                        bot.send_message(message.chat.id, "القسم المحدد غير موجود.")
                        return

                    # إنشاء نسخة من البطاقات الأصلية (بدون بيانات المراجعة)
                    original_cards = []
                    for card in user_questions[user_id][section]:
                        original_cards.append({
                            'question': card['question'],
                            'answer': card['answer']
                        })

                    # إنشاء رمز فريد للمجموعة
                    deck_id = str(abs(hash(f"{user_id}_{section}_{datetime.datetime.now()}" )))[:8]
                    shared_decks[deck_id] = {
                        'name': section,
                        'cards': original_cards,
                        'owner': user_id,
                        'date': datetime.datetime.now().strftime('%Y-%m-%d')
                    }
                    save_data()

                    share_link = f"https://t.me/{bot.get_me().username}?start=import_{deck_id}"
                    bot.send_message(message.chat.id, f"تم إنشاء رابط المشاركة:\n{share_link}\n\nيمكنك مشاركة هذا الرابط مع الآخرين.")

                @bot.message_handler(commands=['alarm'])
                def set_alarm(message):
                    user_id = str(message.from_user.id)
                    now_makkah = datetime.datetime.now(makkah_tz)
                    current_time = now_makkah.strftime("%H:%M")
                    bot.send_message(message.chat.id, f"أدخل وقت المنبه بالتنسيق 24 ساعة (مثال: 18:30)\nالتوقيت الحالي في مكة المكرمة: {current_time}")
                    bot.register_next_step_handler(message, save_alarm, user_id)

                def save_alarm(message, user_id):
                    try:
                        time_str = message.text
                        # التحقق من صيغة الوقت
                        datetime.datetime.strptime(time_str, '%H:%M')
                        user_alarms[user_id] = time_str
                        save_data()

                        # إرسال تأكيد
                        now_makkah = datetime.datetime.now(makkah_tz)
                        current_date = now_makkah.strftime("%Y-%m-%d")
                        bot.send_message(message.chat.id, f"تم ضبط المنبه على الساعة {time_str} بتوقيت مكة المكرمة.\nسيتم تذكيرك يومياً في هذا الوقت.")

                        # إرسال رسالة توضح كيفية إيقاف المنبه
                        markup = telebot.types.InlineKeyboardMarkup()
                        markup.add(telebot.types.InlineKeyboardButton("إيقاف المنبه", callback_data="stop_alarm"))
                        bot.send_message(message.chat.id, "يمكنك إيقاف المنبه في أي وقت:", reply_markup=markup)
                    except ValueError:
                        bot.send_message(message.chat.id, "صيغة الوقت غير صحيحة. يرجى استخدام الصيغة HH:MM")

                # ... (ابقاء جميع الدوال الأخرى كما هي)

                # جدولة التذكيرات
                def send_alarms():
                    now_makkah = datetime.datetime.now(makkah_tz)
                    current_time = now_makkah.strftime('%H:%M')
                    current_date = now_makkah.strftime('%Y-%m-%d')

                    for user_id, alarm_time in user_alarms.items():
                        if alarm_time == current_time:
                            try:
                                # التحقق مما إذا كان هناك بطاقات تحتاج مراجعة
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
                                    bot.send_message(user_id, f"⏰ وقت المراجعة اليومية! لديك بطاقات تحتاج مراجعة.\nالتاريخ: {current_date}\nاستخدم /review لبدء المراجعة.")
                                else:
                                    bot.send_message(user_id, f"⏰ وقت المراجعة اليومية! لا توجد بطاقات تحتاج مراجعة اليوم. 🎉\nالتاريخ: {current_date}")
                            except Exception as e:
                                print(f"Error sending alarm to {user_id}: {e}")

                # تشغيل الجدولة
                def schedule_alarms():
                    schedule.every().minute.do(send_alarms)
                    while True:
                        schedule.run_pending()
                        time.sleep(1)

                # بدء البوت
                if __name__ == '__main__':
                    print("جاري تشغيل البوت...")
                    keep_alive()
                    print("تم تشغيل خادم Flask!")

                    # بدء thread للتذكيرات
                    alarm_thread = Thread(target=schedule_alarms)
                    alarm_thread.daemon = True
                    alarm_thread.start()

                    try:
                        print("تم تشغيل البوت! يمكنك الآن استخدام الأوامر.")
                        bot.infinity_polling(timeout=10, long_polling_timeout=5)
                    except Exception as e:
                        print(f"حدث خطأ: {e}")