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


    def test_customs_trade_and_excise_identifiers_are_taken_out_from_one_table(self):
        # An EORI number, a customs
        # declaration, an import or export
        # licence or an excise registration
        # is a short run of letters, digits,
        # hyphens and spaces, so none of the
        # family reaches scrub's key-like
        # screen and the number a customs
        # broker, a freight forwarder or a
        # border officer asks for first, and
        # the handle one trader's goods,
        # duty and licences are filed under,
        # left whole. I take every spelling
        # out from one table; the label is
        # what tells a real one from a
        # lookalike -- a customs duty
        # amount, a tariff rate, a commodity
        # price -- which stays standing. The
        # examples are built, not anyone's
        # real numbers.
        for text, expected in (
            ('eori number GB123456789000', 'eori number [key]'),
            ('eori registration number GB123456789000', 'eori registration number [key]'),
            ('eori reference 12345678', 'eori reference [key]'),
            ('ata carnet number GB12345678', 'ata carnet number [key]'),
            ('tir carnet reference 12345678', 'tir carnet reference [key]'),
            ('carnet number GB/123456/26', 'carnet number [key]'),
            ('authorised economic operator reference AE12345678', 'authorised economic operator reference [key]'),
            ('authorized economic operator number 12345678', 'authorized economic operator number [key]'),
            ('aeo reference AE12345678', 'aeo reference [key]'),
            ('trusted trader reference 12345678', 'trusted trader reference [key]'),
            ('duty deferment account number DD12345678', 'duty deferment account number [key]'),
            ('duty deferment reference 12345678', 'duty deferment reference [key]'),
            ('deferment account number 12345678', 'deferment account number [key]'),
            ('bonded warehouse reference BW12345678', 'bonded warehouse reference [key]'),
            ('customs warehouse number 12345678', 'customs warehouse number [key]'),
            ('excise warehouse reference EW12345678', 'excise warehouse reference [key]'),
            ('inward processing reference IP12345678', 'inward processing reference [key]'),
            ('outward processing number 12345678', 'outward processing number [key]'),
            ('temporary admission reference TA12345678', 'temporary admission reference [key]'),
            ('returned goods relief reference 12345678', 'returned goods relief reference [key]'),
            ('returned goods reference RG12345678', 'returned goods reference [key]'),
            ('tariff quota reference TQ12345678', 'tariff quota reference [key]'),
            ('import quota number 12345678', 'import quota number [key]'),
            ('export quota reference EQ12345678', 'export quota reference [key]'),
            ('transit guarantee reference 12345678', 'transit guarantee reference [key]'),
            ('customs guarantee number CG12345678', 'customs guarantee number [key]'),
            ('comprehensive guarantee reference 12345678', 'comprehensive guarantee reference [key]'),
            ('common transit reference CT12345678', 'common transit reference [key]'),
            ('intrastat declaration reference 12345678', 'intrastat declaration reference [key]'),
            ('intrastat reference IN12345678', 'intrastat reference [key]'),
            ('warehousekeeper reference WK12345678', 'warehousekeeper reference [key]'),
            ('customs broker account number CB12345678', 'customs broker account number [key]'),
            ('customs broker reference 12345678', 'customs broker reference [key]'),
            ('customs agent reference CA12345678', 'customs agent reference [key]'),
            ('freight forwarder account number FF12345678', 'freight forwarder account number [key]'),
            ('freight forwarder reference 12345678', 'freight forwarder reference [key]'),
            ('customs declaration reference 24GB12345678901234', 'customs declaration reference [key]'),
            ('customs declaration number 12345678', 'customs declaration number [key]'),
            ('customs entry reference CE12345678', 'customs entry reference [key]'),
            ('customs clearance reference 12345678', 'customs clearance reference [key]'),
            ('customs inspection reference CI12345678', 'customs inspection reference [key]'),
            ('customs examination number 12345678', 'customs examination number [key]'),
            ('customs audit reference CA12345678', 'customs audit reference [key]'),
            ('customs appeal reference 12345678', 'customs appeal reference [key]'),
            ('customs seizure reference CS12345678', 'customs seizure reference [key]'),
            ('import declaration reference ID12345678', 'import declaration reference [key]'),
            ('import entry number 12345678', 'import entry number [key]'),
            ('import licence number IL12345678', 'import licence number [key]'),
            ('import license reference 12345678', 'import license reference [key]'),
            ('import permit reference IP12345678', 'import permit reference [key]'),
            ('import clearance reference 12345678', 'import clearance reference [key]'),
            ('export declaration reference ED12345678', 'export declaration reference [key]'),
            ('export entry number 12345678', 'export entry number [key]'),
            ('export licence number EL12345678', 'export licence number [key]'),
            ('export license reference 12345678', 'export license reference [key]'),
            ('export permit reference EP12345678', 'export permit reference [key]'),
            ('export clearance reference 12345678', 'export clearance reference [key]'),
            ('export control licence number EC12345678', 'export control licence number [key]'),
            ('export control reference 12345678', 'export control reference [key]'),
            ('trade licence number TL12345678', 'trade licence number [key]'),
            ('sanctions licence reference SL12345678', 'sanctions licence reference [key]'),
            ('dual use licence number DU12345678', 'dual use licence number [key]'),
            ('arms export licence reference AE12345678', 'arms export licence reference [key]'),
            ('excise licence number EX12345678', 'excise licence number [key]'),
            ('excise registration number GBWK123456789', 'excise registration number [key]'),
            ('excise movement reference EM12345678', 'excise movement reference [key]'),
            ('excise guarantee reference 12345678', 'excise guarantee reference [key]'),
            ('excise approval reference EA12345678', 'excise approval reference [key]'),
            ('tariff code 0101210000', 'tariff code [key]'),
            ('tariff code reference 12345678', 'tariff code reference [key]'),
            ('tariff classification reference TC12345678', 'tariff classification reference [key]'),
            ('commodity code 0101 21 00', 'commodity code [key]'),
            ('commodity code 0101 2100 00', 'commodity code [key]'),
            ('commodity code reference 12345678', 'commodity code reference [key]'),
            ('hs code 010121', 'hs code [key]'),
            ('harmonised system code 0101210000', 'harmonised system code [key]'),
            ('harmonized system code reference 12345678', 'harmonized system code reference [key]'),
            ('certificate of origin number CO12345678', 'certificate of origin number [key]'),
            ('origin certificate reference 12345678', 'origin certificate reference [key]'),
            ('phytosanitary certificate number PC12345678', 'phytosanitary certificate number [key]'),
            ('plant health certificate reference 12345678', 'plant health certificate reference [key]'),
            ('animal health certificate number AH12345678', 'animal health certificate number [key]'),
            ('catch certificate reference 12345678', 'catch certificate reference [key]'),
            ('timber licence number TB12345678', 'timber licence number [key]'),
            ('bill of lading number BL12345678', 'bill of lading number [key]'),
            ('bill of lading reference 12345678', 'bill of lading reference [key]'),
            ('entry summary declaration reference ES12345678', 'entry summary declaration reference [key]'),
            ('exit summary declaration reference 12345678', 'exit summary declaration reference [key]'),
            ('safety and security declaration reference SS12345678', 'safety and security declaration reference [key]'),
            ('transit declaration reference TD12345678', 'transit declaration reference [key]'),
            ('simplified declaration reference 12345678', 'simplified declaration reference [key]'),
            ('supplementary declaration reference SD12345678', 'supplementary declaration reference [key]'),
            ('periodic declaration reference 12345678', 'periodic declaration reference [key]'),
            ('customs reference CU12345678', 'customs reference [key]'),
            ('customs number 12345678', 'customs number [key]'),
            ('import reference IM12345678', 'import reference [key]'),
            ('import number 12345678', 'import number [key]'),
            ('export reference EX12345678', 'export reference [key]'),
            ('export id 12345678', 'export id [key]'),
            ('excise reference EX12345678', 'excise reference [key]'),
            ('excise number 12345678', 'excise number [key]'),
            ('tariff reference TA12345678', 'tariff reference [key]'),
            ('tariff number 12345678', 'tariff number [key]'),
            ('commodity reference CO12345678', 'commodity reference [key]'),
            ('commodity id 12345678', 'commodity id [key]'),
            ('customs declaration reference: CD12345678', 'customs declaration reference: [key]'),
            ('customs declaration reference=CD12345678', 'customs declaration reference=[key]'),
            ('the customs declaration reference is CD12345678', 'the customs declaration reference is [key]'),
            ('"customsDeclarationReference": "CD12345678"', '"customsDeclarationReference": "[key]"'),
            ('customs_declaration_reference CD12345678', 'customs_declaration_reference [key]'),
            ('customs-declaration reference CD12345678', 'customs-declaration reference [key]'),
            ('Customs Declaration Reference CD12345678', 'Customs Declaration Reference [key]'),
            ('customs declaration reference 1234 5678 9012', 'customs declaration reference [key]'),
            ('customs declaration reference ab12 cd34 ef56', 'customs declaration reference [key]'),
            ('eori number GB 123456789000', 'eori number [key]'),
            ('eori GB 123456789000', 'eori [key]'),
            ('eori  number GB123456789000', 'eori number [key]'),
            ('customs  reference 12345678', 'customs reference [key]'),
            ('customs declaration reference CD-1234-5678', 'customs declaration reference [key]'),
            ('customs declaration reference ****-****-5678', 'customs declaration reference [key]'),
            ('customs declaration reference **** **** 5678', 'customs declaration reference [key]'),
            ('customs declaration reference xxxx-xxxx-5678', 'customs declaration reference [key]'),
            ('customs declaration reference CD12345678?ref=abc123', 'customs declaration reference [key]'),
            ('customs declaration reference CD12345678&ref=abc123', 'customs declaration reference [key]'),
            ('eori GB123456789000?next=/status', 'eori [key]'),
            ('eori GB123456789000?next=#section', 'eori [key]'),
            ('customs declaration reference CD12345678?next=/a?x=1#frag', 'customs declaration reference [key]'),
            ('eori GB&nbsp;123456789000', 'eori [key]'),
            ('eori GB\t123456789000', 'eori [key]'),
            ('eori&nbsp;number&nbsp;GB123456789000', 'eori number [key]'),
            ('customs declaration reference CD12345678&' + 'a' * 61, 'customs declaration reference [key]'),
            ('customs declaration reference CD12345678?' + 'a' * 61, 'customs declaration reference [key]'),
            ('customs declaration reference https://example.com/entry?id=12345678', 'customs declaration reference [url]'),
            ('customs declaration reference john.doe@example.com', 'customs declaration reference [address]'),
            ('eori number abc12345+tag@example.com', 'eori number [address]'),
            ('customs declaration reference www.example.com/entry?id=12345678', 'customs declaration reference [key]'),
            ("my export licence's reference is EL12345678", "my export licence's reference is [key]"),
            ('my customs broker’s reference is CB12345678', 'my customs broker’s reference is [key]'),
            ('customs duty amount 12345678', 'customs duty amount 12345678'),
            ('customs duty 12345678', 'customs duty 12345678'),
            ('import duty 12345678', 'import duty 12345678'),
            ('export sales 12345678', 'export sales 12345678'),
            ('customs count 12345678', 'customs count 12345678'),
            ('tariff rate 12345678', 'tariff rate 12345678'),
            ('commodity price 12345678', 'commodity price 12345678'),
            ('excise duty amount 12345678', 'excise duty amount 12345678'),
            ('import value 12345678', 'import value 12345678'),
            ('export value 12345678', 'export value 12345678'),
            ('import licence fee 12345678', 'import licence fee 12345678'),
            ('export licence count 12345678', 'export licence count 12345678'),
            ('customs queue 12345678', 'customs queue 12345678'),
            ('my import is 12345678', 'my import is 12345678'),
            ('customs is pending', 'customs is pending'),
            ('eori is pending', 'eori is pending'),
            ('customs declaration reference 2026', 'customs declaration reference 2026'),
            ('customs declaration reference 2026-01-01', 'customs declaration reference 2026-01-01'),
            ('customs declaration reference 01/01/2026', 'customs declaration reference 01/01/2026'),
            ('customs declaration reference 2026/01/01', 'customs declaration reference 2026/01/01'),
            ('vat number 123456789', 'vat number 123456789'),
            ('tracking number 12345678', 'tracking number 12345678'),
            ('waybill number 12345678', 'waybill number 12345678'),
            ('company number 12345678', 'company number 12345678'),
            ('declaration reference 12345678', 'declaration reference 12345678'),
            ('licence number 12345678', 'licence number 12345678'),
            ('imports reference 12345678', 'imports reference 12345678'),
            ('customses reference 12345678', 'customses reference 12345678'),
            ('the customs declaration came today', 'the customs declaration came today'),
            ('12345678', '12345678'),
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
