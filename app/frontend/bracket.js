// The knockout bracket. A click on a team sends {match, team} back to the app.
const LEFT = [[74, 77, 73, 75, 83, 84, 81, 82], [89, 90, 93, 94], [97, 98]];
const RIGHT = [[76, 78, 79, 80, 86, 88, 85, 87], [91, 92, 95, 96], [99, 100]];
const SHORT = { "Bosnia and Herzegovina": "Bosnia", "South Korea": "S. Korea", "South Africa": "S. Africa", "United States": "USA", "Czech Republic": "Czech Rep.",
  "New Zealand": "N. Zealand", "Saudi Arabia": "Saudi A.", "Republic of Ireland": "Ireland", "Northern Ireland": "N. Ireland", "United Arab Emirates": "UAE",
  "North Macedonia": "N. Macedonia", "Trinidad and Tobago": "Trinidad", "Central African Republic": "CAR", "Equatorial Guinea": "Eq. Guinea" };
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };

export default function ({ data, parentElement, setTriggerValue }) {
  const root = parentElement.querySelector(".bracket"), old = root.scrollLeft;
  const games = Object.fromEntries(data.matches.map((m) => [m.match, m]));
  const focused = parentElement.activeElement?.dataset?.id ?? document.activeElement?.dataset?.id;
  const game = (n) => {
    const m = games[n], card = el("div", "game" + (m.picked ? " picked" : ""));
    card.title = `Match ${m.match}, ${m.city}, ${m.date}`;
    m.teams.forEach((t, i) => {
      const b = el("button", "side" + (m.winner === t ? " win" : "")), img = new Image(), chance = Math.round(100 * m.chances[i]);
      img.src = data.flags[t]; img.alt = "";
      b.type = "button";
      b.dataset.id = `${n}-${i}`;
      const chosen = m.picked && m.winner === t;
      b.setAttribute("aria-pressed", chosen);
      b.setAttribute("aria-label", `${t}, ${chance}% to win match ${n}. ${chosen ? "Your pick, press to undo" : "Press to pick"}`);
      b.append(img, el("span", "name", SHORT[t] ?? t), el("span", "pct", `${chance}%`));
      b.onclick = () => setTriggerValue("pick", { match: n, team: chosen ? null : t });
      card.append(b);
    });
    return card;
  };
  const column = (list, name, side) => { const c = el("div", `round ${side}`); c.append(el("h4", "", name)); const b = el("div", "games"); list.forEach((n) => { const w = el("div", "slot"); w.append(game(n)); b.append(w); }); c.append(b); return c; };
  const names = ["Round of 32", "Round of 16", "Quarter-finals"];
  const left = el("div", "half left"), right = el("div", "half right"), middle = el("div", "middle");
  LEFT.forEach((r, i) => left.append(column(r, names[i], "l")));
  [...RIGHT].reverse().forEach((r, i) => right.append(column(r, names[2 - i], "r")));
  const champion = games[104].winner, cup = el("div", "champion"), img = new Image();
  img.src = data.flags[champion]; img.alt = "";
  cup.append(el("small", "", games[104].picked ? "Your champion" : "Projected champion"), img, el("strong", "", champion));
  middle.append(cup, el("h4", "", "Final"), game(104), el("h4", "semis", "Semi-finals"), game(101), game(102));
  const board = el("div", "board");
  board.append(left, middle, right);
  root.replaceChildren(board);
  root.scrollLeft = parentElement._ready ? old : 0;
  parentElement._ready = true;
  if (focused) root.querySelector(`[data-id="${focused}"]`)?.focus({ preventScroll: true });
}
