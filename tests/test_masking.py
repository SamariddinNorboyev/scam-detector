"""Personal data must never reach the database. All examples here are made up."""

import unittest

from scamdet.masking import file_tag, mask_text, normalize_for_hash, text_hash, url_tag


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


class PhoneTests(unittest.TestCase):
    def test_uzbek_formats(self):
        for number in (
            "+998 90 123 45 67", "+998901234567", "998901234567", "+998(90)123-45-67",
            "+998-90-123-45-67", "(90) 123-45-67", "90 123 45 67", "90-123-45-67",
            "90 1234567", "901234567", "71 200 00 00",
        ):
            with self.subTest(number=number):
                self.assertEqual(mask_text(f"Tel: {number} ga yozing"), "Tel: <PHONE> ga yozing")

    def test_foreign_formats(self):
        for number in ("+7 912 345-67-89", "8 (912) 345-67-89", "+79123456789", "+1 415 555 26 71"):
            with self.subTest(number=number):
                self.assertEqual(mask_text(f"Номер {number}."), "Номер <PHONE>.")

    def test_money_dates_and_codes_stay(self):
        for text in (
            "Siz 5 000 000 so'm yutdingiz", "Balans: 1 250 000.00 UZS", "Summa 500000000 so'm",
            "Summa 150000000 so'm", "Kod: 483920", "12.05.2026 10:30", "USSD *100# yoki *1055#",
            "Ekran 1920x1080", "25 000 000 so'm kredit",
        ):
            with self.subTest(text=text):
                self.assertEqual(mask_text(text), text)


class CardAndIdTests(unittest.TestCase):
    def test_cards(self):
        for card in (
            "8600 1234 5678 9012", "8600123456789012", "8600-1234-5678-9012",
            "8600****1234", "8600 **** **** 1234", "8600 12** **** 1234", "860012******1234",
            "*1234", "**** 1234",
        ):
            with self.subTest(card=card):
                self.assertEqual(mask_text(f"Karta {card} ga"), "Karta <CARD> ga")

    def test_account_pinfl_passport(self):
        self.assertEqual(mask_text("Hisob 2020 8000 1234 5678 9012"), "Hisob <ACCOUNT>")
        self.assertEqual(mask_text("Hisob 20208000123456789012"), "Hisob <ACCOUNT>")
        self.assertEqual(mask_text("JSHSHIR 31234567890123"), "JSHSHIR <PINFL>")
        self.assertEqual(mask_text("Pasport AB1234567 va AB 7654321"), "Pasport <PASSPORT> va <PASSPORT>")


class LinkTests(unittest.TestCase):
    def test_only_the_site_name_is_kept(self):
        self.assertEqual(url_tag("https://yutuq-uz.top/claim?id=77&u=ali"), "<URL:yutuq-uz.top>")
        self.assertEqual(url_tag("HTTP://WWW.Click.UZ/pay"), "<URL:click.uz>")
        self.assertEqual(url_tag("https://user:secret@site.com/x"), "<URL:site.com>")

    def test_file_type_is_kept(self):
        self.assertEqual(url_tag("https://cdn.site.xyz/Rasm.apk"), "<URL:cdn.site.xyz/*.apk>")
        self.assertEqual(url_tag("http://185.12.3.4/app.apk"), "<URL:ip/*.apk>")
        self.assertEqual(url_tag("http://185.12.3.4:8080/"), "<URL:ip>")

    def test_telegram_links(self):
        self.assertEqual(url_tag("t.me/+AbCdEfG123"), "<URL:t.me/+>")
        self.assertEqual(url_tag("https://t.me/joinchat/AAAA"), "<URL:t.me/+>")
        self.assertEqual(url_tag("https://t.me/somebot?start=ref77"), "<URL:t.me/@>")
        self.assertEqual(url_tag("tg://resolve?domain=abc"), "<URL:tg>")

    def test_links_inside_text(self):
        self.assertEqual(
            mask_text("Sayt (click.uz)! Yoki www.payme.uz/pay, yoki https://a.b.xyz/q."),
            "Sayt (<URL:click.uz>)! Yoki <URL:payme.uz>, yoki <URL:a.b.xyz>.",
        )
        self.assertEqual(mask_text("Сайт выигрыш.рф"), "Сайт <URL:выигрыш.рф>")

    def test_ordinary_text_with_dots_stays(self):
        self.assertEqual(mask_text("ok.rahmat keldim.uydaman"), "ok.rahmat keldim.uydaman")

    def test_broken_links_do_not_crash(self):
        for text in ("https://", "http://[bad", "www.", "http://%%%"):
            with self.subTest(text=text):
                self.assertIsInstance(mask_text(text), str)


class NamesAndMailTests(unittest.TestCase):
    def test_email_and_username(self):
        self.assertEqual(
            mask_text("@scam_admin ga yozing yoki ali.valiyev@mail.ru ga"),
            "<USER> ga yozing yoki <EMAIL> ga",
        )

    def test_email_is_not_read_as_a_link(self):
        self.assertEqual(mask_text("info.uz@mail.ru"), "<EMAIL>")


class EntityTests(unittest.TestCase):
    """Telegram sends positions counted in UTF-16 units; emoji take two."""

    def test_hidden_link_that_shows_another_site(self):
        text = "🎁 Sovg'a! click.uz orqali oling"
        entities = [{
            "type": "text_link", "offset": utf16_len("🎁 Sovg'a! "),
            "length": utf16_len("click.uz"), "url": "https://cl1ck-uz.xyz/get",
        }]
        self.assertEqual(
            mask_text(text, entities),
            "🎁 Sovg'a! <URL:click.uz> <URL:cl1ck-uz.xyz> <LINK_MISMATCH> orqali oling",
        )

    def test_hidden_link_behind_plain_words(self):
        text = "Rasmni ko'rish"
        entities = [{"type": "text_link", "offset": 0, "length": utf16_len(text), "url": "http://x.top/a.apk"}]
        self.assertEqual(mask_text(text, entities), "Rasmni ko'rish <URL:x.top/*.apk>")

    def test_mentioned_person_without_username(self):
        text = "😀😀 Alisher Karimov yubordi"
        entities = [{"type": "text_mention", "offset": utf16_len("😀😀 "), "length": utf16_len("Alisher Karimov")}]
        self.assertEqual(mask_text(text, entities), "😀😀 <USER> yubordi")

    def test_phone_and_mail_entities(self):
        text = "Aloqa: 1234-ABCD, pochta x"
        entities = [
            {"type": "phone_number", "offset": utf16_len("Aloqa: "), "length": utf16_len("1234-ABCD")},
            {"type": "email", "offset": utf16_len("Aloqa: 1234-ABCD, pochta "), "length": 1},
        ]
        self.assertEqual(mask_text(text, entities), "Aloqa: <PHONE>, pochta <EMAIL>")

    def test_bad_entities_are_ignored(self):
        text = "Salom dunyo"
        entities = [
            {"type": "url", "offset": 50, "length": 10},      # outside the text
            {"type": "bold", "offset": 0, "length": 5},       # not our business
            {"type": "mention", "offset": 0, "length": 0},    # empty
            {"type": "mention", "offset": None, "length": 3},
        ]
        self.assertEqual(mask_text(text, entities), text)


class FileAndHashTests(unittest.TestCase):
    def test_file_tag(self):
        self.assertEqual(file_tag("Foto_2026.APK"), "<FILE:apk>")
        self.assertEqual(file_tag("no_extension"), "<FILE:other>")
        self.assertEqual(file_tag(None), "<FILE:other>")
        self.assertEqual(file_tag("weird.e x e"), "<FILE:other>")

    def test_same_template_with_other_digits_is_a_repeat(self):
        self.assertEqual(text_hash("Kod: 123456  SALOM"), text_hash("kod: 654321 salom"))
        self.assertEqual(text_hash("so‘m"), text_hash("so'm"))
        self.assertNotEqual(text_hash("Kod: 123456"), text_hash("Parol: 123456"))

    def test_normalize(self):
        self.assertEqual(normalize_for_hash("  O‘ZBEK\u200b  tili 2026 "), "o'zbek tili 0000")

    def test_masking_twice_changes_nothing(self):
        once = mask_text("Tel +998901234567, karta 8600 1234 5678 9012, sayt https://a.uz/x")
        self.assertEqual(mask_text(once), once)


if __name__ == "__main__":
    unittest.main()
