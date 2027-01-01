import base64, json, os, tempfile, unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock
import agent

RSS = b"""<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
<item><title>snow forecast</title><ht:approx_traffic>2000+</ht:approx_traffic>
<ht:news_item><ht:news_item_title>Snow in the Cascades</ht:news_item_title></ht:news_item></item>
<item><title>john doe</title><ht:news_item><ht:news_item_title>Actor John Doe dies at 80</ht:news_item_title></ht:news_item></item>
</channel></rss>"""
PLAN = dict(topic="snow", from_trend=True, scenes=[dict(search="snowy firs", picture=f"firs {i}", text=f"Line {i}") for i in range(4)], caption="Snow day! #pnw", alt_text="Firs")


class R:
    ok, status_code = True, 200
    def __init__(s, j=None, content=b""): s.j, s.content = j, content
    def json(s): return s.j


class Bad(R):
    ok, status_code = False, 400


class T(unittest.TestCase):
    def setUp(s):
        t = Path(tempfile.mkdtemp())
        agent.DRAFTS, agent.MEDIA = t / "d", t / "i"
        agent.DRAFTS.mkdir(); agent.REPLY = t / "reply.json"
        os.environ.pop("REPLY_ISSUE", None)
        os.environ.update(KIND="auto", IDEA="")
        s.sent, s.ghs, s.fail, s.stock = [], [], None, True
        s.people = lambda n: False; s.looks = 0
        os.environ.update(OPENAI_API_KEY="o", PEXELS_API_KEY="p", INSTAGRAM_TOKEN="SECRET1", THREADS_TOKEN="SECRET2",
                          GITHUB_REPOSITORY="vj/p", GITHUB_REPOSITORY_OWNER="vj", GITHUB_EVENT_PATH=str(t / "e"))
        s.event = t / "e"
        agent.CFG.update(mode="approve", visuals="real", rotation=["image", "reel"])
        for p in (mock.patch("requests.request", s.http), mock.patch.object(agent, "gh", s.gh),
                  mock.patch("time.sleep"), mock.patch.object(agent, "frames", lambda p: [b"f"] * 7)):
            p.start(); s.addCleanup(p.stop)

    def gh(s, *a, stdin=None):
        s.ghs.append(a)
        return "https://github.com/vj/p/issues/7" if a[:2] == ("issue", "create") else ""

    def http(s, m, url, **k):
        s.sent.append((m, url, k))
        if s.fail and s.fail in url: return Bad({"error": {"message": "nope"}})
        if "trending/rss" in url: return R(content=RSS)
        if "wikimedia" in url:
            return R({"items": [{"articles": [dict(article="Main_Page", views=9**9), dict(article="Boxing_Day", views=500000),
                      dict(article="Donald_Trump", views=400000), dict(article="Snow_forecast", views=900)]}]})
        if url.endswith("/responses") and k["json"]["instructions"] == agent.PEOPLE_CHECK:
            s.looks += 1
            return R({"output": [{"type": "message", "content": [{"text": json.dumps({"people": s.people(s.looks)})}]}]})
        if url.endswith("/responses"):
            return R({"output": [{"type": "reasoning"}, {"type": "message", "content": [{"text": json.dumps(PLAN)}]}]})
        if "pexels.com/v1/videos" in url:
            f = lambda w, h: dict(file_type="video/mp4", width=w, height=h, link=f"https://cdn/{w}.mp4")
            return R({"videos": [dict(id=i, duration=9, url="u", user={"name": f"Ann{i}"},
                      video_files=[f(1920, 1080), f(2160, 3840), f(1080, 1920)]) for i in range(9)] if s.stock else []})
        if "pexels.com/v1/search" in url:
            return R({"photos": [dict(id=i, width=4000, height=6000, photographer=f"Bo{i}", url="u",
                      src={"original": "https://cdn/p.jpg"}) for i in range(9)] if s.stock else []})
        if "//cdn/" in url: return R(content=b"\xff\xd8real")
        if "images/edits" in url:
            return R({"data": [{"b64_json": base64.b64encode(b"\xff\xd8new").decode()}]})
        if "/media/2" in url: return R(content=b"\xff\xd8old")
        if "images/generations" in url:
            return R({"data": [{"b64_json": base64.b64encode(b"\xff\xd8x").decode()}]})
        return R({"id": "9", "user_id": "5", "status_code": "FINISHED", "status": "FINISHED"})

    def reply(s, text, who="OWNER"):
        s.event.write_text(json.dumps({"issue": {"number": 7}, "comment": {"body": text, "author_association": who}}))
        agent.cmd_comment()

    def published(s): return [u for _, u, _ in s.sent if "publish" in u]
    def d(s): return agent.load_drafts()[0]
    def ready(s): agent.cmd_draft(); agent.cmd_announce()

    def test_filter(s): s.assertEqual([t["topic"] for t in agent.parse_trends(RSS)], ["snow forecast"])

    def test_numbers(s):
        s.assertEqual([agent.to_number(x) for x in ("2000+", "200K+", "1M+", "")], [2000, 200000, 1000000, 0])

    def test_merge_and_rank(s):
        t = agent.get_trends()
        s.assertEqual([x["topic"] for x in t], ["Boxing Day", "snow forecast"])
        s.assertEqual(len(t[1]["seen_in"]), 11)

    def test_one_source_down(s):
        s.fail = "wikimedia"; s.assertEqual(len(agent.get_trends()), 1)
        s.fail = "trending/rss"; s.assertEqual(len(agent.get_trends()), 2)

    def test_nothing_posts_without_yes(s):
        s.ready(); s.assertEqual(s.published(), []); s.assertEqual(s.d()["status"], "waiting")

    def test_stranger_ignored(s):
        s.ready(); s.reply("approve", "NONE"); s.assertEqual(s.published(), [])

    def test_caption_then_approve_once(s):
        s.ready(); s.reply("caption: Hello"); s.reply("Approve"); s.reply("approve")
        s.assertEqual(len(s.published()), 2); s.assertEqual(s.d()["status"], "posted")
        ig = next(k for m, u, k in s.sent if u.endswith("/5/media"))["json"]
        s.assertEqual(ig["caption"], "Hello\n\nFootage: Bo0 / Pexels"); s.assertFalse(ig["is_ai_generated"])

    def test_skip(s):
        s.ready(); s.reply("skip"); s.reply("approve"); s.assertEqual(s.published(), [])

    def test_partial_retry(s):
        s.ready(); s.fail = "threads_publish"
        with s.assertRaises(SystemExit): s.reply("approve")
        s.fail = None; s.reply("approve")
        s.assertEqual(sum("media_publish" in u for u in s.published()), 1)
        s.assertEqual(s.d()["status"], "posted")

    def test_auto(s):
        agent.CFG["mode"] = "auto"; s.ready(); s.assertEqual(len(s.published()), 2)

    def test_expiry(s):
        s.ready(); later = agent.now() + timedelta(hours=13)
        with mock.patch.object(agent, "now", lambda: later): agent.clean_up(agent.load_drafts())
        s.assertEqual(s.d()["status"], "expired")

    def test_reel(s):
        os.environ["KIND"] = "reel"
        with mock.patch("reel.make_reel") as make: s.ready()
        shots = make.call_args[0][0]
        s.assertEqual(len({str(p) for p in shots}), 4)          # four different real clips
        s.assertEqual({u for _, u, _ in s.sent if "//cdn/" in u}, {"https://cdn/1080.mp4"})
        s.reply("approve")
        ig = next(k for m, u, k in s.sent if u.endswith("/5/media"))["json"]
        th = next(k for m, u, k in s.sent if u.endswith("/threads"))["data"]
        s.assertEqual(ig["media_type"], "REELS"); s.assertTrue(ig["video_url"].endswith(".mp4"))
        s.assertEqual(th["media_type"], "VIDEO")

    def test_no_repeat_footage(s):
        agent.cmd_draft()
        with mock.patch.object(agent, "now", lambda t=agent.now(): t + timedelta(hours=3)), mock.patch("reel.make_reel"): agent.cmd_draft()
        s.assertEqual([d["credits"][0]["id"] for d in agent.load_drafts() if d["kind"] == "image"][:1], ["photo-0"])
        used = {"photo-0"}
        s.assertEqual(agent.find_photo("x", used)[1]["id"], "photo-1")

    def test_people_photos_rejected(s):
        s.people = lambda n: n < 3; agent.cmd_draft()
        s.assertEqual(s.d()["credits"][0]["id"], "photo-2")

    def test_people_clips_rejected(s):
        s.people = lambda n: n == 1
        with tempfile.TemporaryDirectory() as f: s.assertEqual(agent.find_clip("x", set(), f)[1]["id"], "video-1")

    def test_always_people_drops_post(s):
        s.people = lambda n: True
        with s.assertRaises(agent.AgentError): agent.cmd_draft()
        s.assertEqual(agent.load_drafts(), [])

    def test_unclear_answer_stops(s):
        s.people = lambda n: None
        s.assertTrue(agent.has_people([b"x"]))      # not a clear "no" counts as people

    def test_words(s):
        s.assertTrue(agent.PEOPLE_WORDS.search("a woman walking")); s.assertFalse(agent.PEOPLE_WORDS.search("snowy pine forest"))

    def test_shipped_settings(s):
        import tomllib
        c = tomllib.loads((agent.ROOT / "config.toml").read_text())
        agent.CFG.update(visuals=c["visuals"], rotation=c["rotation"]); del os.environ["PEXELS_API_KEY"]
        s.assertEqual({agent.next_kind([{}] * n) for n in range(9)}, {"image"})
        s.ready(); s.reply("approve")
        s.assertFalse(any("pexels" in u for _, u, _ in s.sent))
        drawn = next(k for _, u, k in s.sent if "images/generations" in u)["json"]["prompt"]
        s.assertIn("snapshot", drawn); s.assertIn("no people", drawn)
        ig = next(k for m, u, k in s.sent if u.endswith("/5/media"))["json"]
        s.assertTrue(ig["is_ai_generated"]); s.assertIn("Made with AI", ig["caption"]); s.assertEqual(s.looks, 1)

    def test_plain_feedback_changes_photo(s):
        s.ready(); s.reply("Looks too edited ")
        e = next(k for _, u, k in s.sent if "images/edits" in u)["json"]
        s.assertIn("Looks too edited", e["prompt"]); s.assertIn("no people", e["prompt"])
        s.assertEqual(s.published(), []); s.assertEqual(s.d()["version"], 2)
        s.assertEqual((agent.MEDIA / f"{s.d()['id']}-v2.jpg").read_bytes(), b"\xff\xd8new")
        agent.cmd_show(); s.assertIn("-v2.jpg", s.ghs[-1][-1])
        s.reply("approve")
        ig = next(k for m, u, k in s.sent if u.endswith("/5/media"))["json"]
        s.assertTrue(ig["image_url"].endswith("-v2.jpg"))

    def test_redo_keeps_own_caption(s):
        s.ready(); s.reply("caption: Mine"); s.reply("redo")
        s.assertEqual((s.d()["caption"], s.d()["version"], s.published()), ("Mine", 2, []))

    def test_almost_yes_does_nothing(s):
        s.ready(); s.reply("Looks good!")
        s.assertEqual((s.published(), s.d().get("version")), ([], None)); s.assertIn("approve", s.ghs[-1][-1])

    def test_change_with_person_keeps_old(s):
        s.ready(); s.people = lambda n: True
        with s.assertRaises(SystemExit): s.reply("add my friend")
        s.assertIsNone(s.d().get("version"))

    def test_stranger_cannot_change(s):
        s.ready(); s.reply("make it blue", "NONE"); s.assertFalse(any("edits" in u for _, u, _ in s.sent))

    def test_shared_closes_and_never_posts(s):
        s.ready(); s.assertIn("https://vj.github.io/p/?d=", str(s.ghs))
        s.reply("shared"); s.reply("approve")
        s.assertEqual((s.d()["status"], s.published()), ("shared", []))

    def ask(s, title="Photo request", body="", who="OWNER"):
        os.environ.pop("REQUEST_DETAILS", None)
        s.event.write_text(json.dumps({"issue": {"number": 7, "title": title, "body": body, "author_association": who}}))
        agent.cmd_request()

    FORM = "### Describe the photo\n\nBellevue at night\nwith lights\n\n### Caption\n\n"

    def test_request_form(s):
        s.ask(body=s.FORM + "My words"); d = s.d()
        s.assertEqual((d["request"], d["caption"], d["issue"], d["status"]), ("Bellevue at night\nwith lights", "My words", 7, "waiting"))
        plan = next(k for _, u, k in s.sent if u.endswith("/responses"))["json"]
        s.assertIn("Bellevue at night", plan["input"]); s.assertNotIn("trends", plan["input"])
        s.assertEqual((s.looks, s.published()), (1, []))
        agent.cmd_show(); s.assertIn("Share to Instagram", s.ghs[-1][-1])

    def test_request_plain_issue_and_empty_caption(s):
        s.assertEqual(agent.read_request("Snowy pier", "at dawn"), ("Snowy pier\nat dawn", ""))
        s.assertEqual(agent.read_request("Photo request", s.FORM + "_No response_")[1], "")

    def test_request_from_stranger(s):
        s.ask(body="x", who="NONE"); s.assertEqual((agent.load_drafts(), s.sent), ([], []))

    def test_request_change_redo_and_expiry(s):
        s.ask(body=s.FORM); s.reply("more lights")
        s.assertIn("recent phone", next(k for _, u, k in s.sent if "images/edits" in u)["json"]["prompt"])
        s.reply("redo"); s.assertEqual(s.d()["version"], 3)
        s.assertIn("Bellevue at night", [k for _, u, k in s.sent if u.endswith("/responses") and "avoid_repeating" in k["json"]["input"]][-1]["json"]["input"])
        for hours, status in ((20, "waiting"), (61, "expired")):
            with mock.patch.object(agent, "now", lambda t=agent.now() + timedelta(hours=hours): t): agent.clean_up(agent.load_drafts())
            s.assertEqual(s.d()["status"], status)

    def test_ai_fallback_is_labeled(s):
        s.stock = False; s.ready(); s.reply("approve")
        ig = next(k for m, u, k in s.sent if u.endswith("/5/media"))["json"]
        s.assertTrue(ig["is_ai_generated"]); s.assertIn("Made with AI", ig["caption"])

    def test_image_draws_once(s):
        s.stock = False; s.ready(); s.assertEqual(sum("images/generations" in u for _, u, _ in s.sent), 1)

    def test_rotation_ignores_requests(s):
        s.assertEqual(agent.next_kind([]), "image")
        s.assertEqual(agent.next_kind([{}]), "reel")
        s.assertEqual(agent.next_kind([{}, {"requested": True}]), "reel")

    def test_idea_reaches_plan(s):
        os.environ["IDEA"] = "fast top 3"; agent.cmd_draft()
        s.assertIn("fast top 3", next(k for _, u, k in s.sent if u.endswith("/responses"))["json"]["input"])
        s.assertFalse(any("trending" in u for _, u, _ in s.sent))

    def test_threads_limit(s): 
        d = dict(caption="❄️" * 400, credits=[{"by": "Ann"}], ai=True)
        s.assertLessEqual(len(agent.full_caption(d, 500, lambda t: len(t.encode())).encode()), 500)

    def test_no_token_in_errors(s):
        import requests
        with mock.patch("requests.request", side_effect=requests.ConnectionError("url?access_token=SECRET2")):
            s.assertNotIn("SECRET", " ".join(agent.publish({**PLAN, "id": "x", "kind": "image", "credits": [], "ai": True, "posted": {}})))


if __name__ == "__main__":
    unittest.main()
