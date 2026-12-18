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


    def test_funeral_burial_and_cremation_identifiers_are_taken_out_from_one_table(self):
        # A funeral arrangement, a grave
        # plot or a coroner case number is a
        # short run of letters, digits,
        # hyphens and spaces, so none of the
        # family reaches scrub's key-like
        # screen and the number a funeral,
        # cemetery or coroner team asks for
        # first, and the handle one
        # arrangement, plot or case is filed
        # under, left whole. I take every
        # spelling out from one table; the
        # label is what tells a real one
        # from a lookalike -- a funeral
        # count, a cremation rate, a
        # cemetery count -- which stays
        # standing. The examples are built,
        # not anyone's real numbers.
        for text, expected in (
            ('funeral director reference FU12345678', 'funeral director reference [key]'),
            ('funeral home reference 12345678', 'funeral home reference [key]'),
            ('crematorium reference FU12345678', 'crematorium reference [key]'),
            ('cemetery reference 12345678', 'cemetery reference [key]'),
            ('burial ground reference FU12345678', 'burial ground reference [key]'),
            ('churchyard reference 12345678', 'churchyard reference [key]'),
            ('columbarium reference FU12345678', 'columbarium reference [key]'),
            ('mausoleum reference 12345678', 'mausoleum reference [key]'),
            ('green burial reference FU12345678', 'green burial reference [key]'),
            ('natural burial reference 12345678', 'natural burial reference [key]'),
            ('woodland burial reference FU12345678', 'woodland burial reference [key]'),
            ('coroner reference 12345678', 'coroner reference [key]'),
            ('inquest reference FU12345678', 'inquest reference [key]'),
            ('mortuary reference 12345678', 'mortuary reference [key]'),
            ('bereavement service reference FU12345678', 'bereavement service reference [key]'),
            ('bereavement support reference 12345678', 'bereavement support reference [key]'),
            ('funeral plan reference FU12345678', 'funeral plan reference [key]'),
            ('prepaid funeral reference 12345678', 'prepaid funeral reference [key]'),
            ('funeral arrangement reference FU12345678', 'funeral arrangement reference [key]'),
            ('funeral booking reference 12345678', 'funeral booking reference [key]'),
            ('cremation booking reference FU12345678', 'cremation booking reference [key]'),
            ('burial booking reference 12345678', 'burial booking reference [key]'),
            ('grave plot reference FU12345678', 'grave plot reference [key]'),
            ('burial plot reference 12345678', 'burial plot reference [key]'),
            ('exhumation licence reference FU12345678', 'exhumation licence reference [key]'),
            ('exhumation license reference 12345678', 'exhumation license reference [key]'),
            ('disinterment licence reference FU12345678', 'disinterment licence reference [key]'),
            ('disinterment license reference 12345678', 'disinterment license reference [key]'),
            ('headstone permit reference FU12345678', 'headstone permit reference [key]'),
            ('memorial permit reference 12345678', 'memorial permit reference [key]'),
            ('grave deed reference FU12345678', 'grave deed reference [key]'),
            ('burial deed reference 12345678', 'burial deed reference [key]'),
            ('exclusive right of burial reference FU12345678', 'exclusive right of burial reference [key]'),
            ('right of burial reference 12345678', 'right of burial reference [key]'),
            ('ashes interment reference FU12345678', 'ashes interment reference [key]'),
            ('ashes scattering reference 12345678', 'ashes scattering reference [key]'),
            ('coroner case reference FU12345678', 'coroner case reference [key]'),
            ('inquest case reference 12345678', 'inquest case reference [key]'),
            ('post mortem reference FU12345678', 'post mortem reference [key]'),
            ('funeral director licence reference 12345678', 'funeral director licence reference [key]'),
            ('funeral director license reference FU12345678', 'funeral director license reference [key]'),
            ('funeral reference 12345678', 'funeral reference [key]'),
            ('burial reference FU12345678', 'burial reference [key]'),
            ('cremation reference 12345678', 'cremation reference [key]'),
            ('grave reference FU12345678', 'grave reference [key]'),
            ('memorial reference 12345678', 'memorial reference [key]'),
            ('headstone reference FU12345678', 'headstone reference [key]'),
            ('bereavement reference 12345678', 'bereavement reference [key]'),
            ('ashes reference FU12345678', 'ashes reference [key]'),
            ('interment reference 12345678', 'interment reference [key]'),
            ('exhumation reference FU12345678', 'exhumation reference [key]'),
            ('funeral arrangement reference: FU12345678', 'funeral arrangement reference: [key]'),
            ('funeral arrangement reference=FU12345678', 'funeral arrangement reference=[key]'),
            ('the funeral arrangement reference is FU12345678', 'the funeral arrangement reference is [key]'),
            ('"funeralArrangementReference": "FU12345678"', '"funeralArrangementReference": "[key]"'),
            ('funeral_arrangement_reference FU12345678', 'funeral_arrangement_reference [key]'),
            ('funeral-arrangement-reference FU12345678', 'funeral-arrangement-reference [key]'),
            ('Funeral Arrangement Reference FU12345678', 'Funeral Arrangement Reference [key]'),
            ('funeral\tarrangement\treference FU12345678', 'funeral arrangement reference [key]'),
            ('funeral  arrangement  reference   FU12345678', 'funeral arrangement reference [key]'),
            ('funeral\xa0arrangement\xa0reference FU12345678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference 1234 5678 9012', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference ab12 cd34 ef56', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference AB CD1234 EF56', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference AB 1234 5678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference FU-1234-5678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference (FU12345678)', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference [FU12345678]', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference ****-****-5678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference **** **** 5678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference xxxx-xxxx-5678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference FU12345678?ref=abc123', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference FU12345678&ref=abc123', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference FU12345678?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference https://example.com/case?id=12345678', 'funeral arrangement reference [url]'),
            ('funeral arrangement reference john.doe@example.com', 'funeral arrangement reference [address]'),
            ('funeral arrangement reference www.example.com/case?id=12345678', 'funeral arrangement reference [key]'),
            ('funeral arrangement reference www.example.com/case?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'funeral arrangement reference [key]'),
            ("my funeral arrangement's reference is FU12345678", "my funeral arrangement's reference is [key]"),
            ('funeral count 12345678', 'funeral count 12345678'),
            ('cremation rate 12345678', 'cremation rate 12345678'),
            ('cemetery count 12345678', 'cemetery count 12345678'),
            ('funeral director count 12345678', 'funeral director count 12345678'),
            ('crematorium fee 12345678', 'crematorium fee 12345678'),
            ('burial total 123456', 'burial total 123456'),
            ('grave count 123456', 'grave count 123456'),
            ('my funeral is 12345678', 'my funeral is 12345678'),
            ('funeral is pending', 'funeral is pending'),
            ('funeral arrangement is pending', 'funeral arrangement is pending'),
            ('funeral arrangement 2026', 'funeral arrangement 2026'),
            ('funeral arrangement 2026-01-01', 'funeral arrangement 2026-01-01'),
            ('funeral arrangement 2026/01/01', 'funeral arrangement 2026/01/01'),
            ('funeral arrangement 01/01/2026', 'funeral arrangement 01/01/2026'),
            ('funeral arrangement (2026/01/01)', 'funeral arrangement (2026/01/01)'),
            ('case number 12345678', 'case number 12345678'),
            ('death certificate reference 12345678', 'death certificate reference 12345678'),
            ('stillbirth certificate reference 12345678', 'stillbirth certificate reference 12345678'),
            ('licence number 12345678', 'licence number 12345678'),
            ('the funeral director came today', 'the funeral director came today'),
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

    def test_taking_a_funeral_identifier_out_never_unscreens_a_premise(self):
        # I screen the premise as it read before the identifier
        # table took anything out, so a held term in the query
        # tail the table removes (after ? or &) still drops the
        # premise; a funeral identifier with no held term still
        # leaves, redacted, with its prose standing.
        self.catalog(
            "x",
            op(1, com="funeral arrangement reference FU12345?note=retard "
                      "and the moon is a hard drive tonight"),
            op(2, com="grave plot reference FU12345&ref=retard "
                      "and the moon is a hard drive tonight"),
            op(3, com="funeral arrangement reference FU12345678 "
                      "and the moon is a hard drive tonight"),
            op(4, com="the government is hiding a second moon "
                      "behind the first one"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [3, 4])
        self.assertEqual(got["dropped"]["screened"], 2)
        self.assertEqual(
            got["threads"][0]["premise"],
            "funeral arrangement reference [key] "
            "and the moon is a hard drive tonight")
        self.assertNotIn("retard", json.dumps(got))
        self.assertNotIn("FU12345", json.dumps(got))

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

    def test_taking_a_funeral_identifier_out_never_unscreens_a_post(self):
        # The same screen as the premise: the post as it read
        # before the table, so its query tail (after ? or &)
        # cannot hide a held term from the guard; a funeral
        # identifier with no held term still leaves, redacted,
        # with its prose standing.
        self.thread(
            "x", 7,
            op(7, com="funeral arrangement reference FU12345?note=retard "
                      "and the moon is a hard drive tonight"),
            {"no": 8, "resto": 7, "time": int(T0),
             "com": "coroner case reference FU12345&ref=retard "
                    "and the moon is a hard drive tonight"},
            {"no": 9, "resto": 7, "time": int(T0),
             "com": "funeral arrangement reference FU12345678 "
                    "and the moon is a hard drive tonight"},
            {"no": 10, "resto": 7, "time": int(T0),
             "com": "it says buy eggs"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [9, 10])
        self.assertEqual(got["dropped"]["screened"], 2)
        self.assertEqual(
            got["posts"][0]["text"],
            "funeral arrangement reference [key] "
            "and the moon is a hard drive tonight")
        self.assertNotIn("retard", json.dumps(got))
        self.assertNotIn("FU12345", json.dumps(got))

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
