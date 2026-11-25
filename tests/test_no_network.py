"""(raiders) The runtime opens no network connection of its own: host/ and gpu/vk/ (comments left out) have no call that opens
one (sockets, name lookups, WinHTTP / WinINet, libcurl, a curl or wget command line, the curl or wget program a spawn names)
outside the allowlist below, each entry with its reason. An upstream merge that adds networking fails here. Also checks that
what is allowed only for upstream's game stays behind its game gate: the Discord status (a local IPC to another program, which
publishes what is being played), and (T22d, Longshot) the crash window's report and the performance statistics, which post
to Longshot's servers with the system's curl. No game files.

    python -I -B tests/test_no_network.py
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANNED = ("host", "gpu/vk")
SUFFIXES = {".c", ".cpp", ".h", ".hpp", ".cc", ".inl"}

# what opens or prepares a network connection
PATTERNS = {
    "socket(": re.compile(r"\bsocket\s*\("),
    "connect(": re.compile(r"\bconnect\s*\("),
    "getaddrinfo(": re.compile(r"\bgetaddrinfo\s*\("),
    "gethostbyname(": re.compile(r"\bgethostbyname\s*\("),
    "sendto(": re.compile(r"\bsendto\s*\("),
    "WSAStartup": re.compile(r"\bWSAStartup\b"),
    "curl_": re.compile(r"\bcurl_\w+\s*\("),
    "WinHttp": re.compile(r"\bWinHttp\w+\s*\("),
    "WinINet": re.compile(r"\b(InternetOpen|InternetConnect|HttpOpenRequest|URLDownloadTo)\w*\s*\("),
    "curl/wget command": re.compile(r"\"[^\"\n]*\b(curl|wget)\s"),
    # ((T22d) the program by its path or file name, as a spawn names it: "/usr/bin/curl", L"\\curl.exe")
    "curl/wget program": re.compile(r"\"[^\"\n]*\b(curl|wget)(\.exe)?\""),
}

# (file, pattern) -> why it is allowed
ALLOWED = {
    ("host/discord_rpc.c", "socket("): "the Discord status: an AF_UNIX socket to a Discord client on this machine (local IPC, no "
                                       "network); started only for upstream's game (checked below)",
    ("host/discord_rpc.c", "connect("): "the same socket's connect, to the discord-ipc-N path",
    ("host/nn_audio_in.c", "connect("): "a function of its own named connect (it opens the microphone), not the socket call",
    # ((T22d) Longshot removed host/hos_update.c, the update offer two entries here allowed)
    ("host/control.c", "socket("): "Longshot's control bridge: an AF_UNIX socket in a folder of this user's (local IPC for a tool "
                                   "or test on this PC, no network), opened only when HOS_CONTROL names its path",
    ("host/control.c", "connect("): "the same socket: a probe of whether another game listens on that path",
    ("host/hos_crash_dialog.h", "curl/wget command"): "a sentence of the crash window (\"or curl is missing\"), not a call",
    ("host/hos_crash_dialog.c", "curl/wget program"): "the crash window's Report automatically: a POST to Longshot's server "
                                                      "(not a Nintendo service) with the system's curl when the player presses "
                                                      "Send; the window starts only for upstream's game (checked below)",
    ("gpu/vk/perf_curl.cpp", "curl/wget program"): "the performance statistics' POST to Longshot's server (not a Nintendo "
                                                   "service) with the system's curl, ticked on by Longshot's launcher; on only "
                                                   "for upstream's game (checked below)",
}


def strip_comments(text):
    """C and C++ comments out (string literals kept), line count kept"""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * text.count("\n", i, j))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def findings(root=ROOT):
    """[(file, line, pattern)] of every match outside comments"""
    hits = []
    for top in SCANNED:
        for path in sorted((root / top).rglob("*")):
            if path.suffix not in SUFFIXES or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            text = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
            for no, line in enumerate(text.split("\n"), 1):
                for name, pattern in PATTERNS.items():
                    if pattern.search(line):
                        hits.append((rel, no, name))
    return hits


def body(path, head):
    """the text of the function that starts at head, to its closing brace at the start of a line"""
    src = (ROOT / path).read_text(encoding="utf-8")
    start = src[src.index(head):]
    return start[:start.index("\n}\n")]


class NoNetwork(unittest.TestCase):
    def test_no_network_call_outside_the_allowlist(self):
        bad = [h for h in findings() if (h[0], h[2]) not in ALLOWED]
        self.assertEqual(bad, [], "network calls in the runtime: add a reason to ALLOWED only if it reaches no network, or "
                                  "is not a Nintendo service and can be turned off")

    def test_every_allowance_is_used(self):
        used = {(f, p) for f, _, p in findings()}
        self.assertEqual(sorted(set(ALLOWED) - used), [], "allowlist entries that match nothing: remove them")

    def test_the_patterns_catch_what_they_should(self):
        sample = strip_comments('int s = socket(AF_INET, 1, 0); /* socket( in a comment */\n'
                                '// connect( in a comment\nconnect (s, a, n);\nWinHttpOpen(L"x");\n'
                                'snprintf(cmd, n, "curl -s %s", url);\ncurl_easy_init();\n')
        got = {name for line in sample.split("\n") for name, p in PATTERNS.items() if p.search(line)}
        self.assertEqual(got, {"socket(", "connect(", "WinHttp", "curl/wget command", "curl_"})
        self.assertEqual(strip_comments("a /* x\ny */ b").count("\n"), 1)   # (line numbers kept)
        programs = strip_comments('const char *p[] = {"/usr/bin/curl", "x"};\nw + L"\\\\curl.exe";\nputs("curly");\n')
        self.assertEqual([bool(PATTERNS["curl/wget program"].search(l)) for l in programs.split("\n")],
                         [True, True, False, False])

    def test_discord_status_starts_only_for_upstreams_game(self):
        # (the status names Ocarina of Time under Longshot's Discord application: for any other game it stays off, and the
        # option that turns it on is read after this check)
        fn = body("host/discord_rpc.c", "void hos_discord_start(void) {")
        lines = [l.strip() for l in fn.split("\n")[1:] if l.strip()]
        self.assertTrue(lines[0].startswith('if (!hos_game_is("oot")) return;'), lines[:2])
        self.assertLess(fn.index('hos_game_is("oot")'), fn.index('"HOS_DISCORD"'))

    def test_crash_window_starts_only_for_upstreams_game(self):
        # ((T22d) the window is the only way to Report automatically's POST and Report manually's issue form: it returns for
        # any other game before it asks whether it is wanted, so before anything is spawned)
        fn = body("host/hos_crash_dialog.c", "void hos_crash_watch_start(int argc, char **argv) {")
        gate = fn.index('if (!hos_game_is("oot")) {')
        self.assertLess(gate, fn.index("hos_crash_watch_wanted("))
        self.assertLess(gate, fn.index("spawn("))
        self.assertIn("return;", fn[gate:fn.index("\n    }\n", gate)])

    def test_performance_statistics_only_for_upstreams_game(self):
        # ((T22d) off for another game before the launcher's tick or the folder's address is read; and the builder writes no
        # report address into another game's folder)
        fn = body("gpu/vk/perf_report.cpp", "bool perf_report_init() {")
        first = [l.strip() for l in fn.split("\n")[1:] if l.strip()][0]
        self.assertTrue(first.startswith("if (!vk_game_oot.load(std::memory_order_relaxed)) return false;"), first)
        make_game = (ROOT / "nx2" / "make_game.py").read_text(encoding="utf-8")
        self.assertIn('_addresses.address("crash_reports") if upstream_reports else ""', make_game)
        self.assertIn('_addresses.address("perf_reports") if upstream_reports else ""', make_game)
        raiders = (ROOT / "games" / "raiders" / "game.py").read_text(encoding="utf-8")
        self.assertIn("\nUPSTREAM_REPORTS = False\n", raiders)


if __name__ == "__main__":
    unittest.main()
