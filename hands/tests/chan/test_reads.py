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


    def test_council_tax_and_business_rates_identifiers_are_taken_out_from_one_table(self):
        # A council tax account, a business
        # rates bill or a Valuation Office
        # appeal number is a short run of
        # letters, digits, hyphens and
        # spaces, so none of the family
        # reaches scrub's key-like screen
        # and the number a billing authority
        # asks for first, and the handle one
        # household, hereditament or
        # ratepayer account is filed under,
        # left whole. I take every spelling
        # out from one table; the label is
        # what tells a real one from a
        # lookalike -- a council tax count,
        # a business rates count, a council
        # tax band, a rateable value amount
        # -- which stays standing. The
        # examples are built, not anyone's
        # real numbers.
        for text, expected in (
            ('council tax reduction reference CT12345678', 'council tax reduction reference [key]'),
            ('council tax support reference 12345678', 'council tax support reference [key]'),
            ('local council tax support reference CT12345678', 'local council tax support reference [key]'),
            ('single person discount reference 12345678', 'single person discount reference [key]'),
            ('small business rate relief reference CT12345678', 'small business rate relief reference [key]'),
            ('business rates relief reference 12345678', 'business rates relief reference [key]'),
            ('business rate relief reference CT12345678', 'business rate relief reference [key]'),
            ('transitional relief reference 12345678', 'transitional relief reference [key]'),
            ('empty property relief reference CT12345678', 'empty property relief reference [key]'),
            ('check challenge appeal reference 12345678', 'check challenge appeal reference [key]'),
            ('valuation office agency reference CT12345678', 'valuation office agency reference [key]'),
            ('valuation office reference 12345678', 'valuation office reference [key]'),
            ('non domestic rates reference CT12345678', 'non domestic rates reference [key]'),
            ('rating list reference 12345678', 'rating list reference [key]'),
            ('valuation list reference CT12345678', 'valuation list reference [key]'),
            ('council tax reference 12345678', 'council tax reference [key]'),
            ('business rates reference CT12345678', 'business rates reference [key]'),
            ('council tax account reference 12345678', 'council tax account reference [key]'),
            ('council tax bill reference CT12345678', 'council tax bill reference [key]'),
            ('council tax arrears reference 12345678', 'council tax arrears reference [key]'),
            ('council tax liability order reference CT12345678', 'council tax liability order reference [key]'),
            ('council tax summons reference 12345678', 'council tax summons reference [key]'),
            ('council tax exemption reference CT12345678', 'council tax exemption reference [key]'),
            ('council tax discount reference 12345678', 'council tax discount reference [key]'),
            ('council tax premium reference CT12345678', 'council tax premium reference [key]'),
            ('council tax payment reference 12345678', 'council tax payment reference [key]'),
            ('council tax instalment reference CT12345678', 'council tax instalment reference [key]'),
            ('council tax installment reference 12345678', 'council tax installment reference [key]'),
            ('council tax direct debit reference CT12345678', 'council tax direct debit reference [key]'),
            ('second home premium reference 12345678', 'second home premium reference [key]'),
            ('empty property premium reference CT12345678', 'empty property premium reference [key]'),
            ('business rates account reference 12345678', 'business rates account reference [key]'),
            ('business rates bill reference CT12345678', 'business rates bill reference [key]'),
            ('business rates arrears reference 12345678', 'business rates arrears reference [key]'),
            ('non domestic rate reference CT12345678', 'non domestic rate reference [key]'),
            ('rateable value appeal reference 12345678', 'rateable value appeal reference [key]'),
            ('valuation appeal reference CT12345678', 'valuation appeal reference [key]'),
            ('rating appeal reference 12345678', 'rating appeal reference [key]'),
            ('council tax appeal reference CT12345678', 'council tax appeal reference [key]'),
            ('hereditament assessment reference 12345678', 'hereditament assessment reference [key]'),
            ('local taxation account reference CT12345678', 'local taxation account reference [key]'),
            ('billing authority account reference 12345678', 'billing authority account reference [key]'),
            ('hereditament reference CT12345678', 'hereditament reference [key]'),
            ('voa reference 12345678', 'voa reference [key]'),
            ('billing authority reference CT12345678', 'billing authority reference [key]'),
            ('local taxation reference 12345678', 'local taxation reference [key]'),
            ('ratepayer reference CT12345678', 'ratepayer reference [key]'),
            ('council taxpayer reference 12345678', 'council taxpayer reference [key]'),
            ('non domestic ratepayer reference CT12345678', 'non domestic ratepayer reference [key]'),
            ('business ratepayer reference 12345678', 'business ratepayer reference [key]'),
            ('council tax account reference: CT12345678', 'council tax account reference: [key]'),
            ('council tax account reference=CT12345678', 'council tax account reference=[key]'),
            ('the council tax account reference is CT12345678', 'the council tax account reference is [key]'),
            ('"councilTaxAccountReference": "CT12345678"', '"councilTaxAccountReference": "[key]"'),
            ('council_tax_account_reference CT12345678', 'council_tax_account_reference [key]'),
            ('council-tax-account-reference CT12345678', 'council-tax-account-reference [key]'),
            ('Council Tax Account Reference CT12345678', 'Council Tax Account Reference [key]'),
            ('council\ttax\taccount\treference CT12345678', 'council tax account reference [key]'),
            ('council  tax  account  reference   CT12345678', 'council tax account reference [key]'),
            ('council\xa0tax\xa0account\xa0reference CT12345678', 'council tax account reference [key]'),
            ('council tax account reference 1234 5678 9012', 'council tax account reference [key]'),
            ('council tax account reference ab12 cd34 ef56', 'council tax account reference [key]'),
            ('council tax account reference AB CD1234 EF56', 'council tax account reference [key]'),
            ('council tax account reference AB 1234 5678', 'council tax account reference [key]'),
            ('council tax account reference CT-1234-5678', 'council tax account reference [key]'),
            ('council tax account reference (CT12345678)', 'council tax account reference [key]'),
            ('council tax account reference [CT12345678]', 'council tax account reference [key]'),
            ('council tax account reference ****-****-5678', 'council tax account reference [key]'),
            ('council tax account reference **** **** 5678', 'council tax account reference [key]'),
            ('council tax account reference xxxx-xxxx-5678', 'council tax account reference [key]'),
            ('council tax account reference CT12345678?ref=abc123', 'council tax account reference [key]'),
            ('council tax account reference CT12345678&ref=abc123', 'council tax account reference [key]'),
            ('council tax account reference CT12345678?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'council tax account reference [key]'),
            ('council tax account reference https://example.com/case?id=12345678', 'council tax account reference [url]'),
            ('council tax account reference john.doe@example.com', 'council tax account reference [address]'),
            ('council tax account reference www.example.com/case?id=12345678', 'council tax account reference [key]'),
            ('council tax account reference www.example.com/case?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'council tax account reference [key]'),
            ("my council tax account's reference is CT12345678", "my council tax account's reference is [key]"),
            # I take a query or ampersand tail however long it is, so
            # a long tail cannot leave the identifier standing; the
            # short tails above are the positive controls.
            ('council tax account CT12345678?ref=' + 'a' * 497, 'council tax account [key]'),
            ('council tax account CT12345678&ref=' + 'a' * 24, 'council tax account [key]'),
            ('council tax account CT12345678&ref=' + 'a' * 497, 'council tax account [key]'),
            # I allow any horizontal whitespace between the groups
            # of a grouped value, as I do inside the label.
            ('council tax account 1234\t5678\t9012', 'council tax account [key]'),
            ('council tax account ab12\tcd34\tef56', 'council tax account [key]'),
            ('council tax account AB\tCD1234\tEF56', 'council tax account [key]'),
            ('council tax account ****\t****\t5678', 'council tax account [key]'),
            ('council tax account 1234\xa05678\xa09012', 'council tax account [key]'),
            # I leave a clearly marked payment amount standing and
            # still take the value after a payment reference above.
            ('council tax payment: 125.00 GBP', 'council tax payment: 125.00 GBP'),
            ('council tax payment: 12500 GBP', 'council tax payment: 12500 GBP'),
            ('council tax payment: GBP12500', 'council tax payment: GBP12500'),
            # An address or a whole key-like token after my label
            # keeps the mask scrub and the address passes give it;
            # an ordinary identifier above still leaves as [key].
            ('council tax account sk-abc123', 'council tax account [redacted]'),
            ('council tax account abc12+tag@example.com', 'council tax account [address]'),
            ('council tax account 192.0.2.1', 'council tax account [host]'),
            # I match a label and its value across a line break, and
            # a label split across lines, because I run my table on
            # the joined text.
            ('council tax account reference<br>CT12345678', 'council tax account reference\n[key]'),
            ('council<br>tax account reference CT12345678', 'council\ntax account reference [key]'),
            ('council tax count 12345678', 'council tax count 12345678'),
            ('business rates count 12345678', 'business rates count 12345678'),
            ('council tax band d', 'council tax band d'),
            ('rateable value 12345678', 'rateable value 12345678'),
            ('council tax rise 123456', 'council tax rise 123456'),
            ('my ratepayer is 12345678', 'my ratepayer is 12345678'),
            ('council tax is pending', 'council tax is pending'),
            ('council tax account is pending', 'council tax account is pending'),
            ('council tax account 2026', 'council tax account 2026'),
            ('council tax account 2026-01-01', 'council tax account 2026-01-01'),
            ('council tax account 2026/01/01', 'council tax account 2026/01/01'),
            ('council tax account 01/01/2026', 'council tax account 01/01/2026'),
            ('council tax account (2026/01/01)', 'council tax account (2026/01/01)'),
            ('case number 12345678', 'case number 12345678'),
            ('income tax reference 12345678', 'income tax reference 12345678'),
            ('vat reference 12345678', 'vat reference 12345678'),
            ('premises licence reference 12345678', 'premises licence reference 12345678'),
            ('tenancy reference 12345678', 'tenancy reference 12345678'),
            ('the council tax team came today', 'the council tax team came today'),
            ('12345678', '12345678'),
        ):
            self.assertEqual(reads.plain(text), expected, text)
        # My council rule leaves a number with no label alone, but
        # scrub still takes a long unlabelled run out.
        self.assertEqual(reads.plain('1' * 32), '[redacted]')
        self.assertEqual(reads.plain('12345678'), '12345678')

    def test_my_council_masking_cannot_pull_later_text_into_a_window(self):
        # I choose how much text leaves before I mask a council
        # identifier, so masking an early value cannot pull a
        # later value into a premise or past plain's length cap
        # that the unmasked text had already clipped out.
        early = 'council tax account 123456 789012 345678 901234 '
        body = early + 'word ' * 42 + 'council tax account reference<br>CT87654321'
        self.assertNotIn('CT87654321', reads.premise({'sub': '', 'com': body}))
        # The same later identifier inside the window I chose is
        # masked, across the line break a premise joins with " / ".
        short = 'council tax account reference<br>CT87654321 and the moon is a hard drive'
        self.assertEqual(
            reads.premise({'sub': '', 'com': short}),
            'council tax account reference / [key] and the moon is a hard drive')
        prefix = (early + 'word ' * 3000)[:10010]
        self.assertNotIn('TAILMARKER', reads.plain(prefix + 'TAILMARKER'))
        self.assertIn('TAILMARKER', reads.plain(early + 'TAILMARKER'))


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

    def test_my_council_masking_does_not_hide_a_slur_from_a_premise(self):
        # I screen the premise I clipped before my council masking,
        # so a screened term after a council label is still counted
        # as screened instead of leaving as [key]; an ordinary
        # council identifier in the same place still leaves masked.
        self.catalog("x",
                     op(1, com="council tax account n1ger and the moon is a hard drive tonight"),
                     op(2, com="council tax account CT12345678 and the moon is a hard drive tonight"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2])
        self.assertEqual(got["threads"][0]["premise"],
                         "council tax account [key] and the moon is a hard drive tonight")
        self.assertEqual(got["dropped"]["screened"], 1)
        self.assertEqual([spark["no"] for spark in reads.sparks("x", 10, seed="s")["sparks"]], [2])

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

    def test_my_council_masking_does_not_hide_a_slur_from_a_thread(self):
        # I screen each post before my council masking and return
        # only the masked text for a post that passes, so a screened
        # term after a council label is dropped and counted; an
        # ordinary council identifier still leaves as [key].
        self.thread("x", 7,
                    op(7, com="council tax account n1ger hello there friend"),
                    {"no": 8, "resto": 7, "time": int(T0),
                     "com": "council tax account CT12345678 hello there friend"},
                    {"no": 9, "resto": 7, "time": int(T0),
                     "sub": "council tax account reference",
                     "com": "CT87654321 hello there friend"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [8, 9])
        self.assertEqual(got["posts"][0]["text"],
                         "council tax account [key] hello there friend")
        # I mask a subject label and the value at the start of its
        # post together, so the split fields cannot leak it.
        self.assertEqual(got["posts"][1]["subject"],
                         "council tax account reference")
        self.assertEqual(got["posts"][1]["text"], "[key] hello there friend")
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
