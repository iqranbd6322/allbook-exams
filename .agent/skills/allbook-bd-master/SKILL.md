---
name: allbook-bd-master
description: >-
  AllBook.bd (www.allbook.bd) প্রজেক্টের এ টু জেড সম্পূর্ণ মাস্টার রেকর্ড,
  অটোমেশন বট, GitHub Actions শিডিউল, Blogger থিম ডিজাইন, টেলিগ্রাম ও হোয়াটসঅ্যাপ
  ইন্টিগ্রেশন, থার্ড-পার্টি লিংক, সিক্রেটস ম্যানেজমেন্ট ও ডিজাস্টার রিকভারি গাইড।
  ভবিষ্যতে AllBook.bd নিয়ে যেকোনো কাজ বা আপডেটের আগে এই স্কিলটি অবশ্যই পড়তে হবে।
---

# AllBook.bd — এ টু জেড মাস্টার রেকর্ড ও স্কিল গাইড

> **নিরাপত্তা নোট:** এই ফাইলে কোনো ব্যক্তিগত পাসওয়ার্ড বা গোপন API Key প্লেইন-টেক্সটে রাখা হয়নি, যাতে ফাইলটি নিরাপদে **GitHub, Google Drive এবং পিসিতে** ব্যাকআপ রাখা যায়। প্রতিটি পাসওয়ার্ড/টোকেন কোথায় সংরক্ষিত আছে এবং কীভাবে রিকভার করতে হবে তা নিচে ধাপে ধাপে দেওয়া আছে।

---

## ১. প্রজেক্টের মূল পরিচয় ও লিংকসমূহ

| বিবরণ | মান / লিংক |
| :--- | :--- |
| **মূল ওয়েবসাইট** | `https://www.allbook.bd/` |
| **Blogger Blog ID** | `2310551399154438372` |
| **Blogger ড্যাশবোর্ড** | `https://www.blogger.com/blog/posts/2310551399154438372` |
| **Blogger থিম এডিটর** | `https://www.blogger.com/blog/themes/2310551399154438372` |
| **GitHub রিপোজিটরি** | `https://github.com/iqranbd6322/allbook-exams` |
| **GitHub Actions (বট লগ)** | `https://github.com/iqranbd6322/allbook-exams/actions` |
| **GitHub Secrets (সব API Key)** | `https://github.com/iqranbd6322/allbook-exams/settings/secrets/actions` |
| **অফিসিয়াল টেলিগ্রাম চ্যানেল** | `AllBook.bd — Job Prep & Live Exam` → `https://t.me/allbook_bd` (`@allbook_bd`) |
| **টেলিগ্রাম অটো-পোস্ট বট** | `AllBook.bd Auto-Post Bot` → `@allbook_bd_autopost_bot` *(চ্যানেলের Admin)* |
| **লোকাল ওয়ার্কস্পেস পাথ** | `c:\Users\SK\Documents\antigravity\beautiful-babbage` |

---

## ২. ওয়েবসাইট ডিজাইন, ফন্ট, কালার ও SEO সেটআপ (লাইভ)

### ক) ভিজ্যুয়াল ডিজাইন (ডিজাইন A — ব্যালেন্সড ২-কলাম এডিটোরিয়াল)
- **লোগো:** বর্তমান **AllBook.bd** (`ALLBOOK.BD — YOUR GATEWAY TO KNOWLEDGE`) লোগোটি অপরিবর্তিত রাখা হয়েছে *(কখনো বদলানো যাবে না)*।
- **বাংলা ও ইংরেজি ফন্ট (`abswer.com` ম্যাচ):** Google Fonts থেকে **`Noto Serif Bengali`** (বাংলা) + **`Inter`** (ইংরেজি ও সংখ্যা)।
- **কালার থিম:** শান্ত ও চোখের আরামদায়ক **সাদা (`#FFFFFF` / `#F8FBFF`) ও হালকা নীল (`#EFF6FF` / `#2563EB`)**।
- **ডেস্কটপ লেআউট:** বামপাশে স্লিম **দুপুর ২টার লাইভ এক্সাম ব্যানার** + **ক্যাটাগরি চিপস** (`সব পোস্ট`, `🎯 চাকরি প্রস্তুতি হাব`, `📢 সরকারি চাকরি`, `📚 ৫১তম বিসিএস`, `📝 লাইভ এক্সাম`, `🛠️ ফ্রি টুলস ▾`) + **২-কলাম পোস্ট কার্ড গ্রিড**; ডানপাশে ক্লিন সাদা **Popular Posts** ও **Labels** সাইডবার।
- **মোবাইল লেআউট (`390px` ভেরিফাইড, `0px overflow`):**
  - লাইভ এক্সাম ব্যানার ও `পরীক্ষা দিন →` বাটন একদম সেন্টার্ড।
  - `🛠️ ফ্রি টুলস ▾` বাটনে ক্লিক করলে **৫টি ফ্রি টুলের এক্সপ্যান্ডেবল ড্রয়ার** খুলে যায় (আইকন, টাইটেল ও সাব-টাইটেলসহ)।
  - ১-কলাম ফুল-উইথ ক্লিন পোস্ট কার্ড।
- **টেলিগ্রাম লিংক:** ওয়েবসাইটের হেডার, সাইডবার, পোস্ট পেজ ও ফুটারের সব ৪টি টেলিগ্রাম লিংক এখন শুধু `https://t.me/allbook_bd`।

### খ) AdSense ও SEO সেফটি সেটআপ
- **অটো `<meta name="description">` ফলব্যাক:** Blogger থিমের `<head>`-এ `<b:if cond='data:view.isSingleItem and !data:blog.metaDescription'>` যুক্ত করা আছে, যাতে Blogger API দিয়ে পাবলিশ হওয়া প্রতিটি পোস্টে অটোমেটিক ১৪০-অক্ষরের `<meta name="description">` ও `og:description` রেন্ডার হয়।
- **সেফ অ্যাড জোন:** `.ab-adsense-safe-zone` (২৪px সেফ মার্জিন, খালি থাকলে লুকানো থাকে — অ্যাডসেন্স অ্যাপ্রুভালের আগে কোনো ফেক অ্যাড বক্স দেখায় না)।
- **সিঙ্গেল ক্লিন PDF বাটন:** জব পোস্টের শেষে কোনো লম্বা `iframe` প্রিভিউ নেই; শুধু ১টি ক্লিন বাটন (`📄 অফিশিয়াল বিজ্ঞপ্তি / পিডিএফ দেখুন ও ডাউনলোড করুন ↗`) আছে।

---

## ৩. অটোমেশন বট ও GitHub Actions শিডিউল (এ টু জেড)

সব বট **GitHub Actions**-এ সম্পূর্ণ ফ্রিতে ও অটোমেটিক চলে (পিসি বন্ধ থাকলেও চলবে):

| # | ওয়ার্কফ্লো ফাইল | পাইথন স্ক্রিপ্ট | সময় (বাংলাদেশ সময়) | Cron (UTC) | কী কাজ করে |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **১** | `.github/workflows/auto-post.yml` | `scripts/auto_post_bot.py` | **সকাল ৭:০০টা** ও **সন্ধ্যা ৬:৩০টা** | `55 0 * * *` এবং `25 12 * * *` | `data/topics_queue.json` থেকে মৌলিক বাংলা SEO আর্টিকেল + WebP থাম্বনেইল বানিয়ে AllBook.bd-এ পাবলিশ করে এবং **WhatsApp গ্রুপ + `@allbook_bd` টেলিগ্রামে** অটো-শেয়ার করে। |
| **২** | `.github/workflows/daily-live-exam.yml` | `scripts/daily_exam_bot.py` | **প্রতিদিন দুপুর ২:০০টা** *(১ জানুয়ারি ২০২৭ থেকে চালু)* | `55 7 * * *` | `data/question_bank.json` (৪,৮১৩টি যাচাইকৃত MCQ) থেকে সাপ্তাহিক রুটিন অনুযায়ী ইন্টারঅ্যাক্টিভ লাইভ MCQ এক্সাম + লিডারবোর্ড পাবলিশ করে এবং **WhatsApp + `@allbook_bd`-এ** অটো-শেয়ার করে। |
| **৩** | `.github/workflows/job-news-monitor.yml` | `scripts/job_news_bot.py` | **প্রতি ২ ঘণ্টা পরপর** | `15 */2 * * *` | ১৮টি অফিশিয়াল সরকারি পোর্টাল স্ক্যান করে (২-লেয়ার ফিল্টারসহ) নতুন জব সার্কুলার/পরীক্ষার তারিখ/রেজাল্ট পাবলিশ করে + **OneSignal Push + WhatsApp + `@allbook_bd`** অ্যালার্ট পাঠায়। |
| **৪** | `.github/workflows/update-exams.yml` | `scripts/check_govt_exams.py` | **প্রতি ৬ ঘণ্টা পরপর** | `0 */6 * * *` | সরকারি পরীক্ষার কাউন্টডাউন ও নোটিশ `data/exams.json`-এ আপডেট করে। |

### সাপ্তাহিক লাইভ এক্সাম রুটিন (প্রতিদিন দুপুর ২:০০টা)
- **শনিবার:** বিসিএস প্রিলিমিনারি স্পেশাল (`৩০ প্রশ্ন | ২৫ মিনিট | নেগেটিভ ০.৫০`) — অটোমেটিক `data/bcs_cycle.json` অনুযায়ী সক্রিয় বিসিএস নম্বর (`৫১তম বিসিএস`) নেয়।
- **রবিবার:** প্রাইমারি সহকারী শিক্ষক স্পেশাল (`৩০ প্রশ্ন | ২৫ মিনিট | নেগেটিভ ০.২৫`)
- **সোমবার:** বাংলা ভাষা ও সাহিত্য স্পেশাল (`২৫ প্রশ্ন | ২০ মিনিট | নেগেটিভ ০.২৫`)
- **মঙ্গলবার:** English Grammar ও Vocabulary (`২৫ প্রশ্ন | ২০ মিনিট | নেগেটিভ ০.২৫`)
- **বুধবার:** গণিত ও মানসিক দক্ষতা স্পেশাল (`২৫ প্রশ্ন | ২৫ মিনিট | নেগেটিভ ০.২৫`)
- **বৃহস্পতিবার:** সাধারণ জ্ঞান, বিজ্ঞান ও আইসিটি (`৩০ প্রশ্ন | ২০ মিনিট | নেগেটিভ ০.২৫`)
- **শুক্রবার:** মেগা লাইভ মডেল টেস্ট (`৫০ প্রশ্ন | ৪০ মিনিট | নেগেটিভ ০.৫০`)

---

## ৪. গুরুত্বপূর্ণ ডেটা ফাইল ও অটো বিসিএস সাইকেল

- **`data/bcs_cycle.json`** — সক্রিয় বিসিএস সাইকেল কনফিগ (`active_bcs_number: 51`)। পরীক্ষার তারিখ (`exam_date: "YYYY-MM-DD"`) বসালে ওই তারিখ পার হওয়ার পরদিনই বট অটোমেটিক `51` → `52` (`৫২তম বিসিএস`) করে নেবে।
- **`data/topics_queue.json`** — মোট ১৫৬টি টপিক (১৫১টি বাকি = টানা ৭৫ দিনের অটো-পোস্ট)।
- **`data/question_bank.json`** — ৪,৮১৩টি যাচাইকৃত ১০ম–৫০তম বিসিএস MCQ (টানা ১৪৫+ দিনের লাইভ এক্সাম)।
- **`data/exams.json`** — সরকারি পরীক্ষার আপডেট ও কাউন্টডাউন।
- **`data/seen_job_notices.json`** — প্রকাশিত জব নোটিশের ডুপ্লিকেট প্রিভেনশন লগ।

---

## ৫. ওয়েবসাইটের সব ফ্রি টুল ও জরুরি পেজ

### ফ্রি টুল ও হাব পেজসমূহ:
1. **চাকরি প্রস্তুতি হাব:** `https://www.allbook.bd/p/job-preparation-hub.html`
2. **টেলিটক ছবি ও স্বাক্ষর রিসাইজার:** `https://www.allbook.bd/p/teletalk-photo-signature-resizer.html`
3. **সিগনেচার ব্যাকগ্রাউন্ড রিমুভার ও প্রো কালারাইজার:** `https://www.allbook.bd/p/signature-bg-remover-pro-colorizer.html`
4. **সরকারি চাকরির বয়স ক্যালকুলেটর:** `https://www.allbook.bd/p/govt-job-age-calculator.html`
5. **নেগেটিভ মার্কস ও স্কোর ক্যালকুলেটর:** `https://www.allbook.bd/p/negative-marks-calculator.html`
6. **সরকারি চাকরির পরীক্ষায় অংশগ্রহণের নিয়ম:** `https://www.allbook.bd/p/govt-exam-attend-guide.html`
7. **প্রফেশনাল সিভি মেকার:** `https://www.allbook.bd/p/professional-cv-maker.html`
8. **এনআইডি কার্ড ফ্রন্ট-ব্যাক জয়েনার:** `https://www.allbook.bd/p/nid-card-front-back-joiner-online-free.html`

### পলিসি ও লিগ্যাল পেজসমূহ:
- Privacy Policy: `https://www.allbook.bd/p/privacy-and-policy.html`
- Terms & Conditions: `https://www.allbook.bd/p/terms-and-conditions.html`
- About Us: `https://www.allbook.bd/p/about-us.html`
- Contact Us: `https://www.allbook.bd/p/contact-us.html`
- Disclaimer: `https://www.allbook.bd/p/disclaimer.html`
- DMCA: `https://www.allbook.bd/p/dmca.html`
- Sitemap: `https://www.allbook.bd/p/sitemap.html` ও `https://www.allbook.bd/sitemap.xml`

---

## ৬. ব্যবহৃত সকল থার্ড-পার্টি সাইট ও ড্যাশবোর্ড লিংক

| সার্ভিস | কী কাজে ব্যবহৃত | ড্যাশবোর্ড / লিংক |
| :--- | :--- | :--- |
| **Blogger (Google)** | ওয়েবসাইট হোস্টিং, পোস্ট ও থিম | `https://www.blogger.com/` |
| **GitHub** | কোড ব্যাকআপ ও ফ্রি অটোমেশন সার্ভার | `https://github.com/iqranbd6322/allbook-exams` |
| **Telegram Web** | চ্যানেল ম্যানেজমেন্ট (`@allbook_bd`) | `https://web.telegram.org/a/` |
| **Telegram `@BotFather`** | বট টোকেন (`@allbook_bd_autopost_bot`) | `https://t.me/BotFather` |
| **Green-API** | হোয়াটসঅ্যাপ গ্রুপে অটো-মেসেজ পাঠানো | `https://console.green-api.com/` |
| **Groq Console** | ফ্রি ফাস্ট AI আর্টিকেল জেনারেটর (Primary) | `https://console.groq.com/keys` |
| **Google AI Studio (Gemini)** | ব্যাকআপ AI আর্টিকেল জেনারেটর | `https://aistudio.google.com/apikey` |
| **Google Cloud Console** | Blogger API v3 OAuth (`credentials.json`) | `https://console.cloud.google.com/` |
| **OneSignal** | ওয়েবসাইটে ফ্রি ওয়েব পুশ নোটিফিকেশন | `https://dashboard.onesignal.com/` |
| **Google Apps Script** | লাইভ এক্সাম লিডারবোর্ড (`leaderboard_apps_script.gs`) | `https://script.google.com/` |
| **Google Search Console** | সাইটম্যাপ ও ইনডেক্সিং মনিটর | `https://search.google.com/search-console` |
| **Google AdSense** | ওয়েবসাইট মনিটাইজেশন | `https://www.google.com/adsense/` |
| **Google Fonts** | `Noto Serif Bengali` + `Inter` ফন্ট | `https://fonts.google.com/` |

### মনিটরকৃত ১৮টি অফিশিয়াল সরকারি পোর্টাল (`scripts/job_news_bot.py`):
`bpsc.gov.bd`, `dpe.gov.bd`, `ntrca.gov.bd`, `dshe.gov.bd`, `erecruitment.bb.org.bd`, `joinbangladesharmy.army.mil.bd`, `joinnavy.navy.mil.bd`, `joinairforce.baf.mil.bd`, `police.gov.bd`, `bgb.gov.bd`, `ansarvdp.gov.bd`, `fireservice.gov.bd`, `coastguard.gov.bd`, `alljobs.teletalk.com.bd`, `railway.gov.bd`, `nbr.gov.bd`, `dghs.gov.bd`, `bjsc.gov.bd`।

---

## ৭. পাসওয়ার্ড, টোকেন ও সিক্রেটস কোথায় আছে?

> **গুরুত্বপূর্ণ:** আপনার Google, GitHub বা Telegram অ্যাকাউন্টের ব্যক্তিগত পাসওয়ার্ড AI কখনোই সংরক্ষণ করে না (ওগুলো আপনার ব্রাউজারে লগইন করা ছিল)। বটগুলোর সব API Key ও Token নিরাপদে **GitHub Secrets**-এ সেভ করা আছে:
> `https://github.com/iqranbd6322/allbook-exams/settings/secrets/actions`

### GitHub Secrets-এর সম্পূর্ণ তালিকা (১৩টি):
1. `BLOGGER_CLIENT_ID` — Google Cloud Console (OAuth Client) / লোকাল `credentials.json`
2. `BLOGGER_CLIENT_SECRET` — Google Cloud Console / লোকাল `credentials.json`
3. `BLOGGER_REFRESH_TOKEN` — লোকাল `token.json` (দরকার হলে `python scripts/show_blogger_secrets.py` দিয়ে দেখা যায়)
4. `GROQ_API_KEY` — `https://console.groq.com/keys` থেকে রিজেনারেট করা যায়
5. `GEMINI_API_KEY` — `https://aistudio.google.com/apikey` থেকে রিজেনারেট করা যায়
6. `GREEN_API_ID` — `https://console.green-api.com/` ইনস্ট্যান্স আইডি
7. `GREEN_API_TOKEN` — `https://console.green-api.com/` এপিআই টোকেন
8. `WHATSAPP_GROUP_ID` — হোয়াটসঅ্যাপ গ্রুপ আইডি (`...@g.us`)
9. `TELEGRAM_BOT_TOKEN` — Telegram-এ `@BotFather` → `/mybots` → `@allbook_bd_autopost_bot` → **API Token**
10. `TELEGRAM_CHAT_ID` — `@allbook_bd`
11. `ONESIGNAL_APP_ID` — OneSignal Dashboard → Settings → Keys & IDs
12. `ONESIGNAL_REST_API_KEY` — OneSignal Dashboard → Settings → Keys & IDs
13. `LEADERBOARD_API_URL` — Google Apps Script Web App URL

---

## ৮. ল্যাপটপ ক্র্যাশ বা প্রজেক্ট ডিলিট হলে ৫ মিনিটে রিকভারি গাইড

আপনার ল্যাপটপ হঠাৎ বন্ধ হয়ে গেলে বা Antigravity প্রজেক্ট ডিলিট হয়ে গেলেও **কিছুই হারাবে না**, কারণ পুরো কোড ও অটোমেশন **GitHub-এ ক্লাউডে সেভ করা আছে**!

১. নতুন ফোল্ডারে টার্মিনাল খুলে কমান্ড দিন:
```bash
git clone https://github.com/iqranbd6322/allbook-exams.git
cd allbook-exams
```
২. GitHub Actions বটগুলো রিকভার করারও দরকার নেই — ওগুলো আগে থেকেই GitHub সার্ভারে অটোমেটিক চলতে থাকবে!
৩. শুধু লোকালভাবে `blogger_cli.py` চালাতে চাইলে পিসির নিরাপদ ব্যাকআপ (যেমন Google Drive) থেকে `credentials.json` ও `token.json` ফাইল দুটো এই ফোল্ডারে কপি করে রাখুন।
৪. আর এই `SKILL.md` ফাইলটি GitHub-এর `.agent/skills/allbook-bd-master/SKILL.md`-এ থাকায়, ভবিষ্যতে যেকোনো নতুন পিসিতে এই রিপো ক্লোন করলেই Antigravity নিজে থেকেই পুরো প্রজেক্ট সম্পর্কে সব জেনে যাবে!

---

## ৯. ভবিষ্যতের এজেন্টের জন্য বাধ্যতামূলক নিয়মাবলি

1. **Google AdSense প্রথম আবেদনে অ্যাপ্রুভাল = ১ নম্বর অগ্রাধিকার:** কখনোই কপিরাইটযুক্ত পাইরেটেড বইয়ের PDF হোস্ট বা লিংক করা যাবে না, কোনো ফেক অ্যাড বক্স রাখা যাবে না, এবং সবসময় পরিচ্ছন্ন, অরিজিনাল ও ফাস্ট UX বজায় রাখতে হবে।
2. **অনুমতি ছাড়া কোনো লাইভ পরিবর্তন নয়:** যেকোনো কোড, থিম, বা পোস্ট পরিবর্তনের আগে ইউজারকে স্পষ্টভাবে জিজ্ঞেস করে সরাসরি **"হ্যাঁ"** অনুমতি নিয়ে তবেই কাজ করতে হবে।
3. **ব্র্যান্ডিং নিয়ম:** বর্তমান **AllBook.bd** লোগো কখনো পরিবর্তন করা যাবে না; ফন্ট সবসময় **`Noto Serif Bengali` + `Inter`** এবং কালার থিম শান্ত **সাদা ও হালকা নীল** রাখতে হবে।
