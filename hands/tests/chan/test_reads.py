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


    def test_a_projected_coordinate_is_taken_out(self):
        # One table of projected systems, not one pattern per system:
        # a bare easting/northing pair is a location, and no URL,
        # email, IP or key-like run matches it, so it left whole.
        examples = (
            "512345.12, 3123456.12",      # Nepalese UTM
            "512345.12, 1612345.12",      # Philippine PRS92 PTM
            "532456.12, 2567890.12",      # Bangladesh TM
            "1567890.12, 6589012.12",     # Swedish RT90
            "654321.12, 212345.12",       # Swiss LV03
            "65432.12, 2901234.12",       # South African Lo
            "654321.12, 3321098.12",      # Egyptian TM
            "605432.12, 1195432.12",      # Vietnamese VN-2000
            "6543210.12, 4654321.12",     # Montenegrin Gauss-Kruger
            "4354321.87, 4654321.12",     # Albanian Gauss-Kruger
            "6543210.12, 4854321.87",     # Bosnian Gauss-Kruger
            "7535100.12, 4654300.87",     # North Macedonian Gauss-Kruger
            "5462100.12, 5917300.87",     # Belarusian Gauss-Kruger
            "10621000.12, 4205000.87",    # Turkmen Gauss-Kruger
            "13483210.12, 4748321.87",    # Kyrgyz Gauss-Kruger
            "18483210.12, 5283210.87",    # Mongolian Gauss-Kruger
            "12483210.12, 4283210.87",    # Tajik Gauss-Kruger
            "11454321.12, 4543210.87",    # Uzbek Gauss-Kruger
            "14543210.12, 4785432.87",    # Kazakh Gauss-Kruger
            "8543210.12, 4454321.87",     # Armenian Gauss-Kruger
            "9543210.12, 4454321.87",     # Azerbaijani Gauss-Kruger
            "8483210.12, 4632109.87",     # Georgian Gauss-Kruger
            "6321543.21, 5598765.43",     # Ukrainian UCS-2000
            "582345.67, 6087654.32",      # Lithuanian LKS94
            "413210.45, 4545678.90",      # Turkish TUREF TM30
            "5792500.35, 7501234.29",     # Polish PL-2000, northing first
            "7418000.35, 6182000.29",     # Russian Gauss-Kruger
            "3568000.35, 5640000.29",     # German Gauss-Kruger
            "715830.35, 734697.29",       # Irish ITM
            "236210.35, 817190.29",       # Indonesian TM-3
            "530123.45, 180123.45",       # British National Grid
            "662123.45, 1520123.45",      # Thai UTM
            "4420123.45, 38501234.56",    # Chinese CGCS2000, northing first
            "6170123.45, 5500123.45",     # Argentine POSGAR, northing first
            "262123.45, 6640123.45",      # Norwegian UTM33
            "440123.45, 4474123.45",      # Spanish UTM30
            "198523.45, 552847.45",       # Korean TM
            "725000.45, 6175000.45",      # Danish UTM32
            "313000.45, 4835000.45",      # Canadian MTM
            "1748000.45, 5428000.45",     # New Zealand NZTM2000
            "-743210.12, -1043210.34",    # Czech S-JTSK
            "459123.45, 5078123.45",      # Croatian HTRS96/TM
            "835123.45, 822123.45",       # Hong Kong 1980
        )
        for example in examples:
            self.assertEqual(reads.plain(f"meet at {example} ok"),
                             "meet at [address] ok", example)
        # The shared spelling policy: whole metres, either axis
        # order, whitespace before the comma, a semicolon, slash,
        # whitespace or line break between the axes, the fullwidth
        # comma, and an E/N/Y/X label as its own token.
        for text in ("meet at 654321, 3321098 ok",
                     "meet at 3321098.12, 654321.12 ok",
                     "meet at 654321.12 , 3321098.12 ok",
                     "meet at 654321.12; 3321098.12 ok",
                     "meet at 654321.12 / 3321098.12 ok",
                     "meet at 654321.12 3321098.12 ok",
                     "meet at 654321.12\n3321098.12 ok",
                     "meet at 654321.1267，3321098.1267 ok",
                     "meet at E 654321.12, N 3321098.12 ok",
                     "meet at E: 654321, N: 3321098 ok",
                     "meet at Y65432.12 X2901234.12 ok",
                     "meet at x = 6087654.32, y = 582345.67 ok",
                     # The North Macedonian zone digit dropped, the
                     # Swiss grouping, and the Thai zone designator.
                     "meet at 535100, 4654300 ok",
                     "meet at 654'321.12, 212'345.12 ok",
                     "meet at 654 321, 212 345 ok",
                     "meet at 47P 662123.45, 1520123.45 ok",
                     # A decimal comma on either axis, when the
                     # separator between them is not itself a comma:
                     # the native fraction spelling for several rows
                     # in the table, German Gauss-Kruger included.
                     "meet at 654321,12; 3321098,12 ok",
                     "meet at 3568000,35; 5640000,29 ok",
                     "meet at 654321,12 / 3321098,12 ok",
                     "meet at 654321,12 3321098,12 ok",
                     # A label with space before its colon, a label
                     # on the line above its axis, and a long gap
                     # after a label all still stand as its token.
                     "meet at E : 654321, N : 3321098 ok",
                     "meet at E\n654321, N\n3321098 ok",
                     "meet at E" + " " * 50 + "654321, N 3321098 ok"):
            self.assertEqual(reads.plain(text), "meet at [address] ok", text)
        # A label is its own token, never the tail of a word.
        self.assertEqual(reads.plain("ZONE 4354321.87, 4654321.12"),
                         "ZONE [address]")
        self.assertEqual(reads.plain("in 4354321.87, 4654321.12"),
                         "in [address]")
        # A coordinate overlapping a URL, an email, an embedded-IPv6
        # address or a key-like run takes the whole overlapping span
        # with it: no host, path, query, domain or key remainder is
        # left behind under scrub's threshold.
        self.assertEqual(
            reads.plain("mail 654321.12,3321098.12@example.com ok"),
            "mail [address] ok")
        self.assertEqual(
            reads.plain("see 532456.12,2567890.12@foo."
                        "https://example.com/private?token=abc ok"),
            "see [address] ok")
        self.assertEqual(
            reads.plain("see https://example.com/?q=654321,3321098 ok"),
            "see [url] ok")
        self.assertEqual(
            reads.plain("meet at 654321,3321098"
                        "https://example.com/private ok"),
            "meet at [address] ok")
        self.assertEqual(
            reads.plain("key abcdefghijklmnopqrstuvwxyz532456.12, "
                        "2567890.12 ok"),
            "key [redacted] ok")
        self.assertEqual(
            reads.plain("secret=" + "a" * 26 + "654321.12,3321098.12"),
            "secret=[redacted]")
        self.assertEqual(
            reads.plain("secret=" + "a" * 26 + "654321,3321098"
                        + "b" * 25),
            "secret=[redacted]")
        self.assertEqual(
            reads.plain("server pkabcdef2001:db8:0:0:0:0:192.0.2.1 down"),
            "server [redacted] down")
        # Two pairs sharing an axis are one run: the second pair
        # starts inside the first, so collecting only whole matches
        # left its far axis standing as a lone number.
        self.assertEqual(
            reads.plain("meet at 654321,3321098,654322 ok"),
            "meet at [address] ok")
        self.assertEqual(
            reads.plain("see https://example.com/?q=654321 "
                        "3321098,654322 ok"),
            "see [url] ok")
        # A MAC address whose first octet is the fraction of a
        # coordinate axis goes whole with the pair: taking the pair
        # out first left five octets standing, and five octets are
        # not a MAC address the later pass could still take out.
        for text in ("meet at 654321, 3321098.12:34:56:78:9a:bc ok",
                     "meet at 654321, 3321098.12-34-56-78-9a-bc ok",
                     "meet at 654321; 3321098,12:34:56:78:9a:bc ok"):
            self.assertEqual(reads.plain(text), "meet at [address] ok", text)
        # The longest pair at a start wins, not the first alternative
        # that matches there: the short Nepalese reading of this run
        # left the Swiss decimal-comma pair's northing standing.
        self.assertEqual(
            reads.plain("meet at 654321,3321098; 012345,12 ok"),
            "meet at [address] ok")
        self.assertEqual(
            reads.plain("meet at 654321,12; 012345,12 ok"),
            "meet at [address] ok")
        # And the plain cases still stand on their own: a coordinate
        # and a MAC address each go, while prose that is neither --
        # a clock, five octets on their own -- stays.
        self.assertEqual(reads.plain("meet at 654321.12, 3321098.12 ok"),
                         "meet at [address] ok")
        self.assertEqual(reads.plain("my mac is 12:34:56:78:9a:bc ok"),
                         "my mac is [address] ok")
        self.assertEqual(reads.plain("meet at 12:34:56 today"),
                         "meet at 12:34:56 today")
        self.assertEqual(reads.plain("meet at 34:56:78:9a:bc today"),
                         "meet at 34:56:78:9a:bc today")
        # Lookalikes stay: a room and floor, a dotted run, a version
        # and a lone axis are not a coordinate pair.
        self.assertEqual(reads.plain("room 14 on floor 4"),
                         "room 14 on floor 4")
        self.assertEqual(
            reads.plain("see 1.654321.12, 3321098.12 ok"),
            "see 1.654321.12, 3321098.12 ok")
        self.assertEqual(
            reads.plain("version 1.2.3 and 654321.12 alone"),
            "version 1.2.3 and 654321.12 alone")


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
