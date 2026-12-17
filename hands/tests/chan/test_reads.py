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

    def test_wallet_addresses_are_taken_out_from_one_table(self):
        # A wallet address is an address: whoever holds it can name
        # the poster and follow every payment they made. scrub's
        # key-like screen only sees an unbroken run of 32 or more
        # characters, so a shorter legacy address, a grouped
        # spelling, a resolving name and a labelled prefixless
        # address left my hand whole. I take every spelling out
        # from one table; a price, a date, a Solidity file and
        # the same words with no address after them stay standing.
        # The examples are built, not anyone's real addresses.
        self.assertEqual(reads.plain('donate 1A1zP9eA1zP9eA1zP9eA1zP9eA1z thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('donate 3J98t1WpEZ73CNmQviecrnyiWrnqRhWJ98 thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('donate bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kqw508d thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('donate bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297 thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('send 0xde0B295669a9FD93d5F28D9Ec85E40f4cb697BAd please'),
                         'send [address] please')
        self.assertEqual(reads.plain('send LepRWK7F5RLjvcaYzDuUJQzF28g9 please'),
                         'send [address] please')
        self.assertEqual(reads.plain('send ltc1qw508d6qejxtdg4y5r3zarvary0c5xw7kqw508d please'),
                         'send [address] please')
        self.assertEqual(reads.plain('tip D8r8yQ2m4K9pN3vX7cF5hJ6sT1wZ4aB8r8 wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip rEb8TK3gBgk5auZkwc6sHnwrGVJH8 wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip TRQn9Y2khEsLMt8N9aK3pQ7vX4cF6hJ8sR wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip t1VsbCRDvPz6k8mN3qX7cF5hJ9sT2wZ4Vsb wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip tz1burnburnburnburnburnburjAYjjXburn wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip GCKFBEIYTKP6Y7Q3R5S2N7M4P7Q6R3T6V2WCKFBEIYTKP6Y7Q3R5S2N7 wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip CKFBEIYTKP6Y7Q3R5S2N7M4P7Q6R3T6V2W7X2Y5Z7A3B6C6D2E5F7G2H4C wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip 4AdUndXHHZ6cfufTMvppY6JwXNouMBzSkbLYfpAV5Usx3skxNgYeYTRj5UzqtReoS44qo9mtSCqjN2sBy2p2k2AdUndXHHZ wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip addr1vx2fxv2umyhttkxyxp8x0dlpdt3k6cwng5pxj3jhsydzer3n0d3vllmyqwsx5wktcd8cc3sq835lu7drv2xwl2wywfgse35a3x wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('pay lnbc2500u1pvjluezqpzry9x8gf2tvdw0s3jn54khce6mua7lqqqsyqcyq5rqwzqfpg9scrgwpugp34xse now'),
                         'pay [address] now')
        self.assertEqual(reads.plain('donate 16L5 yRNP Tuci SgXG HqYw n9N6 NeoK qopA u thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('donate bc1q w508 d6qe jxtd g4y5 r3za rvar y0c5 xw7k qw50 8d thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('send 0xde 0B29 5669 a9FD 93d5 F28D 9Ec8 5E40 f4cb 697B Ad please'),
                         'send [address] please')
        self.assertEqual(reads.plain('send 0xde-0B29-5669-a9FD-93d5-F28D-9Ec8-5E40-f4cb-697B-Ad please'),
                         'send [address] please')
        self.assertEqual(reads.plain('tip rpvV etND TqUW Tynu GQJn xi3K z9pS ZYDZ xM wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip 4AdU ndXH HZ6c fufT Mvpp Y6Jw XNou MBzS kbLY fpAV 5Usx 3skx NgYe YTRj 5Uzq tReo S44q o9mt SCqj N2sB y2p2 k2Ad UndX HHZ wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('solana wallet: 7xKz 9mPq R4vN 8cF3 hJ6s T1wZ 5aB9 dE2g H4jK 7mN3 pQ6r ok'),
                         'solana wallet: [address] ok')
        self.assertEqual(reads.plain('send it to janedoe.eth please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('send it to vault.janedoe.eth please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('send it to janedoe.crypto please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('send it to janedoe.wallet please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('my wallet address is 7xKz9mPqR4vN8cF3hJ6sT1wZ5aB9dE2gH4jK7mN3pQ6r ok'),
                         'my wallet address is [address] ok')
        self.assertEqual(reads.plain('solana wallet: 7xKz9mPqR4vN8cF3hJ6sT1wZ5aB9dE2gH4jK7mN3pQ6r ok'),
                         'solana wallet: [address] ok')
        self.assertEqual(reads.plain('BTC wallet: 1A1zP 9eA1z P9eA1 zP9eA 1zP9e A1z ok'),
                         'BTC wallet: [address] ok')
        self.assertEqual(reads.plain('deposit address: qpm2qsznhks23z7629mms6s4cwef74vcwvy22gdx6a ok'),
                         'deposit address: [address] ok')
        self.assertEqual(reads.plain('bitcoincash wallet qpm2qsznhks23z7629mms6s4cwef74vcwvy22gdx6a ok'),
                         'bitcoincash wallet [address] ok')
        self.assertEqual(reads.plain('"wallet_address": "7xKz9mPqR4vN8cF3hJ6sT1wZ5aB9dE2gH4jK7mN3pQ6r"'),
                         '"wallet_address": "[address]"')
        self.assertEqual(reads.plain('"btc_address": "1A1zP9eA1zP9eA1zP9eA1zP9eA1z"'),
                         '"btc_address": "[address]"')
        self.assertEqual(reads.plain('solana name: janedoe.sol ok'),
                         'solana name: [address] ok')
        self.assertEqual(reads.plain('send to 7xKz9mPqR4vN8cF3hJ6sT1wZ5aB9dE2gH4jK7mN3pQ6r please'),
                         'send to [address] please')
        self.assertEqual(reads.plain('tip jar: D8r8yQ 2m4K9p N3vX7c F5hJ6s T1wZ4a B8r8 ok'),
                         'tip jar: [address] ok')
        self.assertEqual(reads.plain('mail jane.doe@example.com please'),
                         'mail [address] please')
        self.assertEqual(reads.plain('see https://example.com/3J98t1WpEZ73CNmQviecrnyiWrnqRhWJ98 ok'),
                         'see [url] ok')
        # A name standing as a URI scheme takes the whole URL
        # with it, and a spelling glued into a longer key-like
        # token takes the whole token: replacing only the
        # address would leave what scrub used to take.
        self.assertEqual(reads.plain('see janedoe.eth://example.com/path?token=abc123 ok'),
                         'see [url] ok')
        self.assertEqual(reads.plain('see foo+janedoe.eth://example.com/path?token=abc123 ok'),
                         'see [url] ok')
        self.assertEqual(reads.plain('key abc123-3J98t1WpEZ73CNmQviecrnyiWrnqRhWJ98 end'),
                         'key [redacted] end')
        self.assertEqual(reads.plain('key sk-3J98t1WpEZ73CNmQviecrnyiWrnqRhWJ end'),
                         'key [redacted] end')
        # The whole URL wins over the email pass too: a
        # wallet-shaped scheme after an email local part
        # takes its path and query with it, and a label in
        # front of such a URL is kept once, not twice. A
        # token glued together from several components
        # goes whole, not component by component.
        self.assertEqual(reads.plain('see x@janedoe.eth://example.com/path?token=abc ok'),
                         'see [url] ok')
        self.assertEqual(reads.plain('wallet address: janedoe.eth://example.com/path ok'),
                         'wallet address: [url] ok')
        self.assertEqual(reads.plain('key abc-def-3J98t1WpEZ73CNmQviecrnyiWrnqRhWJ98 end'),
                         'key [redacted] end')
        # Two grouped spellings side by side both go: the
        # search resumes where the first accepted value
        # ends, not where its candidate swallowed to.
        self.assertEqual(reads.plain('donate 16L5 yRNP Tuci SgXG HqYw n9N6 NeoK qopA u 16L5 yRNP Tuci SgXG HqYw n9N6 NeoK qopA u thanks'),
                         'donate [address] [address] thanks')
        # A bech32 prefix split by the grouping still
        # reads: the separator belongs to the prefix, not
        # to the data alphabet.
        self.assertEqual(reads.plain('tip addr 1vx2 fxv2 umyh ttkx yxp8 x0dl pdt3 k6cw ng5p xj3j hsyd zer3 n0d3 vllm yqws x5wk tcd8 cc3s q835 lu7d rv2x wl2w ywfg se35 a3x wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip stak e1qq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqq wow'),
                         'tip [address] wow')
        self.assertEqual(reads.plain('tip bcrt 1qqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq qqqq wow'),
                         'tip [address] wow')
        # Grouped prose in fours can fit a legacy shape,
        # one capital letter and all; mixed case alone is
        # not evidence. Behind "send to" a grouped legacy
        # spelling must carry its checksum, and a grouped
        # Solana spelling groups that read as an address.
        self.assertEqual(reads.plain('send to 16L5 yRNP Tuci SgXG HqYw n9N6 NeoK qopA u please'),
                         'send to [address] please')
        self.assertEqual(reads.plain('send to 7xKz 9mPq R4vN 8cF3 hJ6s T1wZ 5aB9 dE2g H4jK 7mN3 pQ6r ok'),
                         'send to [address] ok')
        # Grouped in fours means every family: a BOLT 11
        # invoice with its separator, an LNURL and an
        # Algorand address with its two-character final group.
        self.assertEqual(reads.plain('pay lnbc 2500 u1pv jlue zqpz ry9x 8gf2 tvdw 0s3j n54k hce6 mua7 lqqq syqc yq5r qwzq fpg9 scrg wpug p34x se now'),
                         'pay [address] now')
        self.assertEqual(reads.plain('pay lnur l1dp qpzr y9x8 gf2t vdw0 s3jn 54kh ce6m ua7l qqqs yqcy q5rq wzqf pg9s crgw pugp 34xs e now'),
                         'pay [address] now')
        self.assertEqual(reads.plain('tip AAAA AAAA AAAA AAAA AAAA AAAA AAAA AAAA AAAA AAAA AAAA AAAA AAAA Y5HF KQ wow'),
                         'tip [address] wow')
        # A resolving name in whatever case, with a short
        # subname too.
        self.assertEqual(reads.plain('send it to JANEDOE.ETH please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('send it to a.janedoe.eth please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('send it to ab.janedoe.eth please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('solana name: JANEDOE.SOL ok'),
                         'solana name: [address] ok')
        # A hyphen in a resolving name is a literal
        # character, not a grouping separator: a-b.eth
        # reads whole, bare and behind its label alike.
        self.assertEqual(reads.plain('send it to a-b.eth please'),
                         'send it to [address] please')
        self.assertEqual(reads.plain('wallet address: a-b.eth ok'),
                         'wallet address: [address] ok')
        # Bech32 and Lightning spellings are all-lowercase
        # or all-uppercase, never mixed: the uppercase
        # grouped spellings go like the lowercase ones
        # above, and a mixed-case spelling stays standing.
        self.assertEqual(reads.plain('donate BC1Q W508 D6QE JXTD G4Y5 R3ZA RVAR Y0C5 XW7K V8F3 T4 thanks'),
                         'donate [address] thanks')
        self.assertEqual(reads.plain('pay LNUR L1DP QPZR Y9X8 GF2T VDW0 S3JN 54KH CE6M UA7L QQQS YQCY Q5RQ WZQF PG9S CRGW PUGP 34XS E now'),
                         'pay [address] now')
        self.assertEqual(reads.plain('pay LNBC 2500 U1PV JLUE ZQPZ RY9X 8GF2 TVDW 0S3J N54K HCE6 MUA7 LQQQ SYQC YQ5R QWZQ FPG9 SCRG WPUG P34X SE now'),
                         'pay [address] now')
        self.assertEqual(reads.plain('wallet address: BC1QW508D6QEJXTDG4Y5R3ZARVARY0C5XW7KV8F3T4 ok'),
                         'wallet address: [address] ok')
        self.assertEqual(reads.plain('deposit address: QPM2QSZNHKS23Z7629MMS6S4CWEF74VCWVY22GDX6A ok'),
                         'deposit address: [address] ok')
        self.assertEqual(reads.plain('send 0Xde0B 2956 69a9 FD93 d5F2 8D9E c85E 40f4 cb69 7BAd please'),
                         'send [address] please')
        self.assertEqual(reads.plain('donate Bc1q W508 d6qe JXTD g4y5 R3ZA rvar Y0C5 xw7k V8F3 t4 thanks'),
                         'donate Bc1q W508 d6qe JXTD g4y5 R3ZA rvar Y0C5 xw7k V8F3 t4 thanks')
        # An IPv6 host goes whole even when its final
        # group also starts a wallet name: the host span
        # is taken before the wallet table can split it.
        self.assertEqual(reads.plain('host 2001:db8:85a3:0:0:8a2e:370:abc.eth end'),
                         'host [host].eth end')
        self.assertEqual(reads.plain('it costs $50.00 today'),
                         'it costs $50.00 today')
        self.assertEqual(reads.plain('the price is $1,250.99 now'),
                         'the price is $1,250.99 now')
        self.assertEqual(reads.plain('on 2026-12-17 at 12:34:56 we met'),
                         'on 2026-12-17 at 12:34:56 we met')
        self.assertEqual(reads.plain('version 1.2.3 is out'),
                         'version 1.2.3 is out')
        self.assertEqual(reads.plain('open contract.sol and read it'),
                         'open contract.sol and read it')
        self.assertEqual(reads.plain('my wallet is empty today'),
                         'my wallet is empty today')
        self.assertEqual(reads.plain('wallet address unknown'),
                         'wallet address unknown')
        self.assertEqual(reads.plain('send to the store for milk'),
                         'send to the store for milk')
        self.assertEqual(reads.plain('send to room 1234 when they come back home'),
                         'send to room 1234 when they come back home')
        self.assertEqual(reads.plain('send to room 1234 when they come back Home'),
                         'send to room 1234 when they come back Home')
        self.assertEqual(reads.plain('room 1234 when they come back Home today'),
                         'room 1234 when they come back Home today')
        self.assertEqual(reads.plain('send to Room 1234 When They Come Back Home With Your Best Friend'),
                         'send to Room 1234 When They Come Back Home With Your Best Friend')
        self.assertEqual(reads.plain('my address is 123 Main Street'),
                         'my address is 123 Main Street')
        self.assertEqual(reads.plain('the colour is 0x1234 in the file'),
                         'the colour is 0x1234 in the file')
        self.assertEqual(reads.plain('a bc1 short word stays'),
                         'a bc1 short word stays')
        self.assertEqual(reads.plain('this post will make them very glad today'),
                         'this post will make them very glad today')
        self.assertEqual(reads.plain('call 911 or 112 now'),
                         'call 911 or 112 now')
        self.assertEqual(reads.plain('isbn 978-3-16-148410-0 here'),
                         'isbn 978-3-16-148410-0 here')
        self.assertEqual(reads.plain('score was 415-555 in the end'),
                         'score was 415-555 in the end')
        self.assertEqual(reads.plain('the meeting moved to room 404 today'),
                         'the meeting moved to room 404 today')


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
