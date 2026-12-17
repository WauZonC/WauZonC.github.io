import { writeFile } from 'node:fs/promises';

// Save aggregate public counts only. Leave the last snapshot intact on errors.
const response = await fetch('https://github.com/users/WauZonC/contributions', {
  signal: AbortSignal.timeout(12000),
  headers: { 'Accept-Language': 'en' },
});
if (!response.ok) throw Error('Contribution calendar HTTP ' + response.status);
const html = await response.text();
const tips = new Map();
for (const [, id, count] of html.matchAll(/<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contributions?\b/gi)) {
  tips.set(id, count === 'No' ? 0 : Number(count.replaceAll(',', '')));
}
const days = [];
for (const [tag] of html.matchAll(/<td\b[^>]*data-date="[^"]+"[^>]*>/g)) {
  const id = tag.match(/\bid="([^"]+)"/)?.[1];
  const date = tag.match(/data-date="(\d{4}-\d\d-\d\d)"/)?.[1];
  const count = tips.get(id);
  if (!date || !Number.isInteger(count)) throw Error('Unexpected calendar markup');
  days.push({date, count});
}
days.sort((a, b) => a.date.localeCompare(b.date));
if (days.length < 350 || days.some(({date}, i) => Date.parse(date) !== Date.parse(days[0].date) + 86400000 * i)) {
  throw Error('Incomplete contribution calendar');
}
const snapshot = { start: days[0].date, counts: days.map(day => day.count) };
await writeFile(new URL('../src/contributions.json', import.meta.url), JSON.stringify(snapshot) + '\n');
console.log(days.length, 'days through', days.at(-1).date);
