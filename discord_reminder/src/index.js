// Posts one Discord reminder per season, once the league date passes February 3rd.
// Runs on the schedule in wrangler.jsonc. If anything fails, the next run tries again.

export default {
  async scheduled(event, env) {
    const response = await fetch(env.DATE_URL);
    const date = (await response.text()).trim();
    if (!response.ok || !/^\d{4}-\d{2}-\d{2}$/.test(date)) {
      throw new Error(`Unexpected reply from StatsPlus (${response.status}): ${date.slice(0, 100)}`);
    }

    const season = Number(date.slice(0, 4));
    const key = `reminded-${season}`;
    if (season < Number(env.FIRST_SEASON) || date.slice(5) <= env.REMIND_AFTER || await env.STATE.get(key)) {
      console.log(`League date is ${date}, no reminder needed.`);
      return;
    }

    const post = await fetch(env.DISCORD_WEBHOOK_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: 'WBF Commish Bot',
        content: `<@&${env.DISCORD_ROLE_ID}> The league is at **${date}**. Time to update the schedule: `
          + `load \`wbf_schedule_${season}.lsdl\`.\n`
          + `If that file isn't built yet, run \`python3 make_actuals.py --first ${season}\`.`,
        allowed_mentions: { roles: [env.DISCORD_ROLE_ID] },
      }),
    });
    if (!post.ok) throw new Error(`Discord refused the reminder (${post.status}).`);
    await env.STATE.put(key, date);
    console.log(`Reminded for ${season}.`);
  },
};
