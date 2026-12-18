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


    def test_social_care_and_safeguarding_identifiers_are_taken_out_from_one_table(self):
        # A safeguarding referral, a care
        # plan, a child protection case or a
        # direct payment account number is a
        # short run of letters, digits,
        # hyphens and spaces, so none of the
        # family reaches scrub's key-like
        # screen and the number a social
        # worker, a safeguarding team or a
        # care provider asks for first, and
        # the handle one person's care,
        # support and safety are filed
        # under, left whole. I take every
        # spelling out from one table; the
        # label is what tells a real one
        # from a lookalike -- a care amount,
        # a safeguarding training count, a
        # social care budget -- which stays
        # standing. The examples are built,
        # not anyone's real numbers.
        for text, expected in (
            ('mash reference MA12345678', 'mash reference [key]'),
            ('mash referral reference 12345678', 'mash referral reference [key]'),
            ('multi agency safeguarding hub reference MH12345678', 'multi agency safeguarding hub reference [key]'),
            ('multi-agency safeguarding hub reference 12345678', 'multi-agency safeguarding hub reference [key]'),
            ('dols authorisation number DO12345678', 'dols authorisation number [key]'),
            ('dols reference 12345678', 'dols reference [key]'),
            ('deprivation of liberty safeguards reference DL12345678', 'deprivation of liberty safeguards reference [key]'),
            ('deprivation of liberty authorisation number 12345678', 'deprivation of liberty authorisation number [key]'),
            ('liberty protection safeguards reference LP12345678', 'liberty protection safeguards reference [key]'),
            ('section 42 enquiry reference SE12345678', 'section 42 enquiry reference [key]'),
            ('section 47 enquiry reference 12345678', 'section 47 enquiry reference [key]'),
            ('section 17 assessment reference SA12345678', 'section 17 assessment reference [key]'),
            ('s47 enquiry reference 12345678', 's47 enquiry reference [key]'),
            ('direct payment account number DP12345678', 'direct payment account number [key]'),
            ('direct payments reference 12345678', 'direct payments reference [key]'),
            ('personal budget reference PB12345678', 'personal budget reference [key]'),
            ('personal health budget reference 12345678', 'personal health budget reference [key]'),
            ('individual service fund reference IS12345678', 'individual service fund reference [key]'),
            ('care act assessment reference CA12345678', 'care act assessment reference [key]'),
            ('children act assessment reference 12345678', 'children act assessment reference [key]'),
            ('court of protection case number CP12345678', 'court of protection case number [key]'),
            ('court of protection reference 12345678', 'court of protection reference [key]'),
            ('adult social care assessment reference AS12345678', 'adult social care assessment reference [key]'),
            ("children's social care case reference CS12345678", "children's social care case reference [key]"),
            ("children's services case reference 12345678", "children's services case reference [key]"),
            ('social care assessment reference SC12345678', 'social care assessment reference [key]'),
            ('social care case number 12345678', 'social care case number [key]'),
            ('social care record reference SR12345678', 'social care record reference [key]'),
            ('social care plan reference 12345678', 'social care plan reference [key]'),
            ('social care package reference SP12345678', 'social care package reference [key]'),
            ('social care referral reference 12345678', 'social care referral reference [key]'),
            ('social care service user reference SU12345678', 'social care service user reference [key]'),
            ('social services case reference SS12345678', 'social services case reference [key]'),
            ('social worker case reference SW12345678', 'social worker case reference [key]'),
            ('care and support plan reference CS12345678', 'care and support plan reference [key]'),
            ('care assessment reference CA12345678', 'care assessment reference [key]'),
            ('care plan reference CP12345678', 'care plan reference [key]'),
            ('care plan review reference 12345678', 'care plan review reference [key]'),
            ('care package reference 12345678', 'care package reference [key]'),
            ('care record reference CR12345678', 'care record reference [key]'),
            ('support plan reference SP12345678', 'support plan reference [key]'),
            ('carer assessment reference CA12345678', 'carer assessment reference [key]'),
            ("carer's assessment reference 12345678", "carer's assessment reference [key]"),
            ('carer support plan reference CS12345678', 'carer support plan reference [key]'),
            ('safeguarding referral reference SG12345678', 'safeguarding referral reference [key]'),
            ('safeguarding enquiry reference 12345678', 'safeguarding enquiry reference [key]'),
            ('safeguarding case number SG12345678', 'safeguarding case number [key]'),
            ('safeguarding concern reference 12345678', 'safeguarding concern reference [key]'),
            ('adult safeguarding referral reference AS12345678', 'adult safeguarding referral reference [key]'),
            ('child safeguarding case reference 12345678', 'child safeguarding case reference [key]'),
            ('child protection plan reference CP12345678', 'child protection plan reference [key]'),
            ('child protection case number 12345678', 'child protection case number [key]'),
            ('child protection register reference CR12345678', 'child protection register reference [key]'),
            ('child in need plan reference CN12345678', 'child in need plan reference [key]'),
            ('child in need case reference 12345678', 'child in need case reference [key]'),
            ('looked after child placement reference LA12345678', 'looked after child placement reference [key]'),
            ('looked after child record reference 12345678', 'looked after child record reference [key]'),
            ('care leaver pathway plan reference CL12345678', 'care leaver pathway plan reference [key]'),
            ('care leaver record reference 12345678', 'care leaver record reference [key]'),
            ('early help assessment reference EH12345678', 'early help assessment reference [key]'),
            ('early help case reference 12345678', 'early help case reference [key]'),
            ('family support case reference FS12345678', 'family support case reference [key]'),
            ('parenting assessment reference PA12345678', 'parenting assessment reference [key]'),
            ('connected person assessment reference 12345678', 'connected person assessment reference [key]'),
            ('kinship care assessment reference KC12345678', 'kinship care assessment reference [key]'),
            ('special guardianship assessment reference SG12345678', 'special guardianship assessment reference [key]'),
            ('fostering assessment reference FO12345678', 'fostering assessment reference [key]'),
            ('fostering placement reference 12345678', 'fostering placement reference [key]'),
            ('foster placement reference FP12345678', 'foster placement reference [key]'),
            ('adoption assessment reference AD12345678', 'adoption assessment reference [key]'),
            ('adoption support reference 12345678', 'adoption support reference [key]'),
            ('mental capacity assessment reference MC12345678', 'mental capacity assessment reference [key]'),
            ('best interests decision reference BI12345678', 'best interests decision reference [key]'),
            ('residential care placement reference RC12345678', 'residential care placement reference [key]'),
            ('nursing home placement reference 12345678', 'nursing home placement reference [key]'),
            ('care home placement reference CH12345678', 'care home placement reference [key]'),
            ('supported living placement reference SL12345678', 'supported living placement reference [key]'),
            ('respite care reference RE12345678', 'respite care reference [key]'),
            ('domiciliary care package reference DC12345678', 'domiciliary care package reference [key]'),
            ('home care package reference 12345678', 'home care package reference [key]'),
            ('day care placement reference DA12345678', 'day care placement reference [key]'),
            ('day centre placement reference 12345678', 'day centre placement reference [key]'),
            ('shared lives placement reference SL12345678', 'shared lives placement reference [key]'),
            ('reablement case reference RE12345678', 'reablement case reference [key]'),
            ('intermediate care case reference 12345678', 'intermediate care case reference [key]'),
            ('telecare account number TE12345678', 'telecare account number [key]'),
            ('assistive technology case reference AT12345678', 'assistive technology case reference [key]'),
            ('meals on wheels account number MW12345678', 'meals on wheels account number [key]'),
            ('discharge to assess case reference DA12345678', 'discharge to assess case reference [key]'),
            ('hospital discharge referral reference 12345678', 'hospital discharge referral reference [key]'),
            ('service user record reference SU12345678', 'service user record reference [key]'),
            ('pathway plan reference PP12345678', 'pathway plan reference [key]'),
            ('safeguarding reference SG12345678', 'safeguarding reference [key]'),
            ('safeguarding id 12345678', 'safeguarding id [key]'),
            ('carer reference CA12345678', 'carer reference [key]'),
            ('carer id 12345678', 'carer id [key]'),
            ('social care reference SC12345678', 'social care reference [key]'),
            ('social care id 12345678', 'social care id [key]'),
            ('child protection reference CP12345678', 'child protection reference [key]'),
            ('early help reference EH12345678', 'early help reference [key]'),
            ('child in need reference CN12345678', 'child in need reference [key]'),
            ('looked after child reference LA12345678', 'looked after child reference [key]'),
            ('care leaver reference CL12345678', 'care leaver reference [key]'),
            ('respite reference RE12345678', 'respite reference [key]'),
            ('telecare reference TE12345678', 'telecare reference [key]'),
            ('reablement reference 12345678', 'reablement reference [key]'),
            ('fostering reference FO12345678', 'fostering reference [key]'),
            ('safeguarding_reference=SG12345678', 'safeguarding_reference=[key]'),
            ('safeguardingReference: SG12345678', 'safeguardingReference: [key]'),
            ('socialCareReference: SC12345678', 'socialCareReference: [key]'),
            ('carePlanReference: CP12345678', 'carePlanReference: [key]'),
            ('"safeguarding reference": "SG12345678"', '"safeguarding reference": "[key]"'),
            ('safeguarding-reference SG12345678', 'safeguarding-reference [key]'),
            ('Safeguarding Reference SG12345678', 'Safeguarding Reference [key]'),
            ('safeguarding reference sg1234567d', 'safeguarding reference [key]'),
            ('safeguarding reference ****-****-5678', 'safeguarding reference [key]'),
            ('care plan reference **** **** 5678', 'care plan reference [key]'),
            ('social care id xx-xx-1234567', 'social care id [key]'),
            ('child protection plan ****67890', 'child protection plan [key]'),
            ('safeguarding reference SG12345678.', 'safeguarding reference [key].'),
            ('safeguarding reference SG12345678, care plan reference CP12345678, carer id CA12345678', 'safeguarding reference [key], care plan reference [key], carer id [key]'),
            ('safeguarding reference 1234 5678 9012', 'safeguarding reference [key]'),
            ('care assessment reference ab12 cd34 ef56', 'care assessment reference [key]'),
            ('care assessment reference AB12-CD34-EF56', 'care assessment reference [key]'),
            ('safeguarding reference SG12345678?ref=abc123', 'safeguarding reference [key]'),
            ('safeguarding reference SG12345678&ref=abc123', 'safeguarding reference [key]'),
            ('safeguarding reference https://example.com/case?id=12345678', 'safeguarding reference [url]'),
            ('safeguarding reference john.doe@example.com', 'safeguarding reference [address]'),
            ('safeguarding reference www.example.com/case?id=12345678', 'safeguarding reference [key]'),
            ("my care plan's reference is CP12345678", "my care plan's reference is [key]"),
            ("my carer's assessment reference is CA12345678", "my carer's assessment reference is [key]"),
            ('my safeguarding referral’s reference is SG12345678', 'my safeguarding referral’s reference is [key]'),
            ('care amount 12345678', 'care amount 12345678'),
            ('care cost 12345678', 'care cost 12345678'),
            ('care fee 12345678', 'care fee 12345678'),
            ('care hours 12345678', 'care hours 12345678'),
            ('safeguarding training 12345678', 'safeguarding training 12345678'),
            ('safeguarding count 12345678', 'safeguarding count 12345678'),
            ('carer allowance 12345678', 'carer allowance 12345678'),
            ('carer count 12345678', 'carer count 12345678'),
            ('social care budget 12345678', 'social care budget 12345678'),
            ('social care spending 12345678', 'social care spending 12345678'),
            ('child protection training 12345678', 'child protection training 12345678'),
            ('care home count 12345678', 'care home count 12345678'),
            ('fostering allowance 12345678', 'fostering allowance 12345678'),
            ('direct payment amount 12345678', 'direct payment amount 12345678'),
            ('personal budget amount 12345678', 'personal budget amount 12345678'),
            ('looked after child count 12345678', 'looked after child count 12345678'),
            ('early help count 12345678', 'early help count 12345678'),
            ('respite hours 12345678', 'respite hours 12345678'),
            ('care plan review date 2026-01-01', 'care plan review date 2026-01-01'),
            ('my carer is 12345678', 'my carer is 12345678'),
            ('my safeguarding is pending', 'my safeguarding is pending'),
            ('care is pending', 'care is pending'),
            ('safeguarding reference 2026', 'safeguarding reference 2026'),
            ('safeguarding reference 2026-01-01', 'safeguarding reference 2026-01-01'),
            ('safeguarding reference 01/01/2026', 'safeguarding reference 01/01/2026'),
            ('care id CA12345678', 'care id CA12345678'),
            ('service user id SU12345678', 'service user id SU12345678'),
            ('social worker registration number SW12345678', 'social worker registration number SW12345678'),
            ('foster carer registration number FC12345678', 'foster carer registration number FC12345678'),
            ('carer registration number CA12345678', 'carer registration number CA12345678'),
            ('adoption certificate number 12345678', 'adoption certificate number 12345678'),
            ('blue badge number BB12345678', 'blue badge number BB12345678'),
            ('carers reference 12345678', 'carers reference 12345678'),
            ('safeguardings reference 12345678', 'safeguardings reference 12345678'),
            ('the care plan came today', 'the care plan came today'),
            ('12345678', '12345678'),
            # A bare direct payment or
            # personal budget is an amount
            # until its marker names it an
            # account; a bracketed value, a
            # value on the next line and a
            # non-breaking space inside a
            # grouped value are still the
            # labelled identifier, a mixed
            # or multiply-masked value goes
            # whole, a slash-separated
            # year-first date stays, an
            # ampersand query tail goes
            # with its value, and an
            # address with a plus in it
            # still leaves whole.
            ('personal budget: 12500', 'personal budget: 12500'),
            ('direct payment: 12500', 'direct payment: 12500'),
            ('personal health budget: 12500', 'personal health budget: 12500'),
            ('personal budget reference: 12500', 'personal budget reference: [key]'),
            ('direct payment account number: 12500', 'direct payment account number: [key]'),
            ('direct payment account: 12500', 'direct payment account: [key]'),
            ('safeguarding reference (SG12345678)', 'safeguarding reference ([key])'),
            ('care plan reference (12345678)', 'care plan reference ([key])'),
            ('safeguarding reference [SG12345678]', 'safeguarding reference [[key]]'),
            ('safeguarding reference: (SG12345678)', 'safeguarding reference: ([key])'),
            ('care plan ref:<br>123456789', 'care plan ref:\n[key]'),
            ('safeguarding reference\nSG12345678', 'safeguarding reference\n[key]'),
            ('safeguarding ref #SG12345678', 'safeguarding ref #[key]'),
            ('safeguarding reference - SG12345678', 'safeguarding reference - [key]'),
            ('safeguarding reference \u2014 SG12345678', 'safeguarding reference \u2014 [key]'),
            ('care plan ref: SG1234\n5678', 'care plan ref: [key]'),
            ('my safeguarding is\npending', 'my safeguarding is\npending'),
            ('care plan reference 1234\u00a05678', 'care plan reference [key]'),
            ('care plan reference 1234&nbsp;5678', 'care plan reference [key]'),
            ('care assessment reference 1234 5678 AB90', 'care assessment reference [key]'),
            ('care assessment reference 1234 5678 AB90 today', 'care assessment reference [key] today'),
            ('safeguarding reference ****-1234-5678', 'safeguarding reference [key]'),
            ('safeguarding reference ****-****-1234-5678', 'safeguarding reference [key]'),
            ('social care id xx-1234-5678', 'social care id [key]'),
            ('safeguarding reference 2026/01/01', 'safeguarding reference 2026/01/01'),
            ('safeguarding reference 1234/5678', 'safeguarding reference [key]'),
            ('safeguarding reference AB123&ref=abcdefghijklmnopqrstuvwxyz', 'safeguarding reference [key]'),
            ('care plan reference CP12345+@example.org', 'care plan reference [address]'),
            ('care plan reference CP12345+tag@example.org', 'care plan reference [address]'),
            # The address and URL
            # exemption is limited to
            # that span: a dot-plus local
            # part and a plus before the
            # scheme delimiter still leave
            # whole, while the labelled
            # groups before an address or
            # URL that starts inside a
            # grouped value still go. A
            # grouped value is taken
            # complete, tail group and
            # all, with the ordinary words
            # after it staying, and a long
            # first token joins its tail
            # group wrapped or not.
            ('care plan reference CP12345.+tag@example.org', 'care plan reference [address]'),
            ('care plan reference CP12345.+@example.org', 'care plan reference [address]'),
            ('safeguarding reference abc123+://example.com/case?id=12345678', 'safeguarding reference [url]'),
            ('care plan reference CP1234 5678+tag@example.org', 'care plan reference [key] [address]'),
            ('care plan reference 1234 abc123+://example.com/case?id=12345678', 'care plan reference [key] [url]'),
            ('safeguarding reference 1234 5678 9012 3456 7890', 'safeguarding reference [key]'),
            ('safeguarding reference 1234 5678 9012 3456 7890 pending review', 'safeguarding reference [key] pending review'),
            ('safeguarding reference 1234 5678 9012 3456 7890 1234 5678 9012 3456', 'safeguarding reference [key]'),
            ('safeguarding ref #SG12345678<br>5678', 'safeguarding ref #[key]'),
            ('safeguarding ref #SG12345678 5678', 'safeguarding ref #[key]'),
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
