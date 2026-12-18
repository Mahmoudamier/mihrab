<p align="center">
  <img src="app/assets/logo.png" width="128" alt="شعار مِحراب">
</p>

<h1 align="center">مِحراب | Mihrab</h1>

<p align="center">
  <a href="https://github.com/Mahmoudamier/mihrab/releases/latest/download/MIHRAB-Setup.exe">
    <img src="https://img.shields.io/badge/Download-MIHRAB--Setup.exe-1f7a4d?style=for-the-badge&logo=windows" alt="Download MIHRAB-Setup.exe">
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=flat-square&logo=windows" alt="Windows 10 / 11">
  <img src="https://img.shields.io/github/v/release/Mahmoudamier/mihrab?style=flat-square&label=version" alt="Version">
  <img src="https://img.shields.io/github/downloads/Mahmoudamier/mihrab/total?style=flat-square&label=downloads" alt="Downloads">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python" alt="Python 3.11">
</p>

<p align="center">
  <strong>تنزيل مباشر (ويندوز):</strong>
  <a href="https://github.com/Mahmoudamier/mihrab/releases/latest/download/MIHRAB-Setup.exe">MIHRAB-Setup.exe</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/Mahmoudamier/mihrab/releases/latest">كل الإصدارات</a>
</p>

<div dir="rtl">

تطبيق سطح مكتب عربي لويندوز، يجمع مواقيت الصلاة والتقويم الهجري والأذكار والمسبحة في واجهة واحدة هادئة، ويعمل دون اتصال بالإنترنت.

</div>

<p align="center">
  <img src="docs/screenshots/home.png" width="100%" alt="الشاشة الرئيسية — الصلاة القادمة والعد التنازلي">
</p>

> **Status:** source-available preview. No license has been selected yet; until a `LICENSE` file is added, all rights are reserved. Please open an issue before reusing the code.

---

## مِحراب بالعربية

### الأقسام الأربعة

| القسم | ما يقدّمه |
| --- | --- |
| **الرئيسية** | الصلاة القادمة، العد التنازلي، مواقيت اليوم، حالة الأذان، ملخّص الأذكار والمسبحة |
| **مواقيت الصلاة** | المواقيت اليومية والشهرية، طريقة الحساب، مذهب العصر، زوايا الفجر والعشاء، التعديلات اليدوية |
| **التقويم الهجري** | التاريخ الهجري، شبكة الشهر، المناسبات، تعديل بداية الشهر (±3 أيام) |
| **المسبحة والأذكار** | أذكار الصباح والمساء والنوم وغيرها، عدّاد مسبحة بأهداف وذاكرة يومية |

الإعدادات متاحة دائمًا من زر الترس في الشريط العلوي، وليست قسمًا من الأقسام الأربعة.

### ما أُزيل في هذا الإصدار

قارئ القرآن، ومتابعة الصلاة، والقبلة. التطبيق **لا يراقب العبادة ولا يسأل عن أداء الصلاة**، ولا يسجّل أي حالة صلاة تلقائيًا.

### المزايا

- مواقيت صلاة محسوبة محليًا (بدون أي واجهة برمجية عبر الإنترنت)، مع افتراضي **الهيئة المصرية العامة للمساحة**، ودعم طريقة أم القرى ورابطة العالم الإسلامي وغيرها.
- منطقة زمنية IANA كاملة لكل موقع، مع التعامل الصحيح مع التوقيت الصيفي المصري (`Africa/Cairo`).
- تحديد الموقع تلقائيًا عبر خدمة موقع ويندوز بعد إذنك، مع بديل يدوي دائم (بحث مدينة أو إدخال الإحداثيات).
- أذان قابل للتخصيص: استيراد ملفات، تعيين ملف لكل صلاة، معاينة، مستوى صوت عام ولكل صلاة، وتعطيل صلاة بعينها. يُوجَّه الصوت تلقائيًا إلى جهاز الإخراج النشط في ويندوز (السماعات أو مكبرات الصوت) ويتابع تغيّره أثناء التشغيل، مع إمكانية تثبيت جهاز معيّن من الإعدادات.
- يعمل الأذان والتذكيرات والتطبيق مصغّرًا أو بعد إغلاق النافذة إلى شريط النظام.
- أيقونة شريط النظام تعرض الصلاة القادمة والعد التنازلي بالثواني، وتتحدث تلقائيًا عند دخول وقت الصلاة وعند منتصف الليل.
- أداة عائمة اختيارية: تعرض الصلاة القادمة والعد التنازلي، والتاريخ الهجري، وعدًّا تنازليًا لمناسبة إسلامية (مثل قدوم رمضان أو العيد). يمكن اختيار ما يظهر فيها من إعدادات الأداة أو من قائمتها، وهي قابلة للسحب وتُحفظ في موضعها.
- تحديثات من GitHub Releases: فحص يدوي أو تلقائي مرة كل 24 ساعة، ملاحظات الإصدار، تنزيل مع تقدم، تأجيل، والتثبيت فقط بموافقتك. يتم التحقق من SHA-256 دائمًا، ومن توقيع Ed25519 إلزاميًا عند تضمين المفتاح العام، قبل أي تثبيت، ثم يُعاد تشغيل التطبيق بعد التحديث الصامت.
- نسخ احتياطي يدوي واستعادة، ونسخة أمان تلقائية قبل ترقية قاعدة البيانات.
- واجهة عربية أصلية من اليمين إلى اليسار، مع إمكانية التبديل إلى الإنجليزية، ومظهر داكن/فاتح/تلقائي بهوية مِحراب (أخضر غامق، ذهبي هادئ، عاجي).
- لا حسابات، لا تتبّع، ولا إرسال لموقعك أو عباداتك إلى أي خادم.

### متطلبات التشغيل

- **ويندوز 10 (64 بت) أو ويندوز 11**.
- لا يحتاج المستخدم النهائي إلى Python أو أي نافذة أوامر؛ المثبّت يتضمن كل ما يحتاجه.
- مساحة قرص تقريبية: 250–350 ميجابايت بعد التثبيت (بسبب محرك الويب المضمّن).
- اتصال بالإنترنت مطلوب فقط للتحقق من التحديثات وتنزيلها، أو لتحديد الموقع عبر ويندوز. مواقيت الصلاة والأذكار تعمل دون اتصال.

### التثبيت

1. نزّل `MIHRAB-Setup.exe` من صفحة [Releases](../../releases) (أو شغّل `MIHRAB-Setup.exe` الموجود مباشرة في جذر المشروع بعد البناء).
2. شغّل المثبّت. التثبيت لكل مستخدم ولا يحتاج صلاحيات مدير.
3. عند أول تشغيل ستجد القاهرة كموقع افتراضي؛ غيّر مدينتك من **الإعدادات ← الموقع**.

بيانات المستخدم تُحفظ في `%APPDATA%\Mihrab` (قاعدة البيانات، ملفات الأذان، النسخ الاحتياطية، السجلات) ولا يحذفها التحديث أو إلغاء التثبيت.

### الخصوصية

- تُحسب مواقيت الصلاة على جهازك اعتمادًا على الإحداثيات المحفوظة محليًا.
- لا يُرسل الموقع الدقيق إلى أي خادم. عند تحديد الموقع تلقائيًا يُستخدم الإحداثيات لاختيار أقرب مدينة محفوظة في التطبيق، ويُحفظ كل شيء محليًا.
- لا توجد تحليلات أو حسابات أو إعلانات.
- التحديثات تُنزّل من مستودع GitHub المُعلن فقط، ويُرفض أي ملف لا يطابق البصمة المنشورة.

### البناء من المصدر

يتطلب Python 3.11 (64 بت) و[Inno Setup 6](https://jrsoftware.org/isdl.php) لبناء المثبّت.

```powershell
python -m pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File build.ps1
```

- مجلد التطبيق الجاهز (ملفات بناء مؤقتة): `dist\Mihrab\Mihrab.exe`
- **المثبّت النهائي للمستخدم:** `MIHRAB-Setup.exe` في جذر المشروع (يُنسخ تلقائيًا بعد كل بناء ناجح)
- مجلد النشر النظيف لجزء GitHub Releases: `dist-public\` (يحتوي `MIHRAB-Setup.exe` وبصمته و`SHA256SUMS.txt` وتوقيع `.sig` إن وُجد)
- ملفات البناء المؤقتة/المرقّمة بالإصدار: `release\Mihrab-Setup-<version>.exe` و`release\SHA256SUMS.txt`

أوامر التطوير المفيدة:

```powershell
$env:PYTHONIOENCODING="utf-8"; python -m unittest discover -s tests -v
$env:MIHRAB_HOME="$env:TEMP\mihrab-dev"; $env:MIHRAB_DEV="1"; python app\main.py
```

### التحديثات

يعتمد التحديث على GitHub Releases. قبل النشر:

1. ارفع الإصدار (`APP_VERSION` في `app/core/paths.py`) ووسم Git مثل `v1.1.0`.
2. يعمل سير العمل `.github/workflows/release.yml` تلقائيًا على بناء المثبّت وبصمته ورفعه إلى صفحة الإصدار.
3. يقرأ التطبيق المستودع من `app/assets/update-repo.txt` الذي يكتبه سير العمل، أو من متغير البيئة `MIHRAB_UPDATE_REPO=owner/repo` للتجربة المحلية.

التفاصيل الكاملة في [docs/UPDATES.md](docs/UPDATES.md).

### لقطات الشاشة

<div dir="rtl">

لقطات حقيقية من التطبيق (1320×860) مولّدة عبر `python tools/capture_docs.py`.

#### الرئيسية — الصلاة القادمة والعد التنازلي

![الرئيسية — الصلاة القادمة والعد التنازلي](docs/screenshots/home.png)

#### مواقيت الصلاة — اليوم والشهر وطريقة الحساب

![مواقيت الصلاة](docs/screenshots/prayer.png)

#### التقويم الهجري — الشهر والمناسبات

![التقويم الهجري](docs/screenshots/hijri.png)

#### الأذكار والمسبحة

![الأذكار والمسبحة](docs/screenshots/azkar.png)

</div>

### الترخيص

لم يُختر ترخيص بعد. لا يوجد ملف `LICENSE` في هذا المستودع، ولذلك تُحفظ جميع الحقوق لأصحاب المشروع افتراضيًا. لا تفترض أي إذن لإعادة الاستخدام أو إعادة التوزيع حتى يُضاف ترخيص صريح.

### شكر وتقدير

- بيانات المدن: GeoNames (CC BY 4.0).
- الأذكار: حصن المسلم (واجهة hisnmuslim.com العامة).
- الخط: IBM Plex Sans Arabic (SIL Open Font License).
- أيقونات الواجهة: مجموعة مرسومة بأسلوب Lucide.

---

## Mihrab in English

Mihrab is an Arabic-first Windows desktop companion for prayer times, the Hijri calendar, azkar and tasbeeh. It runs fully offline for everything that matters, and never monitors or records worship.

### Four sections only

1. **Home** — next prayer, live countdown, today's times, adhan status, azkar/tasbeeh summary.
2. **Prayer Times** — daily and monthly timetables, calculation method, Asr school, Fajr/Isha angles, per-prayer adjustments.
3. **Hijri Calendar** — Hijri date, month grid, occasions, month-start adjustment (±3 days).
4. **Tasbeeh & Azkar** — morning/evening/sleep and other azkar, plus a persistent tasbeeh counter.

Settings is always reachable from the gear button in the top bar and is intentionally not a fifth section.

The Quran reader, prayer tracker and Qibla screen were removed in 1.1. There is no automatic marking of prayers and no prompt asking whether a prayer was performed.

### Highlights

- Local prayer-time engine (no online API). EGYPT is the default method; other conventions, high-latitude rules, time formats and manual offsets are supported.
- Correct IANA time zones, including Egypt's DST rules (`Africa/Cairo`).
- Automatic location through Windows Location Services after permission, with an always-available manual city/coordinate fallback.
- Adhan imports, per-prayer files, preview, global and per-prayer volume, and per-prayer enable/disable. Playback automatically follows the active Windows output device (headphones or speakers), switches mid-playback when it changes, and can optionally be pinned to a specific device in Settings.
- Tray tooltip with the next prayer and a per-second countdown, switching automatically at prayer time and midnight; explicit **Quit Mihrab**.
- Optional floating widget showing the next prayer countdown, today's Hijri date and a live countdown to an important Islamic event (such as Ramadan or Eid). Each block can be toggled from the widget's right-click menu or Settings; the widget is draggable, can stay on top, and remembers its position.
- GitHub Releases updater: manual or 24-hour automatic check, release notes, progress, postpone, and install only after explicit approval. SHA-256 verification is mandatory and an Ed25519 signature is enforced whenever a public key is bundled (fail-closed); installation only starts after the app has closed its window and database, and the installer reopens Mihrab afterwards.
- Local backups, a safety backup before destructive database migrations, and no reset of settings, azkar, tasbeeh or adhan files on update.
- Arabic RTL UI with optional English, light/dark/system themes, and the Mihrab palette (deep forest green, muted gold, ivory).
- No accounts, no analytics, no upload of your location or worship data.

### Requirements

- Windows 10 x64 or Windows 11.
- End users do not need Python or a console; the installer bundles the runtime.
- Roughly 250–350 MB installed (embedded web engine).
- Internet is needed only for update checks/downloads and Windows location detection.

### Install

Download `MIHRAB-Setup.exe` from [Releases](../../releases) (or run the `MIHRAB-Setup.exe` that the build places directly in the project root) and run it. The default install is per-user and does not require administrator rights. User data lives in `%APPDATA%\Mihrab` and survives updates and uninstalls.

### Build

```powershell
python -m pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File build.ps1
```

Outputs: `MIHRAB-Setup.exe` in the project root (the end-user installer), `dist-public\` (clean folder for GitHub Releases: installer, `.sha256`, `SHA256SUMS.txt`, optional `.sig`), `dist\Mihrab\Mihrab.exe` (app folder), and the versioned build artifact in `release\`.

### Update publishing and security

The workflow `.github/workflows/release.yml` builds on every `v*` tag, embeds the repository slug into the app, computes SHA-256 digests, optionally signs with Ed25519 via repository secrets, and publishes the installer, checksum and signature to GitHub Releases.

- `MIHRAB_UPDATE_PUBKEY` — base64 or PEM Ed25519 public key embedded in the app.
- `MIHRAB_SIGN_KEY_B64` — base64 Ed25519 private key used only by CI to sign builds.
- Private keys must never be committed. See [docs/UPDATES.md](docs/UPDATES.md).

The updater refuses to install when no published SHA-256 digest/checksum is available, when the digest does not match, or when the Ed25519 signature is missing/invalid while a public key is bundled (fail-closed). After a silent update the installer reopens Mihrab automatically.

### License

No license has been selected yet. There is no `LICENSE` file, so all rights are reserved by default. Do not assume permission to reuse or redistribute until an explicit license is added.
