# Sinf yordamchisi — Telegram bot + Mini App

## Deploy (Render, bepul)
1. GitHub'da yangi repo oching va shu papkani yuklang.
2. BotFather: `/newbot` → token oling. Mini app uchun alohida sozlash shart emas (kod menu tugmasini o'zi qo'yadi).
3. render.com → New → Blueprint → repo'ni tanlang.
4. Environment: `BOT_TOKEN`, `ADMIN_IDS`, `BASE_URL` (Render bergan https manzil).
5. Deploy tugagach botga `/start` yozing.

Eslatma: Render bepul rejada fayl tizimi vaqtincha — baza o'chib ketishi mumkin. Doimiy saqlash uchun
Render "Disk" (pullik) yoki Railway Volume ulang va `DB_PATH=/data/data.db` qiling.
Bepul rejada servis uxlab qolmasligi uchun uptimerobot.com orqali `/health` ni 5 daqiqada pinglang
(aks holda 7:00 eslatma ketmay qolishi mumkin).

## Admin buyruqlari
/dars 1|1|08:30|Matematika|12-xona · /dars_ochir id · /jadval
/vazifa_qosh Fan|matn · /elon matn
