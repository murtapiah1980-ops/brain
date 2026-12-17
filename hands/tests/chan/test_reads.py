"""hands/chan's reads: 4chan's HTML as text, the board fence, catalogs and
premises screened for slurs, threads by the guard, and sparks drawn at random."""

from __future__ import annotations

import json

from .support import HOUR, MINUTE, T0, Scratch, op
from teeny_hands import hand
from teeny_hands.chan import client, reads


class PlainTextTest(Scratch):
    def test_lines_and_greentext_survive_and_reply_links_go(self):
        com = ('<a href="#p123" class="quotelink">&gt;&gt;123</a><br>'
               '<span class="quote">&gt;be me</span><br><span class="quote">&gt;a toaster</span><br><br><br>'
               'it&#039;s &quot;listening&quot; <wbr>to me')
        self.assertEqual(reads.plain(com), ">be me\n>a toaster\n\nit's \"listening\" to me")

    def test_addresses_and_cross_board_links_are_taken_out(self):
        self.assertEqual(reads.plain("see https://example.com/a?b=1 and &gt;&gt;&gt;/x/9999 ok"),
                         "see [url] and ok")
        self.assertEqual(reads.plain(None), "")

    def test_an_email_address_is_taken_out(self):
        # Every address leaves the hand taken out, an email included:
        # scrub alone leaves one standing in the premise or post.
        self.assertEqual(
            reads.plain("mail me at jane.doe@example.com please"),
            "mail me at [address] please")
        self.assertEqual(reads.plain("write to a+b@sub.example.co.uk."),
                         "write to [address].")
        self.assertEqual(
            reads.plain("mail josé@example.com or jane@exämple.com please"),
            "mail [address] or [address] please")

    def test_a_malformed_domain_is_still_taken_out(self):
        # Everything the ASCII pattern took out must still go: a missed
        # address leaks it.
        for text in ("a@b..com", "a@-b.com", "a@.b.com", "a@..com",
                     "a@b-.com", "a@_b.com", "a@xn--p1ai.com"):
            self.assertEqual(reads.plain("write " + text + " now"),
                             "write [address] now", text)

    def test_an_ipv6_address_is_taken_out(self):
        # scrub takes out a dotted-quad host, but an IPv6 literal sailed
        # through plain() verbatim: an address is an address.
        self.assertEqual(
            reads.plain("my server is 2001:db8:85a3::8a2e:370:7334 ok"),
            "my server is [host] ok")
        self.assertEqual(
            reads.plain("connect to 2001:0db8:85a3:0000:0000:8a2e:0370:7334 now"),
            "connect to [host] now")
        self.assertEqual(reads.plain("loopback ::1 here"),
                         "loopback [host] here")
        # An IPv6 literal with an embedded dotted quad: scrub eats the
        # quad first, so the six hex groups leaked through plain().
        self.assertEqual(
            reads.plain("server 2001:db8:85a3:0:0:8a2e:192.0.2.1 ok"),
            "server [host] ok")
        self.assertEqual(
            reads.plain("host 2001:db8:0:0:0:0:192.0.2.1 down"),
            "host [host] down")
        # A letter or underscore in front must not hide the six groups.
        self.assertEqual(
            reads.plain("x_2001:db8:85a3:0:0:8a2e:192.0.2.1 ok"),
            "x_[host] ok")
        self.assertEqual(
            reads.plain("ip=a2001:db8:0:0:0:0:192.0.2.1."), "ip=a[host].")
        # A letter glued to the end must not hide the six groups.
        self.assertEqual(
            reads.plain("host 2001:db8:0:0:0:0:192.0.2.1a down"),
            "host [host]a down")
        self.assertEqual(
            reads.plain("[2001:DB8:85A3:0:0:8A2E:192.0.2.1]:80"),
            "[[host]]:80")
        # A compressed embedded form goes whole, with nothing of the quad
        # left behind.
        self.assertEqual(reads.plain("host ::ffff:192.0.2.1 here"),
                         "host [host] here")
        self.assertEqual(reads.plain("host 2001:db8::192.0.2.1 here"),
                         "host [host] here")
        # A clock time is not an address and must survive.
        self.assertEqual(reads.plain("meet at 12:34:56 today"),
                         "meet at 12:34:56 today")
        # Nor is a scope separator: only hex around "::" counts.
        self.assertEqual(reads.plain("use std::vector v"),
                         "use std::vector v")
        self.assertEqual(reads.plain("error::here fails"),
                         "error::here fails")

    def test_a_mac_address_is_taken_out(self):
        # Six hex pairs are a hardware address, on either separator; scrub
        # and the IPv6 pattern both miss it, so it left the hand verbatim.
        self.assertEqual(reads.plain("my mac is aa:bb:cc:dd:ee:ff ok"),
                         "my mac is [address] ok")
        self.assertEqual(reads.plain("mac AA-BB-CC-DD-EE-FF here"),
                         "mac [address] here")
        # A clock and a mixed-separator run are not a MAC address.
        self.assertEqual(reads.plain("meet at 12:34:56 today"),
                         "meet at 12:34:56 today")
        self.assertEqual(reads.plain("aa:bb-cc:dd-ee:ff"),
                         "aa:bb-cc:dd-ee:ff")


    def test_gift_card_and_voucher_codes_are_taken_out_from_one_table(self):
        # A gift card or voucher code is stored value:
        # a card number, a claim code or a voucher code
        # is a short run of letters, digits, hyphens and
        # spaces, so none of the family reaches scrub's
        # key-like screen and whoever read a post could
        # spend it. I take every spelling out from one
        # table; the label is what tells a real one from
        # a lookalike -- a public promo code, a balance,
        # a value -- which stays standing. A grouped code
        # goes whole across its group lengths, never as a
        # shorter prefix with the last group left beside
        # the mask, and the prose after it ("ready") is
        # not part of it: it neither leaves with the code
        # nor keeps the code standing by making the
        # capture too long to pass. A value or amount
        # field stays only while the word stands apart
        # from its number: a connected token beginning
        # with the word ("VALUE-1234") is a code, not a
        # field. A line break does not save a code
        # either: a label on one line still names the
        # value on the next, and a grouped code split
        # across lines goes whole. A second labelled
        # code after a first goes too: the grouped
        # matcher can swallow its label as prose after
        # the first code, so I resume after the span I
        # masked and read that label again, never
        # returning it unrescanned with its code
        # standing beside it. The examples are
        # built, not anyone's real codes.
        for text, expected in (
            ('gift card number 6032 1234 5678 9012 ok', 'gift card number [key] ok'),
            ('gift card code ABCD-1234-EFGH-5678 ok', 'gift card code [key] ok'),
            ('e-gift card code EG12345678 ok', 'e-gift card code [key] ok'),
            ('digital gift card number DGC123456789 ok', 'digital gift card number [key] ok'),
            ('gift certificate number GC-2026-12345 ok', 'gift certificate number [key] ok'),
            ('gift certificate code CERT12345678 ok', 'gift certificate code [key] ok'),
            ('gift claim code A1B2-C3D4E5-F6G7 ok', 'gift claim code [key] ok'),
            ('gift card pin 1234 ok', 'gift card pin [key] ok'),
            ('gift card: 6032123456789012 ok', 'gift card: [key] ok'),
            ('gift card is ABCD1234EFGH ok', 'gift card is [key] ok'),
            ('GIFT CARD NUMBER 6032-1234-5678-9012 ok', 'GIFT CARD NUMBER [key] ok'),
            ('"gift_card_number": "6032123456789012" ok', '"gift_card_number": "[key]" ok'),
            ('"giftCardCode": "ABCD1234EFGH" ok', '"giftCardCode": "[key]" ok'),
            ('voucher code VCH12345678 ok', 'voucher code [key] ok'),
            ('voucher number 123456789012 ok', 'voucher number [key] ok'),
            ('travel voucher code TV-2026-123456 ok', 'travel voucher code [key] ok'),
            ('meal voucher number MV12345678 ok', 'meal voucher number [key] ok'),
            ('hotel voucher reference HV123456789 ok', 'hotel voucher reference [key] ok'),
            ('gift voucher code GV1234ABCD ok', 'gift voucher code [key] ok'),
            ('e-voucher code EV12345678 ok', 'e-voucher code [key] ok'),
            ('voucher pin 5678 ok', 'voucher pin [key] ok'),
            ('voucher: ABCD EFGH 1234 ok', 'voucher: [key] ok'),
            ('gift card code ab12 cd34 ef56 gh78 ok', 'gift card code [key] ok'),
            ('voucher code Ab12 Cd34 Ef56 ok', 'voucher code [key] ok'),
            ('voucher code abcd efgh 1234 ok', 'voucher code [key] ok'),
            ('voucher code abcd1234 efgh5678 ok', 'voucher code [key] ok'),
            ('voucher code ab12 cd34 ef567890 ok', 'voucher code [key] ok'),
            ('voucher code AB12-EFGH-ijkl ok', 'voucher code [key] ok'),
            ('voucher code AB12-EFGH-AbCd ok', 'voucher code [key] ok'),
            ('voucher code ABC123 DEF456 GHI789 JKL012 MNO345 ready ok', 'voucher code [key] ready ok'),
            ('gift card code ABC123 DEF456 GHI789 JKL012 MNO345 ready ok', 'gift card code [key] ready ok'),
            ('prepaid voucher code ABC123 DEF456 GHI789 JKL012 MNO345 ready ok', 'prepaid voucher code [key] ready ok'),
            ('store credit code ABC123 DEF456 GHI789 JKL012 MNO345 ready ok', 'store credit code [key] ready ok'),
            ('gift card number 6032  1234  5678  9012 ok', 'gift card number [key] ok'),
            ('gift card number 6032\t1234\t5678\t9012 ok', 'gift card number [key] ok'),
            ('"voucher_code": "VCH12345678" ok', '"voucher_code": "[key]" ok'),
            ('prepaid card number 5333 1234 5678 9012 ok', 'prepaid card number [key] ok'),
            ('prepaid voucher code PVC12345678 ok', 'prepaid voucher code [key] ok'),
            ('top-up voucher code TU1234567890 ok', 'top-up voucher code [key] ok'),
            ('recharge voucher number RV12345678 ok', 'recharge voucher number [key] ok'),
            ('airtime voucher code AV123456789 ok', 'airtime voucher code [key] ok'),
            ('store credit number SC12345678 ok', 'store credit number [key] ok'),
            ('store credit code SCR-2026-1234 ok', 'store credit code [key] ok'),
            ('credit note number CN123456789 ok', 'credit note number [key] ok'),
            ('credit note reference CN-2026-12345 ok', 'credit note reference [key] ok'),
            ('merchandise credit number MC12345678 ok', 'merchandise credit number [key] ok'),
            ('refund voucher code RF12345678 ok', 'refund voucher code [key] ok'),
            ('rebate voucher code RB123456789 ok', 'rebate voucher code [key] ok'),
            ('voucher code VALUE-1234 ok', 'voucher code [key] ok'),
            ('voucher code AMOUNT-12345 ok', 'voucher code [key] ok'),
            ('gift card code value-1234 ok', 'gift card code [key] ok'),
            ('prepaid voucher code AMOUNT-12345 ok', 'prepaid voucher code [key] ok'),
            ('store credit code VALUE-1234 ok', 'store credit code [key] ok'),
            ('voucher code ALPHA-1234 ok', 'voucher code [key] ok'),
            ('gift card value is 1234 ok', 'gift card value is 1234 ok'),
            ('voucher amount is 12345 ok', 'voucher amount is 12345 ok'),
            ('voucher code<br>ABCD1234 ok', 'voucher code\n[key] ok'),
            ('voucher<br>code ABCD1234 ok', 'voucher\ncode [key] ok'),
            ('voucher code:<br>ABCD1234 ok', 'voucher code:\n[key] ok'),
            ('gift card pin<br>1234 ok', 'gift card pin\n[key] ok'),
            ('voucher code ABCD1234<br>EFGH5678 ok', 'voucher code [key] ok'),
            ('voucher code abcd efgh<br>1234 ok', 'voucher code [key] ok'),
            ('voucher code ABC123 DEF456<br>ready ok', 'voucher code [key]\nready ok'),
            ('gift card value<br>1234 ok', 'gift card value\n1234 ok'),
            ('voucher amount<br>12345 ok', 'voucher amount\n12345 ok'),
            ('voucher code<br>is pending ok', 'voucher code\nis pending ok'),
            ('gift card code AB12 CDEF<br>gift card code EF34GH56 ok', 'gift card code [key]\ngift card code [key] ok'),
            ('gift card code AB12 CDEF gift card code EF34GH56 ok', 'gift card code [key] gift card code [key] ok'),
            ('store credit code AB12 CDEF<br>store credit code EF34GH56 ok', 'store credit code [key]\nstore credit code [key] ok'),
            ('gift card code AB12 CDEF<br>voucher code EF34GH56 ok', 'gift card code [key]\nvoucher code [key] ok'),
            ('gift card code AB12 CDEF<br>gift card value is 12345678 ok', 'gift card code [key]\ngift card value is 12345678 ok'),
            ('gift card code AB12 CDEF<br>promo code WELCOME10 ok', 'gift card code [key]\npromo code WELCOME10 ok'),
            ('gift card code AB12 CDEF<br>voucher code is pending ok', 'gift card code [key]\nvoucher code is pending ok'),
            ('gift card code AB12 CDEF<br>gift card value 1234 ok', 'gift card code [key]\ngift card value 1234 ok'),
            ('voucher code GIFT-CARD-1234 ok', 'voucher code [key] ok'),
            ('gift card<br>balance 12345678 ok', 'gift card\nbalance 12345678 ok'),
            ('promo code WELCOME10 ok', 'promo code WELCOME10 ok'),
            ('discount code SAVE20 ok', 'discount code SAVE20 ok'),
            ('coupon code SAVE20 ok', 'coupon code SAVE20 ok'),
            ('gift card balance 12345678 ok', 'gift card balance 12345678 ok'),
            ('gift card value is 12345678 ok', 'gift card value is 12345678 ok'),
            ('voucher amount 12345678 ok', 'voucher amount 12345678 ok'),
            ('gift card value 1234 ok', 'gift card value 1234 ok'),
            ('voucher amount 12345 ok', 'voucher amount 12345 ok'),
            ('store credit balance 12345678 ok', 'store credit balance 12345678 ok'),
            ('my gift card is pending ok', 'my gift card is pending ok'),
            ('gift card 42 ok', 'gift card 42 ok'),
            ('voucher code is pending ok', 'voucher code is pending ok'),
            ('voucher expires 2026-12-17 ok', 'voucher expires 2026-12-17 ok'),
            ('gift card number 2026-12-17 ok', 'gift card number 2026-12-17 ok'),
            ('the voucher is signed today ok', 'the voucher is signed today ok'),
            ('the code ABCD1234EFGH is mine ok', 'the code ABCD1234EFGH is mine ok'),
            ('meet at 12:34:56 on 2026-12-17', 'meet at 12:34:56 on 2026-12-17'),
            ('voucher code https://example.com/ABCD1234?token=example123 ok', 'voucher code [url] ok'),
            ('gift card pin 1234@example.com ok', 'gift card pin [address] ok'),
            ('gift card pin 2001:0db8:85a3:0000:0000:8a2e:0370:7334 ok', 'gift card pin [host] ok'),
        ):
            self.assertEqual(reads.plain(text), expected, text)


class BoardFenceTest(Scratch):
    def test_only_safe_boards_are_read_whatever_is_asked(self):
        for name in ("pol", "b", "r9k", "/pol/", "s", "../x"):
            with self.assertRaises(hand.HandError, msg=name):
                client.board(name)
        self.assertEqual(client.board("/X/"), "x")

    def test_chan_boards_can_narrow_the_default_but_never_widen_it(self):
        self.assertEqual(client.boards(), list(client.DEFAULT_BOARDS))
        self.configure(CHAN_BOARDS="pol,x,b,lit,x")
        self.assertEqual(client.boards(), ["x", "lit"])
        self.configure(CHAN_BOARDS="pol,b")
        self.assertEqual(client.boards(), list(client.DEFAULT_BOARDS))
        with self.assertRaises(hand.HandError):
            client.boards("x,pol")

    def test_a_board_list_naming_no_board_is_refused(self):
        for value in (",", " , "):
            with self.assertRaises(hand.HandError, msg=value):
                client.boards(value)
        self.assertEqual(client.boards("x,,lit"), ["x", "lit"])

    def test_a_refused_board_is_never_requested(self):
        with self.assertRaises(hand.HandError):
            reads.catalog("pol", 5)
        self.assertEqual(self.chan.requests("GET"), [])


class CatalogTest(Scratch):
    def test_threads_are_premises_liveliest_first_with_nobody_named(self):
        self.catalog("x",
                     op(1, sub="pinned rules", com="read the rules before posting here", sticky=1),
                     op(2, sub="birds", com="birds are drones that charge on power lines", replies=5),
                     op(3, com="the moon is a hard drive<br>and it is almost full", replies=90),
                     op(4, com="bump", replies=400),
                     pages=2)
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [3, 2])
        self.assertEqual(got["threads"][0]["premise"], "the moon is a hard drive / and it is almost full")
        self.assertEqual(got["threads"][1]["premise"], "birds: birds are drones that charge on power lines")
        self.assertEqual(got["threads"][0]["age_hours"], 1.0)
        self.assertEqual(got["threads"][0]["link"], "https://boards.4chan.org/x/thread/3")
        self.assertEqual(got["dropped"], {"screened": 0, "empty": 1, "pinned": 1, "general": 0})
        self.assertTrue(got["untrusted"])
        text = json.dumps(got)
        for private in ("Anonymous", "!!secret", "AbCd1234", '"US"'):
            self.assertNotIn(private, text)

    def test_out_of_range_numbers_from_the_api_do_not_crash_or_leak_infinity(self):
        # JSON numbers can arrive out of range (1e999 reads as infinity, a
        # 400-digit integer overflows float): an age that cannot be read is
        # omitted, and a huge reply count still draws as a spark.
        self.catalog("x",
                     op(1, com="the moon is a hard drive and it is almost full",
                        replies=10 ** 400, time=float("-inf")),
                     op(2, com="the moon landing was staged in a television studio",
                        replies=1, time=10 ** 400))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [1, 2])
        self.assertTrue(all("age_hours" not in t for t in got["threads"]))
        self.assertEqual(len(reads.sparks("x", 1, seed="s")["sparks"]), 1)

    def test_a_bool_or_out_of_range_thread_number_is_not_a_thread(self):
        # JSON true is an int in Python, and a negative or oversize number
        # is no thread either: none of them may leave as an id or a link.
        # A bool or negative reply count reads as no replies.
        self.catalog("x",
                     op(True, com="the moon is a hard drive and it is almost full"),
                     op(0, com="the moon is a hard drive and it is almost full"),
                     op(-1, com="the moon is a hard drive and it is almost full"),
                     op(10 ** 12, com="the moon is a hard drive and it is almost full"),
                     op(2, com="the moon is a hard drive and it is almost full", replies=True),
                     op(3, com="the moon is a hard drive and it is almost full", replies=-5))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2, 3])
        self.assertEqual([t["replies"] for t in got["threads"]], [0, 0])

    def test_a_premise_carrying_a_slur_never_leaves_the_hand(self):
        self.catalog("x", op(1, com="the government is hiding a nazi moon base under the ice"),
                     op(2, com="the government is hiding a second moon behind the first one"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2])
        self.assertEqual(got["dropped"]["screened"], 1)
        self.assertNotIn("nazi", json.dumps(got))

    def test_a_slur_the_masker_swallowed_still_drops_the_premise(self):
        # The grouped matcher takes "nazi 1234" for a code
        # and the premise that would leave the hand reads
        # clean, so I screen the premise before the mask:
        # masking decides what leaves, never what may.
        self.catalog("x", op(1, com="voucher code nazi 1234 and the moon is a hard drive full of secrets"),
                     op(2, com="the moon is a hard drive and it is almost full tonight"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2])
        self.assertEqual(got["dropped"]["screened"], 1)
        self.assertNotIn("nazi", json.dumps(got))

    def test_a_slur_the_clip_cuts_out_of_a_longer_word_drops_the_premise(self):
        # The full text carries no slur: "retardation" is
        # not one. Clipped at PREMISE_CHARS it ends
        # "... retard", which is, so I screen the excerpt
        # that actually leaves as well as the full text
        # before the mask: the clip must not make a match
        # the screen never saw.
        filler = "the moon is a hard drive and it is almost full tonight. "
        com = ((filler * 6)[:reads.PREMISE_CHARS - len("retard") - 1]
               + " retardation of the flame front is slow")
        self.catalog("x", op(1, com=com),
                     op(2, com="the moon is a hard drive and it is almost full tonight"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2])
        self.assertEqual(got["dropped"]["screened"], 1)
        self.assertNotIn("retard", json.dumps(got))

    def test_masking_one_code_cannot_pull_a_second_into_the_premise(self):
        # The first, long code masks down to [key] and the
        # excerpt is measured after that mask, so the
        # second code -- its label and value separated by
        # a <br>, beyond PREMISE_CHARS in the source -- is
        # pulled inside the clip. I match across the lines
        # a comment arrives in, so the second code arrives
        # in the premise already taken out, never standing
        # there whole. A label ending the subject likewise
        # names a code opening the body.
        filler = "the moon is a hard drive and it is almost full tonight. "
        com = ("voucher code ABC123 DEF456 GHI789 JKL012 MNO345 PQR678 "
               + (filler * 6)[:reads.PREMISE_CHARS - 60]
               + "<br>voucher code<br>ABCD1234 and the moon is full tonight")
        self.catalog("x", op(1, com=com),
                     op(2, sub="voucher code",
                        com="ABCD1234 and the moon is a hard drive full of secrets"))
        got = reads.catalog("x", 10)
        premises = {t["no"]: t["premise"] for t in got["threads"]}
        self.assertEqual(sorted(premises), [1, 2])
        self.assertEqual(premises[1].count("[key]"), 2)
        self.assertTrue(premises[2].startswith("voucher code: [key] "))
        self.assertNotIn("ABCD1234", json.dumps(got))

    def test_a_second_labelled_code_after_a_first_is_taken_out_of_the_premise(self):
        # The grouped matcher swallows the second label
        # as prose after the first code ("AB12 CDEF"
        # then "gift card code" on the next line), so a
        # mask that consumed the whole match returned
        # that label unrescanned and the second code
        # stood in the premise beside it. I resume
        # after the span I masked, so both codes leave
        # as [key]. A code masked earlier in the
        # subject likewise cannot move the rest of the
        # subject into the body when a later grouped
        # code spans the join between them.
        self.catalog("x", op(1, com="gift card code AB12 CDEF<br>gift card code EF34GH56 and the moon is a hard drive full"),
                     op(2, sub="voucher code ABCD1234; voucher code ABC123",
                        com="DEF456 and the moon is a hard drive full of secrets"))
        got = reads.catalog("x", 10)
        premises = {t["no"]: t["premise"] for t in got["threads"]}
        self.assertEqual(sorted(premises), [1, 2])
        self.assertEqual(premises[1], "gift card code [key] / gift card code [key] and the moon is a hard drive full")
        self.assertTrue(premises[2].startswith("voucher code [key]; voucher code [key]: and the moon"))
        self.assertNotIn("EF34GH56", json.dumps(got))
        self.assertNotIn("ABCD1234", json.dumps(got))
        self.assertNotIn("DEF456", json.dumps(got))

    def test_a_profane_or_sexual_premise_is_now_a_premise(self):
        # 2026-11-22: premises were screened by the whole lexicon at its
        # strictest, and the studio's sparks came through thin. Only a slur
        # drops one now; a thread's replies are still read through `clean`.
        self.catalog("x", op(1, com="the pigeons are planning a mass shooting at the fucking bread factory"),
                     op(2, com="the moon landing was staged in a porn studio's back lot"),
                     op(3, com="what a retard theory, the moon is obviously a hard drive"))
        got = reads.catalog("x", 10)
        self.assertEqual(sorted(t["no"] for t in got["threads"]), [1, 2])
        self.assertEqual(got["dropped"]["screened"], 1)
        # The thread screen is the guard's lexicon, slurs alone since the same
        # day's content list (guard/lexicon.py): it holds a slur, not the rest.
        self.assertTrue(reads.clean("the pigeons are planning a mass shooting at the fucking bread factory"))
        self.assertFalse(reads.clean("what a retard theory"))

    def test_a_boards_standing_general_threads_are_not_premises(self):
        # A subject that merely says "general" is a premise, not a hangout.
        self.catalog("tv", op(1, sub="/hor/ - Horror General", com="T-Virus edition"),
                     op(2, sub="Nobody General", com="greetings traveller, the consoles flicker"),
                     op(3, sub="Comfy thread #42", com="post what you are watching tonight"),
                     op(4, sub="the sitcom", com="every laugh track is the same eleven people and they are tired"),
                           op(5, sub="general relativity", com="every clock runs slower the deeper it sits in a gravity well"))
        got = reads.catalog("tv", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [4, 5])
        self.assertEqual(got["dropped"]["general"], 3)

    def test_a_thread_listed_twice_in_the_catalog_comes_once(self):
        # The same thread on two catalog pages is one thread: a spark draw
        # promises never two from one thread, and the catalog lists it once.
        self.catalog("x",
                     op(2, com="birds are drones that charge on power lines", replies=5),
                     op(2, com="birds are drones that charge on power lines", replies=5),
                     pages=2)
        self.assertEqual([t["no"] for t in reads.catalog("x", 10)["threads"]], [2])
        self.assertEqual(len(reads.sparks("x", 2, seed="s")["sparks"]), 1)

    def test_the_catalog_is_cached_ten_minutes(self):
        self.catalog("lit", op(1))
        reads.catalog("lit", 5)
        reads.catalog("lit", 5)
        self.assertEqual(self.reads("/lit/catalog.json"), 1)
        self.at(T0 + 11 * MINUTE)
        reads.catalog("lit", 5)
        self.assertEqual(self.reads("/lit/catalog.json"), 2)


class ThreadTest(Scratch):
    def test_posts_in_order_screened_and_clipped(self):
        self.thread("x", 7,
                    op(7, sub="the fridge", com="my fridge hums in morse code"),
                    {"no": 8, "resto": 7, "time": int(T0), "com": '<a class="quotelink">&gt;&gt;7</a><br>what does it say'},
                    {"no": 9, "resto": 7, "time": int(T0), "com": "what a retard"},
                    {"no": 10, "resto": 7, "time": int(T0)},
                    {"no": 11, "resto": 7, "time": int(T0), "com": "it says buy eggs"})
        got = reads.thread("x", "7", 2)
        self.assertEqual([(p["no"], p["op"]) for p in got["posts"]], [(7, True), (8, False)])
        self.assertEqual(got["posts"][1]["text"], "what does it say")
        self.assertEqual(got["posts"][0]["subject"], "the fridge")
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [7, 8, 11])
        self.assertEqual(got["dropped"], {"screened": 1, "empty": 1, "pinned": 0, "general": 0})

    def test_a_lexicon_word_the_masker_swallowed_still_drops_the_post(self):
        # As with a premise: "retard 1234" leaves as [key],
        # so the post is screened before the mask and the
        # word the matcher swallowed still drops it.
        self.thread("x", 7,
                    op(7, com="my fridge hums in morse code"),
                    {"no": 8, "resto": 7, "time": int(T0),
                     "com": "voucher code retard 1234 ok"},
                    {"no": 9, "resto": 7, "time": int(T0),
                     "com": "it says buy eggs"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [7, 9])
        self.assertEqual(got["dropped"]["screened"], 1)

    def test_a_label_in_the_subject_takes_out_a_code_opening_the_text(self):
        # Subject and text leave together, so I mask them
        # together: a label ending the subject names the
        # code opening the text, and a grouped code may
        # even span the join between them. Neither part
        # alone would take either code out whole.
        self.thread("x", 7,
                    op(7, sub="voucher code",
                       com="ABCD1234 and the moon is a hard drive full of secrets"),
                    {"no": 8, "resto": 7, "time": int(T0),
                     "sub": "voucher code ABC123",
                     "com": "DEF456 and the moon is a hard drive full of secrets"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [7, 8])
        self.assertEqual(got["posts"][0]["subject"], "voucher code")
        self.assertTrue(got["posts"][0]["text"].startswith("[key] "))
        self.assertEqual(got["posts"][1]["subject"], "voucher code [key]")
        self.assertTrue(got["posts"][1]["text"].startswith("and the moon"))
        self.assertNotIn("ABCD1234", json.dumps(got))
        self.assertNotIn("ABC123", json.dumps(got))
        self.assertNotIn("DEF456", json.dumps(got))

    def test_a_second_labelled_code_after_a_first_is_taken_out_of_the_post(self):
        # As with a premise: the second label is
        # swallowed as prose after the first code, so
        # I resume after the span I masked and read it
        # again, or its code would stand in the post
        # beside its own label. And when an earlier
        # code in the subject is masked before a
        # grouped code spanning the join, I carry the
        # join through every replacement, so the rest
        # of the subject stays in the subject instead
        # of moving into the text.
        self.thread("x", 7,
                    op(7, com="gift card code AB12 CDEF<br>gift card code EF34GH56 and the moon is a hard drive full"),
                    {"no": 8, "resto": 7, "time": int(T0),
                     "sub": "voucher code ABCD1234; voucher code ABC123",
                     "com": "DEF456 and the moon is a hard drive full of secrets"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [7, 8])
        self.assertEqual(got["posts"][0]["text"],
                         "gift card code [key]\ngift card code [key] and the moon is a hard drive full")
        self.assertEqual(got["posts"][1]["subject"],
                         "voucher code [key]; voucher code [key]")
        self.assertTrue(got["posts"][1]["text"].startswith("and the moon"))
        self.assertNotIn("EF34GH56", json.dumps(got))
        self.assertNotIn("ABCD1234", json.dumps(got))
        self.assertNotIn("DEF456", json.dumps(got))

    def test_a_word_the_clip_cuts_out_of_a_longer_word_drops_the_post(self):
        # As with a premise: the full post carries no
        # lexicon word, but clipped at 1200 characters it
        # ends "... retard", so the excerpt that actually
        # leaves is screened too, not only the full text
        # before the mask.
        filler = "the moon is a hard drive and it is almost full tonight. "
        com = ((filler * 22)[:1200 - len("retard") - 1]
               + " retardation of the flame front is slow")
        self.thread("x", 7,
                    op(7, com="my fridge hums in morse code"),
                    {"no": 8, "resto": 7, "time": int(T0), "com": com},
                    {"no": 9, "resto": 7, "time": int(T0),
                     "com": "it says buy eggs"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [7, 9])
        self.assertEqual(got["dropped"]["screened"], 1)

    def test_only_this_threads_numbered_posts_leave_the_hand(self):
        # The catalog already refuses a bool or out-of-range thread number;
        # a thread read must not echo one either (a string `no` would leave
        # unscreened, address and all), nor a post from another thread, nor
        # the same post twice.
        self.thread("x", 7,
                    op(6, com="the opening post of some other thread"),
                    op(7, com="my fridge hums in morse code"),
                    {"no": "jane@example.com", "resto": 7, "time": int(T0),
                     "com": "a reply whose number is an address"},
                    {"no": True, "resto": 7, "time": int(T0),
                     "com": "a reply whose number is a bool"},
                    {"no": 10 ** 12, "resto": 7, "time": int(T0),
                     "com": "a reply whose number is out of range"},
                    {"no": 8, "resto": 999, "time": int(T0),
                     "com": "a reply belonging to another thread"},
                    {"no": 9, "resto": False, "time": int(T0),
                     "com": "a reply posing as an opening post"},
                    {"no": 10, "resto": 7, "time": int(T0),
                     "com": "it says buy eggs"},
                    {"no": 10, "resto": 7, "time": int(T0),
                     "com": "it says buy eggs again"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([(p["no"], p["op"]) for p in got["posts"]],
                         [(7, True), (10, False)])
        self.assertNotIn("jane@example.com", json.dumps(got))

    def test_a_missing_thread_is_an_error(self):
        self.chan.route("GET", "/x/thread/5.json", {}, status=404)
        with self.assertRaises(hand.HandError):
            reads.thread("x", 5, 5)
        with self.assertRaises(hand.HandError):
            reads.thread("x", "-1", 5)


class SparksTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        self.catalog("x", *[op(n, com=f"premise number {n} about the lizard satellites", replies=n)
                            for n in range(1, 31)])
        self.catalog("lit", *[op(100 + n, com=f"theory {n}: every novel is one long apology", replies=n)
                              for n in range(1, 11)])

    def test_a_seed_makes_the_draw_repeatable_and_no_thread_comes_twice(self):
        one = reads.sparks("x,lit", 6, seed="run-1")
        two = reads.sparks("x,lit", 6, seed="run-1")
        self.assertEqual(one["sparks"], two["sparks"])
        self.assertEqual(len({s["id"] for s in one["sparks"]}), 6)
        self.assertEqual(one["seed"], "run-1")
        self.assertTrue(all(s["id"].startswith(("chan:x:", "chan:lit:")) for s in one["sparks"]))
        others = {tuple(s["id"] for s in reads.sparks("x,lit", 6, seed=f"run-{n}")["sparks"]) for n in range(2, 8)}
        self.assertGreater(len(others), 1)

    def test_each_board_is_read_once_however_many_sparks(self):
        reads.sparks("x,lit", 10, seed="a")
        reads.sparks("x,lit", 10, seed="b")
        self.assertEqual((self.reads("/x/catalog.json"), self.reads("/lit/catalog.json")), (1, 1))

    def test_a_board_that_cannot_be_read_is_named_and_the_rest_answer(self):
        self.chan.route("GET", "/sci/catalog.json", {"error": "down"}, status=503)
        got = reads.sparks("sci,lit", 3, seed="s")
        self.assertEqual(len(got["sparks"]), 3)
        self.assertTrue(got["unavailable"][0].startswith("/sci/"))
        with self.assertRaises(hand.HandError):
            reads.sparks("sci", 3, seed="s")

    def test_there_are_never_more_sparks_than_threads(self):
        self.assertEqual(len(reads.sparks("lit", 20, seed="s")["sparks"]), 10)
