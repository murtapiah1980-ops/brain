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


    def test_military_and_veteran_service_identifiers_are_taken_out_from_one_table(self):
        # A soldier's service number, a veteran's
        # ID card or a DoD ID is a short run of
        # letters, digits, hyphens and spaces,
        # so none of the family reaches scrub's
        # key-like screen and who served where
        # left whole -- the number names one
        # person in uniform. I take every
        # spelling out from one table; the label
        # is what tells a real one from a
        # lookalike -- a salary, a budget, a
        # benefit amount -- which stays
        # standing. The examples are built, not
        # anyone's real numbers.
        for text, expected in (
            ('army service number 12345678 ok', 'army service number [key] ok'),
            ('navy service number NV12345678 ok', 'navy service number [key] ok'),
            ('naval service number NV-2026-12345 ok', 'naval service number [key] ok'),
            ('air force service number AF123456789 ok', 'air force service number [key] ok'),
            ('marine corps service number MC12345678 ok', 'marine corps service number [key] ok'),
            ('coast guard personnel id CG12345678 ok', 'coast guard personnel id [key] ok'),
            ('space force service number SF12345678 ok', 'space force service number [key] ok'),
            ('national guard id number NG123456789 ok', 'national guard id number [key] ok'),
            ('royal navy service number RN12345678 ok', 'royal navy service number [key] ok'),
            ('royal air force service number RAF1234567 ok', 'royal air force service number [key] ok'),
            ('british army regimental number BA12345678 ok', 'british army regimental number [key] ok'),
            ('armed forces service number 1234 5678 ok', 'armed forces service number [key] ok'),
            ('defence force service number DF12345678 ok', 'defence force service number [key] ok'),
            ('military id number MI123456789 ok', 'military id number [key] ok'),
            ('military service number MS-2026-1234 ok', 'military service number [key] ok'),
            ('military dependent id card number MD12345678 ok', 'military dependent id card number [key] ok'),
            ('military spouse id card MS123456789 ok', 'military spouse id card [key] ok'),
            ('soldier service number 12345678 ok', 'soldier service number [key] ok'),
            ('sailor service number SL12345678 ok', 'sailor service number [key] ok'),
            ('airman service number AM123456789 ok', 'airman service number [key] ok'),
            ('airwoman service number AW12345678 ok', 'airwoman service number [key] ok'),
            ('marine service number MR12345678 ok', 'marine service number [key] ok'),
            ('serviceman service number SM123456789 ok', 'serviceman service number [key] ok'),
            ('servicewoman id number SW12345678 ok', 'servicewoman id number [key] ok'),
            ('service member id 1234567890 ok', 'service member id [key] ok'),
            ('servicemember id number SM12345678 ok', 'servicemember id number [key] ok'),
            ('veteran id card number VT123456789 ok', 'veteran id card number [key] ok'),
            ('veteran card number VT-2026-12345 ok', 'veteran card number [key] ok'),
            ('veteran health identification card number VH12345678 ok', 'veteran health identification card number [key] ok'),
            ('veteran file number VF12345678 ok', 'veteran file number [key] ok'),
            ('cadet service number CD12345678 ok', 'cadet service number [key] ok'),
            ('recruit service number RC123456789 ok', 'recruit service number [key] ok'),
            ('DoD ID 1234567890 ok', 'DoD ID [key] ok'),
            ('EDIPI number 1234567890 ok', 'EDIPI number [key] ok'),
            ('DEERS beneficiary number DB12345678 ok', 'DEERS beneficiary number [key] ok'),
            ('CAC number CA123456789 ok', 'CAC number [key] ok'),
            ('common access card number CA-2026-12345 ok', 'common access card number [key] ok'),
            ('VHIC number VH12345678 ok', 'VHIC number [key] ok'),
            ('uniformed services id card number US12345678 ok', 'uniformed services id card number [key] ok'),
            ('service number 12345678 ok', 'service number [key] ok'),
            ('regimental number RG12345678 ok', 'regimental number [key] ok'),
            ('enlistment number EN123456789 ok', 'enlistment number [key] ok'),
            ('conscription number CN12345678 ok', 'conscription number [key] ok'),
            ('national service number NS12345678 ok', 'national service number [key] ok'),
            ('selective service registration number SS12345678 ok', 'selective service registration number [key] ok'),
            ('draft registration number DR123456789 ok', 'draft registration number [key] ok'),
            ('discharge certificate number DC12345678 ok', 'discharge certificate number [key] ok'),
            ('VA file number VA12345678 ok', 'VA file number [key] ok'),
            ('army service number is 12345678 ok', 'army service number is [key] ok'),
            ('ARMY SERVICE NUMBER 1234 5678 ok', 'ARMY SERVICE NUMBER [key] ok'),
            ('"army_service_number": "12345678" ok', '"army_service_number": "[key]" ok'),
            ('"militaryIdNumber": "MI12345678" ok', '"militaryIdNumber": "[key]" ok'),
            ('"serviceNumber": "12345678" ok', '"serviceNumber": "[key]" ok'),
            ('army service number 12345678 and veteran card number VT12345678 ok', 'army service number [key] and veteran card number [key] ok'),
            ('army salary 12345678 ok', 'army salary 12345678 ok'),
            ('navy budget 12345678 ok', 'navy budget 12345678 ok'),
            ('veteran benefit 12345678 ok', 'veteran benefit 12345678 ok'),
            ('military pension payment 12345678 ok', 'military pension payment 12345678 ok'),
            ('veteran discount 12345678 ok', 'veteran discount 12345678 ok'),
            ('service charge 12345678 ok', 'service charge 12345678 ok'),
            ('army base 12345678 ok', 'army base 12345678 ok'),
            ('navy ship number 12345678 ok', 'navy ship number 12345678 ok'),
            ('military id is pending ok', 'military id is pending ok'),
            ('service number is pending ok', 'service number is pending ok'),
            ('army 12345678 ok', 'army 12345678 ok'),
            ('veteran 12345678 ok', 'veteran 12345678 ok'),
            ('personnel number 12345678 ok', 'personnel number 12345678 ok'),
            ('army service number 2026-12-17 ok', 'army service number 2026-12-17 ok'),
            ('the soldier came home today ok', 'the soldier came home today ok'),
            ('the number 12345678 is mine ok', 'the number 12345678 is mine ok'),
            ('meet at 12:34:56 on 2026-12-17', 'meet at 12:34:56 on 2026-12-17'),
            # A spaced value goes whole, however its
            # groups are sized: not a prefix taken
            # and a tail left standing.
            ('army service number AB1234 56789012 ok', 'army service number [key] ok'),
            ('army service number AB 12345678 ok', 'army service number [key] ok'),
            ('army service number ab1234 56789012 ok', 'army service number [key] ok'),
            ('army service number 12345678 THIS IS FINE ok', 'army service number [key] THIS IS FINE ok'),
            # A word that merely starts with a label
            # is not one, and a label glued to its
            # value has no boundary between them.
            ('caching123456 ok', 'caching123456 ok'),
            ('service numberplate123456 ok', 'service numberplate123456 ok'),
            # A URL after a label leaves whole, as
            # scrub takes it, query and all.
            ('army service number https://example.com/12345678?q=abcdef ok', 'army service number [url] ok'),
            # An email after a label is an address
            # whole, local part and all, not a value
            # with a tail left standing.
            ('army service number abc123+tag@example.com ok', 'army service number [address] ok'),
            ('army service number abc123%tag@example.com ok', 'army service number [address] ok'),
            # A label trailing into a long blank is
            # just a label, and reads back at once.
            ('army service number' + ' ' * 400, 'army service number'),
        ):
            self.assertEqual(reads.plain(text), expected, text)

    def test_a_long_digit_run_after_a_label_reads_back_at_once(self):
        # A run of thousands of digits after a
        # label is no identifier, and my value
        # pattern must not try every split of it
        # before it fails: that read grew with
        # the square of the run. Each group is
        # read one way only and bounded, so both
        # lengths read back at once.
        import time

        for digits in (2000, 4000):
            started = time.perf_counter()
            reads.plain('army service number ' + '1' * digits + '@')
            self.assertLess(time.perf_counter() - started, 1.0, digits)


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
        # The third premise hides its slur inside a
        # grouped identifier my table masks. I
        # screen the unmasked reading, so masking
        # cannot change whether a premise drops.
        # The fourth premise hides its slur past
        # the unmasked clip: masking the grouped
        # identifier shortens the text, so the
        # masked window I show reaches it. I
        # screen the masked reading too, so
        # nothing I show goes unchecked.
        self.catalog("x", op(1, com="the government is hiding a nazi moon base under the ice"),
                     op(2, com="the government is hiding a second moon behind the first one"),
                     op(3, com="army service number NAZI 12345678 and the moon is a hard drive"),
                     op(4, com="army service number AB1234 56789012 ok "
                               + "a " * 121 + "nazi end"))
        got = reads.catalog("x", 10)
        self.assertEqual([t["no"] for t in got["threads"]], [2])
        self.assertEqual(got["dropped"]["screened"], 3)
        self.assertNotIn("nazi", json.dumps(got).lower())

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

    def test_masking_an_identifier_never_admits_a_screened_post(self):
        # A grouped identifier can carry a word the
        # guard holds. The guard reads the unmasked
        # text, as it did before my table, so the
        # post drops exactly as it would have; a
        # clean identifier still leaves masked.
        self.thread("x", 7,
                    op(7, com="my fridge hums in morse code"),
                    {"no": 8, "resto": 7, "time": int(T0),
                     "com": "army service number NAZI 12345678 and more words here"},
                    {"no": 9, "resto": 7, "time": int(T0),
                     "com": "army service number AB1234 56789012 and more words here"},
                    # Past the unmasked clip, inside the
                    # masked one: masking shortens the
                    # post, so the window that leaves
                    # reaches a word the unmasked
                    # window never held. The guard
                    # reads the masked text too.
                    {"no": 10, "resto": 7, "time": int(T0),
                     "com": "army service number AB1234 56789012 ok "
                            + "a " * 581 + "nazi end"})
        got = reads.thread("x", 7, 20)
        self.assertEqual([p["no"] for p in got["posts"]], [7, 9])
        self.assertEqual(got["posts"][1]["text"],
                         "army service number [key] and more words here")
        self.assertEqual(got["dropped"]["screened"], 2)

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
