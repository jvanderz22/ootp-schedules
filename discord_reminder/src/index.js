// Posts Discord reminders to the commissioners, each once per season, when the league date passes a set day.
// Runs on the schedule in wrangler.jsonc. If anything fails, the next run tries again.

// To add a reminder, give it a new id, the league date (MM-DD) it should come after, and its text.
// Don't change an id once it's in use, or that reminder can post twice in a season.
const REMINDERS = [
  {
    id: 'schedule',
    after: '02-03',
    text: (season) => `Time to update the schedule: load \`wbf_schedule_${season}.lsdl\`.`,
  },
  {
    id: 'draft',
    after: '04-15',
    text: (season) => `The ${season} draft should be starting soon.`,
  },
  {
    id: 'trade-deadline',
    after: '07-20',
    text: () => 'Time to schedule the trade deadline sims.',
  },
];

export default {
  async scheduled(event, env) {
    const response = await fetch(env.DATE_URL);
    const date = (await response.text()).trim();
    if (!response.ok || !/^\d{4}-\d{2}-\d{2}$/.test(date)) {
      throw new Error(`Unexpected reply from StatsPlus (${response.status}): ${date.slice(0, 100)}`);
    }

    const season = Number(date.slice(0, 4));
    const passed = season < Number(env.FIRST_SEASON) ? [] : REMINDERS.filter(({ after }) => date.slice(5) > after);
    let sent = 0;
    const errors = [];
    for (const { id, text } of passed) {
      const key = `reminded-${id}-${season}`;
      try {
        if (await env.STATE.get(key)) continue;
        await post(env, `The league is at **${date}**. ${text(season)}`);
        await env.STATE.put(key, date);
        console.log(`Sent the ${id} reminder for ${season}.`);
        sent += 1;
      } catch (error) {
        errors.push(`${id}: ${error.message}`); // still try the others
      }
    }
    if (errors.length) throw new Error(errors.join('; '));
    if (!sent) console.log(`League date is ${date}, no reminder needed.`);
  },
};

async function post(env, text) {
  const response = await fetch(env.DISCORD_WEBHOOK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      username: 'WBF Commish Bot',
      content: `<@&${env.DISCORD_ROLE_ID}> ${text}`,
      allowed_mentions: { roles: [env.DISCORD_ROLE_ID] },
    }),
  });
  if (!response.ok) throw new Error(`Discord refused the reminder (${response.status}).`);
}
