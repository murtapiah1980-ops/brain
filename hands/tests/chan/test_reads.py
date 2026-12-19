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


    def test_intellectual_property_identifiers_are_taken_out_from_one_table(self):
        # A patent application, a trade mark
        # registration or a registered
        # design number is a short run of
        # letters, digits, hyphens and
        # spaces, so none of the family
        # reaches scrub's key-like screen
        # and the number an inventor, a
        # proprietor or a licensee asks for
        # first, and the handle one patent,
        # one trade mark or one design is
        # filed under, left whole. I take
        # every spelling out from one table;
        # the label is what tells a real one
        # from a lookalike -- a patent
        # count, a trademark count, a
        # copyright year, an inventor count
        # -- which stays standing. The
        # examples are built, not anyone's
        # real numbers.
        for text, expected in (
            ('world intellectual property organization reference PT12345678', 'world intellectual property organization reference [key]'),
            ('intellectual property office reference 12345678', 'intellectual property office reference [key]'),
            ('protected designation of origin reference PT12345678', 'protected designation of origin reference [key]'),
            ('protected geographical indication reference 12345678', 'protected geographical indication reference [key]'),
            ('supplementary protection certificate reference PT12345678', 'supplementary protection certificate reference [key]'),
            ('patent cooperation treaty reference 12345678', 'patent cooperation treaty reference [key]'),
            ('european patent office reference PT12345678', 'european patent office reference [key]'),
            ('registered designs register reference 12345678', 'registered designs register reference [key]'),
            ('unregistered design right reference PT12345678', 'unregistered design right reference [key]'),
            ('plant breeders rights reference 12345678', 'plant breeders rights reference [key]'),
            ('plant variety rights reference PT12345678', 'plant variety rights reference [key]'),
            ('trade mark registry reference 12345678', 'trade mark registry reference [key]'),
            ('trade mark register reference PT12345678', 'trade mark register reference [key]'),
            ('trademark registry reference 12345678', 'trademark registry reference [key]'),
            ('trademark register reference PT12345678', 'trademark register reference [key]'),
            ('madrid protocol reference 12345678', 'madrid protocol reference [key]'),
            ('madrid system reference PT12345678', 'madrid system reference [key]'),
            ('hague agreement reference 12345678', 'hague agreement reference [key]'),
            ('hague system reference PT12345678', 'hague system reference [key]'),
            ('unitary patent reference 12345678', 'unitary patent reference [key]'),
            ('patent register reference PT12345678', 'patent register reference [key]'),
            ('patent office reference 12345678', 'patent office reference [key]'),
            ('database right reference PT12345678', 'database right reference [key]'),
            ('supplementary protection certificate application reference 12345678', 'supplementary protection certificate application reference [key]'),
            ('international patent application reference PT12345678', 'international patent application reference [key]'),
            ('european patent application reference 12345678', 'european patent application reference [key]'),
            ('intellectual property registration reference PT12345678', 'intellectual property registration reference [key]'),
            ('intellectual property assignment reference 12345678', 'intellectual property assignment reference [key]'),
            ('intellectual property licence reference PT12345678', 'intellectual property licence reference [key]'),
            ('intellectual property license reference 12345678', 'intellectual property license reference [key]'),
            ('plant variety rights application reference PT12345678', 'plant variety rights application reference [key]'),
            ('registered design application reference 12345678', 'registered design application reference [key]'),
            ('registered design registration reference PT12345678', 'registered design registration reference [key]'),
            ('registered design assignment reference 12345678', 'registered design assignment reference [key]'),
            ('registered design licence reference PT12345678', 'registered design licence reference [key]'),
            ('registered design license reference 12345678', 'registered design license reference [key]'),
            ('trade mark registration reference PT12345678', 'trade mark registration reference [key]'),
            ('trade mark application reference 12345678', 'trade mark application reference [key]'),
            ('trade mark assignment reference PT12345678', 'trade mark assignment reference [key]'),
            ('trade mark opposition reference 12345678', 'trade mark opposition reference [key]'),
            ('trade mark journal entry reference PT12345678', 'trade mark journal entry reference [key]'),
            ('trade mark licence reference 12345678', 'trade mark licence reference [key]'),
            ('trade mark license reference PT12345678', 'trade mark license reference [key]'),
            ('trade mark renewal reference 12345678', 'trade mark renewal reference [key]'),
            ('trademark registration reference PT12345678', 'trademark registration reference [key]'),
            ('trademark application reference 12345678', 'trademark application reference [key]'),
            ('trademark assignment reference PT12345678', 'trademark assignment reference [key]'),
            ('trademark opposition reference 12345678', 'trademark opposition reference [key]'),
            ('trademark licence reference PT12345678', 'trademark licence reference [key]'),
            ('trademark license reference 12345678', 'trademark license reference [key]'),
            ('trademark renewal reference PT12345678', 'trademark renewal reference [key]'),
            ('copyright registration reference 12345678', 'copyright registration reference [key]'),
            ('copyright assignment reference PT12345678', 'copyright assignment reference [key]'),
            ('copyright licence reference 12345678', 'copyright licence reference [key]'),
            ('copyright license reference PT12345678', 'copyright license reference [key]'),
            ('design registration reference 12345678', 'design registration reference [key]'),
            ('patent specification reference PT12345678', 'patent specification reference [key]'),
            ('patent publication reference 12345678', 'patent publication reference [key]'),
            ('patent application reference PT12345678', 'patent application reference [key]'),
            ('patent assignment reference 12345678', 'patent assignment reference [key]'),
            ('patent opposition reference PT12345678', 'patent opposition reference [key]'),
            ('patent revocation reference 12345678', 'patent revocation reference [key]'),
            ('patent licence reference PT12345678', 'patent licence reference [key]'),
            ('patent license reference 12345678', 'patent license reference [key]'),
            ('patent renewal reference PT12345678', 'patent renewal reference [key]'),
            ('patent priority reference 12345678', 'patent priority reference [key]'),
            ('patent family reference PT12345678', 'patent family reference [key]'),
            ('patent grant reference 12345678', 'patent grant reference [key]'),
            ('pct application reference PT12345678', 'pct application reference [key]'),
            ('intellectual property reference 12345678', 'intellectual property reference [key]'),
            ('registered design reference PT12345678', 'registered design reference [key]'),
            ('design right reference 12345678', 'design right reference [key]'),
            ('trade secret reference PT12345678', 'trade secret reference [key]'),
            ('trade mark reference 12345678', 'trade mark reference [key]'),
            ('trademark reference PT12345678', 'trademark reference [key]'),
            ('copyright reference 12345678', 'copyright reference [key]'),
            ('inventor reference PT12345678', 'inventor reference [key]'),
            ('patent reference 12345678', 'patent reference [key]'),
            ('patent application reference: PT12345678', 'patent application reference: [key]'),
            ('patent application reference=PT12345678', 'patent application reference=[key]'),
            ('the patent application reference is PT12345678', 'the patent application reference is [key]'),
            ('"patentApplicationReference": "PT12345678"', '"patentApplicationReference": "[key]"'),
            ('patent_application_reference PT12345678', 'patent_application_reference [key]'),
            ('patent-application-reference PT12345678', 'patent-application-reference [key]'),
            ('Patent Application Reference PT12345678', 'Patent Application Reference [key]'),
            ('patent\tapplication\treference PT12345678', 'patent application reference [key]'),
            ('patent  application  reference   PT12345678', 'patent application reference [key]'),
            ('patent\xa0application\xa0reference PT12345678', 'patent application reference [key]'),
            ('patent application reference 1234 5678 9012', 'patent application reference [key]'),
            ('patent application reference ab12 cd34 ef56', 'patent application reference [key]'),
            ('patent application reference AB CD1234 EF56', 'patent application reference [key]'),
            ('patent application reference AB 1234 5678', 'patent application reference [key]'),
            ('patent application reference PT-1234-5678', 'patent application reference [key]'),
            ('patent application reference (PT12345678)', 'patent application reference [key]'),
            ('patent application reference [PT12345678]', 'patent application reference [key]'),
            ('patent application reference ****-****-5678', 'patent application reference [key]'),
            ('patent application reference **** **** 5678', 'patent application reference [key]'),
            ('patent application reference xxxx-xxxx-5678', 'patent application reference [key]'),
            ('patent application reference PT12345678?ref=abc123', 'patent application reference [key]'),
            ('patent application reference PT12345678&ref=abc123', 'patent application reference [key]'),
            ('patent application reference PT12345678?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'patent application reference [key]'),
            ('patent application reference https://example.com/case?id=12345678', 'patent application reference [url]'),
            ('patent application reference john.doe@example.com', 'patent application reference [address]'),
            ('patent application reference www.example.com/case?id=12345678', 'patent application reference [key]'),
            ('patent application reference www.example.com/case?ref=a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1', 'patent application reference [key]'),
            ("my patent application's reference is PT12345678", "my patent application's reference is [key]"),
            ("plant breeders' rights reference 12345678", "plant breeders' rights reference [key]"),
            ('plant breeders\u2019 rights reference 12345678', 'plant breeders\u2019 rights reference [key]'),
            ('patent application 1234  5678', 'patent application [key]'),
            ('patent application 1234\t5678', 'patent application [key]'),
            ('patent application 1234\xa05678', 'patent application [key]'),
            ('patent application 1234 5678 AB90', 'patent application [key]'),
            ('patent application 1234 5678 pending', 'patent application [key] pending'),
            ('patent application [****-****-5678]', 'patent application [key]'),
            ('patent application [\u2022\u2022\u2022\u2022-\u2022\u2022\u2022\u2022-5678]', 'patent application [key]'),
            ('patent application PT12345678?ref=' + 'x' * 497, 'patent application [key]'),
            ('patent application PT12345678?next=/a/b pending', 'patent application [key] pending'),
            ('patent application PT12345678&ref=' + 'x' * 20, 'patent application [key]'),
            ('patent application 2026/01/01&ref=a', 'patent application 2026/01/01&ref=a'),
            ('patent application 12345678+@example.com', 'patent application [address]'),
            ('patent application abc12+ssh://example.com/a', 'patent application [url]'),
            ('patent application sk-12345678', 'patent application [redacted]'),
            ('patent application 192.0.2.1', 'patent application [host]'),
            ('patent application ' + 'A' * 32, 'patent application [redacted]'),
            ('"europeanPatentApplicationReference": "PT12345678"', '"europeanPatentApplicationReference": "[key]"'),
            ('patent application PT12345678 ' + 'a' * 40, 'patent application [key] [redacted]'),
            ('patent count 12345678', 'patent count 12345678'),
            ('trademark count 12345678', 'trademark count 12345678'),
            ('copyright year 12345678', 'copyright year 12345678'),
            ('inventor count 12345678', 'inventor count 12345678'),
            ('my inventor is 12345678', 'my inventor is 12345678'),
            ('patent is pending', 'patent is pending'),
            ('patent application is pending', 'patent application is pending'),
            ('patent application 2026', 'patent application 2026'),
            ('patent application 2026-01-01', 'patent application 2026-01-01'),
            ('patent application 2026/01/01', 'patent application 2026/01/01'),
            ('patent application 01/01/2026', 'patent application 01/01/2026'),
            ('patent application (2026/01/01)', 'patent application (2026/01/01)'),
            ('application number 12345678', 'application number 12345678'),
            ('company registration reference 12345678', 'company registration reference 12345678'),
            ('court case reference 12345678', 'court case reference 12345678'),
            ('professional registration reference 12345678', 'professional registration reference 12345678'),
            ('domain name reference 12345678', 'domain name reference 12345678'),
            ('insurance policy reference 12345678', 'insurance policy reference 12345678'),
            ('tax reference 12345678', 'tax reference 12345678'),
            ('12345678', '12345678'),
            # A rejected first reading must not hide the label
            # from the row that recognizes it whole: the
            # certificate row reads "application" as its value
            # and rejects it, and the application row still
            # takes the number.
            ('supplementaryProtectionCertificate application reference PT12345678', 'supplementaryProtectionCertificate application reference [key]'),
            # A glued query tail goes whole even when it holds
            # non-ASCII letters, an email address an earlier
            # pass already marked, or a ";" parameter split;
            # the prose after a space stays.
            ('patent application PT12345678?ref=café tail', 'patent application [key] tail'),
            ('patent application PT12345678?ref=foo@example.com&next=secret123 tail', 'patent application [key] tail'),
            ('patent application PT12345678?ref=foo@example.com;next=secret123 tail', 'patent application [key] tail'),
            # An address or a key-like token after the label
            # keeps its own marker, and its glued tail goes
            # with it instead of leaving parameters standing.
            ('patent application foo@example.com&next=secret123 tail', 'patent application [address] tail'),
            ('patent application sk-12345678?ref=secret123 tail', 'patent application [redacted] tail'),
            # A recognized compact label standing alone is kept
            # whole, with a value and with a rejected one; the
            # same label glued into a larger key-like run is
            # not kept, and scrub takes the whole token.
            ('europeanPatentApplicationReference PT12345678', 'europeanPatentApplicationReference [key]'),
            ('europeanPatentApplicationReference pending', 'europeanPatentApplicationReference pending'),
            ('abc123-europeanPatentApplicationReference PT12345678', '[redacted] [key]'),
        ):
            self.assertEqual(reads.plain(text), expected, text)
        # The label is restored before the line limit is
        # applied: a label placeholder near the limit is never
        # cut in half and left standing as an internal
        # fragment, and a label that fits is restored whole.
        label = 'europeanPatentApplicationReference PT12345678'
        self.assertEqual(reads.plain('a ' * 100 + label),
                         'a ' * 100 + 'europeanPatentApplicationReference [key]')
        long = reads.plain('a ' * 4999 + label)
        self.assertNotIn('\ue000', long)
        self.assertNotIn('\ue001', long)
        self.assertTrue(long.endswith('...'), long[-40:])
        self.assertLessEqual(len(long), 10_003)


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
