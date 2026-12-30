# WBF Commish Bot

Reminds the commissioners on Discord when the league reaches certain dates. Each reminder is sent once per season.

| When the league date is after | Reminder |
|---|---|
| February 5 | Update the schedule |
| April 15 | The draft should be starting soon |
| July 20 | Schedule the trade deadline sims |

It's a Cloudflare Worker that runs once a day at 7pm EST (8pm during daylight saving time). It reads the league
date from [StatsPlus](https://atl-01.statsplus.net/wbf/api/date/) and posts through a Discord webhook. Cloudflare
KV storage records which reminders have been sent. If a post fails, the bot tries again the next day.

## Changing it

- **Reminders:** edit the list at the top of `src/index.js`. Give each new one its own `id`, and don't change an
  `id` that's in use, or that reminder can be sent twice in a season.
- **Time of day:** edit `crons` in `wrangler.jsonc`. Times are in UTC.

Then deploy from this folder:

```sh
npx wrangler deploy
```

A new reminder whose date has already passed this season is sent at the next daily check.

## Testing

This sends real messages, so use a webhook in a private channel if you don't want to ping everyone.

1. Create `.dev.vars` in this folder. Git ignores it.

   ```
   DISCORD_WEBHOOK_URL="..."
   DISCORD_ROLE_ID="..."
   ```

2. Start the bot locally. Set `FIRST_SEASON` to the current league year or earlier.

   ```sh
   npx wrangler dev --test-scheduled --port 8798 --var FIRST_SEASON:2122
   ```

3. Trigger it from a second terminal:

   ```sh
   curl 'http://localhost:8798/__scheduled?cron=0+0+*+*+*'
   ```

It sends every reminder whose date has passed this league year. To run the test again, stop the bot and delete
`.wrangler/state`.

## Setting it up from scratch

1. In Discord, create a webhook in the channel to post in (Channel Settings → Integrations → Webhooks). Anyone
   with its URL can post there, so keep it out of git.
2. Turn on Developer Mode in Discord, then copy the ID of the role to ping (Server Settings → Roles).
3. Open Workers & Pages once in the Cloudflare dashboard. Schedules don't work on a new account until you do.
4. If you're using a different Cloudflare account, remove the `id` line under `kv_namespaces` in
   `wrangler.jsonc`. A new one is created when you deploy.
5. Deploy and add the two secrets:

   ```sh
   npx wrangler login
   npx wrangler deploy
   npx wrangler secret put DISCORD_WEBHOOK_URL
   npx wrangler secret put DISCORD_ROLE_ID
   ```

To move the messages to another channel in the same server, edit the webhook in Discord. To change the role, set
`DISCORD_ROLE_ID` again. Neither needs a new deploy.
