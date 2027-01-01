# Trend poster

Every 3 hours: finds a big, safe topic trending across the US and beyond, makes a realistic, phone-style
photo, writes a caption, and asks you before posting to Instagram and Threads.

## Set up (once)

1. **GitHub.** Create a new **public** repository and add everything in this folder, including
   the `.github` folder. It must be public because Instagram and Threads fetch each file from
   a public link. Drafts are visible there too. Your keys are not.
2. **OpenAI.** Create an API key with billing on, and set a monthly spending limit.
   OpenAI may ask you to verify your organization before image models work.
3. **Pexels (optional).** Only needed if you set `visuals = "real"` to use stock photos and clips.
   Get a free key at pexels.com/api.
4. **Instagram.** Switch the account to Creator or Business. At developers.facebook.com, create
   an app, add Instagram with Instagram Login, and generate a token for your account with
   `instagram_business_basic` and `instagram_business_content_publish`.
5. **Threads.** Add the Threads use case, add yourself as a tester, accept the invite in Threads,
   and generate a **long-lived** token with `threads_basic` and `threads_content_publish`.
6. **Renewal key.** The two tokens last 60 days. To renew them automatically, make a GitHub
   fine-grained token for only this repository with **Secrets: read and write**. It expires too,
   so note its date.
7. In the repository, open Settings > Secrets and variables > Actions, and add:
   `OPENAI_API_KEY`, `INSTAGRAM_TOKEN`, `THREADS_TOKEN`, `SECRETS_PAT` (and `PEXELS_API_KEY` if used).
   Never put these in a file or a chat.
8. Open Actions > Make a post > Run workflow to try it now.

## Daily use

Each draft arrives as a GitHub issue. The GitHub phone app can notify you.

**Share it yourself (no Meta setup):** tap **Share to Instagram** in the draft, or open
`https://YOUR-NAME.github.io/trend-poster/` on your phone. The photo opens in the share menu and the
caption is copied, ready to paste. Turn on Instagram's AI label before you post.
Needs GitHub Pages: Settings > Pages > Deploy from a branch > `main` and `/docs` > Save.

**Or reply to the draft:**

- `shared` after you post it yourself
- `approve` to post it automatically (needs Instagram and Threads connected)
- What you'd change, in your own words: `too edited`, `less clutter`, `make it daytime`
- `redo` for a completely new photo on the same topic
- `caption: new words` to change the text
- `skip` to drop it

Changes take a minute or two. The new photo appears as a reply, and nothing posts until `approve`.

Only the repository owner's replies count. Drafts expire after 12 hours.

## Describe a photo

Open `https://YOUR-NAME.github.io/trend-poster/`, type what you want and tap **Continue on GitHub**,
then **Create**. Or open a new issue in this project and describe the photo there.
The photo arrives as a reply in the same issue. Then reply with changes, `redo` or `shared` as usual.
Real places come out as look-alikes, not exact copies. People are always left out.

## Ask for something specific

Open Actions > Make a post > Run workflow. Choose image or reel, and type an idea if you like.
Seen a reel you like? Describe how it works, for example: "Fast top 3 list. Opens with a bold
claim, one tip per shot, ends with a question." The agent borrows that format and uses its own
shots and words. It can't open reel links or find trending reels by itself.

## Music (reels only)

Reels come with a simple tune the agent makes itself. To use your own, add songs you have the
right to use to the `music` folder. Instagram's own trending songs can't be added this way.

## Change it

Edit `config.toml`: real footage or AI, how many reels, account description, platforms, regions.
Set `mode = "auto"` when you trust it to post alone.
To pause, open Actions > Make a post > Disable workflow.

## Good to know

- Trends come from Google in 10 regions plus Wikipedia's most-read pages. Change them in `config.toml`.
- Many top trends are celebrities, politics or bad news. The agent skips those, so it posts the
  biggest safe trend, not always the number one.
- GitHub can start scheduled runs late.
- Photos are AI-made and labeled that way when posted. Check each draft for anything misleading,
  and for brands you don't want on your account.
- No people: every photo, AI picture and clip (a frame every half second) is checked before use,
  and anything with a person is thrown out. It is an AI check, so still glance at each draft.
- With `visuals = "real"`, posts credit the Pexels creators.
- Images and videos live on a branch called `media` and are deleted after 3 days.
- GitHub serves videos with a generic file type. If Instagram refuses the first reel, set
  `media_base_url` in `config.toml` to another public file host.
