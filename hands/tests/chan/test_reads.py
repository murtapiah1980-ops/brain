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


    def test_research_and_funding_identifiers_are_taken_out_from_one_table(self):
        # A research grant number, a
        # clinical trial or ethics
        # approval reference, a
        # participant or manuscript id
        # is a short run of letters,
        # digits, hyphens and spaces,
        # so none of the family
        # reaches scrub's key-like
        # screen and the number a
        # funder's portal, a trial
        # registry, an ethics
        # committee or a journal's
        # submission desk asks for,
        # and the handle one person's
        # funding, study place or
        # unpublished manuscript is
        # filed under, left whole. I
        # take every spelling out
        # from one table; the label is
        # what tells a real one from a
        # lookalike -- a grant amount,
        # a trial result, a manuscript
        # word count -- which stays
        # standing. The examples are
        # built, not anyone's real
        # numbers.
        for text, expected in (
            ('my research grant number is 12345678', 'my research grant number is [key]'),
            ('research grant id RG12345678', 'research grant id [key]'),
            ('grant award number GA12345678', 'grant award number [key]'),
            ('grant application id 12345678', 'grant application id [key]'),
            ('grant agreement number GR12345678', 'grant agreement number [key]'),
            ('funding award number FA12345678', 'funding award number [key]'),
            ('funding agreement reference FU12345678', 'funding agreement reference [key]'),
            ('fellowship award id FE12345678', 'fellowship award id [key]'),
            ('research fellowship number RF12345678', 'research fellowship number [key]'),
            ('studentship award number ST12345678', 'studentship award number [key]'),
            ('scholarship award id SC12345678', 'scholarship award id [key]'),
            ('bursary award number BU12345678', 'bursary award number [key]'),
            ('travel grant number TR12345678', 'travel grant number [key]'),
            ('equipment grant id EQ12345678', 'equipment grant id [key]'),
            ('doctoral grant number DO12345678', 'doctoral grant number [key]'),
            ('postdoctoral fellowship id PO12345678', 'postdoctoral fellowship id [key]'),
            ('nih grant number 12345678', 'nih grant number [key]'),
            ('nih award id NI12345678', 'nih award id [key]'),
            ('nsf grant number 1234567', 'nsf grant number [key]'),
            ('ukri grant reference UK12345678', 'ukri grant reference [key]'),
            ('erc grant number ER12345678', 'erc grant number [key]'),
            ('wellcome trust grant id WE12345678', 'wellcome trust grant id [key]'),
            ('horizon europe grant number HE12345678', 'horizon europe grant number [key]'),
            ('medical research council grant id MR12345678', 'medical research council grant id [key]'),
            ('epsrc grant number EP12345678', 'epsrc grant number [key]'),
            ('innovate uk grant id IN12345678', 'innovate uk grant id [key]'),
            ('clinical trial number NCT12345678', 'clinical trial number [key]'),
            ('clinical trial id CT12345678', 'clinical trial id [key]'),
            ('clinical trial registration number NCT12345678', 'clinical trial registration number [key]'),
            ('trial registration number TR12345678', 'trial registration number [key]'),
            ('study protocol number SP12345678', 'study protocol number [key]'),
            ('research protocol id RP12345678', 'research protocol id [key]'),
            ('trial protocol number TP12345678', 'trial protocol number [key]'),
            ('ethics approval number EA12345678', 'ethics approval number [key]'),
            ('ethics approval reference 12345678', 'ethics approval reference [key]'),
            ('research ethics approval id RE12345678', 'research ethics approval id [key]'),
            ('ethics committee approval number EC12345678', 'ethics committee approval number [key]'),
            ('institutional review board number IR12345678', 'institutional review board number [key]'),
            ('irb approval number IR12345678', 'irb approval number [key]'),
            ('irb protocol id 12345678', 'irb protocol id [key]'),
            ('research project number RP12345678', 'research project number [key]'),
            ('research project id 12345678', 'research project id [key]'),
            ('research project reference PR12345678', 'research project reference [key]'),
            ('research study number RS12345678', 'research study number [key]'),
            ('study registration number SR12345678', 'study registration number [key]'),
            ('research participant id PA12345678', 'research participant id [key]'),
            ('study participant number 12345678', 'study participant number [key]'),
            ('trial participant id TP12345678', 'trial participant id [key]'),
            ('principal investigator id PI12345678', 'principal investigator id [key]'),
            ('co-investigator id CO12345678', 'co-investigator id [key]'),
            ('co investigator number 12345678', 'co investigator number [key]'),
            ('manuscript submission id MS12345678', 'manuscript submission id [key]'),
            ('journal submission number JS12345678', 'journal submission number [key]'),
            ('conference submission id CS12345678', 'conference submission id [key]'),
            ('abstract submission number AS12345678', 'abstract submission number [key]'),
            ('grant number 12345678', 'grant number [key]'),
            ('grant id GR12345678', 'grant id [key]'),
            ('grant reference GR12345678', 'grant reference [key]'),
            ('fellowship number FE12345678', 'fellowship number [key]'),
            ('fellowship id 12345678', 'fellowship id [key]'),
            ('studentship number ST12345678', 'studentship number [key]'),
            ('scholarship id SC12345678', 'scholarship id [key]'),
            ('bursary number BU12345678', 'bursary number [key]'),
            ('manuscript id MA12345678', 'manuscript id [key]'),
            ('manuscript number 12345678', 'manuscript number [key]'),
            ('manuscript reference MR12345678', 'manuscript reference [key]'),
            ('researcher id RE12345678', 'researcher id [key]'),
            ('researcher number 12345678', 'researcher number [key]'),
            ('investigator id IN12345678', 'investigator id [key]'),
            ('participant id PA12345678', 'participant id [key]'),
            ('participant number 12345678', 'participant number [key]'),
            ('protocol number PR12345678', 'protocol number [key]'),
            ('protocol id 12345678', 'protocol id [key]'),
            ('funder reference FU12345678', 'funder reference [key]'),
            ('funding number 12345678', 'funding number [key]'),
            ('funding reference FR12345678', 'funding reference [key]'),
            ('grant_number=12345678', 'grant_number=[key]'),
            ('grantNumber: 12345678', 'grantNumber: [key]'),
            ('researchGrantId: RG12345678', 'researchGrantId: [key]'),
            ('"grant number": "12345678"', '"grant number": "[key]"'),
            ('grant-number GR12345678', 'grant-number [key]'),
            ('Grant Number 12345678', 'Grant Number [key]'),
            ('grant number 1234567d', 'grant number [key]'),
            ('grant number ****-****-5678', 'grant number [key]'),
            ('grant number **** **** 5678', 'grant number [key]'),
            ('research grant id xx-xx-1234567', 'research grant id [key]'),
            ('clinical trial number ****67890', 'clinical trial number [key]'),
            ('grant number 12345678.', 'grant number [key].'),
            ('grant number 12345678, clinical trial id CT12345678, participant id PA12345678', 'grant number [key], clinical trial id [key], participant id [key]'),
            ('grant number 1234 5678 9012', 'grant number [key]'),
            ('research grant number ab12 cd34 ef56', 'research grant number [key]'),
            ('research grant number AB12-CD34-EF56', 'research grant number [key]'),
            ('grant number 12345678?ref=abc123', 'grant number [key]'),
            ('grant number 12345678&ref=abc123', 'grant number [key]'),
            ('grant number https://example.com/grant?id=12345678', 'grant number [url]'),
            ('grant number john.doe@example.com', 'grant number [address]'),
            ('grant number www.example.com/grant?id=12345678', 'grant number [key]'),
            ("my grant's number is 12345678", "my grant's number is [key]"),
            ("my researcher's id is RE12345678", "my researcher's id is [key]"),
            ('my clinical trial’s number is NCT12345678', 'my clinical trial’s number is [key]'),
            ('irb number IR12345678', 'irb number [key]'),
            ('irb reference IR12345678', 'irb reference [key]'),
            ('ethics committee reference EA12345678', 'ethics committee reference [key]'),
            ('ethics committee number EA12345678', 'ethics committee number [key]'),
            ('award number 12345678', 'award number [key]'),
            ('trial registry number NCT12345678', 'trial registry number [key]'),
            ('clinical trial registry id NCT12345678', 'clinical trial registry id [key]'),
            ('grant #12345678', 'grant #[key]'),
            ('grant number (12345678)', 'grant number ([key])'),
            ('grant number 1234567 8901234', 'grant number [key]'),
            ('research grant number abc1234 def5678', 'research grant number [key]'),
            ('participant id AB12 CD34-EF56', 'participant id [key]'),
            ('grant number abc123+def456', 'grant number [key]'),
            ('participant id PA12345678?ref=abc/def', 'participant id [key]'),
            ('participant id AB123456789012345 CD123456789012345', 'participant id [key]'),
            ('participant id PA12345678?ref=user@example.com', 'participant id [key]'),
            ('participant id PA12345678?next=https://example.com/path', 'participant id [key]'),
            ('participant id AB12 3 CD34', 'participant id [key]'),
            ('participant id PA12345678?next=https://example.com/a?x=1', 'participant id [key]'),
            ('participant id PA12345678?next=https://example.com/a,b', 'participant id [key]'),
            ('participant id PA12345678?next=https://example.com/a#frag1', 'participant id [key]'),
            ('clinical trial id NCT12345678 10000 enrolled', 'clinical trial id [key] 10000 enrolled'),
            ('participant id AB12345 67890', 'participant id [key]'),
            ('participant id AB12345 67890 enrolled', 'participant id [key] 67890 enrolled'),
            ('clinical trial id NCT12345678 10000 200 enrolled', 'clinical trial id [key] 200 enrolled'),
            ('clinical trial id NCT12345678 10000?ref=abc123 enrolled', 'clinical trial id [key] 10000 enrolled'),
            ('participant id abc123.://example.com/secret123', 'participant id [url]'),
            ('participant id 12345&nbsp;67890', 'participant id [key]'),
            ('research grant RG12345678', 'research grant [key]'),
            ('grant amount 12345678', 'grant amount 12345678'),
            ('grant amount is 12345678', 'grant amount is 12345678'),
            ('research grant amount 12345678', 'research grant amount 12345678'),
            ('funding amount 12345678', 'funding amount 12345678'),
            ('grant total 12345678', 'grant total 12345678'),
            ('grant deadline 12345678', 'grant deadline 12345678'),
            ('fellowship salary 12345678', 'fellowship salary 12345678'),
            ('fellowship stipend 12345678', 'fellowship stipend 12345678'),
            ('scholarship amount 12345678', 'scholarship amount 12345678'),
            ('grant award ceremony 12345678', 'grant award ceremony 12345678'),
            ('clinical trial phase 12345678', 'clinical trial phase 12345678'),
            ('clinical trial results 12345678', 'clinical trial results 12345678'),
            ('trial outcome 12345678', 'trial outcome 12345678'),
            ('participant count 12345678', 'participant count 12345678'),
            ('researcher count 12345678', 'researcher count 12345678'),
            ('manuscript word count 12345678', 'manuscript word count 12345678'),
            ('manuscript pages 12345678', 'manuscript pages 12345678'),
            ('research project budget 12345678', 'research project budget 12345678'),
            ('research study results 12345678', 'research study results 12345678'),
            ('ethics approval date 12345678', 'ethics approval date 12345678'),
            ('protocol version 12345678', 'protocol version 12345678'),
            ('my grant is 12345678', 'my grant is 12345678'),
            ('my manuscript is 12345678', 'my manuscript is 12345678'),
            ('grant is pending', 'grant is pending'),
            ('clinical trial is pending', 'clinical trial is pending'),
            ('research grant is 100000 dollars', 'research grant is 100000 dollars'),
            ('research grant is 100000', 'research grant is 100000'),
            ('research grant number is 100000', 'research grant number is [key]'),
            ('grant number 2026&ref=abc123', 'grant number 2026&ref=abc123'),
            ('grant number 12345678+@example.com', 'grant number [address]'),
            ('grant number 2026', 'grant number 2026'),
            ('grant number 2026-01-01', 'grant number 2026-01-01'),
            ('grant number 01/01/2026', 'grant number 01/01/2026'),
            ('account number AC12345678', 'account number AC12345678'),
            ('client number CL12345678', 'client number CL12345678'),
            ('customer number CU12345678', 'customer number CU12345678'),
            ('grantwriter id 12345678', 'grantwriter id 12345678'),
            ('grantmaking number 12345678', 'grantmaking number 12345678'),
            ('the grant letter came today', 'the grant letter came today'),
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
