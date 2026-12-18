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


    def test_mental_health_and_crisis_identifiers_are_taken_out_from_one_table(self):
        # A CAMHS referral, a crisis team
        # case or a mental health tribunal
        # number is a short run of letters,
        # digits, hyphens and spaces, so
        # none of the family reaches scrub's
        # key-like screen and the number a
        # mental health or crisis team asks
        # for first, and the handle one
        # referral, detention or tribunal
        # case is filed under, left whole. I
        # take every spelling out from one
        # table; the label is what tells a
        # real one from a lookalike -- a
        # mental health count, a crisis team
        # count, the year of an Act -- which
        # stays standing. The examples are
        # built, not anyone's real numbers.
        for text, expected in (
            ('mental health act reference MH12345678', 'mental health act reference [key]'),
            ('mental health tribunal reference 12345678', 'mental health tribunal reference [key]'),
            ('approved mental health professional reference MH12345678', 'approved mental health professional reference [key]'),
            ('community treatment order reference 12345678', 'community treatment order reference [key]'),
            ('hospital order reference MH12345678', 'hospital order reference [key]'),
            ('place of safety reference 12345678', 'place of safety reference [key]'),
            ('nearest relative reference MH12345678', 'nearest relative reference [key]'),
            ('crisis team reference 12345678', 'crisis team reference [key]'),
            ('crisis line reference MH12345678', 'crisis line reference [key]'),
            ('home treatment team reference 12345678', 'home treatment team reference [key]'),
            ('community mental health team reference MH12345678', 'community mental health team reference [key]'),
            ('early intervention in psychosis reference 12345678', 'early intervention in psychosis reference [key]'),
            ('assertive outreach reference MH12345678', 'assertive outreach reference [key]'),
            ('perinatal mental health reference 12345678', 'perinatal mental health reference [key]'),
            ('child and adolescent mental health reference MH12345678', 'child and adolescent mental health reference [key]'),
            ('camhs reference 12345678', 'camhs reference [key]'),
            ('talking therapies reference MH12345678', 'talking therapies reference [key]'),
            ('crisis assessment reference 12345678', 'crisis assessment reference [key]'),
            ('mental health assessment reference MH12345678', 'mental health assessment reference [key]'),
            ('section 136 reference 12345678', 'section 136 reference [key]'),
            ('section 2 reference MH12345678', 'section 2 reference [key]'),
            ('section 3 reference 12345678', 'section 3 reference [key]'),
            ('mental health referral reference MH12345678', 'mental health referral reference [key]'),
            ('crisis referral reference 12345678', 'crisis referral reference [key]'),
            ('camhs referral reference MH12345678', 'camhs referral reference [key]'),
            ('psychiatry referral reference 12345678', 'psychiatry referral reference [key]'),
            ('psychology referral reference MH12345678', 'psychology referral reference [key]'),
            ('talking therapies referral reference 12345678', 'talking therapies referral reference [key]'),
            ('eating disorder referral reference MH12345678', 'eating disorder referral reference [key]'),
            ('perinatal mental health referral reference 12345678', 'perinatal mental health referral reference [key]'),
            ('mental health case reference MH12345678', 'mental health case reference [key]'),
            ('crisis case reference 12345678', 'crisis case reference [key]'),
            ('mental health tribunal case reference MH12345678', 'mental health tribunal case reference [key]'),
            ('mental health detention reference 12345678', 'mental health detention reference [key]'),
            ('conditional discharge reference MH12345678', 'conditional discharge reference [key]'),
            ('section 117 aftercare reference 12345678', 'section 117 aftercare reference [key]'),
            ('crisis plan reference MH12345678', 'crisis plan reference [key]'),
            ('nearest relative nomination reference 12345678', 'nearest relative nomination reference [key]'),
            ('place of safety detention reference MH12345678', 'place of safety detention reference [key]'),
            ('mental health reference 12345678', 'mental health reference [key]'),
            ('crisis reference MH12345678', 'crisis reference [key]'),
            ('psychiatry reference 12345678', 'psychiatry reference [key]'),
            ('psychiatric reference MH12345678', 'psychiatric reference [key]'),
            ('psychology reference 12345678', 'psychology reference [key]'),
            ('psychosis reference MH12345678', 'psychosis reference [key]'),
            ('eating disorder reference 12345678', 'eating disorder reference [key]'),
            ('self harm reference MH12345678', 'self harm reference [key]'),
            ('suicide prevention reference 12345678', 'suicide prevention reference [key]'),
            ('camhs referral reference: MH12345678', 'camhs referral reference: [key]'),
            ('camhs referral reference=MH12345678', 'camhs referral reference=[key]'),
            ('the camhs referral reference is MH12345678', 'the camhs referral reference is [key]'),
            ('"camhsReferralReference": "MH12345678"', '"camhsReferralReference": "[key]"'),
            ('camhs_referral_reference MH12345678', 'camhs_referral_reference [key]'),
            ('camhs-referral-reference MH12345678', 'camhs-referral-reference [key]'),
            ('Camhs Referral Reference MH12345678', 'Camhs Referral Reference [key]'),
            ('camhs\treferral\treference MH12345678', 'camhs referral reference [key]'),
            ('camhs  referral  reference   MH12345678', 'camhs referral reference [key]'),
            ('camhs\xa0referral\xa0reference MH12345678', 'camhs referral reference [key]'),
            ('camhs referral reference 1234 5678 9012', 'camhs referral reference [key]'),
            ('camhs referral reference ab12 cd34 ef56', 'camhs referral reference [key]'),
            ('camhs referral reference AB CD1234 EF56', 'camhs referral reference [key]'),
            ('camhs referral reference AB 1234 5678', 'camhs referral reference [key]'),
            ('camhs referral reference MH-1234-5678', 'camhs referral reference [key]'),
            ('camhs referral reference (MH12345678)', 'camhs referral reference [key]'),
            ('camhs referral reference [MH12345678]', 'camhs referral reference [key]'),
            ('camhs referral reference ****-****-5678', 'camhs referral reference [key]'),
            ('camhs referral reference **** **** 5678', 'camhs referral reference [key]'),
            ('camhs referral reference xxxx-xxxx-5678', 'camhs referral reference [key]'),
            ('camhs referral reference MH12345678?ref=abc123', 'camhs referral reference [key]'),
            ('camhs referral reference MH12345678&ref=abc123', 'camhs referral reference [key]'),
            ('camhs referral reference MH12345678?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'camhs referral reference [key]'),
            ('camhs referral reference https://example.com/case?id=12345678', 'camhs referral reference [url]'),
            ('camhs referral reference john.doe@example.com', 'camhs referral reference [address]'),
            ('camhs referral reference www.example.com/case?id=12345678', 'camhs referral reference [key]'),
            ('camhs referral reference www.example.com/case?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'camhs referral reference [key]'),
            ("my camhs referral's reference is MH12345678", "my camhs referral's reference is [key]"),
            ('mental health count 12345678', 'mental health count 12345678'),
            ('crisis team count 12345678', 'crisis team count 12345678'),
            ('camhs waiting list total 123456', 'camhs waiting list total 123456'),
            ('mental health act 1983', 'mental health act 1983'),
            ('section 2 2026', 'section 2 2026'),
            ('crisis line count 123456', 'crisis line count 123456'),
            ('talking therapies total 123456', 'talking therapies total 123456'),
            ('my crisis is 12345678', 'my crisis is 12345678'),
            ('crisis is pending', 'crisis is pending'),
            ('camhs referral is pending', 'camhs referral is pending'),
            ('camhs referral 2026', 'camhs referral 2026'),
            ('camhs referral 2026-01-01', 'camhs referral 2026-01-01'),
            ('camhs referral 2026/01/01', 'camhs referral 2026/01/01'),
            ('camhs referral 01/01/2026', 'camhs referral 01/01/2026'),
            ('camhs referral (2026/01/01)', 'camhs referral (2026/01/01)'),
            ('case number 12345678', 'case number 12345678'),
            ('deprivation of liberty safeguards reference 12345678', 'deprivation of liberty safeguards reference 12345678'),
            ('court of protection reference 12345678', 'court of protection reference 12345678'),
            ('mental capacity assessment reference 12345678', 'mental capacity assessment reference 12345678'),
            ('hospital appointment reference 12345678', 'hospital appointment reference 12345678'),
            ('the crisis team came today', 'the crisis team came today'),
            ('12345678', '12345678'),
            # A grouped value on any horizontal whitespace, a
            # bracketed multi-group value, a "#" touching its
            # number, and a label and value either side of a
            # line break are the same identifier.
            ('camhs referral reference 1234\t5678', 'camhs referral reference [key]'),
            ('camhs referral reference 1234\u00a05678', 'camhs referral reference [key]'),
            ('camhs referral reference 1234  5678', 'camhs referral reference [key]'),
            ('camhs referral [AB 12 34 56]', 'camhs referral [key]'),
            ('camhs referral (12 34 56)', 'camhs referral [key]'),
            ('camhs referral [MH 1234 5678]', 'camhs referral [key]'),
            ('crisis #12345678', 'crisis #[key]'),
            ('crisis team #12345678', 'crisis team #[key]'),
            ('camhs referral #MH12345678', 'camhs referral #[key]'),
            ('crisis reference#12345678', 'crisis reference#[key]'),
            ('camhs referral reference:<br>MH12345678', 'camhs referral reference:\n[key]'),
            ('MH12345678', 'MH12345678'),
            # A query tail past any cap goes with its reference,
            # never back out whole.
            ('camhs referral reference MH12345?note=' + 'a' * 496,
             'camhs referral reference [key]'),
            # An email leaves whole as an address, and a whole
            # key-like token as scrub names it; a short referral
            # is still a key.
            ('camhs referral reference mh12345+tag@example.com',
             'camhs referral reference [address]'),
            ('camhs referral reference ghp_abc123',
             'camhs referral reference [redacted]'),
            ('camhs referral reference MH12345',
             'camhs referral reference [key]'),
            # A bare number after a named scheme needs its
            # marker; a count and the years of an Act stay, and
            # a self-identifying value is taken as it is.
            ('crisis team 10000 calls this year',
             'crisis team 10000 calls this year'),
            ('Mental Health Act 1983/2007', 'Mental Health Act 1983/2007'),
            ('crisis team reference 10000', 'crisis team reference [key]'),
            ('crisis team MH12345678', 'crisis team [key]'),
            ('camhs referral 12345678', 'camhs referral [key]'),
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

    def test_taking_an_identifier_out_never_unscreens_a_premise(self):
        # I screen the premise as it read before the identifier
        # table took anything out, so a held term in the query
        # tail the table removes still drops the premise.
        self.catalog(
            "x",
            op(1, com="camhs referral reference MH12345?note=retard "
                      "and the moon is a hard drive tonight"),
            op(2, com="the government is hiding a second moon "
                      "behind the first one"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2])
        self.assertEqual(got["dropped"]["screened"], 1)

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

    def test_taking_an_identifier_out_never_unscreens_a_post(self):
        # The same screen as the premise: the post as it read
        # before the table, so its query tail cannot hide a
        # held term from the guard.
        self.thread(
            "x", 7,
            op(7, com="camhs referral reference MH12345?note=retard "
                      "and the moon is a hard drive tonight"),
            {"no": 8, "resto": 7, "time": int(T0),
             "com": "it says buy eggs"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [8])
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
