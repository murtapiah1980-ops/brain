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


    def test_firearm_identifiers_are_taken_out_from_one_table(self):
        # A firearm serial number, a gun
        # licence or permit number, an FFL
        # number or a concealed carry permit
        # number is a short run of letters,
        # digits, hyphens and spaces, so none
        # of the family reaches scrub's
        # key-like screen and which firearm,
        # licence or permit a post names left
        # whole -- the number names one
        # firearm or one licence exactly. I
        # take every spelling out from one
        # table; the label is what tells a
        # real one from a lookalike -- a gun
        # price, a rifle model, a hunting
        # licence -- which stays standing.
        # The examples are built, not
        # anyone's real numbers.
        for text, expected in (
            ('my firearm serial number is ABC123456', 'my firearm serial number is [key]'),
            ('gun serial number 12345678', 'gun serial number [key]'),
            ('rifle serial no. 123-456-789', 'rifle serial no. [key]'),
            ('pistol serial number 123 456 789', 'pistol serial number [key]'),
            ('handgun serial id HG123456', 'handgun serial id [key]'),
            ('shotgun serial number SG 1234 AB', 'shotgun serial number [key]'),
            ('revolver serial number RV123456', 'revolver serial number [key]'),
            ('carbine serial number CB123456', 'carbine serial number [key]'),
            ('firearm registration number FR1234567', 'firearm registration number [key]'),
            ('gun registration number 1234567', 'gun registration number [key]'),
            ('weapon registration number WP123456', 'weapon registration number [key]'),
            ('arms licence number AL123456', 'arms licence number [key]'),
            ('suppressor serial number SUP123456', 'suppressor serial number [key]'),
            ('silencer serial number SIL123456', 'silencer serial number [key]'),
            ('firearm identification number FI123456', 'firearm identification number [key]'),
            ('gun id GN123456', 'gun id [key]'),
            ('firearm licence number FL123456', 'firearm licence number [key]'),
            ('firearms license number FL123456', 'firearms license number [key]'),
            ('gun licence number GL123456', 'gun licence number [key]'),
            ('gun permit number GP123456', 'gun permit number [key]'),
            ('pistol permit number PP123456', 'pistol permit number [key]'),
            ('handgun permit number HP123456', 'handgun permit number [key]'),
            ('firearm certificate number FC123456', 'firearm certificate number [key]'),
            ('shotgun certificate number SC123456', 'shotgun certificate number [key]'),
            ('firearm owner identification card number FO123456', 'firearm owner identification card number [key]'),
            ('gun dealer licence number GD123456', 'gun dealer licence number [key]'),
            ('firearm import permit number IP123456', 'firearm import permit number [key]'),
            ('firearm transfer number FT123456', 'firearm transfer number [key]'),
            ('FFL number 123456789', 'FFL number [key]'),
            ('FFL 123456789', 'FFL [key]'),
            ('federal firearms license number 123456789', 'federal firearms license number [key]'),
            ('federal firearm licence number 123456789', 'federal firearm licence number [key]'),
            ('ATF licence number ATF123456', 'ATF licence number [key]'),
            ('concealed carry permit number CC123456', 'concealed carry permit number [key]'),
            ('concealed handgun licence number CH123456', 'concealed handgun licence number [key]'),
            ('concealed permit number CP123456', 'concealed permit number [key]'),
            ('CCW permit number CCW123456', 'CCW permit number [key]'),
            ('CHL number CHL123456', 'CHL number [key]'),
            ('carry permit number CP123456', 'carry permit number [key]'),
            ('FOID card number FOID123456', 'FOID card number [key]'),
            ('FOID number 123456789', 'FOID number [key]'),
            ('NFA tax stamp number NFA123456', 'NFA tax stamp number [key]'),
            ('tax stamp number TS123456', 'tax stamp number [key]'),
            ('NICS transaction number NTN123456', 'NICS transaction number [key]'),
            ('background check transaction number BC123456', 'background check transaction number [key]'),
            ('firearm background check number BC123456', 'firearm background check number [key]'),
            ('firearm_serial_number=ABC123456', 'firearm_serial_number=[key]'),
            ('gunLicenceNumber: GL123456', 'gunLicenceNumber: [key]'),
            ('"firearm serial number": "ABC123456"', '"firearm serial number": "[key]"'),
            ('concealed-carry-permit-number CC123456', 'concealed-carry-permit-number [key]'),
            ('Firearm Serial Number ABC123456', 'Firearm Serial Number [key]'),
            ('firearm serial number ****3456', 'firearm serial number [key]'),
            ('gun licence number xx-12345', 'gun licence number [key]'),
            ('gun permit number GP123456.', 'gun permit number [key].'),
            ('firearm serial number ABC123456, gun licence number GL123456', 'firearm serial number [key], gun licence number [key]'),
            ('rifle serial number abc12345d', 'rifle serial number [key]'),
            ('gun price 12345678', 'gun price 12345678'),
            ('gun count 12345678', 'gun count 12345678'),
            ('rifle model 12345678', 'rifle model 12345678'),
            ('rifle caliber 12345678', 'rifle caliber 12345678'),
            ('pistol grip 12345678', 'pistol grip 12345678'),
            ('gun show 12345678', 'gun show 12345678'),
            ('firearm licence fee 12345678', 'firearm licence fee 12345678'),
            ('gun permit fee is 12345678', 'gun permit fee is 12345678'),
            ('serial number 12345678', 'serial number 12345678'),
            ('licence number 12345678', 'licence number 12345678'),
            ('permit number 12345678', 'permit number 12345678'),
            ('hunting licence number HL123456', 'hunting licence number HL123456'),
            ('fishing licence number FL123456', 'fishing licence number FL123456'),
            ('gun licence is pending', 'gun licence is pending'),
            ('firearm serial pending', 'firearm serial pending'),
            ('concealed carry permit is pending', 'concealed carry permit is pending'),
            ('gun licence 2020', 'gun licence 2020'),
            ('firearm registration 2020', 'firearm registration 2020'),
            ('gun licence number 2020-01-01', 'gun licence number 2020-01-01'),
            ('the gun licence came today', 'the gun licence came today'),
            ('12345678', '12345678'),
            # I take a spaced serial in lower
            # case too, and my whole spaced or
            # masked value goes, tail and all;
            # my dates, my longer words and a
            # URL after my label stay whole.
            ('shotgun serial number sg 1234 ab', 'shotgun serial number [key]'),
            ('pistol serial number abc 123 def', 'pistol serial number [key]'),
            ('gun licence number gl 123456', 'gun licence number [key]'),
            ('concealed carry permit number cc 123456', 'concealed carry permit number [key]'),
            ('gun licence is pending review', 'gun licence is pending review'),
            ('gun serial number 2020/01/01', 'gun serial number 2020/01/01'),
            ('gun serial number 2020.01.01', 'gun serial number 2020.01.01'),
            ('gun serial number ****1234-AB', 'gun serial number [key]'),
            ('gun serial number ****1234-ab', 'gun serial number [key]'),
            ('gun serial number 1234567 1234', 'gun serial number [key]'),
            ('gun serial number ABC1234 5678', 'gun serial number [key]'),
            ('shotgun serial number sg 1234567 ab', 'shotgun serial number [key]'),
            ('gun licence number gl 12345678', 'gun licence number [key]'),
            ('gun serializable12345', 'gun serializable12345'),
            ('gun identity12345', 'gun identity12345'),
            ('gunLicenceNumberGL123456', 'gunLicenceNumber[key]'),
            ('gun permit number https://a.co/12345?token=abc123', 'gun permit number [url]'),
            ('gun licence' + ' ' * 500 + '!', 'gun licence !'),
            # A possessive label and the number
            # "of my gun" name the same firearm,
            # and I take those too; a possessive
            # price and another thing's serial
            # stay standing.
            ("my gun's serial number is ABC123456", "my gun's serial number is [key]"),
            ("firearm's licence number FL123456", "firearm's licence number [key]"),
            ('my gun\u2019s serial number is ABC123456', 'my gun\u2019s serial number is [key]'),
            ("concealed carry permit's number CC123456", "concealed carry permit's number [key]"),
            ('serial number of my gun is ABC123456', 'serial number of my gun is [key]'),
            ('licence number of my firearm is FL123456', 'licence number of my firearm is [key]'),
            ("my gun's price is 12345678", "my gun's price is 12345678"),
            ('serial number of my car is ABC123456', 'serial number of my car is ABC123456'),
            # No spaced group of mine is a fee, a
            # price, a cost or a count, however
            # short the number after it, and a
            # spaced value stops before "and" and
            # my next label, so both identifiers
            # in one line go.
            ('firearm licence fee 12345', 'firearm licence fee 12345'),
            ('gun permit price 12345', 'gun permit price 12345'),
            ('gun licence cost 12345', 'gun licence cost 12345'),
            ('gun licence count 12345', 'gun licence count 12345'),
            ('gun serial number AB123 and gun licence number GL123456', 'gun serial number [key] and gun licence number [key]'),
            ('gun serial number ab123 gun licence number gl123456', 'gun serial number [key] gun licence number [key]'),
            # An email and a long key-like string
            # go whole before my table runs, even
            # with my label glued inside one, so
            # I cannot split one and leave its
            # head standing.
            ('mail jane.gunLicenceNumberGL123456+tag@example.com please', 'mail [address] please'),
            ('aaaaaaaaaa-gunLicenceNumberGL123456', '[redacted]'),
            # A short word my screens would drop
            # a post for stays standing beside my
            # [key], so the screen still sees it.
            ('gun serial number abc123 nazi', 'gun serial number [key] nazi'),
            ('gun licence number nazi 123456', 'gun licence number nazi [key]'),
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
