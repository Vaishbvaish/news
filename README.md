# News

A spoken news bulletin, three times a day, from the Economic Times and the Times of India.
Each one covers AI and tech, India's deals, markets, politics and world news, as audio and as a captioned video.

## Put it online (once)

1. Create a free account at https://github.com.
2. Create a new **public** repository. Leave it empty: no README, no licence.
3. In this folder, run these, with your own repository address:

   ```
   git init -b main
   git add .
   git commit -m "News app"
   git remote add origin https://github.com/YOUR-NAME/YOUR-REPO.git
   git push -u origin main
   ```

4. On GitHub, open the **Actions** tab and wait for the "Bulletin" run to turn green.
5. Open **Settings > Pages**. Under "Branch" choose `gh-pages` and `/ (root)`, then Save.
6. After a minute or two, the app is at `https://YOUR-NAME.github.io/YOUR-REPO/`.

## Put it on your phone

Open that address, then:

- **Android (Chrome):** menu > Add to Home screen.
- **iPhone (Safari):** Share > Add to Home Screen.

Use the normal audio player when walking or travelling, because it is made for a locked screen.
Video usually stops when the screen locks.

## Get notifications

1. Install the free **ntfy** app (Play Store or App Store) and allow its notifications.
2. Think of a channel name nobody could guess, such as `news-` plus random letters and numbers.
   Anyone who knows the name can read the channel or post to it, so don't share it or put it in these files.
3. In ntfy, tap **+** and subscribe to that name.
4. On GitHub: **Settings > Secrets and variables > Actions > New repository secret**.
   Name: `NTFY_TOPIC`. Value: your channel name.
5. Test it with **Actions > Bulletin > Run workflow**.

## When bulletins arrive

Notifications come at 1 pm and 9 pm India time. The morning bulletin is made too, without a notification. Builds start about 50 minutes earlier, because
GitHub sometimes starts them late. If one is very late, the notification comes when it is ready.
The morning bulletin uses news published since 8 pm the night before. The others use only news from that day.
Refreshing the app shows the newest finished bulletin; it does not collect news itself.
To make one immediately: **Actions > Bulletin > Run workflow**.

## Change things

Everything is in `config.py`: length, voices, number of stories per section, the topics that
matter more to you, and the words that block a story. Build times are in `.github/workflows/bulletin.yml`.

## Try it on this computer

```
pip install -r requirements.txt
python build.py
python serve.py
```

Then open http://localhost:8000.

## If it stops working

Run `python news.py` to see whether each newspaper feed is being read, and how new its stories are.

Open the **Actions** tab and click the newest red run to see which step failed.

- **Too few stories:** the newspapers' feeds were down or their addresses changed. Update `FEEDS` in `config.py`.
- **Voice errors:** the main voice is a free Microsoft service with no guarantee. If it fails, a backup Google voice is used.
- **No new runs at all:** open the Bulletin workflow in the Actions tab and choose "Enable workflow".

The news and photos belong to their publishers; photos load directly from the newspapers' websites. This is for personal use, and every story links to the original.
