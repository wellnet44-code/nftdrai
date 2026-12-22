import asyncio
from datetime import datetime, timedelta, timezone
from html import escape
import logging
import secrets
import re

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
)

from config import Config
from database import Offer, OfferDatabase
from parser import (
    format_amount,
)


STAR_EMOJI_ID = "5217427186285325482"
GRAM_EMOJI_ID = "5264766603584641330"
DECLINE_BUTTON_EMOJI_ID = "5774077015388852135"
ACCEPT_BUTTON_EMOJI_ID = "5774022692642492953"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

router = Router()
config: Config
database: OfferDatabase
BOT_USERNAME: str = ""


def remaining_minutes(offer: Offer) -> tuple[int, int]:
    seconds = max(0, int((offer.expires_at - datetime.now(timezone.utc)).total_seconds()))
    return divmod(seconds // 60, 60)


def is_english(offer: Offer) -> bool:
    return offer.language.lower() == "en"


def is_chinese(offer: Offer) -> bool:
    return offer.language.lower() == "zh"


def is_arabic(offer: Offer) -> bool:
    return offer.language.lower() == "ar"


def is_korean(offer: Offer) -> bool:
    return offer.language.lower() == "ko"


def is_japanese(offer: Offer) -> bool:
    return offer.language.lower() == "ja"


def is_tagalog(offer: Offer) -> bool:
    return offer.language.lower() == "tl"


def is_thai(offer: Offer) -> bool:
    return offer.language.lower() == "th"


def is_malay(offer: Offer) -> bool:
    return offer.language.lower() == "ms"


def nft_preview_options(gift_url: str) -> LinkPreviewOptions:
    return LinkPreviewOptions(
        url=f"{gift_url}#",
        is_disabled=False,
        prefer_large_media=True,
        show_above_text=True,
    )


def callback_status_text(offer: Offer) -> str:
    if is_english(offer):
        return "Done"
    if is_chinese(offer):
        return "完成"
    if is_arabic(offer):
        return "تم"
    if is_korean(offer):
        return "완료"
    if is_japanese(offer):
        return "完了"
    if is_tagalog(offer):
        return "Tapos na"
    if is_thai(offer):
        return "เสร็จแล้ว"
    if is_malay(offer):
        return "Selesai"
    return "Готово"


def accept_warning_text(offer: Offer) -> str:
    if is_english(offer):
        return (
            "⚠️ Stars have been deposited to the Telegram system. "
            "Transfer the NFT within 30 minutes or the offer will be cancelled."
        )
    if is_chinese(offer):
        return "⚠️ 星星已存入 Telegram 系统。请在30分钟内转移 NFT，否则报价将被取消。"
    if is_arabic(offer):
        return "⚠️ تم إيداع النجوم في نظام Telegram. انقل NFT خلال 30 دقيقة وإلا سيتم إلغاء العرض."
    if is_korean(offer):
        return "⚠️ 별이 Telegram 시스템에 입금되었습니다. 30분 이내에 NFT를 전송하지 않으면 제안이 취소됩니다."
    if is_japanese(offer):
        return "⚠️ Telegramシステムにスターが入金されました。30分以内にNFTを転送しないと、オファーはキャンセルされます。"
    if is_tagalog(offer):
        return "⚠️ Naideposito na ang Stars sa Telegram system. Ilipat ang NFT sa loob ng 30 minuto o makakansela ang alok."
    if is_thai(offer):
        return "⚠️ ฝากดาวเข้าสู่ระบบ Telegram แล้ว โอน NFT ภายใน 30 นาที มิฉะนั้นข้อเสนอจะถูกยกเลิก"
    if is_malay(offer):
        return "⚠️ Stars telah dimasukkan ke dalam sistem Telegram. Pindahkan NFT dalam masa 30 minit atau tawaran akan dibatalkan."
    return "⚠️ Звёзды внесены в систему Telegram. Передайте NFT в течение 30 минут, иначе оффер будет отменён."


async def safe_callback_answer(
    callback: CallbackQuery,
    text: str = "",
    *,
    show_alert: bool = False,
) -> None:
    try:
        await callback.answer(text, show_alert=show_alert)
    except TelegramBadRequest as error:
        if "query is too old" in str(error).lower() or "query id is invalid" in str(error).lower():
            logger.debug("Ignoring expired callback query: %s", error)
            return
        raise


def offer_caption(offer: Offer, *, resolved: bool = False) -> str:
    english = is_english(offer)
    buyer = escape(offer.buyer_name)
    amount = escape(format_amount(offer.amount))
    gift_name = escape(f"{offer.gift_name}#{offer.gift_number}")
    gift_link = escape(offer.gift_url, quote=True)
    hours, minutes = remaining_minutes(offer)

    if offer.currency == "stars":
        price = f'<b>{amount} <tg-emoji emoji-id="{STAR_EMOJI_ID}">⭐️</tg-emoji></b>'
    else:
        price = f'<b>{amount} <tg-emoji emoji-id="{GRAM_EMOJI_ID}">💎</tg-emoji></b>'

    if english:
        first_line = (
            f"Usеr <b>{buyer}</b> is оffеring уоu {price} fоr thе соllесtiblе itеm "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>.\n\n'
            f"Thе оffеr is vаlid fоr аnоthеr <b>{hours} h. {minutes} min.</b>."
        )
    elif is_chinese(offer):
        first_line = (
            f"用户 <b>{buyer}</b> 向您提供 {price}，作为收藏品 "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>。\n\n'
            f"报价还剩 <b>{hours} 小时 {minutes} 分钟</b>有效。"
        )
    elif is_arabic(offer):
        first_line = (
            f"المستخدم <b>{buyer}</b> يعرض عليك {price} مقابل العنصر القابل للتحصيل "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>.\n\n'
            f"العرض صالح لمدة <b>{hours} ساعة و{minutes} دقيقة</b> أخرى."
        )
    elif is_korean(offer):
        first_line = (
            f"사용자 <b>{buyer}</b>님이 수집품 "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>에 대해 {price}을(를) 제안합니다.\n\n'
            f"제안은 앞으로 <b>{hours}시간 {minutes}분</b> 동안 유효합니다."
        )
    elif is_japanese(offer):
        first_line = (
            f"ユーザー <b>{buyer}</b> がコレクションアイテム "
            f'<a href="{gift_link}"><b>{gift_name}</b></a> に {price} を提示しています。\n\n'
            f"オファーの有効期限はあと <b>{hours}時間 {minutes}分</b> です。"
        )
    elif is_tagalog(offer):
        first_line = (
            f"Ang user na si <b>{buyer}</b> ay nag-aalok sa iyo ng {price} para sa collectible item "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>.\n\n'
            f"Valid ang alok nang <b>{hours} oras at {minutes} minuto</b> pa."
        )
    elif is_thai(offer):
        first_line = (
            f"ผู้ใช้ <b>{buyer}</b> เสนอ {price} สำหรับของสะสม "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>\n\n'
            f"ข้อเสนอมีผลอีก <b>{hours} ชั่วโมง {minutes} นาที</b>"
        )
    elif is_malay(offer):
        first_line = (
            f"Pengguna <b>{buyer}</b> menawarkan {price} untuk item koleksi "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>.\n\n'
            f"Tawaran sah untuk <b>{hours} jam {minutes} minit</b> lagi."
        )
    else:
        first_line = (
            f"Пoльзoвaтeль <b>{buyer}</b> прeдлaгaeт Вaм {price} зa кoллeкциoнный прeдмeт "
            f'<a href="{gift_link}"><b>{gift_name}</b></a>\n\n'
            f"<b>Прeдлoжeниe дeйствyeт eщe {hours} ч. {minutes} мин.</b>"
        )

    if resolved:
        if english:
            statuses = {
                "accepted": "Offer accepted.",
                "declined": "Offer declined.",
                "expired": "Offer expired.",
            }
            fallback_status = "Offer processed."
        elif is_chinese(offer):
            statuses = {
                "accepted": "报价已接受。",
                "declined": "报价已拒绝。",
                "expired": "报价已过期。",
            }
            fallback_status = "报价已处理。"
        elif is_arabic(offer):
            statuses = {
                "accepted": "تم قبول العرض.",
                "declined": "تم رفض العرض.",
                "expired": "انتهت صلاحية العرض.",
            }
            fallback_status = "تمت معالجة العرض."
        elif is_korean(offer):
            statuses = {
                "accepted": "제안이 수락되었습니다.",
                "declined": "제안이 거부되었습니다.",
                "expired": "제안이 만료되었습니다.",
            }
            fallback_status = "제안이 처리되었습니다."
        elif is_japanese(offer):
            statuses = {
                "accepted": "オファーが承認されました。",
                "declined": "オファーが拒否されました。",
                "expired": "オファーが期限切れになりました。",
            }
            fallback_status = "オファーが処理されました。"
        elif is_tagalog(offer):
            statuses = {
                "accepted": "Tinanggap ang alok.",
                "declined": "Tinanggihan ang alok.",
                "expired": "Nag-expire na ang alok.",
            }
            fallback_status = "Naproseso ang alok."
        elif is_thai(offer):
            statuses = {
                "accepted": "ยอมรับข้อเสนอแล้ว",
                "declined": "ปฏิเสธข้อเสนอแล้ว",
                "expired": "ข้อเสนอหมดอายุแล้ว",
            }
            fallback_status = "ประมวลผลข้อเสนอแล้ว"
        elif is_malay(offer):
            statuses = {
                "accepted": "Tawaran diterima.",
                "declined": "Tawaran ditolak.",
                "expired": "Tawaran tamat tempoh.",
            }
            fallback_status = "Tawaran diproses."
        else:
            statuses = {
                "accepted": "Предложение принято.",
                "declined": "Предложение отклонено.",
                "expired": "Срок действия предложения истёк.",
            }
            fallback_status = "Предложение обработано."
        
        second_line = f"<i>{escape(statuses.get(offer.status, fallback_status))}</i>"
        if not (
            english
            or is_chinese(offer)
            or is_arabic(offer)
            or is_korean(offer)
            or is_japanese(offer)
            or is_tagalog(offer)
            or is_thai(offer)
            or is_malay(offer)
        ):
            second_line = second_line.replace("р", "ρ")
        return f"{first_line}\n\n{second_line}"
    
    return first_line


def offer_keyboard(offer: Offer) -> InlineKeyboardMarkup:
    if is_english(offer):
        decline_text = "Decline"
        accept_text = "Accept"
    elif is_chinese(offer):
        decline_text = "拒绝"
        accept_text = "接受"
    elif is_arabic(offer):
        decline_text = "رفض"
        accept_text = "قبول"
    elif is_korean(offer):
        decline_text = "거절"
        accept_text = "수락"
    elif is_japanese(offer):
        decline_text = "拒否"
        accept_text = "承認"
    elif is_tagalog(offer):
        decline_text = "Tanggihan"
        accept_text = "Tanggapin"
    elif is_thai(offer):
        decline_text = "ปฏิเสธ"
        accept_text = "ยอมรับ"
    elif is_malay(offer):
        decline_text = "Tolak"
        accept_text = "Terima"
    else:
        decline_text = "Отклонить"
        accept_text = "Принять"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=decline_text,
                    callback_data=f"offer:decline:{offer.id}",
                    icon_custom_emoji_id=DECLINE_BUTTON_EMOJI_ID,
                ),
                InlineKeyboardButton(
                    text=accept_text,
                    callback_data=f"offer:accept:{offer.id}",
                    icon_custom_emoji_id=ACCEPT_BUTTON_EMOJI_ID,
                ),
            ]
        ]
    )


def accepted_caption(offer: Offer) -> str:
    english = is_english(offer)
    amount = escape(format_amount(offer.amount))
    gift_name = escape(f"{offer.gift_name}#{offer.gift_number}")
    gift_link = escape(offer.gift_url, quote=True)
    
    if offer.currency == "stars":
        emoji = f'<tg-emoji emoji-id="{STAR_EMOJI_ID}">⭐️</tg-emoji>'
        currency_label = "Stаrs" if english else "звёзд"
    else:
        emoji = f'<tg-emoji emoji-id="{GRAM_EMOJI_ID}">💎</tg-emoji>'
        currency_label = "Grаm" if english else "грам"

    gift_emoji = '<tg-emoji emoji-id="6032937473162614352">🎁</tg-emoji>'
    transfer_emoji = "•"

    if english:
        return (
            f'{gift_emoji}Соllесtiblе itеm: <a href="{gift_link}"><b>{gift_name}</b></a> '
            f'<b>suссеssfullу sоld!</b>\n\n'
            f'{transfer_emoji} <b>Trаnsfеr thе соllесtiblе itеm tо thе buуеr tо rесеivе '
            f'{amount} {emoji} {currency_label}.</b>'
        )
    if is_chinese(offer):
        return (
            f'{gift_emoji}收藏品：<a href="{gift_link}"><b>{gift_name}</b></a> <b>已成功售出！</b>\n\n'
            f'{transfer_emoji} <b>请将收藏品转给买家，以获得 {amount} {emoji} {currency_label}。</b>'
        )
    if is_arabic(offer):
        return (
            f'{gift_emoji}العنصر القابل للتحصيل: <a href="{gift_link}"><b>{gift_name}</b></a> '
            f'<b>تم بيعه بنجاح!</b>\n\n'
            f'{transfer_emoji} <b>انقل العنصر القابل للتحصيل إلى المشتري لاستلام {amount} {emoji} {currency_label}.</b>'
        )
    if is_korean(offer):
        return (
            f'{gift_emoji}수집품: <a href="{gift_link}"><b>{gift_name}</b></a> '
            f'<b>성공적으로 판매되었습니다!</b>\n\n'
            f'{transfer_emoji} <b>구매자에게 수집품을 전달하여 {amount} {emoji} {currency_label}을(를) 받으세요.</b>'
        )
    if is_japanese(offer):
        return (
            f'{gift_emoji}コレクションアイテム: <a href="{gift_link}"><b>{gift_name}</b></a> '
            f'<b>正常に販売されました！</b>\n\n'
            f'{transfer_emoji} <b>コレクションアイテムを購入者に転送して {amount} {emoji} {currency_label} を受け取ります。</b>'
        )
    if is_tagalog(offer):
        return (
            f'{gift_emoji}Collectible item: <a href="{gift_link}"><b>{gift_name}</b></a> '
            f'<b>matagumpay na nabenta!</b>\n\n'
            f'{transfer_emoji} <b>I-transfer ang collectible item sa buyer para makatanggap ng '
            f'{amount} {emoji} {currency_label}.</b>'
        )
    if is_thai(offer):
        return (
            f'{gift_emoji}ของสะสม: <a href="{gift_link}"><b>{gift_name}</b></a> <b>ขายสำเร็จแล้ว!</b>\n\n'
            f'{transfer_emoji} <b>โอนของสะสมให้ผู้ซื้อเพื่อรับ {amount} {emoji} {currency_label}.</b>'
        )
    if is_malay(offer):
        return (
            f'{gift_emoji}Item koleksi: <a href="{gift_link}"><b>{gift_name}</b></a> '
            f'<b>berjaya dijual!</b>\n\n'
            f'{transfer_emoji} <b>Pindahkan item koleksi kepada pembeli untuk menerima '
            f'{amount} {emoji} {currency_label}.</b>'
        )
    russian_caption = (
        f'{gift_emoji}Кoллeкциoнный прeдмeт: <a href="{gift_link}"><b>{gift_name}</b></a> '
        f'<b>ycпeшнo прoдaн!</b>\n\n'
        f'{transfer_emoji} <b>Передайте кoллeкциoнный прeдмeт пoлyчaтeлю для зαчисления. '
        f'{amount} {emoji} {currency_label}.</b>'
    )
    return russian_caption


def accepted_keyboard(offer: Offer) -> InlineKeyboardMarkup:
    if is_english(offer):
        transfer_text = "Transfer NFT"
        confirm_text = "Confirm transfer"
    elif is_chinese(offer):
        transfer_text = "转移 NFT"
        confirm_text = "确认转移"
    elif is_arabic(offer):
        transfer_text = "نقل NFT"
        confirm_text = "تأكيد النقل"
    elif is_korean(offer):
        transfer_text = "NFT 전송"
        confirm_text = "전송 확인"
    elif is_japanese(offer):
        transfer_text = "NFTを転送"
        confirm_text = "転送を確認"
    elif is_tagalog(offer):
        transfer_text = "I-transfer ang NFT"
        confirm_text = "Kumpirmahin ang pag-transfer"
    elif is_thai(offer):
        transfer_text = "โอน NFT"
        confirm_text = "ยืนยันการโอน"
    elif is_malay(offer):
        transfer_text = "Pindahkan NFT"
        confirm_text = "Sahkan pemindahan"
    else:
        transfer_text = "Передать NFT"
        confirm_text = "Подтвердить передачу"

    if offer.buyer_username:
        recipient = f"@{offer.buyer_username}"
    else:
        recipient = str(offer.buyer_id)

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=transfer_text,
                    url=f"tg://send_gift?to={recipient}",
                    icon_custom_emoji_id=ACCEPT_BUTTON_EMOJI_ID,
                )
            ],
            [
                InlineKeyboardButton(
                    text=confirm_text,
                    callback_data=f"offer:confirm:{offer.id}",
                    icon_custom_emoji_id=ACCEPT_BUTTON_EMOJI_ID,
                )
            ],
        ]
    )


def confirm_not_transferred_text(offer: Offer) -> str:
    gift_name = f"{offer.gift_name}#{offer.gift_number}"
    if is_english(offer):
        return (
            f"⚠️ You haven't transferred the gift «{gift_name}» yet.\n\n"
            "Please transfer it first using the «Transfer NFT» button, "
            "then tap «Confirm transfer» to finish the deal."
        )
    if is_chinese(offer):
        return (
            f"⚠️ 您还没有转移礼物 «{gift_name}»。\n\n"
            "请先点击「转移 NFT」按钮完成转移，然后点击「确认转移」以完成交易。"
        )
    if is_arabic(offer):
        return (
            f"⚠️ لم تقم بنقل الهدية «{gift_name}» بعد.\n\n"
            "يرجى نقلها أولاً باستخدام زر «نقل NFT»، ثم اضغط «تأكيد النقل» لإتمام الصفقة."
        )
    if is_korean(offer):
        return (
            f"⚠️ 아직 선물 «{gift_name}»을(를) 전송하지 않았습니다.\n\n"
            "먼저 «NFT 전송» 버튼으로 전송한 후 «전송 확인»을 눌러 거래를 완료하세요."
        )
    if is_japanese(offer):
        return (
            f"⚠️ ギフト「{gift_name}」はまだ転送されていません。\n\n"
            "先に「NFTを転送」ボタンで転送し、その後「転送を確認」を押して取引を完了してください。"
        )
    if is_tagalog(offer):
        return (
            f"⚠️ Hindi mo pa naipapasa ang regalo «{gift_name}».\n\n"
            "Paki-transfer muna gamit ang «I-transfer ang NFT», "
            "pagkatapos ay pindutin ang «Kumpirmahin ang pag-transfer» para tapusin ang deal."
        )
    if is_thai(offer):
        return (
            f"⚠️ คุณยังไม่ได้โอนของขวัญ «{gift_name}»\n\n"
            "กรุณาโอนก่อนโดยใช้ปุ่ม «โอน NFT» จากนั้นกด «ยืนยันการโอน» เพื่อเสร็จสิ้นธุรกรรม"
        )
    if is_malay(offer):
        return (
            f"⚠️ Anda belum memindahkan hadiah «{gift_name}».\n\n"
            "Sila pindahkan dahulu menggunakan butang «Pindahkan NFT», "
            "kemudian tekan «Sahkan pemindahan» untuk melengkapkan urus niaga."
        )
    return (
        f"⚠️ Вы ещё не передали подарок «{gift_name}».\n\n"
        "Пожалуйста, сначала передайте его через кнопку «Передать NFT», "
        "а затем нажмите «Подтвердить передачу», чтобы завершить сделку."
    )


def back_keyboard(offer: Offer) -> InlineKeyboardMarkup:
    if is_arabic(offer):
        text = "العودة إلى النقل"
    elif is_chinese(offer):
        text = "返回转移页面"
    elif is_english(offer):
        text = "Back to transfer"
    elif is_korean(offer):
        text = "전송으로 돌아가기"
    elif is_japanese(offer):
        text = "転送に戻る"
    elif is_tagalog(offer):
        text = "Bumalik sa pag-transfer"
    elif is_thai(offer):
        text = "กลับไปที่การโอน"
    elif is_malay(offer):
        text = "Kembali ke pemindahan"
    else:
        text = "Вернуться к передаче"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=text,
                    callback_data=f"offer:back:{offer.id}",
                )
            ]
        ]
    )


def transfer_help_caption(offer: Offer) -> str:
    english = is_english(offer)
    buyer = escape(offer_recipient(offer))
    gift_name = escape(f"{offer.gift_name}#{offer.gift_number}")
    if english:
        return (
            f"<b>How to transfer the gift to {buyer}:</b>\n\n"
            f"1. Transfer the gift to user: {buyer}.\n"
            f"2. Tap «Transfer NFT» and select {gift_name}.\n"
            "3. Confirm the gift transfer.\n\n"
            "Telegram will record the transaction and instantly credit the payment "
            "to your balance. The reserve is active for 24 hours."
        )
    if is_chinese(offer):
        return (
            f"<b>如何将礼物转给 {buyer}：</b>\n\n"
            f"1. 打开用户 {buyer} 的个人资料。\n"
            f"2. 点击“转移 NFT”，然后选择 {gift_name}。\n"
            "3. 确认礼物转移。\n\n"
            "Telegram 会记录交易，并将款项立即记入你的余额。预留时间为 24 小时。"
        )
    if is_arabic(offer):
        return (
            f"<b>كيفية نقل الهدية إلى {buyer}</b>\n\n"
            f"1. افتح الملف الشخصي للمستخدم {buyer}.\n"
            f"2. اضغط «نقل NFT» واختر {gift_name}.\n"
            "3. أكد نقل الهدية.\n\n"
            "سيسجل Telegram المعاملة ويضيف المبلغ إلى رصيدك. مدة الحجز 24 ساعة."
        )
    if is_korean(offer):
        return (
            f"<b>{buyer}에게 선물을 전달하는 방법:</b>\n\n"
            f"1. 사용자 {buyer}에게 선물을 전달하세요.\n"
            f"2. «NFT 전송»을 누르고 {gift_name}을(를) 선택하세요.\n"
            "3. 선물 전송을 확인하세요.\n\n"
            "Telegram이 거래를 기록하고 즉시 잔액에 입금됩니다. 예약은 24시간 동안 유효합니다."
        )
    if is_japanese(offer):
        return (
            f"<b>{buyer}へのギフトの転送方法:</b>\n\n"
            f"1. ユーザー {buyer} にギフトを転送します。\n"
            f"2. «NFT転送»をタップして {gift_name} を選択します。\n"
            "3. ギフトの転送を確認します。\n\n"
            "Telegramは取引を記録し、即座に残高に支払いを入金します。予約は24時間有効です。"
        )
    if is_tagalog(offer):
        return (
            f"<b>Paano i-transfer ang regalo kay {buyer}:</b>\n\n"
            f"1. I-transfer ang regalo sa user: {buyer}.\n"
            f"2. I-tap ang «I-transfer ang NFT» at piliin ang {gift_name}.\n"
            "3. Kumpirmahin ang pag-transfer ng regalo.\n\n"
            "Ire-record ng Telegram ang transaksyon at agad na i-credit ang bayad "
            "sa iyong balanse. Ang reserve ay aktibo sa loob ng 24 na oras."
        )
    if is_thai(offer):
        return (
            f"<b>วิธีโอนของขวัญให้ {buyer}:</b>\n\n"
            f"1. โอนของขวัญให้ผู้ใช้: {buyer}.\n"
            f"2. แตะ «โอน NFT» และเลือก {gift_name}.\n"
            "3. ยืนยันการโอนของขวัญ\n\n"
            "Telegram จะบันทึกธุรกรรมและเครดิตการชำระเงินเข้ายอดคงเหลือของคุณทันที การจองใช้ได้ 24 ชั่วโมง"
        )
    if is_malay(offer):
        return (
            f"<b>Cara memindahkan hadiah kepada {buyer}:</b>\n\n"
            f"1. Pindahkan hadiah kepada pengguna: {buyer}.\n"
            f"2. Ketik «Pindahkan NFT» dan pilih {gift_name}.\n"
            "3. Sahkan pemindahan hadiah.\n\n"
            "Telegram akan merekodkan transaksi dan mengkreditkan pembayaran "
            "ke baki anda serta-merta. Tempahan aktif selama 24 jam."
        )
    return (
        f"<b>Как передать подарок пользователю: {buyer}</b>\n\n"
        f"1. Передайте подарок пользователю: {buyer}.\n"
        f"2. Нажмите «Передать NFT» и выберите {gift_name}.\n"
        "3. Подтвердите передачу подарка.\n\n"
        "Telegram зафиксирует транзакцию и моментально зачислит оплату "
        "на ваш баланс. Резерв действует 24 часа."
    )


def offer_recipient(offer: Offer) -> str:
    if offer.recipient_username:
        return offer.recipient_username
    if offer.buyer_username:
        return f"@{offer.buyer_username}"
    return offer.buyer_name


def start_text() -> str:
    return (
        "👋 <b>Добро пожаловать в NFT Offer Bot!</b>\n\n"
        "<blockquote>Этот бот позволяет создавать офферы на покупку коллекционных NFT-подарков в Telegram.</blockquote>\n\n"
        "<b>Как создать оффер:</b>\n"
        "1. Напишите в любом чате: <code>@ваш_бот ССЫЛКА ЦЕНА ВАЛЮТА ЯЗЫК</code>\n"
        "2. Отправьте результат в нужный чат.\n"
        "3. Получатель сможет нажать <b>«Принять»</b> или <b>«Отклонить»</b>.\n\n"
        "<b>Примеры:</b>\n"
        "<code>@ваш_бот https://t.me/nft/DurovsCap-1234 500 stars ru</code>\n"
        "<code>@ваш_бот https://t.me/nft/DurovsCap-1234 250 gram en</code>\n\n"
        "<b>Валюты:</b> <code>stars</code> (⭐️) или <code>gram</code> (💎)\n"
        "<b>Языки:</b> ru, en, zh, ar, ko, ja, tl, th, ms\n\n"
        "<blockquote>⚠️ <b>Важно:</b> Оффер действует 8 часов. После принятия у вас будет 30 минут, чтобы передать NFT.</blockquote>\n"
    )

@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    return


@router.message(F.text == "/work")
async def work_handler(message: Message) -> None:
    await message.answer(start_text(), parse_mode=ParseMode.HTML)


@router.callback_query(F.data.startswith("offer:"))
async def offer_callback(callback: CallbackQuery, bot: Bot) -> None:
    if callback.data is None:
        await safe_callback_answer(callback, "Ошибка: нет данных", show_alert=True)
        return

    parts = callback.data.split(":")
    if len(parts) != 3 or parts[1] not in {"accept", "decline", "help", "back", "transfer", "confirm"}:
        await safe_callback_answer(callback, "Ошибка: неверный формат кнопки", show_alert=True)
        return

    try:
        offer_id = int(parts[2])
        current = database.get_offer(offer_id)
    except (ValueError, LookupError) as e:
        await safe_callback_answer(callback, f"Оффер ID {parts[2]} не найден!\nОшибка: {e}", show_alert=True)
        return

    if parts[1] == "help":
        try:
            if callback.inline_message_id:
                await bot.edit_message_text(
                    inline_message_id=callback.inline_message_id,
                    text=transfer_help_caption(current),
                    parse_mode=ParseMode.HTML,
                    reply_markup=back_keyboard(current),
                )
            elif callback.message:
                await bot.edit_message_text(
                    chat_id=callback.message.chat.id,
                    message_id=callback.message.message_id,
                    text=transfer_help_caption(current),
                    parse_mode=ParseMode.HTML,
                    reply_markup=back_keyboard(current),
                )
        except TelegramBadRequest as e:
            logger.warning(f"Не удалось отредактировать help: {e}")
        await safe_callback_answer(callback, callback_status_text(current))
        return

    if parts[1] == "back":
        try:
            if callback.inline_message_id:
                await bot.edit_message_text(
                    inline_message_id=callback.inline_message_id,
                    text=accepted_caption(current),
                    parse_mode=ParseMode.HTML,
                    link_preview_options=nft_preview_options(current.gift_url),
                    reply_markup=accepted_keyboard(current),
                )
            elif callback.message:
                await bot.edit_message_text(
                    chat_id=callback.message.chat.id,
                    message_id=callback.message.message_id,
                    text=accepted_caption(current),
                    parse_mode=ParseMode.HTML,
                    link_preview_options=nft_preview_options(current.gift_url),
                    reply_markup=accepted_keyboard(current),
                )
        except TelegramBadRequest as e:
            logger.warning(f"Не удалось отредактировать back: {e}")
        await safe_callback_answer(callback, callback_status_text(current))
        return

    if parts[1] == "transfer":
        if is_english(current):
            hint = "Open the buyer profile and transfer the gift in Telegram."
        elif is_chinese(current):
            hint = "请打开买家资料，并在 Telegram 中转移礼物。"
        elif is_arabic(current):
            hint = "افتح ملف المشتري وانقل الهدية عبر Telegram."
        elif is_korean(current):
            hint = "구매자 프로필을 열고 Telegram에서 선물을 전송하세요."
        elif is_japanese(current):
            hint = "購入者のプロフィールを開き、Telegramでギフトを転送してください。"
        elif is_tagalog(current):
            hint = "Buksan ang profile ng buyer at i-transfer ang regalo sa Telegram."
        elif is_thai(current):
            hint = "เปิดโปรไฟล์ผู้ซื้อและโอนของขวัญใน Telegram"
        elif is_malay(current):
            hint = "Buka profil pembeli dan pindahkan hadiah dalam Telegram."
        else:
            hint = "Откройте профиль покупателя и передайте подарок через Telegram."
        await safe_callback_answer(callback, hint, show_alert=True)
        return

    if parts[1] == "confirm":
        await safe_callback_answer(
            callback,
            confirm_not_transferred_text(current),
            show_alert=True,
        )
        return

    new_status = "accepted" if parts[1] == "accept" else "declined"

    offer = database.take_pending_offer(offer_id, new_status)

    if offer is None:
        db_offer = database.get_offer(offer_id)
        await safe_callback_answer(
            callback, 
            f"❌ Не удалось обработать оффер!\n\n"
            f"ID: {offer_id}\n"
            f"Статус: {db_offer.status}\n"
            f"Истек: {db_offer.expires_at}\n",
            show_alert=True
        )
        return

    # --- ОТКЛОНЕНИЕ ---
    if offer.status == "declined":
        try:
            if callback.inline_message_id:
                await bot.delete_message(inline_message_id=callback.inline_message_id)
            elif callback.message:
                await bot.delete_message(
                    chat_id=callback.message.chat.id,
                    message_id=callback.message.message_id
                )
        except TelegramBadRequest as e:
            logger.warning(f"Не удалось удалить: {e}")
            
        await safe_callback_answer(callback, "Готово")
        return

    # --- ПРИНЯТИЕ ---
    try:
        if callback.inline_message_id:
            await bot.edit_message_text(
                inline_message_id=callback.inline_message_id,
                text=accepted_caption(offer),
                parse_mode=ParseMode.HTML,
                link_preview_options=nft_preview_options(offer.gift_url),
                reply_markup=accepted_keyboard(offer),
            )
        elif callback.message:
            await bot.edit_message_text(
                chat_id=callback.message.chat.id,
                message_id=callback.message.message_id,
                text=accepted_caption(offer),
                parse_mode=ParseMode.HTML,
                link_preview_options=nft_preview_options(offer.gift_url),
                reply_markup=accepted_keyboard(offer),
            )
        else:
            await bot.send_message(
                chat_id=callback.from_user.id,
                text=accepted_caption(offer),
                parse_mode=ParseMode.HTML,
                link_preview_options=nft_preview_options(offer.gift_url),
                reply_markup=accepted_keyboard(offer),
            )
    except TelegramForbiddenError as e:
        await safe_callback_answer(
            callback, 
            f"❌ Бот не может писать в этот чат!\nПричина: {e.message}",
            show_alert=True
        )
        return
    except TelegramBadRequest as e:
        await safe_callback_answer(callback, f"❌ Ошибка Telegram: {e.message}", show_alert=True)
        return
    except Exception as e:
        await safe_callback_answer(callback, f"❌ Неизвестная ошибка: {str(e)}", show_alert=True)
        return

    await safe_callback_answer(callback, accept_warning_text(offer), show_alert=True)


# ================= INLINE MODE =================

INLINE_RE = re.compile(
    r"^(?P<url>https?://t\.me/nft/[^\s]+)\s+(?P<amount>[\d.,]+)\s+(?P<currency>stars?|s|gram|g)\s+(?P<lang>[a-zA-Z]{2})\s*$",
    re.IGNORECASE,
)


def parse_inline_query(text: str):
    m = INLINE_RE.match(text.strip())
    if not m:
        return None
    url = m.group("url")
    if "/nft/" not in url:
        return None
    name_part = url.rstrip("/").split("/")[-1]
    if "#" in name_part:
        name_part = name_part.split("#")[0]
    if "-" in name_part:
        base, num = name_part.rsplit("-", 1)
    else:
        base, num = name_part, "1"
    amount_raw = m.group("amount").replace(",", ".")
    try:
        amount = float(amount_raw) if "." in amount_raw else int(amount_raw)
    except ValueError:
        return None
    currency = m.group("currency").lower()
    if currency in {"s", "star", "stars"}:
        currency = "stars"
    elif currency in {"g", "gram"}:
        currency = "gram"
    else:
        return None
    lang = m.group("lang").lower()
    if lang not in {"ru", "en", "zh", "ar", "ko", "ja", "tl", "th", "ms"}:
        lang = "ru"
    return {
        "url": url,
        "gift_name": base,
        "gift_number": num,
        "amount": amount,
        "currency": currency,
        "language": lang,
    }


@router.inline_query()
async def inline_offer_handler(inline_query: InlineQuery, bot: Bot) -> None:
    user_id = inline_query.from_user.id

    parsed = parse_inline_query(inline_query.query)
    if parsed is None:
        try:
            await inline_query.answer(
                results=[],
                cache_time=0,
                is_personal=True,
                switch_pm_text="Формат: ссылка цена stars/gram язык",
                switch_pm_parameter="help",
            )
        except TelegramBadRequest:
            pass
        return

    now = datetime.now(timezone.utc)
    offer = database.create_offer(
        business_connection_id="",
        chat_id=0,
        source_message_id=0,
        buyer_id=user_id,
        buyer_name=inline_query.from_user.first_name or "Пользователь",
        buyer_username=inline_query.from_user.username,
        gift_url=parsed["url"],
        gift_name=parsed["gift_name"],
        gift_number=parsed["gift_number"],
        language=parsed["language"],
        amount=parsed["amount"],
        currency=parsed["currency"],
        created_at=now.isoformat(),
        expires_at=(now + timedelta(hours=config.offer_ttl_hours)).isoformat(),
    )

    caption = offer_caption(offer)

    result = InlineQueryResultArticle(
        id=f"offer_{offer.id}",
        title="📦 Создать оффер",
        description=f"{parsed['gift_name']}#{parsed['gift_number']} — "
                    f"{parsed['amount']} {parsed['currency'].upper()} ({parsed['language']})",
        input_message_content=InputTextMessageContent(
            message_text=caption,
            parse_mode=ParseMode.HTML,
            link_preview_options=nft_preview_options(parsed["url"]),
        ),
        reply_markup=offer_keyboard(offer),
    )

    try:
        await inline_query.answer(
            results=[result],
            cache_time=0,
            is_personal=True,
        )
    except TelegramBadRequest as error:
        logger.debug("Inline answer failed (expired query): %s", error)


# ================= END INLINE MODE =================


async def expiry_worker() -> None:
    while True:
        try:
            expired = database.expire_old_offers()
            if expired:
                logger.info("Expired %s offer(s)", expired)
        except Exception:
            logger.exception("Offer expiry worker failed")
        await asyncio.sleep(60)


async def main() -> None:
    global config, database, BOT_USERNAME
    config = Config.from_env()
    database = OfferDatabase(config.database_path)
    bot = Bot(token=config.bot_token)
    me = await bot.get_me()
    BOT_USERNAME = me.username or ""
    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    expiry_task = asyncio.create_task(expiry_worker())
    try:
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        expiry_task.cancel()
        database.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.error("Bot stopped")