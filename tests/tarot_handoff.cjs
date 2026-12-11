// Exercise the shipped browser script with just the DOM needed for its handoff.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const script = fs.readFileSync(process.argv[2], "utf8");
const readings = fs.readFileSync(path.join(path.dirname(process.argv[2]), "tarot-readings.js"), "utf8");
const origin = "http://127.0.0.1:8080";
const id = "00112233-4455-6677-8899-aabbccddeeff";
const chat = origin + "/c/" + id;
const key = "chat-input-" + id;

function page(referrer, drafts = {}, frame = {}) {
  const storage = new Map(Object.entries(drafts));
  const navigations = [];
  const messages = [];
  const timers = new Map();
  let nextTimer = 0;
  const elements = new Map();
  const listeners = () => ({
    events: new Map(),
    addEventListener(type, callback) { this.events.set(type, callback); },
    fire(type, data = {}) { return this.events.get(type)?.(data); },
  });
  const element = () => ({
    ...listeners(), attributes: {}, setAttribute(k, v) { this.attributes[k] = v; },
    removeAttribute(k) { delete this.attributes[k]; }, querySelector: () => null,
    classList: { values: new Set(), add(k) { this.values.add(k); },
      remove(k) { this.values.delete(k); }, contains(k) { return this.values.has(k); } },
    focus() {}, select() {}, dataset: {}, children: [],
    get firstElementChild() { return this.children[0]; },
    append(...nodes) {
      for (const node of nodes) { this.children.push(node); node.parentElement = this; }
    },
    replaceChildren() { for (const node of this.children) node.parentElement = null; this.children = []; },
    style: { setProperty() {} },
    getBoundingClientRect: () => ({ top: 0, left: 0, width: 30, height: 40 }),
    getContext: () => null,
    click() {
      if (this.href) navigations.push({ url: this.href, target: this.target, rel: this.rel });
      else if (!this.disabled) return this.fire("click");
    },
  });
  const nav = new URL("/?model=wanfeng", origin);
  nav.firstChild = {};
  const backs = [element(), element(), element()];
  const deck = element();
  deck.querySelectorAll = () => backs;
  elements.set("deck", deck);
  const location = { origin, search: frame.search ?? "", assign(url) { navigations.push({ url }); } };
  const window = {
    ...listeners(), location, matchMedia: () => ({ matches: frame.reducedMotion ?? true }),
    setTimeout(callback) { timers.set(++nextTimer, callback); return nextTimer; },
    clearTimeout(id) { timers.delete(id); },
  };
  const host = {
    get location() {
      if (frame.foreign) throw Error("Blocked a frame with a different origin");
      return location;
    },
    postMessage(data, target) { messages.push({ data, target }); },
  };
  window.parent = frame.parent ? host : window;
  const context = vm.createContext({
    URL, URLSearchParams, location, window, getComputedStyle: () => ({ transform: "none" }),
    DOMMatrixReadOnly: class { a = 1; b = 0; },
    history: { state: null, replaceState(state) { this.state = state; } },
    sessionStorage: { getItem: k => storage.get(k) ?? null, setItem: (k,v) => storage.set(k,v) },
    document: { ...listeners(), body: element(), referrer, querySelector: () => nav, createElement: element,
      getElementById(id) {
        if (!elements.has(id)) elements.set(id, element());
        return elements.get(id);
      },
    },
  });
  vm.runInContext(readings, context);
  vm.runInContext(script, context);
  return { nav, storage, navigations, elements, messages, backs, document: context.document,
    cards: vm.runInContext("cards", context), compose: context.composeTarotReading,
    scenes: vm.runInContext("tarotScenes", context),
    carryCard() { vm.runInContext("activeCard = cards[0]; openChat();", context); },
    hand() { return vm.runInContext("spread", context); },
    resume(source = host, from = origin) {
      window.fire("message", { data: { type: "wanfeng-tarot:resume" }, source, origin: from });
    },
    reply(ok, source = host, from = origin) {
      window.fire("message", { data: { type: "wanfeng-tarot:result", ok }, source, origin: from });
    },
    turnResult(id, status, source = host, from = origin) {
      window.fire("message", { data: { type: "wanfeng-tarot:turn-result", id, status }, source, origin: from });
    },
    expire() { for (const callback of timers.values()) callback(); },
  };
}

// The table's words reach the model as the person's message, so they keep 晚风's plain
// voice: a picture of what this deck shows and a usual theme, with no advice, no
// lines for the person to agree with, and no em dashes.
const copy = page("");
assert.equal(copy.cards.length, 22);
for (const card of copy.cards) {
  assert(card.picture && card.meaning && !("phrases" in card), card.name);
  for (const text of [card.picture, card.meaning]) assert(!/[你—。]/.test(text), text);
}
assert.equal(Object.keys(copy.scenes).length, 22);
for (const [name, scene] of Object.entries(copy.scenes)) {
  // One person carries every story: 「有个人」 opens it and 「那人」 takes the last step.
  assert(scene.opening.startsWith("有个人") && scene.step.startsWith("那人"), name);
  assert(Object.values(scene).every(text => !/[你—]/.test(text)), name);
}

const original = { prompt: "这句还没发", files: [{ id: "my-file" }], selectedSkillIds: ["hold-space"] };
const saved = page(chat, { [key]: JSON.stringify(original) });
saved.carryCard();
saved.carryCard();
const restored = JSON.parse(saved.storage.get(key));
assert.ok(restored.prompt.startsWith(original.prompt + "\n\n【晚风塔罗】"));
assert.equal(restored.prompt.split("【晚风塔罗】").length, 2);
assert(restored.prompt.endsWith("\n牌名：愚人\n画面：两座山，一条弯弯的小路，天上一个太阳\n"
  + "牌义：刚出发，前面的路还没看清\n想听晚风聊聊这张牌。"));
assert.deepEqual({ ...restored, prompt: original.prompt }, original);
assert.ok(saved.navigations.every(n => n.url === chat));

for (const from of ["", origin + "/", "https://example.org/c/" + id, origin + "/shared/" + id]) {
  const home = page(from);
  home.carryCard();
  const url = new URL(home.navigations[0].url);
  assert.equal(url.origin + url.pathname, origin + "/");
  assert.equal(url.searchParams.get("model"), "wanfeng");
  assert.ok(url.searchParams.get("q").startsWith("【晚风塔罗】"));
  assert.equal(home.storage.size, 0);
}
const unsent = JSON.stringify(original);
const home = page(origin + "/", { "chat-input": unsent });
home.carryCard();
assert.equal(home.navigations[0].target, "_blank");
assert.equal(home.navigations[0].rel, "noopener");
assert.ok(new URL(home.navigations[0].url).searchParams.get("q"));
assert.equal(home.storage.get("chat-input"), unsent);

for (const bad of ["bad JSON", JSON.stringify({ prompt: "字".repeat(4999) })]) {
  const fallback = page(chat, { [key]: bad });
  fallback.carryCard();
  assert.equal(fallback.navigations.length, 0);
  assert.equal(fallback.storage.get(key), bad);
  assert.equal(fallback.elements.get("manual-handoff").hidden, false);
  assert.ok(fallback.elements.get("card-text").value.startsWith("【晚风塔罗】"));
  assert.equal(fallback.nav.href, chat);
}

const frame = { search: "?embedded=1", parent: true };
const game = page(chat, { [key]: unsent }, frame);
assert.equal(game.nav.hidden, true);
assert.equal(game.elements.get("close-game").hidden, false);
assert.equal(game.elements.get("chat-label").textContent, "带回这段聊天");
const again = game.elements.get("again");
const choose = game.elements.get("chat");
const untouched = game.hand();
game.resume();
assert.equal(game.hand(), untouched);
let last;
for (let cycle = 0; cycle < 2; cycle++) {
  const seen = new Set();
  for (let index = 0; index < 22; index++) {
    const available = game.backs.filter(button => !button.hidden);
    assert.equal(available.length, Math.min(3, 22 - index));
    available.at(-1).click();
    const name = game.elements.get("card-name").textContent;
    assert.ok(name && name !== last && !seen.has(name));
    seen.add(name);
    last = name;
    if (index % 2 === 0) {
      game.resume({}, origin);
      game.resume(undefined, "https://example.org");
      assert.equal(game.elements.get("result").hidden, false);
      game.resume();
      assert.equal(game.elements.get("result").hidden, true);
    } else {
      again.click();
    }
  }
  assert.equal(seen.size, 22);
}
assert.equal(game.messages.length, 0);
game.backs[0].click();
choose.click();
choose.click();
assert.equal(game.messages.length, 1);
assert.equal(game.messages[0].target, origin);
assert.equal(game.messages[0].data.type, "wanfeng-tarot:choose");
assert.ok(game.messages[0].data.text.startsWith("【晚风塔罗】"));
assert.ok(game.messages[0].data.text.includes(game.elements.get("card-name").textContent));
game.reply(false, {}, origin);
game.reply(false, undefined, "https://example.org");
assert.equal(choose.disabled, true);
game.reply(false);
assert.equal(game.elements.get("manual-handoff").hidden, false);
assert.equal(game.elements.get("card-text").value, game.messages[0].data.text);
assert.equal(choose.disabled, false);
choose.click();
game.expire();
assert.equal(choose.disabled, false);
choose.click();
game.reply(true);
assert.equal(choose.disabled, false);
assert.equal(game.storage.get(key), unsent);
assert.equal(game.navigations.length, 0);
game.elements.get("close-game").click();
game.document.fire("keydown", { key: "Escape", preventDefault() {} });
assert.equal(game.messages.at(-1).data.type, "wanfeng-tarot:close");
assert.equal(game.messages.at(-2).data.type, "wanfeng-tarot:close");

for (const standalone of [{ ...frame, foreign: true }, { ...frame, parent: false }, { parent: true }]) {
  const direct = page("", {}, standalone);
  direct.carryCard();
  assert.equal(direct.messages.length, 0);
  assert.equal(direct.navigations.length, 1);
}

// Draw the compass across a shoe boundary, flipping positions out of order.
// Position order in the story/draft must not depend on which card was clicked first.
const mixed = page(chat, { [key]: unsent }, frame);
const el = id => mixed.elements.get(id);
// Cycle every card through every narrative position. Changing the card in any
// one position, or reversing two positions, must change the resulting story.
for (const [id, size] of [["river", 3], ["compass", 4]]) {
  const deck = mixed.cards;
  assert.equal(deck.length, 22);
  for (let start = 0; start < deck.length; start++) {
    const ordered = Array.from({length: size}, (_, i) => deck[(start + i) % deck.length]);
    const tale = mixed.compose(id, ordered);
    assert(tale.length > 20 && /[。！？]$/.test(tale) && !/undefined|null/.test(tale));
    for (let i = 0; i < size; i++) {
      const replaced = [...ordered];
      replaced[i] = deck[(start + size) % deck.length];
      assert.notEqual(tale, mixed.compose(id, replaced));
    }
    [ordered[0], ordered[1]] = [ordered[1], ordered[0]];
    assert.notEqual(tale, mixed.compose(id, ordered));
  }
}
const firstShoe = [];
for (let i = 0; i < 20; i++) {
  mixed.backs[0].click();
  firstShoe.push(el("card-name").textContent);
  el("again").click();
}
el("layout-compass").click();
const slots = el("layout-board").children;
assert.equal(slots.length, 4);
const names = [];
for (const index of [2, 0, 3, 1]) {
  slots[index].click();
  const detail = el("layout-detail-title").textContent;
  names[index] = detail.split(" · ")[1];
  const count = el("deck-count").textContent;
  slots[index].click();
  assert.equal(el("deck-count").textContent, count);
  mixed.resume();
  assert.equal(el("layout-detail-title").textContent, detail);
  if (index !== 1) {
    assert.equal(el("result").hidden, true);
    el("layout-river").click();
    assert.equal(el("layout-board").dataset.layout, "compass");
    el("chat").click();
    assert.equal(mixed.messages.length, 0);
  }
}
assert.equal(new Set([...firstShoe, names[2], names[0]]).size, 22);
assert.equal(new Set(names).size, 4);
assert.equal(el("result").hidden, false);
assert(el("layout-combination").textContent);
const combo = el("layout-combination").textContent;
slots[2].click();
assert(el("layout-detail-title").textContent.includes(names[2]));
assert.equal(el("layout-combination").textContent, combo);
el("options").children[2].click();
el("chat").click();
const group = mixed.messages.at(-1).data.text;
assert.equal(group.split("【晚风塔罗】").length, 2);
assert(group.includes("牌阵：心事罗盘") && group.includes("合读：" + combo));
assert(group.includes("共读方式：一起读成故事") && group.endsWith("想听晚风聊聊这组牌。"));
assert(group.includes("我想聊的牌位：卡住的地方 · " + names[2]));
const positions = ["放不下的事", "手边的支持", "卡住的地方", "可以试的一步"];
const orderedLines = group.split("\n").slice(2, 6);
orderedLines.forEach((line, i) => assert(line.startsWith(positions[i] + "：" + names[i] + "。")));
assert(orderedLines.every(line => /。画面：[^；]+；牌义：[^。]+。$/.test(line)));
assert(group.length <= 1500, "native composer handoff limit");
mixed.reply(false);
assert.equal(el("card-text").value, group);
el("story-direct").checked = true;
el("chat").click();
assert(mixed.messages.at(-1).data.text.includes("共读方式：直接听故事"));
mixed.reply(true);
mixed.resume();
assert.equal(el("result").hidden, false);
assert.equal(el("layout-combination").textContent, combo);
assert.equal(mixed.storage.get(key), unsent);

const nextShoe = [names[3], names[1]];
el("layout-single").click();
for (let i = 0; i < 20; i++) {
  mixed.backs[0].click();
  nextShoe.push(el("card-name").textContent);
  el("again").click();
}
assert.equal(new Set(nextShoe).size, 22);
el("layout-river").click();
assert.equal(el("layout-board").children.length, 3);
el("layout-board").children[2].click();
el("layout-reset").click();
assert.equal(el("layout-detail").hidden, true);
assert.equal(el("layout-compass").disabled, false);
for (const slot of el("layout-board").children) slot.click();
assert(el("layout-combination").textContent);
el("again").click();
assert.equal(el("result").hidden, true);
assert.equal(el("layout-combination").textContent, "");

// Standalone hosts receive the same complete ordered layout in an editable draft.
const directSpread = page(chat, { [key]: JSON.stringify(original) });
directSpread.elements.get("layout-river").click();
for (const slot of directSpread.elements.get("layout-board").children) slot.click();
directSpread.elements.get("chat").click();
const savedSpread = JSON.parse(directSpread.storage.get(key));
assert.deepEqual(savedSpread.files, original.files);
assert(savedSpread.prompt.startsWith(original.prompt + "\n\n【晚风塔罗】\n牌阵：时间之河"));
assert(savedSpread.prompt.endsWith("想听晚风聊聊这组牌。"));
assert.equal(directSpread.navigations[0].url, chat);

async function testReopenDuringRedraw() {
  const table = page(chat, {}, { ...frame, reducedMotion: false });
  let cancelled = false;
  let finish;
  table.elements.get("face").animate = () => ({
    finished: new Promise(resolve => { finish = resolve; }),
    cancel() { cancelled = true; },
  });
  table.backs[0].click();
  const animation = table.elements.get("again").click();
  table.resume();
  assert.equal(cancelled, true);
  table.backs[0].click();
  finish();
  await animation;
  assert.equal(table.elements.get("result").hidden, false);
  assert.equal(table.elements.get("deck-count").textContent, "已翻 2 / 22");
  assert.equal(table.messages.length, 0);
}
testReopenDuringRedraw().catch(error => { console.error(error); process.exitCode = 1; });

const liveFrame = {search: "?embedded=1&live=1", parent: true};
const liveGame = page(chat, {}, liveFrame);
const control = id => liveGame.elements.get(id);
const liveSlots = control("layout-board").children;
assert.equal(control("layout-board").dataset.layout, "river");
assert.equal(liveGame.messages.length, 0);
liveSlots[1].click();
const firstTurn = liveGame.messages[0];
assert.equal(firstTurn.target, origin);
assert.equal(firstTurn.data.type, "wanfeng-tarot:turn");
assert(firstTurn.data.text.startsWith("【晚风塔罗】\n玩法：边抽边聊\n牌阵：时间之河\n刚翻开：此刻 · "));
assert(firstTurn.data.text.endsWith("接着刚才的话聊聊这张牌。"));
assert(!firstTurn.data.text.includes("下一步") && !firstTurn.data.text.includes("来时的路"));
liveGame.turnResult("wrong-id", "sent");
liveGame.turnResult(firstTurn.data.id, "sent", {}, origin);
liveGame.turnResult(firstTurn.data.id, "sent", undefined, "https://example.org");
liveSlots[0].click();
assert.equal(liveGame.messages.length, 1);
liveGame.turnResult(firstTurn.data.id, "busy");
assert.equal(control("live-retry").hidden, false);
control("live-retry").click();
control("live-retry").click();
assert.equal(liveGame.messages.length, 2);
assert.deepEqual(liveGame.messages[1], firstTurn);
liveGame.expire();
assert.equal(control("live-retry").hidden, false);
liveGame.turnResult(firstTurn.data.id, "sent"); // A late successful acknowledgement.
assert.equal(control("live-retry").hidden, true);
liveSlots[1].click();
liveGame.resume();
assert.equal(liveGame.messages.length, 2);
const firstName = control("layout-detail-title").textContent;
liveSlots[2].click();
const secondTurn = liveGame.messages.at(-1).data;
assert.notEqual(secondTurn.id, firstTurn.data.id);
assert(secondTurn.text.includes("本局进度：2/3\n桌上已翻：" + firstName + "、下一步 · "));
liveGame.turnResult(firstTurn.data.id, "error"); // A stale reply cannot unlock this card.
assert.equal(control("live-retry").hidden, true);
liveGame.turnResult(secondTurn.id, "draft");
assert(control("live-status").textContent.includes("输入框"));
liveSlots[0].click();
assert(liveGame.messages.at(-1).data.text.includes("本局进度：3/3\n桌上已翻：来时的路 · "));
assert.equal(control("layout-combination").hidden, true);
liveGame.turnResult(liveGame.messages.at(-1).data.id, "sent");
control("chat").click();
control("again").click();
control("layout-single").click();
assert.equal(liveGame.messages.length, 4);
liveGame.backs[0].click();
const singleTurn = liveGame.messages.at(-1).data;
assert(singleTurn.text.includes("牌阵：单牌\n刚翻开：这一张 · "));
liveGame.turnResult(singleTurn.id, "sent");
liveGame.resume();
liveGame.backs[0].click();
assert.equal(liveGame.messages.length, 5);
assert.equal(liveGame.navigations.length, 0);

for (const untrusted of [{...liveFrame, foreign:true}, {...liveFrame, parent:false}]) {
  const table = page(chat, {}, untrusted);
  table.backs[0].click();
  assert.equal(table.messages.length, 0);
  assert.equal(table.elements.get("enter-live").textContent, "去聊天开新局");
  assert.equal(table.elements.get("enter-live").href, "/c/" + id + "?tarot=1");
}

// A live round reads like a sitting with a reader: the question first, then each
// flip carries it, and the person decides when to read the spread together or stop.
const question = "两张演唱会的票，要不要一个人去";
const roundGame = page(chat, {}, liveFrame);
const round = id => roundGame.elements.get(id);
const sent = () => roundGame.messages.at(-1).data;
assert.equal(round("live-ask").hidden, false);
assert.equal(round("live-ask-send").disabled, true);
round("live-question").value = "   ";
round("live-question").fire("input");
assert.equal(round("live-ask-send").disabled, true);
round("live-ask").fire("submit", { preventDefault() {} });
assert.equal(roundGame.messages.length, 0);
round("live-question").value = " " + question + " ";
round("live-question").fire("input");
assert.equal(round("live-ask-send").disabled, false);
round("live-ask").fire("submit", { preventDefault() {} });
const asked = sent();
assert.equal(asked.text, "【晚风塔罗】\n想问的事：" + question + "\n玩法：边抽边聊\n想带着这件事翻牌。");
assert.equal(round("live-ask").hidden, true);
assert.equal(round("live-question-shown").textContent, "这局想问：" + question);
round("layout-board").children[0].click(); // Waits until the question has reached the chat.
assert.equal(roundGame.messages.length, 1);
roundGame.turnResult(asked.id, "sent");
assert(round("live-status").textContent.includes("说给晚风了"));
const flips = [];
for (const index of [1, 0, 2]) {
  assert.equal(round("live-together").hidden, true);
  assert.equal(round("live-close").hidden, true);
  round("layout-board").children[index].click();
  flips.push(sent());
  assert(sent().text.startsWith("【晚风塔罗】\n想问的事：" + question + "\n玩法：边抽边聊\n牌阵：时间之河\n刚翻开："));
  assert(/\n画面：[^\n]+\n牌义：[^\n]+\n本局进度：\d\/3\n桌上已翻：/.test(sent().text));
  roundGame.turnResult(sent().id, "sent");
}
assert.equal(round("again").hidden, true);
assert.equal(round("live-together").hidden, false);
assert.equal(round("live-close").hidden, false);
round("live-together").click();
const together = sent();
assert.match(together.text, new RegExp("^【晚风塔罗】\\n想问的事：" + question + "\\n玩法：边抽边聊\\n牌阵：时间之河\\n"
  + "桌上已翻：来时的路 · \\S+、此刻 · \\S+、下一步 · \\S+\\n把这几张连起来看看。$"));
round("live-close").click(); // Waits for the reading together.
assert.equal(roundGame.messages.length, 5);
roundGame.turnResult(together.id, "sent");
assert.equal(round("live-together").hidden, true);
round("live-close").click();
const closing = sent();
assert.equal(closing.text, together.text.replace("把这几张连起来看看。", "这局先到这儿。"));
roundGame.turnResult(closing.id, "busy"); // A reply still streaming keeps the round as it is.
assert.equal(round("live-retry").hidden, false);
assert.equal(round("live-ask").hidden, true);
round("live-retry").click();
assert.deepEqual(sent(), closing);
roundGame.turnResult(closing.id, "sent");
assert(round("live-status").textContent.includes("这局收好了"));
assert.equal(round("live-ask").hidden, false);
assert.equal(round("live-question").value, "");
assert.equal(round("live-question-shown").hidden, true);
assert.equal(round("live-close").hidden, true);
assert([...round("layout-board").children].every(slot => !slot.classList.contains("is-revealed")));
// The next round asks afresh. A question typed but not sent still goes with the first card.
round("live-question").value = "要不要\n  给她回消息";
round("layout-board").children[2].click();
const typed = sent();
assert(typed.text.startsWith("【晚风塔罗】\n想问的事：要不要 给她回消息\n玩法：边抽边聊\n牌阵：时间之河\n刚翻开：下一步 · "));
assert(typed.text.endsWith("本局进度：1/3\n桌上已翻：下一步 · " + typed.text.split("刚翻开：下一步 · ")[1].split("\n")[0]
  + "\n接着刚才的话聊聊这张牌。"));
assert.equal(round("live-ask").hidden, true);

// A single card closes the same way, without a reading together. A closing left in
// the draft still opens a new round on the table.
const singleTable = page(chat, {}, liveFrame);
const single = id => singleTable.elements.get(id);
single("layout-single").click();
singleTable.backs[1].click();
const singleFlip = singleTable.messages.at(-1).data;
assert(singleFlip.text.startsWith("【晚风塔罗】\n玩法：边抽边聊\n牌阵：单牌\n刚翻开：这一张 · "));
singleTable.turnResult(singleFlip.id, "sent");
assert.equal(single("live-together").hidden, true);
assert.equal(single("live-close").hidden, false);
assert.equal(single("again").hidden, false);
single("live-close").click();
const singleClose = singleTable.messages.at(-1).data;
assert.equal(singleClose.text, "【晚风塔罗】\n玩法：边抽边聊\n牌阵：单牌\n桌上已翻：这一张 · "
  + single("card-name").textContent + "\n这局先到这儿。");
singleTable.turnResult(singleClose.id, "draft");
assert(single("live-status").textContent.includes("输入框"));
assert.equal(single("live-ask").hidden, false);
assert.equal(single("live-close").hidden, true);

// The chat folds exactly what the live table writes into a one-line caption.
async function testCaptions() {
  // A data: URL is always loaded as a module, whatever package.json the folder sits under.
  const source = fs.readFileSync(path.join(path.dirname(process.argv[2]), "chat-draw-turns.js"));
  const { liveCaption } = await import("data:text/javascript;base64," + source.toString("base64"));
  const caption = text => liveCaption(text.split("\n").map(line => line.trim()).filter(Boolean));
  const written = [asked, ...flips, together, closing, typed, singleFlip, singleClose, ...liveGame.messages.map(m => m.data)];
  for (const { text } of written) assert(caption(text), text);
  assert.equal(caption(asked.text), "想问：" + question);
  assert.match(caption(flips[0].text), /^翻到 \S+ · 此刻　时间之河 1\/3$/);
  assert.equal(caption(together.text), "连起来看看　时间之河");
  assert.equal(caption(closing.text), "这局到这儿　时间之河");
  assert.equal(caption(singleClose.text), "这局到这儿　单牌");
  // Anything the table never writes stays in full view.
  for (const text of [
    "【晚风塔罗】\n玩法：边抽边聊\n想带着这件事翻牌。",
    asked.text + "\n我再补一句",
    asked.text.replace("想带着这件事翻牌。", "想听晚风聊聊这张牌。"),
    "我先说一句\n" + flips[0].text,
    flips[0].text.replace("画面：", "牌语："),
    flips[0].text.replace("本局进度：1/3", "本局进度：2/3"),
    together.text.replace(/、下一步 · \S+/, ""),
    together.text.replace("牌阵：时间之河", "牌阵：单牌"),
    closing.text.replace(/桌上已翻：来时的路 · (\S+)、此刻 · (\S+)/, "桌上已翻：此刻 · $2、来时的路 · $1"),
  ]) assert.equal(caption(text), null, text);
}
testCaptions().catch(error => { console.error(error); process.exitCode = 1; });
