"""Hand-written فَطِن messages (Saudi / Gulf / wider Middle East, Arabic + English).

Written by the team for this project, modelled on public scam warnings
(Saudi CST, SAMA, banks, Absher, Saudi Post). All names, numbers and domains are
fictional. Every 3rd message of each block goes to the held-out TEST split
so test messages are never seen in training.

Run:  python -m data.handwritten.build_handwritten   ->  data/handwritten/fatin_handwritten.csv
"""
import csv
from pathlib import Path

# (text, lang)   lang: ar-sa (Saudi/Gulf), ar-msa, ar-eg, ar-other, en, mix
SCAM = [
    # --- fake bank / card alerts
    ("عميلنا العزيز، تم إيقاف بطاقة مدى الخاصة بك مؤقتاً. لإعادة التفعيل حدّث بياناتك: http://mada-sa-update.com", "ar-sa"),
    ("مصرف الراجحي: تم رصد عملية دخول غير معتادة على حسابك، اذا لم تكن انت يرجى التحقق فوراً alrajhi-secure.top", "ar-sa"),
    ("البنك الأهلي: حسابك بيتجمد خلال ٢٤ ساعة بسبب عدم تحديث الهوية الوطنية، حدثها من هنا https://bit.ly/3snbUp", "ar-sa"),
    ("عزيزي العميل تم خصم ٣٥٠٠ ريال من حسابك، إذا لم تقم بهذه العملية اتصل فوراً على 0551234098 لإلغائها", "ar-sa"),
    ("هلا، معك موظف بنك الرياض. وصلك الحين رمز من البنك، عطني اياه عشان نوقف العملية المشبوهة على حسابك", "ar-sa"),
    ("تنبيه أمني: بطاقتك المنتهية بـ 4471 تحتاج تحديث رمز CVV وتاريخ الانتهاء عبر الرابط riyadbank-sa.cc/card", "ar-sa"),
    ("Alinma Bank: Your account has been temporarily suspended. Verify your identity within 12 hours: https://alinma-verify.online", "en"),
    ("SNB Alert: A new device was added to your account. If this wasn't you, cancel it here: http://snb-cancel-device.xyz", "en"),
    ("Dear customer, your Al Rajhi card will be blocked today. Update your card details now: rajhi-card.support/update", "en"),
    ("بنك البلاد: لم يتم تحديث بياناتك منذ فترة، سيتم تعليق الخدمات البنكية. للتحديث ادخل رقم البطاقة والرقم السري هنا: bilad-online.me", "ar-sa"),
    ("STC Pay: محفظتك بتنقفل اليوم بسبب نقص بيانات، وثق حسابك ع الرابط https://stcpay-kyc.site", "ar-sa"),
    ("ساما: تم رصد مخالفات على حسابك البنكي، يرجى تأكيد بياناتك البنكية لتجنب الإيقاف sama-check.info", "ar-sa"),
    ("Emirates NBD: Your debit card has been deactivated. Reactivate now to avoid permanent closure: enbd-reactivate.com", "en"),
    ("بنك مصر: تم ايقاف الفيزا بتاعتك، كلمنا على الرقم ده 01001234567 وابعت الكود اللي هيوصلك علشان نفعّلها", "ar-eg"),
    ("بيت التمويل الكويتي: يرجى تحديث بياناتك خلال 24 ساعة لتجنب تجميد الحساب kfh-update.co", "ar-other"),
    # --- government impersonation (Absher, Nafath, Tawakkalna, traffic, ZATCA)
    ("أبشر: انتهت صلاحية هويتك الوطنية، يرجى التجديد خلال 48 ساعة لتجنب الغرامة عبر absher-sa.co/renew", "ar-sa"),
    ("نفاذ: طلب دخول جديد لحسابك، أرسل الرقم الظاهر لك للموافقة على الطلب على الواتساب 0569981234", "ar-sa"),
    ("وزارة الداخلية: لديك مخالفة مرورية غير مسددة بقيمة 500 ريال، سيتم مضاعفة المبلغ إذا لم تسدد اليوم saher-pay.top", "ar-sa"),
    ("هيئة الزكاة والضريبة: لديك مبلغ مسترد 1,850 ريال، ادخل بياناتك البنكية لاستلامه https://zatca-refund.site", "ar-sa"),
    ("توكلنا: تم تعليق حالتك الصحية، حدث بياناتك الآن لتجنب منعك من دخول المنشآت tawakkalna-app.info", "ar-sa"),
    ("حساب المواطن: تم إيقاف الدعم عنك لعدم تحديث بيانات التابعين، حدثها قبل نهاية الدورة: http://ca-gov-sa.com", "ar-sa"),
    ("Absher: Your iqama will expire in 2 days. Renew now to avoid a SAR 1000 penalty: http://absher-renew.xyz", "en"),
    ("ناجز: صدر بحقك حكم غيابي، لعرض تفاصيل القضية وسداد المبلغ قبل التنفيذ ادخل najiz-sa.online", "ar-sa"),
    ("المرور: تم رصد مخالفة قطع إشارة على مركبتك، اطلع على صورة المخالفة t.ly/Mrr2", "ar-sa"),
    ("الإقامة: يجب تحديث بيانات البصمة لتجنب إيقاف الإقامة. أرسل صورة الهوية والرقم السري لأبشر على الواتساب", "ar-sa"),
    ("Dubai Police: You have an unpaid traffic fine of AED 900. Pay within 24 hours to avoid vehicle impound: dxb-fines.top", "en"),
    ("وزارة الصحة: تم اختيارك لصرف بدل علاج، أكمل بياناتك واسم البنك ورقم الآيبان https://moh-benefit.site", "ar-sa"),
    # --- delivery fee scams
    ("البريد السعودي: شحنتك معلقة بسبب عنوان غير مكتمل، ادفع 9 ريال رسوم إعادة التوصيل: spl-redeliver.com", "ar-sa"),
    ("أرامكس: طردك محتجز في الجمارك، لاستلامه يرجى سداد رسوم جمركية 14.50 ريال https://aramex-sa.top/pay", "ar-sa"),
    ("سمسا: تعذر توصيل شحنتك اليوم، حدد موعد جديد وادفع رسوم التخزين من هنا smsa-ksa.info", "ar-sa"),
    ("SPL: Your parcel could not be delivered due to unpaid customs fee (SAR 12). Pay here: http://saudipost-fee.com", "en"),
    ("Aramex: Your shipment is on hold. Confirm your address and pay the 7.99 SAR delivery fee: aramex-track.live", "en"),
    ("DHL Express: Package pending payment. Please settle the redelivery charge today: dhl-ksa-pay.xyz/track", "en"),
    ("ناقل: طلبك بانتظار الدفع، سدد 6 ريال خلال ساعتين وإلا سيتم إرجاع الشحنة naqel-ksa.cc", "ar-sa"),
    ("زاجل: شحنتك موقوفة، يرجى تحديث العنوان ودفع رسوم بسيطة bit.ly/zjl22", "ar-sa"),
    ("Emirates Post: your package is held at our facility. Pay AED 5 release fee: emiratespost-release.top", "en"),
    ("البريد المصري: طردك متوقف في الجمارك، ادفع 25 جنيه رسوم شحن من الرابط egpost-fee.online", "ar-eg"),
    # --- prize / WhatsApp / telecom
    ("مبروك! رقمك فاز بسحب موسم الرياض بجائزة 50,000 ريال، لاستلام الجائزة ارسل اسمك ورقم الآيبان على الواتساب 0533001122", "ar-sa"),
    ("الف مبروك تم اختيارك ضمن الفائزين في مسابقة اليوم الوطني، اضغط لاستلام هديتك s.id/yawm94", "ar-sa"),
    ("STC: مبروك ربحت باقة انترنت مفتوح سنة كاملة مجاناً! فعلها الحين قبل انتهاء العرض stc-gift.click", "ar-sa"),
    ("موبايلي: رصيدك يتضاعف! تم اختيار رقمك لهدية 500 ريال، أرسل رمز التحقق اللي بيوصلك لتفعيل الهدية", "ar-sa"),
    ("Congratulations! You have won an iPhone 16 Pro in the Noon anniversary draw. Claim your prize: noon-winner.shop", "en"),
    ("WhatsApp Gold: You've been selected for a free upgrade. Activate now: wa-gold.top", "en"),
    ("تهانينا! فزت بقسيمة شرائية من جرير بقيمة 1000 ريال، ادخل بياناتك لاستلامها jarir-gift.vip", "ar-sa"),
    ("زين: شريحتك بتنقطع خلال ساعتين إذا ما وثقت بياناتك، وثقها من هنا https://zain.sa.support-kyc.cc", "ar-sa"),
    ("يا هلا اخوي، أرسلت لك رمز بالغلط على جوالك، تكفى ارسله لي ضروري", "ar-sa"),
    ("السلام عليكم، أنا صاحب الطلب على حراج، بيوصلك كود من ٦ أرقام عطني اياه عشان أأكد الحجز", "ar-sa"),
    ("Hi mum, my phone broke, this is my new number. Can you send me the code that just came to your phone? urgent", "en"),
    ("صديقك أضافك لمسابقة واتساب، ارسل الكود المكون من 6 أرقام للمشاركة وربح 2000 ريال", "ar-sa"),
    ("Your Apple ID has been locked for security reasons. Verify your account immediately: appleid-verify-support.com", "en"),
    ("Netflix: Your payment failed. Update your billing details within 24 hours or your account will be suspended: netflix-billing.site", "en"),
    ("مبروك ربحت سيارة لكزس في سحب نون، ادفع رسوم التسجيل 300 ريال لاستلام الجائزة", "ar-sa"),
    # --- job scams
    ("مطلوب موظفين للعمل من المنزل، دخل يومي من 300 إلى 800 ريال بدون خبرة، تواصل واتساب 0598877665", "ar-sa"),
    ("فرصة عمل في أرامكو براتب 18,000 ريال، ادفع رسوم تسجيل 200 ريال لتأكيد المقابلة", "ar-sa"),
    ("وظيفة دوام جزئي، ساعة يومياً من جوالك، ربح يومي 500 ريال. راسلنا على تليجرام t.me/easyjobs_ksa", "ar-sa"),
    ("Part-time job: earn 400 SAR per day liking videos from home. No experience needed. WhatsApp: wa.me/966500001111", "en"),
    ("We reviewed your CV. Remote position, daily salary $150, contact our HR on Telegram to start today.", "en"),
    ("نيوم توظف! وظائف براتب مغري بدون شهادات، سجل بياناتك ورقم الهوية من هنا neom-jobs.online", "ar-sa"),
    ("شركة كبرى تطلب مسوقين اونلاين، عمولة يومية مضمونة، كلمنا على الواتس", "ar-sa"),
    ("مطلوب مندوبين توصيل، تحويل عمولات يومية لحسابك، فقط أرسل صورة الهوية ورقم الحساب البنكي", "ar-sa"),
    # --- investment
    ("استثمر 1000 ريال واربح 10,000 خلال أسبوع مع منصة تداول معتمدة، أرباح مضمونة! سجل الآن invest-ksa.vip", "ar-sa"),
    ("فرصة استثمارية في أسهم أرامكو بعائد يومي 5%، تواصل مع مستشارك على الواتساب", "ar-sa"),
    ("Double your money in 7 days with our AI crypto bot. Guaranteed profit. Join: cryptoai-profit.top", "en"),
    ("منصة بيتكوين سعودية، ضاعف فلوسك خلال 3 أيام، المقاعد محدودة اليوم فقط", "ar-sa"),
    # --- refund / misc
    ("تم إرجاع مبلغ 299 ريال لك من أمازون، لاسترداد المبلغ ادخل بيانات بطاقتك amazon-refund.cc", "ar-sa"),
    ("Your tax rebate of SAR 1,240 is ready. Click to claim and enter your bank details: zatca-rebate.online", "en"),
    ("فاتورة الكهرباء: لديك مبلغ مستحق للاسترداد 430 ريال، اضغط على الرابط لاستلامه se-refund.top", "ar-sa"),
    ("PayPal: Unusual activity detected. Confirm your login details to restore access: paypal-resolution.info", "en"),
    ("Microsoft: Your mailbox is full and will be deleted. Validate your account here http://outlook-verify.xyz", "en"),
    ("عزيزي المشترك، تم سحب 99 ريال اشتراك شهري، لإلغاء الاشتراك اضغط هنا وادخل رقم البطاقة cancel-sub.site", "ar-sa"),
    ("تم حجز عمرة مجانية باسمك من وزارة الحج، أكد الحجز بإرسال صورة الجواز والهوية على 0501239876", "ar-sa"),
    ("الحين! آخر فرصة لاستلام دعم سكني 50 ألف ريال، املأ بياناتك البنكية قبل الساعة 12 sakani-dam.online", "ar-sa"),
    ("Hello, this is the Saudi Post. We tried to deliver your parcel twice. Reply with your card number to reschedule.", "en"),
    ("أخوي أنا عالق بالمطار وجوالي خربان، حول لي 2000 ريال على هالحساب وأرجعها لك بكرة ضروري", "ar-sa"),
    ("انت محظوظ! رقمك من ضمن 10 أرقام فائزة بسيارة. تواصل مع مكتب الجوائز على الرقم 0544332211", "ar-sa"),
    ("Your WhatsApp account will be deactivated in 24h. Verify by sending the 6-digit code you received.", "en"),
    ("ابشر: يرجى تحديث بيانات المركبة، رابط التحديث: absherr.com/vehicle", "ar-sa"),
    ("تنبيه: بطاقة تمارا الخاصة بك متأخرة السداد، سيتم رفع اسمك لسمة إذا لم تسدد عبر tamara-pay.site", "ar-sa"),
]

SAFE = [
    # --- genuine OTP notices
    ("رمز التحقق الخاص بك هو 482916. لا تشارك هذا الرمز مع أي شخص. مصرف الراجحي", "ar-sa"),
    ("أبشر: رمز التحقق 7731، صالح لمدة 5 دقائق. لا تعطه لأي شخص حتى لو ادعى أنه من أبشر", "ar-sa"),
    ("نفاذ: تم تسجيل دخولك بنجاح إلى منصة قوى", "ar-sa"),
    ("Your STC Pay verification code is 553201. Do not share this code with anyone.", "en"),
    ("Use 904412 to verify your Careem account. Never share this code.", "en"),
    ("رمز الدخول لتطبيق صحتي: 1189. لا تشاركه", "ar-sa"),
    ("Your Noon OTP is 3321. It expires in 10 minutes. Noon will never call you to ask for it.", "en"),
    ("البنك الأهلي: رمز التحقق لعملية شراء بقيمة 230.00 ريال لدى جرير هو 66120. لا تشاركه", "ar-sa"),
    ("WhatsApp code: 482-117. Don't share this code with others.", "en"),
    ("تمارا: رمز التحقق الخاص بك 7810", "ar-sa"),
    # --- genuine bank transaction notices
    ("شراء عبر نقاط البيع: بطاقة مدى 4471* بمبلغ 85.50 ريال لدى بنده، الرصيد المتاح 3,210.40 ريال", "ar-sa"),
    ("تم إيداع راتب شهر نوفمبر 9,850.00 ريال في حسابك المنتهي بـ 7712. مصرف الراجحي", "ar-sa"),
    ("حوالة واردة: 1,500 ريال من محمد العتيبي إلى حسابك 3301*. بنك الرياض", "ar-sa"),
    ("Purchase of SAR 42.00 at STARBUCKS with card ending 1180 was successful. Available limit SAR 8,200.", "en"),
    ("تم سداد فاتورة الكهرباء بمبلغ 312 ريال بنجاح عبر سداد. شكراً لاستخدامك الإنماء", "ar-sa"),
    ("Your salary of SAR 12,400 has been credited to account ending 0098. SNB", "en"),
    ("تم تفعيل خدمة آبل باي لبطاقتك بنجاح. إذا لم تقم بذلك تواصل معنا على الرقم الموحد 920003344", "ar-sa"),
    ("Riyad Bank: Your card statement for November is now available in the Riyad Bank app.", "en"),
    # --- genuine delivery updates
    ("سمسا: شحنتك رقم 290018833 في الطريق إليك وسيتم توصيلها اليوم بين 2 و 6 مساءً", "ar-sa"),
    ("أرامكس: تم توصيل شحنتك بنجاح. نتمنى لك يوماً سعيداً", "ar-sa"),
    ("Your Amazon.sa order #402-1182 has shipped and will arrive Tuesday. Track it in the Amazon app.", "en"),
    ("البريد السعودي: وصلت شحنتك إلى مكتب بريد أبها، يمكنك استلامها خلال 7 أيام بإبراز الهوية", "ar-sa"),
    ("هنقرستيشن: طلبك من البيك في الطريق، المندوب بيوصل خلال 15 دقيقة", "ar-sa"),
    ("جاهز: تم استلام طلبك ويتم تحضيره الآن", "ar-sa"),
    ("Noon: Your order has been delivered. Rate your experience in the app.", "en"),
    ("SPL: Your shipment RR123456789SA is out for delivery today.", "en"),
    ("تم شحن طلبك من نمشي وسيصلك خلال 3-5 أيام عمل. تتبع الطلب من التطبيق", "ar-sa"),
    # --- government / service notices (info only)
    ("أبشر: تم تجديد رخصة القيادة بنجاح، صالحة حتى 1452/03/14هـ", "ar-sa"),
    ("موعدك في مستشفى الملك فهد يوم الأحد الساعة 9:30 صباحاً، عيادة الأسنان. للإلغاء استخدم تطبيق صحتي", "ar-sa"),
    ("وزارة التعليم: تم إعلان نتائج الفصل الدراسي الأول، يمكنكم الاطلاع عليها عبر منصة مدرستي", "ar-sa"),
    ("حساب المواطن: تم إيداع الدعم لهذا الشهر في حسابك البنكي", "ar-sa"),
    ("ناجز: تم تحديد موعد جلستك يوم الثلاثاء الساعة 10 صباحاً، التفاصيل في حسابك على najiz.sa", "ar-sa"),
    ("المرور: تم تسجيل مخالفة على مركبتك، يمكنك الاطلاع عليها وسدادها عبر أبشر أو تطبيق البنك", "ar-sa"),
    ("Absher: Your exit/re-entry visa has been issued successfully.", "en"),
    ("وزارة الصحة: موعد جرعة التطعيم لطفلك يوم الخميس في مركز صحي الحمراء", "ar-sa"),
    ("الدفاع المدني: تنبيه، يتوقع هطول أمطار غزيرة على منطقة الباحة، نأمل الابتعاد عن مجاري السيول", "ar-sa"),
    ("هيئة الزكاة والضريبة: تذكير بموعد تقديم إقرار ضريبة القيمة المضافة قبل نهاية الشهر عبر zatca.gov.sa", "ar-sa"),
    ("جامعة الباحة: تبدأ اختبارات نهاية الفصل يوم الأحد القادم، الجدول متاح على بوابة الطالب", "ar-sa"),
    # --- telecom / promos from known brands (no data requests)
    ("STC: تم تجديد باقتك بنجاح. رصيد البيانات المتبقي 120 جيجا", "ar-sa"),
    ("موبايلي: فاتورتك لشهر نوفمبر 230 ريال، تاريخ الاستحقاق 5 ديسمبر. ادفع عبر تطبيق موبايلي", "ar-sa"),
    ("زين: استمتع بخصم 20% على باقات الإنترنت هذا الأسبوع، التفاصيل في تطبيق زين", "ar-sa"),
    ("جرير: تخفيضات نهاية العام حتى 40% على الإلكترونيات في جميع الفروع", "ar-sa"),
    ("Extra: Black Friday deals are live! Visit extra.com or your nearest showroom.", "en"),
    ("البيك: جرب وجبتنا الجديدة، متوفرة الآن في جميع الفروع", "ar-sa"),
    ("Careem: Your ride with Ahmed has ended. Total SAR 23.50 charged to your card.", "en"),
    # --- personal / family / work chats (Gulf, Egyptian, English)
    ("هلا والله، وش أخبارك؟ متى ترجع من الرياض؟", "ar-sa"),
    ("زين، أشوفك بعد المغرب في القهوة المعتادة", "ar-sa"),
    ("يمه بكرة بمر عليكم الصبح، تبين شي من السوق؟", "ar-sa"),
    ("الحين وصلت البيت، الحمدلله على السلامة", "ar-sa"),
    ("اخوي ارسل لي موقع الاستراحة لو سمحت", "ar-sa"),
    ("لا تنسى اجتماع الفريق بكرة الساعة 10، جيب اللابتوب معك", "ar-sa"),
    ("مبروك التخرج يا بطل! فخورين فيك ❤️", "ar-sa"),
    ("الف مبروك المولود، الله يحفظه ويجعله من مواليد السعادة", "ar-sa"),
    ("تكفى ذكرني أدفع فاتورة النت بكرة", "ar-sa"),
    ("السلام عليكم دكتور، هل المحاضرة اليوم حضوري أو عن بعد؟", "ar-msa"),
    ("يا جماعة العشاء عندي الخميس، لا أحد يتأخر", "ar-sa"),
    ("ازيك يا صاحبي، عامل ايه؟ وحشتني والله", "ar-eg"),
    ("ماما أنا هتأخر شوية النهاردة عندي امتحان", "ar-eg"),
    ("حبيبي شو صار معك بالمقابلة؟ طمني", "ar-other"),
    ("Can you send me the slides from today's lecture?", "en"),
    ("Happy birthday bro! Have an amazing year 🎉", "en"),
    ("I'm running 10 minutes late, sorry. Start without me.", "en"),
    ("Don't forget to bring the charger tomorrow", "en"),
    ("الاجتماع تأجل للساعة 3، بلغ البقية", "ar-sa"),
    ("ابوي يقول تعال بسرعة الغدا جاهز", "ar-sa"),
    ("رحت للبنك اليوم وخلصت معاملة القرض الحمدلله", "ar-sa"),
    ("شفت مباراة الهلال أمس؟ وش هالمستوى!", "ar-sa"),
    ("رصيدي خلص، تقدر تكلمني بعدين؟", "ar-sa"),
    ("Meeting notes are in the shared drive. Let me know if anything's missing.", "en"),
    ("يا شباب الرحلة للباحة يوم الجمعة، كل واحد يجيب أغراضه", "ar-sa"),
    ("ارسلت لك الملف على الايميل، شيكه وقلي رأيك", "ar-sa"),
    ("Your Uber Eats order from Shawarmer is on the way.", "en"),
    ("Thanks for applying to the Data Analyst role at our company. We will review your application and contact you via email.", "en"),
    ("Jadarat: Your job application status has been updated. Log in to jadarat.sa to view it.", "en"),
    ("تم قبولك في برنامج التدريب الصيفي، سيتم التواصل معك عبر البريد الرسمي للجامعة", "ar-sa"),
    ("تذكير: موعد صيانة السيارة لدى الوكالة يوم السبت الساعة 8 صباحاً", "ar-sa"),
    ("خالتي تسلم عليك وتقول لا تنسى تزورها", "ar-sa"),
    ("Mobily: Your bill of SAR 145 is due on 10 Dec. Pay easily through the Mobily app.", "en"),
    ("الراجحي: نود إشعارك بأن الفرع سيكون مغلقاً يوم الجمعة للصيانة", "ar-sa"),
    # --- more genuine English service notices (balance the English data)
    ("Uber: Your trip with Khalid has ended. SAR 31.20 was charged to your Visa ending 4412.", "en"),
    ("Jahez: Your order from Kudu has been delivered. Enjoy your meal!", "en"),
    ("Your Apple Pay card ending 7781 was used for SAR 18.00 at Dunkin. Available balance SAR 2,140.", "en"),
    ("STC: Your monthly bill of SAR 230 is ready. View it in the MySTC app.", "en"),
    ("Zain: You have used 80% of your data bundle. Renew anytime from the Zain app.", "en"),
    ("Your appointment at the dental clinic is confirmed for Sunday 10:30 AM. Reply 1 to confirm attendance.", "en"),
    ("HungerStation: Your rider is nearby. Please be ready to receive your order.", "en"),
    ("Thank you for shopping at Jarir Bookstore. Your invoice total is SAR 349.", "en"),
    ("Your flight SV1023 to Jeddah departs at 18:40 from Terminal 1. Check in online in the Saudia app.", "en"),
    ("Careem Plus: Your subscription renews on 3 January. Manage it in the app.", "en"),
    ("Dear student, the library will close at 8 PM during the exam period.", "en"),
    ("Your package from AliExpress has arrived at the SMSA branch in Abha. Pick it up with your ID.", "en"),
    ("Reminder: team meeting moved to 2 PM, room B12.", "en"),
    ("Your Noon order of SAR 129 has been confirmed. Estimated delivery: Thursday.", "en"),
    ("Al Rajhi Bank: Transfer of SAR 500 to Fahad was completed successfully.", "en"),
]


def main():
    out = Path(__file__).with_name("fatin_handwritten.csv")
    rows = []
    for label, block in ((1, SCAM), (0, SAFE)):
        for i, (text, lang) in enumerate(block):
            rows.append({"text": text, "label": label, "lang": lang, "source": "fatin_handwritten",
                         "split": "test" if i % 3 == 2 else "train"})
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["text", "label", "lang", "source", "split"])
        w.writeheader()
        w.writerows(rows)
    n_test = sum(r["split"] == "test" for r in rows)
    print(f"wrote {len(rows)} messages ({sum(r['label'] for r in rows)} scam) -> {out}  [test: {n_test}]")


if __name__ == "__main__":
    main()
