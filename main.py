"""
MULTI-TENANT BOT
=================
.env faylida:
  MASTER_TOKEN=asosiy_bot_tokeni

Lokatsiya 2 xil:
  1. Oddiy lokatsiya — admin bir marta yuboradi, saqlanib qoladi
  2. Live Location  — admin yuboradi, telefon harakat qilganda
                      Telegram avtomatik yangilab turadi
"""

import asyncio
import json
import os
from datetime import datetime, date
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

load_dotenv()

MASTER_TOKEN = ("8650728230:AAE5uPKFHqZhDacwVmV7X5pUdCUmoL1wEbk")
master_bot   = Bot(token=MASTER_TOKEN)
master_dp    = Dispatcher(storage=MemoryStorage())

os.makedirs("data/bots", exist_ok=True)

# ─── JSON ─────────────────────────────────────────────────────
def jload(f):
    if not os.path.exists(f): return {}
    try:
        c = open(f, encoding="utf-8").read().strip()
        return json.loads(c) if c else {}
    except: return {}

def jsave(f, d):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as x:
        json.dump(d, x, ensure_ascii=False, indent=2)

ACCOUNTS_F = "data/accounts.json"
def get_accounts(): return jload(ACCOUNTS_F)
def save_accounts(d): jsave(ACCOUNTS_F, d)

def bdir(token): return f"data/bots/{token.replace(':', '_')[:20]}"
def bl(token, f): return jload(f"{bdir(token)}/{f}.json")
def bs(token, f, d): jsave(f"{bdir(token)}/{f}.json", d)

def find_reply(token, text):
    for k, v in bl(token, "replies").items():
        if k.lower() in text.lower(): return v
    return None

def is_blocked(token, uid):
    return bl(token, "users").get(str(uid), {}).get("blocked", False)

def add_user(token, user):
    users = bl(token, "users"); uid = str(user.id)
    if uid not in users:
        users[uid] = {"user_id": user.id, "username": user.username or "",
                      "full_name": user.full_name or "", "blocked": False,
                      "joined": datetime.now().isoformat()}
    s = bl(token, "stats"); t = str(date.today())
    s["total"] = s.get("total", 0) + 1
    if s.get("day") != t: s["day"] = t; s["today"] = 0
    s["today"] = s.get("today", 0) + 1
    bs(token, "users", users); bs(token, "stats", s)

running_bots = {}

# ═══════════════════════════════════════════════════════════════
#  FOYDALANUVCHI BOTI
# ═══════════════════════════════════════════════════════════════
def create_user_bot(token: str, admin_id: int):
    ubot = Bot(token=token)
    udp  = Dispatcher(storage=MemoryStorage())

    class St(StatesGroup):
        kw       = State()
        rtext    = State()
        rmedia   = State()
        rbuttons = State()
        bc       = State()
        welcome  = State()
        blk      = State()
        unblk    = State()

    # ── Keyboards ─────────────────────────────────────────────
    def adm_kb():
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="📋 Avto javoblar",    callback_data="u_replies"),
                InlineKeyboardButton(text="➕ Javob qo'shish",   callback_data="u_add"),
            ],
            [
                InlineKeyboardButton(text="📊 Statistika",       callback_data="u_stats"),
                InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="u_users"),
            ],
            [
                InlineKeyboardButton(text="📢 Broadcast",        callback_data="u_broadcast"),
                InlineKeyboardButton(text="👋 Xush kelibsiz",    callback_data="u_welcome"),
            ],
            [
                InlineKeyboardButton(text="📍 Lokatsiya",         callback_data="u_location"),
                InlineKeyboardButton(text="🚫 Bloklash",          callback_data="u_block"),
            ],
            [
                InlineKeyboardButton(text="✅ Blokdan chiqarish", callback_data="u_unblock"),
            ],
        ])

    def back_kb():
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="u_back")]
        ])

    def skip_kb():
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⏭ O'tkazish", callback_data="u_skip")],
            [InlineKeyboardButton(text="🔙 Orqaga",   callback_data="u_back")],
        ])

    def loc_kb():
        loc = bl(token, "location")
        has_loc = bool(loc.get("lat"))
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="🗑 Lokatsiyani o'chirish" if has_loc else "📍 Hozircha yo'q",
                callback_data="u_loc_clear" if has_loc else "u_location"
            )],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="u_back")],
        ])

    def parse_buttons(text):
        if not text: return None
        rows = []
        for line in text.strip().splitlines():
            line = line.strip()
            if not line: continue
            if "|" in line:
                p = line.split("|", 1)
                rows.append([InlineKeyboardButton(text=p[0].strip(), url=p[1].strip())])
            else:
                rows.append([InlineKeyboardButton(text=line, callback_data=f"mb_{line[:50]}")])
        return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None

    # ── Javob yuborish ────────────────────────────────────────
    async def send_reply(chat_id, reply, bc_id=None):
        mt = reply.get("media_type"); m = reply.get("media"); t = reply.get("text", "")
        kb = parse_buttons(reply.get("buttons"))
        ext = {"parse_mode": "HTML"}
        if bc_id: ext["business_connection_id"] = bc_id
        try:
            if m and mt == "photo":
                await ubot.send_photo(chat_id, m, caption=t or None, reply_markup=kb, **ext)
            elif m and mt == "video":
                await ubot.send_video(chat_id, m, caption=t or None, reply_markup=kb, **ext)
            elif t:
                await ubot.send_message(chat_id, t, reply_markup=kb, **ext)
        except Exception as e: print(f"Javob xatosi: {e}")

        # Lokatsiya ham yuborilsinmi?
        if reply.get("send_location"):
            loc = bl(token, "location")
            if loc.get("lat"):
                le = {}
                if bc_id: le["business_connection_id"] = bc_id
                try:
                    await ubot.send_location(chat_id, loc["lat"], loc["lon"], **le)
                except Exception as e: print(f"Lokatsiya xatosi: {e}")

    # ── /start ────────────────────────────────────────────────
    @udp.message(Command("start"))
    async def u_start(message: types.Message, state: FSMContext):
        await state.clear()
        user = message.from_user
        add_user(token, user)
        if user.id == admin_id:
            await message.answer("👑 <b>Admin panel</b>", reply_markup=adm_kb(), parse_mode="HTML")
        else:
            s = bl(token, "settings")
            w = s.get("welcome", f"👋 Salom, <b>{user.full_name}</b>!")
            await message.answer(w.replace("{name}", user.full_name), parse_mode="HTML")

    @udp.message(Command("admin"))
    async def u_admin(message: types.Message, state: FSMContext):
        if message.from_user.id != admin_id: return
        await state.clear()
        await message.answer("👑 <b>Admin panel</b>", reply_markup=adm_kb(), parse_mode="HTML")

    # ── Xabar qayta ishlash ───────────────────────────────────
    async def process_msg(message: types.Message, bc_id=None):
        user = message.from_user
        if is_blocked(token, user.id):
            if not bc_id: await message.answer("🚫 Siz bloklangansiz.")
            return
        add_user(token, user)
        text  = message.text or message.caption or ""
        reply = find_reply(token, text) if text else None
        if reply: await send_reply(message.chat.id, reply, bc_id=bc_id)

    @udp.message(F.text & ~F.text.startswith("/"))
    async def u_text(message: types.Message, state: FSMContext):
        if message.from_user.id == admin_id and await state.get_state():
            await u_admin_input(message, state); return
        await process_msg(message)

    @udp.message(F.photo | F.video)
    async def u_media_msg(message: types.Message, state: FSMContext):
        if message.from_user.id == admin_id and await state.get_state() == St.rmedia:
            await u_admin_input(message, state); return
        await process_msg(message)

    # ── LOKATSIYA — oddiy va Live ─────────────────────────────
    @udp.message(F.location)
    async def u_loc_msg(message: types.Message):
        """
        Admin lokatsiya yuborganda saqlanadi.
        Oddiy: bir marta saqlanadi.
        Live:  Telegram har yangilaganda bu handler qayta chaqiriladi
               va koordinatlar avtomatik yangilanadi.
        """
        if message.from_user.id != admin_id: return
        loc  = message.location
        is_live = bool(loc.live_period)

        bs(token, "location", {
            "lat"    : loc.latitude,
            "lon"    : loc.longitude,
            "updated": datetime.now().isoformat(),
            "live"   : is_live,
        })

        if is_live:
            # Live Location — faqat birinchi marta xabar yuboramiz
            print(f"📍 Live Location boshlandi: {loc.latitude:.5f}, {loc.longitude:.5f}")
        else:
            live_txt = ""
            await message.answer(
                f"📍 <b>Oddiy lokatsiya saqlandi</b>\n\n"
                f"Lat: <code>{loc.latitude:.5f}</code>\n"
                f"Lon: <code>{loc.longitude:.5f}</code>\n\n"
                f"<i>Bu lokatsiya o'zgarmas qoladi.\n"
                f"Yangilash uchun qaytadan yuboring.</i>",
                reply_markup=adm_kb(), parse_mode="HTML"
            )

    @udp.edited_message(F.location)
    async def u_loc_updated(message: types.Message):
        """
        Live Location yangilanishi — Telegram telefon
        harakat qilganda bu handlerni chaqiradi.
        Koordinatlar avtomatik yangilanadi.
        """
        if message.from_user.id != admin_id: return
        if not message.location: return

        loc = message.location

        # Live to'xtatilganmi?
        if hasattr(loc, 'live_period') and loc.live_period == 0:
            print("⏹ Live Location to'xtatildi")
            return

        bs(token, "location", {
            "lat"    : loc.latitude,
            "lon"    : loc.longitude,
            "updated": datetime.now().isoformat(),
            "live"   : True,
        })
        print(f"🔄 Live yangilandi: {loc.latitude:.5f}, {loc.longitude:.5f}")

    # ── Business ──────────────────────────────────────────────
    @udp.business_message()
    async def u_business(message: types.Message):
        user = message.from_user; bc_id = message.business_connection_id
        if not user or user.id == admin_id or not bc_id: return
        if is_blocked(token, user.id): return
        add_user(token, user)
        text  = message.text or message.caption or ""
        reply = find_reply(token, text) if text else None
        if reply: await send_reply(message.chat.id, reply, bc_id=bc_id)

    @udp.business_connection()
    async def u_bc(bc: types.BusinessConnection):
        try:
            await ubot.send_message(admin_id,
                f"🔗 <b>Business</b>\n"
                f"👤 {bc.user.full_name} | <code>{bc.user.id}</code>\n"
                f"{'✅ ulandi' if bc.is_enabled else '❌ uzildi'}",
                parse_mode="HTML")
        except: pass

    # ── Admin input ───────────────────────────────────────────
    async def u_admin_input(message: types.Message, state: FSMContext):
        cur = await state.get_state(); data = await state.get_data()

        if cur == St.kw:
            await state.update_data(kw=message.text.strip())
            await state.set_state(St.rtext)
            await message.answer(
                f"✅ Kalit: <b>{message.text}</b>\n\nJavob matnini yozing:",
                parse_mode="HTML", reply_markup=back_kb()
            )

        elif cur == St.rtext:
            await state.update_data(rtext=message.text)
            await state.set_state(St.rmedia)
            await message.answer("📎 Rasm yoki video (ixtiyoriy):", reply_markup=skip_kb())

        elif cur == St.rmedia:
            kw = data.get("kw"); rt = data.get("rtext", "")
            r  = bl(token, "replies")
            if message.photo:
                r[kw] = {"text": rt, "media": message.photo[-1].file_id, "media_type": "photo"}
            elif message.video:
                r[kw] = {"text": rt, "media": message.video.file_id, "media_type": "video"}
            else:
                r[kw] = {"text": rt, "media": None, "media_type": None}
            bs(token, "replies", r)
            await state.set_state(St.rbuttons)
            await message.answer(
                "🔘 Tugmalar (ixtiyoriy):\n"
                "<code>Matn | https://url.com</code> — havola\n"
                "<code>Matn</code> — oddiy tugma\n\nHar biri yangi qatorda:",
                parse_mode="HTML", reply_markup=skip_kb()
            )

        elif cur == St.rbuttons:
            kw = data.get("kw"); r = bl(token, "replies")
            if kw in r: r[kw]["buttons"] = message.text; bs(token, "replies", r)
            await state.clear()
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="📍 Ha, lokatsiya ham", callback_data=f"u_addloc_{kw}"),
                    InlineKeyboardButton(text="❌ Yo'q",               callback_data="u_back"),
                ]
            ])
            await message.answer(
                f"✅ <b>{kw}</b> saqlandi!\n\n📍 Bu javobga lokatsiya ham qo'shilsinmi?",
                parse_mode="HTML", reply_markup=kb
            )

        elif cur == St.bc:
            users = bl(token, "users"); ok = fail = 0
            for u in users.values():
                if u.get("blocked"): continue
                try:
                    await ubot.send_message(u["user_id"], message.text, parse_mode="HTML"); ok += 1
                except: fail += 1
                await asyncio.sleep(0.05)
            await state.clear()
            await message.answer(f"📢 Yuborildi!\n✅ {ok}\n❌ {fail}", reply_markup=adm_kb())

        elif cur == St.welcome:
            s = bl(token, "settings"); s["welcome"] = message.text
            bs(token, "settings", s); await state.clear()
            await message.answer("✅ Xush kelibsiz yangilandi!", reply_markup=adm_kb())

        elif cur == St.blk:
            try:
                uid = str(int(message.text.strip())); users = bl(token, "users")
                if uid in users:
                    users[uid]["blocked"] = True; bs(token, "users", users)
                    await message.answer(f"🚫 {uid} bloklandi!", reply_markup=adm_kb())
                else: await message.answer("❌ Topilmadi.", reply_markup=adm_kb())
            except: await message.answer("❌ Noto'g'ri ID", reply_markup=adm_kb())
            await state.clear()

        elif cur == St.unblk:
            try:
                uid = str(int(message.text.strip())); users = bl(token, "users")
                if uid in users:
                    users[uid]["blocked"] = False; bs(token, "users", users)
                    await message.answer(f"✅ {uid} chiqarildi!", reply_markup=adm_kb())
                else: await message.answer("❌ Topilmadi.", reply_markup=adm_kb())
            except: await message.answer("❌ Noto'g'ri ID", reply_markup=adm_kb())
            await state.clear()

    # ── Callbacks ─────────────────────────────────────────────
    @udp.callback_query(F.data == "u_back")
    async def u_cb_back(call: types.CallbackQuery, state: FSMContext):
        await state.clear()
        try: await call.message.edit_text("👑 <b>Admin panel</b>", reply_markup=adm_kb(), parse_mode="HTML")
        except: await call.answer()

    @udp.callback_query(F.data == "u_skip")
    async def u_cb_skip(call: types.CallbackQuery, state: FSMContext):
        cur = await state.get_state(); data = await state.get_data()
        if cur == St.rmedia:
            kw = data.get("kw"); rt = data.get("rtext", ""); r = bl(token, "replies")
            r[kw] = {"text": rt, "media": None, "media_type": None}; bs(token, "replies", r)
            await state.set_state(St.rbuttons)
            try: await call.message.edit_text(
                "🔘 Tugmalar (ixtiyoriy):\n<code>Matn | https://url.com</code>",
                parse_mode="HTML", reply_markup=skip_kb())
            except: pass
        elif cur == St.rbuttons:
            kw = data.get("kw"); await state.clear()
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="📍 Ha, lokatsiya ham", callback_data=f"u_addloc_{kw}"),
                    InlineKeyboardButton(text="❌ Yo'q",               callback_data="u_back"),
                ]
            ])
            try: await call.message.edit_text(
                f"✅ <b>{kw}</b> saqlandi!\n\n📍 Lokatsiya ham?",
                parse_mode="HTML", reply_markup=kb)
            except: await call.answer("✅ Saqlandi!")

    @udp.callback_query(F.data.startswith("u_addloc_"))
    async def u_cb_addloc(call: types.CallbackQuery):
        kw = call.data[9:]; r = bl(token, "replies")
        if kw in r: r[kw]["send_location"] = True; bs(token, "replies", r)
        try: await call.message.edit_text(
            f"✅ <b>{kw}</b> — lokatsiya ham qo'shildi!\n\n"
            f"ℹ️ Foydalanuvchi yozganda matn + xarita yuboriladi.",
            parse_mode="HTML", reply_markup=adm_kb())
        except: await call.answer("✅ Lokatsiya qo'shildi!")

    @udp.callback_query(F.data == "u_location")
    async def u_cb_location(call: types.CallbackQuery):
        loc = bl(token, "location")
        if loc.get("lat"):
            upd     = loc.get("updated", "")[:19].replace("T", " ")
            is_live = loc.get("live", False)
            mode    = "🔴 Live (doim yangilanib turadi)" if is_live else "📍 Oddiy (o'zgarmas)"
            text = (
                f"📍 <b>Joriy lokatsiya</b>\n\n"
                f"🌐 Lat: <code>{loc['lat']}</code>\n"
                f"🌐 Lon: <code>{loc['lon']}</code>\n"
                f"🕐 Yangilangan: {upd}\n"
                f"📡 Tur: {mode}\n\n"
                f"<i>Yangilash uchun yangi lokatsiya yuboring.</i>"
            )
        else:
            text = (
                "📍 <b>Lokatsiya</b>\n\n"
                "Hozircha lokatsiya yo'q.\n\n"
                "━━━━━━━━━━━━━━━\n"
                "<b>📍 Oddiy lokatsiya:</b>\n"
                "Botga xabar oynasida 📎 → Lokatsiya\n"
                "→ <b>Hozirgi joylashuv</b> ni yuboring\n"
                "Bir marta saqlanadi, o'zgarmas.\n\n"
                "━━━━━━━━━━━━━━━\n"
                "<b>🔴 Live Location (doim yangilanadi):</b>\n"
                "Botga xabar oynasida 📎 → Lokatsiya\n"
                "→ <b>Live Location</b> ni tanlang\n"
                "→ <b>8 soat</b> ni tanlang\n"
                "Telefon harakat qilganda avtomatik yangilanadi! ✅"
            )
        try: await call.message.edit_text(text, reply_markup=loc_kb(), parse_mode="HTML")
        except: await call.answer()

    @udp.callback_query(F.data == "u_loc_clear")
    async def u_cb_loc_clear(call: types.CallbackQuery):
        bs(token, "location", {})
        try: await call.message.edit_text("✅ Lokatsiya o'chirildi.", reply_markup=adm_kb())
        except: await call.answer("✅ O'chirildi!")

    @udp.callback_query(F.data == "u_replies")
    async def u_cb_replies(call: types.CallbackQuery):
        r    = bl(token, "replies")
        text = "📋 <b>Avto javoblar:</b>\n\n" if r else "📋 Avto javob yo'q."
        for k, v in r.items():
            ic  = "🖼" if v.get("media_type")=="photo" else "🎥" if v.get("media_type")=="video" else "💬"
            loc = "📍" if v.get("send_location") else ""
            btn = "🔘" if v.get("buttons") else ""
            text += f"{ic}{loc}{btn} <code>{k}</code> → {v.get('text','')[:35]}\n"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🗑 O'chirish", callback_data="u_del_list")],
            [InlineKeyboardButton(text="🔙 Orqaga",   callback_data="u_back")],
        ])
        try: await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        except: await call.answer()

    @udp.callback_query(F.data == "u_del_list")
    async def u_cb_del_list(call: types.CallbackQuery):
        r = bl(token, "replies")
        if not r: await call.answer("Avto javob yo'q!", show_alert=True); return
        btns = [[InlineKeyboardButton(text=f"🗑 {k}", callback_data=f"udel_{k}")] for k in r]
        btns.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="u_replies")])
        try: await call.message.edit_text("O'chirish:", reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))
        except: await call.answer()

    @udp.callback_query(F.data.startswith("udel_"))
    async def u_cb_do_del(call: types.CallbackQuery):
        k = call.data[5:]; r = bl(token, "replies")
        if k in r: del r[k]; bs(token, "replies", r); await call.answer(f"✅ '{k}' o'chirildi!")
        try: await call.message.edit_text("👑 <b>Admin panel</b>", reply_markup=adm_kb(), parse_mode="HTML")
        except: pass

    @udp.callback_query(F.data == "u_add")
    async def u_cb_add(call: types.CallbackQuery, state: FSMContext):
        await state.set_state(St.kw)
        try: await call.message.edit_text(
            "➕ <b>Kalit so'zni yozing:</b>\n<i>(masalan: manzil, narx, salom)</i>",
            parse_mode="HTML", reply_markup=back_kb())
        except: await call.answer()

    @udp.callback_query(F.data == "u_stats")
    async def u_cb_stats(call: types.CallbackQuery):
        s = bl(token, "stats"); u = bl(token, "users")
        bl2 = sum(1 for x in u.values() if x.get("blocked"))
        loc = bl(token, "location")
        loc_txt = f"{loc['lat']:.4f}, {loc['lon']:.4f}" if loc.get("lat") else "yo'q"
        is_live = "🔴 Live" if loc.get("live") else "📍 Oddiy"
        text = (
            f"📊 <b>Statistika</b>\n\n"
            f"👥 Foydalanuvchilar: <b>{len(u)}</b>\n"
            f"🚫 Bloklangan: <b>{bl2}</b>\n"
            f"💬 Jami xabarlar: <b>{s.get('total',0)}</b>\n"
            f"📅 Bugun: <b>{s.get('today',0)}</b>\n"
            f"📋 Avto javoblar: <b>{len(bl(token,'replies'))}</b>\n"
            f"📍 Lokatsiya: <b>{loc_txt}</b> {is_live if loc.get('lat') else ''}"
        )
        try: await call.message.edit_text(text, reply_markup=back_kb(), parse_mode="HTML")
        except: await call.answer()

    @udp.callback_query(F.data == "u_users")
    async def u_cb_users(call: types.CallbackQuery):
        users = bl(token, "users")
        if not users:
            try: await call.message.edit_text("👥 Foydalanuvchi yo'q.", reply_markup=back_kb())
            except: pass
            return
        text = "👥 <b>Foydalanuvchilar:</b>\n\n"
        for u in list(users.values())[-15:]:
            st = "🚫" if u.get("blocked") else "✅"
            un = f"@{u['username']}" if u.get("username") else "—"
            text += f"{st} <b>{u['full_name']}</b> {un}\n   <code>{u['user_id']}</code>\n\n"
        try: await call.message.edit_text(text, reply_markup=back_kb(), parse_mode="HTML")
        except: await call.answer()

    @udp.callback_query(F.data == "u_broadcast")
    async def u_cb_bc(call: types.CallbackQuery, state: FSMContext):
        await state.set_state(St.bc)
        try: await call.message.edit_text("📢 Xabar matnini yozing:", reply_markup=back_kb())
        except: await call.answer()

    @udp.callback_query(F.data == "u_welcome")
    async def u_cb_welcome(call: types.CallbackQuery, state: FSMContext):
        s = bl(token, "settings"); await state.set_state(St.welcome)
        try:
            await call.message.edit_text(
                f"👋 Hozirgi: <i>{s.get('welcome','—')[:150]}</i>\n\n"
                f"<code>{{name}}</code> = ism\n\nYangi xabarni yozing:",
                parse_mode="HTML", reply_markup=back_kb())
        except: await call.answer()

    @udp.callback_query(F.data == "u_block")
    async def u_cb_block(call: types.CallbackQuery, state: FSMContext):
        await state.set_state(St.blk)
        try: await call.message.edit_text("🚫 Bloklash uchun ID yuboring:", reply_markup=back_kb())
        except: await call.answer()

    @udp.callback_query(F.data == "u_unblock")
    async def u_cb_unblock(call: types.CallbackQuery, state: FSMContext):
        await state.set_state(St.unblk)
        try: await call.message.edit_text("✅ Blokdan chiqarish uchun ID yuboring:", reply_markup=back_kb())
        except: await call.answer()

    return ubot, udp


# ═══════════════════════════════════════════════════════════════
#  MASTER BOT
# ═══════════════════════════════════════════════════════════════
class MasterSt(StatesGroup):
    token = State()

@master_dp.message(Command("start"))
async def master_start(message: types.Message, state: FSMContext):
    await state.clear()
    user = message.from_user; accounts = get_accounts(); uid = str(user.id)
    if uid in accounts:
        acc = accounts[uid]
        kb  = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Qayta ishga tushirish", callback_data="restart_bot")],
            [InlineKeyboardButton(text="🗑 Botni o'chirish",        callback_data="delete_bot")],
        ])
        await message.answer(
            f"✅ <b>Sizning botingiz mavjud!</b>\n\n"
            f"🤖 @{acc.get('username','?')}\n"
            f"📅 Yaratilgan: {acc.get('created','?')[:10]}\n\n"
            f"👉 @{acc.get('username','?')} ga o'ting",
            reply_markup=kb, parse_mode="HTML"
        )
    else:
        await message.answer(
            f"👋 Salom, <b>{user.full_name}</b>!\n\n"
            "🤖 <b>O'z Telegram botingizni yarating!</b>\n\n"
            "1️⃣ @BotFather ga boring\n"
            "2️⃣ /newbot yuboring\n"
            "3️⃣ Tokenni shu yerga yuboring:",
            parse_mode="HTML"
        )
        await state.set_state(MasterSt.token)

@master_dp.callback_query(F.data == "restart_bot")
async def master_restart(call: types.CallbackQuery):
    uid = str(call.from_user.id); accounts = get_accounts()
    if uid not in accounts: await call.answer("Bot topilmadi!", show_alert=True); return
    token = accounts[uid]["token"]
    await stop_user_bot(token); await start_user_bot(token, call.from_user.id)
    await call.answer("✅ Bot qayta ishga tushirildi!")

@master_dp.callback_query(F.data == "delete_bot")
async def master_delete(call: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Ha", callback_data="confirm_delete"),
        InlineKeyboardButton(text="❌ Yo'q", callback_data="cancel_delete"),
    ]])
    try: await call.message.edit_text("⚠️ Haqiqatan ham o'chirmoqchimisiz?", reply_markup=kb)
    except: await call.answer()

@master_dp.callback_query(F.data == "confirm_delete")
async def master_confirm_delete(call: types.CallbackQuery):
    uid = str(call.from_user.id); accounts = get_accounts()
    if uid in accounts:
        token = accounts[uid]["token"]
        await stop_user_bot(token); del accounts[uid]; save_accounts(accounts)
    try: await call.message.edit_text("✅ Botingiz o'chirildi. Yangi bot: /start")
    except: pass

@master_dp.callback_query(F.data == "cancel_delete")
async def master_cancel_delete(call: types.CallbackQuery):
    try: await call.message.edit_text("❌ Bekor qilindi.")
    except: await call.answer()

@master_dp.message(MasterSt.token)
async def master_get_token(message: types.Message, state: FSMContext):
    token = message.text.strip()
    if ":" not in token or len(token) < 30:
        await message.answer("❌ Token noto'g'ri!\nFormat: <code>123456:AAH...</code>", parse_mode="HTML"); return
    await message.answer("⏳ Tekshirilmoqda...")
    try:
        tb = Bot(token=token); info = await tb.get_me(); await tb.session.close()
    except Exception as e:
        await message.answer(f"❌ Token noto'g'ri!\n{str(e)[:150]}"); return
    accounts = get_accounts()
    for uid, acc in accounts.items():
        if acc.get("token") == token and uid != str(message.from_user.id):
            await message.answer("❌ Bu token allaqachon ishlatilgan!"); return
    uid = str(message.from_user.id)
    accounts[uid] = {"token": token, "username": info.username,
                     "admin_id": message.from_user.id, "created": datetime.now().isoformat()}
    save_accounts(accounts)
    await start_user_bot(token, message.from_user.id)
    await state.clear()
    await message.answer(
        f"🎉 <b>Bot yaratildi!</b>\n\n"
        f"🤖 @{info.username}\n\n"
        f"✅ @{info.username} ga o'ting → /start\n\n"
        f"<b>Business:</b> @BotFather → Bot Settings → Business Bot → Enable",
        parse_mode="HTML"
    )

# ═══════════════════════════════════════════════════════════════
#  BOT BOSHQARISH
# ═══════════════════════════════════════════════════════════════
async def start_user_bot(token: str, admin_id: int):
    if token in running_bots: await stop_user_bot(token)
    ubot, udp = create_user_bot(token, admin_id)
    async def run():
        try:
            await udp.start_polling(ubot, allowed_updates=[
                "message", "edited_message",
                "business_message", "business_connection", "callback_query"
            ])
        except asyncio.CancelledError: pass
        except Exception as e: print(f"Bot xatosi ({token[:15]}...): {e}")
    task = asyncio.create_task(run())
    running_bots[token] = {"bot": ubot, "dp": udp, "task": task}
    print(f"✅ Bot ishga tushdi: {token[:15]}...")

async def stop_user_bot(token: str):
    if token not in running_bots: return
    info = running_bots[token]; info["task"].cancel()
    try: await info["bot"].session.close()
    except: pass
    del running_bots[token]

async def main():
    accounts = get_accounts()
    for uid, acc in accounts.items():
        try: await start_user_bot(acc["token"], acc["admin_id"])
        except Exception as e: print(f"Bot yuklanmadi: {e}")
    print(f"✅ Master bot ishga tushdi! ({len(accounts)} ta bot yuklandi)")
    await master_dp.start_polling(master_bot, allowed_updates=["message", "callback_query"])

if __name__ == "__main__":
    asyncio.run(main())