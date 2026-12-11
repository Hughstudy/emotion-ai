"use strict";

// Each drawing uses a 100 × 100 coordinate space. The full deck stays in the browser.
// `picture` names what this deck actually shows, so a reading never borrows a
// different deck's imagery. `meaning` is the card's usual theme in plain words.
// Neither one gives advice or speaks for the person drawing.
const cards = [
  {
    numeral: "0", name: "愚人",
    picture: "两座山，一条弯弯的小路，天上一个太阳",
    meaning: "刚出发，前面的路还没看清",
    drawing: "M4 80L36 34 51 55 62 43 96 80 M24 50L36 34 43 44 38 43 34 48 31 45 M34 86Q72 66 50 63Q42 61 49 58 M71 26a8 8 0 1 0 16 0a8 8 0 1 0 -16 0",
  },
  {
    numeral: "I", name: "魔术师",
    picture: "一根魔杖，杖头一颗亮星，旁边一个无穷符号",
    meaning: "手边已经有的东西，和动手去做",
    drawing: "M23 77L70 24 76 29 29 82Z M65 29L71 34 M28 71L34 77 M75 8L76 14 82 15 76 17 75 23 73 17 67 15 73 14Z M34 26C20 8 11 30 24 32C35 34 39 13 49 22C58 34 44 38 34 26",
  },
  {
    numeral: "II", name: "女祭司",
    picture: "一弯月亮，底下一本摊开的书",
    meaning: "心里有数、还没说出口的事",
    drawing: "M60 13C32 15 34 48 58 50C43 58 25 50 24 33C22 17 40 4 60 13Z M12 64Q34 57 50 68Q65 56 88 62L86 83Q68 76 50 87Q32 78 15 84Z M50 68V87 M21 69Q33 65 43 71 M58 70Q68 64 79 67",
  },
  {
    numeral: "III", name: "皇后",
    picture: "一株麦穗",
    meaning: "照顾和被照顾，慢慢长起来的东西",
    drawing: "M40 89Q51 58 55 16 M48 67Q30 65 29 51Q42 52 48 67Z M51 55Q34 51 35 38Q48 40 51 55Z M53 42Q41 36 43 23Q53 27 53 42Z M54 31Q49 17 58 9Q64 21 54 31Z M53 46Q68 44 72 28Q57 31 53 46Z M50 60Q67 60 72 43Q55 48 50 60Z M46 75Q65 74 70 56Q51 63 46 75Z",
  },
  {
    numeral: "IV", name: "皇帝",
    picture: "两座尖尖的山，山脚一片平地",
    meaning: "规矩和边界，自己能拿主意的那部分",
    drawing: "M5 77L37 24 63 70 M46 51L61 28 94 78H5 M23 48L37 24 45 37 40 36 36 42 32 39Z M51 45L61 28 69 41 63 38 59 43 57 40 M24 81H73 M35 87H63",
  },
  {
    numeral: "V", name: "教皇",
    picture: "一把老钥匙",
    meaning: "别人教过的道理，和一直信着的东西",
    drawing: "M44 39L73 68 81 60 86 65 79 72 84 77 78 83 37 44 M49 32a17 17 0 1 1 -34 0a17 17 0 1 1 34 0 M38 32a6 6 0 1 1 -12 0a6 6 0 1 1 12 0",
  },
  {
    numeral: "VI", name: "恋人",
    picture: "两根带叶子的枝条，从两边伸过来碰在一起",
    meaning: "两个人之间的心意，和要做的选择",
    drawing: "M14 76Q47 68 62 26 M34 64Q19 59 20 46Q34 50 34 64Z M45 52Q36 39 40 31Q51 39 45 52Z M51 45Q67 45 73 33Q59 34 51 45Z M59 32Q54 17 66 12Q69 23 59 32Z M86 78Q66 64 61 49 M75 68Q89 64 87 54Q76 57 75 68Z M68 61Q55 61 52 52Q63 51 68 61Z",
  },
  {
    numeral: "VII", name: "战车",
    picture: "一只车轮，地上两道车辙",
    meaning: "往前走，方向握在自己手里",
    drawing: "M72 51a26 26 0 1 1 -52 0a26 26 0 1 1 52 0 M65 51a19 19 0 1 1 -38 0a19 19 0 1 1 38 0 M46 32V70 M27 51H65 M32 37L60 65 M32 65L60 37 M68 64L92 29 M72 71L94 39 M21 81H77 M31 87H65",
  },
  {
    numeral: "VIII", name: "力量",
    picture: "一朵花，花茎弯着",
    meaning: "不靠硬撑的那种力气",
    drawing: "M39 86Q55 65 50 43 M49 68Q35 68 28 55Q43 54 49 68Z M50 59Q67 57 71 45Q55 45 50 59Z M50 25C37 4 24 22 38 32C14 33 23 53 41 41C34 64 57 66 55 44C67 61 85 43 64 35C86 25 68 8 58 25C63 5 42 5 50 25Z M59 34a7 7 0 1 1 -14 0a7 7 0 1 1 14 0",
  },
  {
    numeral: "IX", name: "隐士",
    picture: "一盏提灯，里面一小簇火苗",
    meaning: "一个人静下来，慢慢往里找",
    drawing: "M29 34L35 26H65L71 34 64 73H36Z M33 34H67 M40 26Q38 8 50 8Q63 8 60 26 M37 74H64L68 80H32Z M44 38L46 68H55L57 38 M50 44Q38 62 50 63Q60 60 50 44Z M22 45L13 42 M74 45L84 41",
  },
  {
    numeral: "X", name: "命运之轮",
    picture: "一个圆轮，八根辐条",
    meaning: "事情在变，有起也有落",
    drawing: "M82 50a32 32 0 1 1 -64 0a32 32 0 1 1 64 0 M76 50a26 26 0 1 1 -52 0a26 26 0 1 1 52 0 M57 50a7 7 0 1 1 -14 0a7 7 0 1 1 14 0 M50 24V43 M50 57V76 M24 50H43 M57 50H76 M31 31L45 45 M55 55L69 69 M31 69L45 55 M55 45L69 31",
  },
  {
    numeral: "XI", name: "正义",
    picture: "一架天平，两边各挂一只秤盘",
    meaning: "公平，各人担各人那一份",
    drawing: "M50 18V79 M34 82H66 M22 29L78 24 M24 30L13 55H36Z M76 26L66 50H88Z M13 55Q24 70 36 55 M66 50Q77 65 88 50 M54 17a4 4 0 1 1 -8 0a4 4 0 1 1 8 0",
  },
  {
    numeral: "XII", name: "倒吊人",
    picture: "一根横着的枝条，底下倒挂着一片叶子",
    meaning: "停下来，换个角度看",
    drawing: "M13 24Q48 29 84 16 M52 23Q45 34 50 43 M50 39Q68 46 69 61Q66 75 54 87Q49 72 41 65Q33 52 50 39Z M50 41Q58 64 54 84 M53 52L61 49 M55 61L63 56 M55 65L46 59 M54 73L61 66",
  },
  {
    numeral: "XIII", name: "死神",
    picture: "一片落在地上的大叶子",
    meaning: "一段结束了，另一段在开始",
    drawing: "M25 77Q39 62 60 44Q71 36 81 17 M29 71Q18 43 46 29Q66 28 81 17Q81 47 61 61Q49 70 29 71Z M41 59L35 44 M51 51L48 35 M56 45L69 41 M37 64L54 62 M17 85Q41 80 58 86 M65 84L79 85",
  },
  {
    numeral: "XIV", name: "节制",
    picture: "两只杯子，水从一只倒进另一只",
    meaning: "慢慢调，两头都顾着",
    drawing: "M12 43L43 30 44 38Q44 50 34 54Q19 58 12 43Z M32 55L35 64 M28 68L42 62 M42 37Q60 39 64 58 M46 34Q64 36 69 57 M54 59H85Q84 74 70 74Q57 74 54 59Z M70 75V83 M62 85H78",
  },
  {
    numeral: "XV", name: "恶魔",
    picture: "两节扣在一起的铁环",
    meaning: "被什么拴着，放不下",
    drawing: "M59 27L67 19Q78 8 86 17Q94 25 84 36L66 54Q56 63 47 54 M54 45Q50 40 56 34L72 18 M43 69L33 80Q22 91 13 82Q5 74 15 64L34 45Q45 36 54 44 M47 54Q51 59 44 65L27 81 M40 61L62 39",
  },
  {
    numeral: "XVI", name: "高塔",
    picture: "一座小塔，塔顶上方一道闪电",
    meaning: "原来的样子突然被打乱",
    drawing: "M22 82H79 M30 81L35 41H64L71 81 M33 41L30 28 38 29 40 35 47 34 46 25 54 25 55 34 61 33 62 27 69 26 66 41Z M45 81V67Q50 59 55 67V81 M43 49V55 M58 49V55 M68 7L55 18 64 17 57 24 M17 23L25 31",
  },
  {
    numeral: "XVII", name: "星星",
    picture: "一颗大星星，底下一片水",
    meaning: "还有盼头，人在慢慢缓过来",
    drawing: "M50 13L54 31 69 23 60 40 80 43 60 48 69 64 54 55 50 74 45 55 30 64 38 48 20 43 39 39 31 24 45 32Z M50 26V59 M35 43H65 M18 81Q34 75 49 81T82 81 M29 88Q39 85 49 87T71 87",
  },
  {
    numeral: "XVIII", name: "月亮",
    picture: "一弯月亮和一颗小星，底下是水波",
    meaning: "看不清、心里发慌的时候",
    drawing: "M62 13C36 23 38 58 65 63C44 76 18 63 18 39C18 20 39 7 62 13Z M75 24L77 31 84 33 77 35 75 42 73 35 66 33 73 31Z M14 81Q30 74 48 80T84 78 M23 88Q40 83 52 87T75 86",
  },
  {
    numeral: "XIX", name: "太阳",
    picture: "一个太阳，四周一圈光",
    meaning: "高兴、暖和、敞亮",
    drawing: "M69 49a19 19 0 1 1 -38 0a19 19 0 1 1 38 0 M50 10V24 M50 75V89 M11 49H25 M75 49H89 M22 21L32 31 M68 67L78 77 M22 77L32 67 M68 31L78 21 M34 13L39 25 M61 73L66 85 M15 64L27 59 M73 39L85 34 M15 34L26 39 M74 59L86 64 M34 85L39 74 M61 25L66 13",
  },
  {
    numeral: "XX", name: "审判",
    picture: "一口正在响的钟",
    meaning: "回头看，被一声叫醒",
    drawing: "M24 66Q34 55 33 38Q33 23 49 21Q68 22 69 39Q68 54 77 66Z M43 67Q50 83 57 67 M47 19Q46 12 50 11Q55 11 54 20 M21 37Q18 47 20 53 M13 34Q9 47 12 57 M79 35Q84 45 81 53 M87 32Q93 45 89 57",
  },
  {
    numeral: "XXI", name: "世界",
    picture: "一圈枝叶编成的环，中间一颗星",
    meaning: "一段路走完了",
    drawing: "M52 86Q20 72 23 44Q23 26 38 16 M49 86Q82 72 78 43Q77 26 62 16 M33 73Q19 71 15 59Q29 62 33 73Z M25 58Q13 53 14 41Q24 48 25 58Z M25 39Q17 30 23 22Q29 31 25 39Z M31 27Q30 16 41 11Q39 22 31 27Z M66 73Q82 69 87 57Q71 62 66 73Z M76 56Q88 49 86 38Q77 45 76 56Z M75 37Q84 27 78 20Q72 28 75 37Z M68 26Q69 15 58 10Q59 21 68 26Z M50 36L53 46 63 49 53 52 50 63 47 52 37 49 47 46Z",
  },
];

const deck = document.getElementById("deck");
const backButtons = [...deck.querySelectorAll("button")];
const face = document.getElementById("face");
const welcome = document.getElementById("welcome");
const result = document.getElementById("result");
const cardName = document.getElementById("card-name");
const options = document.getElementById("options");
const responses = document.getElementById("responses");
const chatButton = document.getElementById("chat");
const chatLabel = document.getElementById("chat-label");
const manualHandoff = document.getElementById("manual-handoff");
const chatLink = document.querySelector(".navigation");
const closeGame = document.getElementById("close-game");
const again = document.getElementById("again");
const enterLive = document.getElementById("enter-live");
const liveStatus = document.getElementById("live-status");
const liveInvitation = liveStatus.textContent;
const liveRetry = document.getElementById("live-retry");
const askForm = document.getElementById("live-ask");
const questionInput = document.getElementById("live-question");
const askSend = document.getElementById("live-ask-send");
const questionShown = document.getElementById("live-question-shown");
const liveTogether = document.getElementById("live-together");
const liveClose = document.getElementById("live-close");
const board = document.getElementById("layout-board");
const layoutReading = document.getElementById("layout-reading");
const layoutHint = document.getElementById("layout-hint");
const combination = document.getElementById("layout-combination");
const resetLayout = document.getElementById("layout-reset");
const storyMode = document.getElementById("story-mode");
const layouts = {
  river: { name: "时间之河", roles: ["来时的路", "此刻", "下一步"],
    invite: "先翻哪张都行，想看哪儿就从哪儿翻。" },
  compass: { name: "心事罗盘", roles: ["放不下的事", "手边的支持", "卡住的地方", "可以试的一步"],
    invite: "四个方向，从最想看的那个翻起。" },
};
const layoutIds = ["single", ...Object.keys(layouts)];
const positions = {
  1: ["翻开这张牌"],
  2: ["翻开左边的牌", "翻开右边的牌"],
  3: ["翻开左边的牌", "翻开中间的牌", "翻开右边的牌"],
};
// Every live message ends with one of these lines. The chat captions and the
// memory filter recognise them, so keep the three places in step.
const liveEndings = {
  ask: "想带着这件事翻牌。",
  flip: "接着刚才的话聊聊这张牌。",
  together: "把这几张连起来看看。",
  close: "这局先到这儿。",
};
const liveFeedback = {
  sent: {
    ask: "说给晚风了。想翻的时候，挑一张就行。", flip: "牌发到聊天里了。",
    together: "请晚风连起来看了。", close: "这局收好了。想再翻，就再写一件事。",
  },
  draft: "放进输入框了，跟你写的话一起发就行。",
  busy: "晚风还在说上一句，说完再发。",
  error: "还没发出去，可以再发一次。",
};

function inChatOverlay() {
  if (new URLSearchParams(location.search).get("embedded") !== "1" || window.parent === window) return false;
  try {
    return window.parent.location.origin === location.origin;
  } catch {
    return false;
  }
}

const embedded = inChatOverlay();
const live = embedded && new URLSearchParams(location.search).get("live") === "1";
// The pinned WebUI opens Markdown links in a new tab and supplies a same-origin
// referrer. Keep its saved-chat path across reloads of this history entry only.
const savedChatPath = /^\/c\/([\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12})\/?$/i;
const source = document.referrer ? new URL(document.referrer) : null;
const fromPath = source?.origin === location.origin ? source.pathname : "";
const sourceChatId = savedChatPath.exec(fromPath)?.[1]
  ?? savedChatPath.exec(history.state?.wanfengChatPath ?? "")?.[1];
if (embedded) {
  enterLive.hidden = true;
  chatLink.hidden = true;
  closeGame.hidden = false;
  chatLabel.textContent = "带回这段聊天";
} else if (sourceChatId) {
  chatLink.pathname = "/c/" + sourceChatId;
  chatLink.search = "";
  enterLive.href = "/c/" + sourceChatId + "?tarot=1";
  chatLink.firstChild.textContent = "返回原聊天 ";
  chatLabel.textContent = "带回这段聊天";
  history.replaceState({ ...history.state, wanfengChatPath: chatLink.pathname }, "");
}
if (live) {
  document.body.classList.add("live-table");
  document.getElementById("live-strip").hidden = false;
  askForm.hidden = false;
  document.getElementById("table-brand").textContent = "边抽边聊";
  closeGame.textContent = "收起牌桌";
}
const defaultChatLabel = chatLabel.textContent;
let spread = [];
let remainingCards = [...cards];
let activeCard;
let lastDrawn;
let layoutId = "single";
let layoutCards = [];
let selectedPhrase;
let handoffTimer;
let pendingText;
let gatherAnimation;
let turnNumber = 0;
let liveTurn = null;
let liveKind = null;
let liveTimer;
// A live round starts with an optional question and lasts until 「这局到这儿」.
// The person can lay out more than one spread for the same question.
let question = "";
let questionLocked = false;
let togetherSent = false;

function describe(card) {
  return "牌上画着" + card.picture + "。常说的是" + card.meaning + "。";
}

function revealedEntries() {
  const layout = layouts[layoutId];
  if (!layout) return activeCard ? ["这一张 · " + activeCard.name] : [];
  return layoutCards.flatMap((card, index) => card ? [layout.roles[index] + " · " + card.name] : []);
}

function spreadComplete() {
  return layoutId === "single" ? Boolean(activeCard) : layoutCards.length > 0 && !layoutCards.includes(null);
}

function typedQuestion() {
  return (questionInput.value || "").replace(/\s+/g, " ").trim().slice(0, 60);
}

function lockLiveDraws() {
  if (!live) return;
  const blocked = liveTurn !== null;
  again.disabled = blocked;
  resetLayout.disabled = blocked;
  lockOtherLayouts(blocked || (layoutCards.some(Boolean) && layoutCards.includes(null)));
  for (const slot of board.children) {
    slot.disabled = blocked && !slot.classList.contains("is-revealed");
  }
  askSend.disabled = blocked || !typedQuestion();
  const finished = spreadComplete();
  liveClose.hidden = !finished;
  liveTogether.hidden = !finished || layoutId === "single" || togetherSent;
  liveClose.disabled = liveTogether.disabled = blocked;
}

// The question is the person's own words. It is fixed by the first message of a round.
function lockQuestion() {
  if (!live || questionLocked) return;
  question = typedQuestion();
  questionLocked = true;
  askForm.hidden = true;
  questionShown.textContent = question ? "这局想问：" + question : "";
  questionShown.hidden = !question;
}

function newRound() {
  question = "";
  questionLocked = false;
  questionInput.value = "";
  askForm.hidden = false;
  questionShown.textContent = "";
  questionShown.hidden = true;
  if (layoutId === "single") deal();
  else startLayout();
}

function finishLiveTurn(status) {
  window.clearTimeout(liveTimer);
  liveTimer = undefined;
  const done = status === "sent" || status === "draft";
  liveRetry.hidden = done;
  const note = status === "sent" ? liveFeedback.sent[liveKind] : liveFeedback[status];
  liveStatus.textContent = note;
  if (done) {
    const kind = liveKind;
    liveTurn = liveKind = null;
    if (kind === "together") togetherSent = true;
    if (kind === "close") {
      newRound();
      liveStatus.textContent = note;
    }
  }
  lockLiveDraws();
}

function sendLiveTurn() {
  if (!liveTurn || liveTimer !== undefined) return;
  liveRetry.hidden = true;
  liveStatus.textContent = liveKind === "flip" ? "正在把这张牌放进聊天…" : "正在发给晚风…";
  liveTimer = window.setTimeout(() => finishLiveTurn("error"), 5000);
  window.parent.postMessage(liveTurn, location.origin);
}

function sendLive(kind, body) {
  const lines = ["【晚风塔罗】"];
  if (question) lines.push("想问的事：" + question);
  lines.push("玩法：边抽边聊", ...body, liveEndings[kind]);
  liveTurn = {type: "wanfeng-tarot:turn", id: kind + "-" + (++turnNumber), text: lines.join("\n")};
  liveKind = kind;
  lockLiveDraws();
  sendLiveTurn();
}

function tableLines() {
  return ["牌阵：" + (layouts[layoutId]?.name ?? "单牌"), "桌上已翻：" + revealedEntries().join("、")];
}

function shareRevealedCard(card, role) {
  lockQuestion();
  const [spreadLine, tableLine] = tableLines();
  sendLive("flip", [spreadLine, "刚翻开：" + role + " · " + card.name, "画面：" + card.picture,
    "牌义：" + card.meaning,
    "本局进度：" + revealedEntries().length + "/" + (layouts[layoutId]?.roles.length ?? 1), tableLine]);
}
liveRetry.addEventListener("click", sendLiveTurn);
questionInput.addEventListener("input", () => {
  askSend.disabled = liveTurn !== null || !typedQuestion();
});
askForm.addEventListener("submit", event => {
  event.preventDefault();
  if (!live || liveTurn || questionLocked || !typedQuestion()) return;
  lockQuestion();
  sendLive("ask", []);
});
liveTogether.addEventListener("click", () => {
  if (!live || liveTurn || layoutId === "single" || !spreadComplete()) return;
  sendLive("together", tableLines());
});
liveClose.addEventListener("click", () => {
  if (!live || liveTurn || !spreadComplete()) return;
  sendLive("close", tableLines());
});

function deal() {
  if (live) liveStatus.textContent = liveInvitation;
  togetherSent = false;
  const freshDeck = !remainingCards.length;
  if (freshDeck) remainingCards = [...cards];
  const pool = remainingCards.length === cards.length
    ? remainingCards.filter(card => card !== lastDrawn) : [...remainingCards];
  const count = Math.min(pool.length, backButtons.length);
  spread = [];
  for (const [index, button] of backButtons.entries()) {
    button.hidden = !pool.length;
    if (button.hidden) continue;
    button.setAttribute("aria-label", positions[count][index]);
    const pick = Math.floor(Math.random() * pool.length);
    spread.push(pool.splice(pick, 1)[0]);
  }
  deck.dataset.size = spread.length;
  if (lastDrawn) {
    document.getElementById("welcome-title").textContent = "再翻一张";
    const invitation = document.getElementById("table-invitation");
    if (freshDeck) invitation.textContent = "这副牌翻完一圈了，重新洗好了。";
    else if (spread.length === 1) invitation.textContent = "只剩最后一张了，翻完就重新洗牌。";
    else invitation.textContent = "刚才那张先放一边，这次翻哪张？";
  }
  if (freshDeck) document.getElementById("deck-count").textContent = cards.length + " 张";
  activeCard = null;
  selectedPhrase = null;
  manualHandoff.hidden = true;
  deck.inert = false;
  deck.querySelector(".picked")?.classList.remove("picked");
  welcome.hidden = false;
  face.hidden = true;
  face.classList.remove("turning");
  result.hidden = true;
  lockLiveDraws();
}

function drawIllustration(card, canvas) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.setTransform(canvas.width / 100, 0, 0, canvas.height / 106, 0, 0);
  ctx.clearRect(0, 0, 100, 106);
  ctx.strokeStyle = "#ab956f";
  ctx.lineWidth = .45;
  ctx.stroke(new Path2D("M6 95V46a44 44 0 0 1 88 0v49Z M9 92V46a41 41 0 0 1 82 0v46Z M38 100H62 M47 103H53"));
  ctx.save();
  ctx.translate(6, 9);
  ctx.scale(.88, .88);
  ctx.strokeStyle = "#364455";
  ctx.lineWidth = 1.55;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.stroke(new Path2D(card.drawing));
  ctx.restore();
}

function useCard(card) {
  lastDrawn = card;
  remainingCards = remainingCards.filter(item => item !== card);
  document.getElementById("deck-count").textContent = "已翻 " + (cards.length - remainingCards.length) + " / " + cards.length;
  if (!embedded) enterLive.textContent = "去聊天开新局";
}

function showOptions(choices) {
  selectedPhrase = null;
  options.replaceChildren();
  for (const phrase of choices) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "option";
    button.textContent = phrase;
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => {
      selectedPhrase = selectedPhrase === phrase ? null : phrase;
      for (const option of options.children) {
        option.setAttribute("aria-pressed", String(option.textContent === selectedPhrase));
      }
    });
    options.append(button);
  }
}

function showCard(index) {
  if (layoutId !== "single" || activeCard || liveTurn || !spread[index]) return;
  const button = backButtons[index];
  const origin = button.getBoundingClientRect();
  const rotation = new DOMMatrixReadOnly(getComputedStyle(button).transform);
  const card = spread[index];
  activeCard = card;
  useCard(card);
  document.getElementById("numeral").textContent = card.numeral;
  document.getElementById("face-name").textContent = card.name;
  cardName.textContent = card.name;
  document.getElementById("meaning").textContent = describe(card);
  button.classList.add("picked");
  deck.inert = true;
  welcome.hidden = true;
  face.hidden = false;
  result.hidden = false;
  drawIllustration(card, document.getElementById("illustration"));
  const target = face.getBoundingClientRect();
  face.style.setProperty("--from-x", (origin.left + origin.width / 2 - target.left - target.width / 2) + "px");
  face.style.setProperty("--from-y", (origin.top + origin.height / 2 - target.top - target.height / 2) + "px");
  face.style.setProperty("--from-scale", button.offsetWidth / target.width);
  face.style.setProperty("--from-angle", Math.atan2(rotation.b, rotation.a) + "rad");
  face.classList.add("turning");
  if (live) shareRevealedCard(card, "这一张");
  else cardName.focus({ preventScroll: true });
}

function span(className, text = "") {
  const node = document.createElement("span");
  node.className = className;
  node.textContent = text;
  return node;
}

function lockOtherLayouts(locked) {
  for (const id of layoutIds) {
    document.getElementById("layout-" + id).disabled = locked && id !== layoutId;
  }
}

function startLayout() {
  if (live) liveStatus.textContent = liveInvitation;
  togetherSent = false;
  const layout = layouts[layoutId];
  layoutCards = Array(layout.roles.length).fill(null);
  board.dataset.layout = layoutId;
  board.replaceChildren();
  for (const [index, role] of layout.roles.entries()) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "layout-slot";
    button.dataset.index = index;
    button.setAttribute("aria-label", "翻开「" + role + "」");
    button.append(span("slot-card"), span("slot-role", role));
    button.addEventListener("click", () => inspectSlot(index, button));
    board.append(button);
  }
  document.getElementById("layout-title").textContent = layout.name;
  layoutHint.textContent = layout.invite;
  document.getElementById("layout-detail").hidden = true;
  combination.hidden = true;
  combination.textContent = "";
  resetLayout.hidden = true;
  result.hidden = true;
  manualHandoff.hidden = true;
  selectedPhrase = null;
  document.getElementById("story-together").checked = true;
  lockOtherLayouts(false);
  lockLiveDraws();
}

function inspectSlot(index, button) {
  if (layoutId === "single" || button.parentElement !== board || handoffTimer !== undefined) return;
  const layout = layouts[layoutId];
  const role = layout.roles[index];
  let card = layoutCards[index];
  if (!card) {
    if (liveTurn) return;
    if (!remainingCards.length) remainingCards = [...cards];
    // Crossing the end of the shoe must never put a card in two positions.
    // The held cards remain in the new shoe for subsequent rounds.
    const firstInShoe = remainingCards.length === cards.length;
    const pool = remainingCards.filter(item => !layoutCards.includes(item) && !(firstInShoe && item === lastDrawn));
    card = pool[Math.floor(Math.random() * pool.length)];
    layoutCards[index] = card;
    useCard(card);
    const front = span("slot-front");
    const canvas = document.createElement("canvas");
    canvas.width = 210;
    canvas.height = 220;
    front.append(span("slot-numeral", card.numeral), canvas, span("slot-name", card.name));
    button.firstElementChild.append(front);
    drawIllustration(card, canvas);
    button.setAttribute("aria-label", "查看「" + role + "」的" + card.name);
    button.classList.add("is-revealed");
    const count = layoutCards.filter(Boolean).length;
    const complete = count === layoutCards.length;
    lockOtherLayouts(!complete);
    resetLayout.hidden = complete;
    layoutHint.textContent = complete ? "都翻开了，点哪张都能再看看。" :
      "翻了 " + count + " / " + layoutCards.length + " 张，再挑一张。";
    if (complete) {
      if (!live) {
        combination.textContent = composeTarotReading(layoutId, layoutCards);
        combination.hidden = false;
        showOptions(layout.roles.map((name, i) => name + " · " + layoutCards[i].name));
      }
      result.hidden = false;
    }
    if (live) shareRevealedCard(card, role);
  }
  for (const slot of board.children) {
    if (slot.classList.contains("is-revealed")) slot.setAttribute("aria-pressed", String(slot === button));
  }
  document.getElementById("layout-detail").hidden = false;
  document.getElementById("layout-detail-title").textContent = role + " · " + card.name;
  document.getElementById("layout-detail-meaning").textContent = describe(card);
}

function selectLayout(id) {
  if (layoutId === id || liveTurn || handoffTimer !== undefined || gatherAnimation) return;
  if (layoutCards.some(Boolean) && layoutCards.includes(null)) return;
  layoutId = id;
  layoutCards = [];
  activeCard = null;
  const single = id === "single";
  for (const key of layoutIds) {
    document.getElementById("layout-" + key).setAttribute("aria-pressed", String(id === key));
  }
  deck.hidden = !single;
  face.hidden = true;
  welcome.hidden = !single;
  board.hidden = single;
  layoutReading.hidden = single;
  storyMode.hidden = single || live;
  // A single card has nothing to choose between; spreads ask which position to stay on.
  responses.hidden = single;
  result.setAttribute("aria-labelledby", single ? "card-name" : "layout-title");
  cardName.hidden = !single;
  document.getElementById("meaning").hidden = !single;
  again.textContent = single ? "再抽一张" : "再摆一局";
  // In the live table a finished spread ends with 「这局到这儿」 instead.
  again.hidden = live && !single;
  if (single) deal();
  else startLayout();
}

for (const id of layoutIds) {
  document.getElementById("layout-" + id).addEventListener("click", () => selectLayout(id));
}
resetLayout.addEventListener("click", () => {
  if (layoutId === "single" || liveTurn || handoffTimer !== undefined || resetLayout.hidden) return;
  startLayout();
  document.getElementById("layout-" + layoutId).focus();
});

function showManualHandoff(cardText) {
  manualHandoff.hidden = false;
  const field = document.getElementById("card-text");
  field.value = cardText;
  field.focus();
  field.select();
}

function handoffFailed() {
  showManualHandoff(pendingText);
  resetChatButton();
}

function openChat() {
  if (live) return;
  const lines = ["【晚风塔罗】"];
  if (layoutId === "single") {
    if (!activeCard) return;
    lines.push("牌名：" + activeCard.name, "画面：" + activeCard.picture, "牌义：" + activeCard.meaning,
      "想听晚风聊聊这张牌。");
  } else {
    if (!layoutCards.length || layoutCards.includes(null)) return;
    const layout = layouts[layoutId];
    lines.push("牌阵：" + layout.name);
    layoutCards.forEach((card, i) => lines.push(layout.roles[i] + "：" + card.name + "。画面：" + card.picture
      + "；牌义：" + card.meaning + "。"));
    lines.push("合读：" + combination.textContent);
    if (selectedPhrase) lines.push("我想聊的牌位：" + selectedPhrase);
    const mode = document.getElementById("story-direct").checked ? "直接听故事" : "一起读成故事";
    lines.push("共读方式：" + mode, "想听晚风聊聊这组牌。");
  }
  chatButton.setAttribute("aria-busy", "true");
  chatLabel.textContent = "正在放进草稿…";
  const cardText = lines.join("\n");
  if (embedded) {
    if (handoffTimer !== undefined) return;
    // Only the explicit carry action shares a card. Draws stay inside the game.
    chatButton.disabled = again.disabled = true;
    responses.disabled = true;
    storyMode.disabled = true;
    manualHandoff.hidden = true;
    pendingText = cardText;
    handoffTimer = window.setTimeout(handoffFailed, 3000);
    window.parent.postMessage({ type: "wanfeng-tarot:choose", text: cardText }, location.origin);
    return;
  }
  const url = new URL(chatLink.href);
  if (!sourceChatId) {
    // q also works in temporary mode, where WebUI skips draft restoration.
    url.searchParams.set("q", cardText);
    let hasDraft;
    try {
      const draft = JSON.parse(sessionStorage.getItem("chat-input"));
      hasDraft = Boolean(draft?.prompt || draft?.files?.length);
    } catch {
      hasDraft = true; // An unreadable draft should also be left in its own tab.
    }
    if (hasDraft) {
      // Let the original tab keep its unsent text, attachments and controls.
      const link = document.createElement("a");
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener";
      link.click();
      resetChatButton();
      return;
    }
    window.location.assign(url.href);
    return;
  }
  // /c/<id> restores its per-tab draft instead of consuming the new-chat q.
  const key = "chat-input-" + sourceChatId;
  try {
    const stored = sessionStorage.getItem(key);
    const draft = stored === null ? {} : JSON.parse(stored);
    if (!draft || typeof draft !== "object" || Array.isArray(draft)
        || (draft.prompt != null && typeof draft.prompt !== "string")) {
      throw new Error("Unsupported chat draft");
    }
    const previous = draft.prompt ?? "";
    if (previous !== cardText && !previous.endsWith("\n\n" + cardText)) {
      draft.prompt = previous ? previous + "\n\n" + cardText : cardText;
    }
    // 0.13.5 discards drafts of 5000 or more characters.
    if (draft.prompt.length >= 5000) throw new Error("Chat draft too long");
    sessionStorage.setItem(key, JSON.stringify(draft));
  } catch {
    showManualHandoff(cardText);
    resetChatButton();
    return;
  }
  window.location.assign(url.href);
}

backButtons.forEach((button, index) => {
  button.addEventListener("click", () => showCard(index));
});
document.getElementById("surprise").addEventListener("click", () => {
  showCard(Math.floor(Math.random() * spread.length));
});
again.addEventListener("click", async () => {
  if (again.disabled || liveTurn) return;
  if (layoutId !== "single") {
    if (layoutCards.includes(null)) return;
    startLayout();
    board.firstElementChild.focus();
    return;
  }
  again.disabled = chatButton.disabled = true;
  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches && face.animate) {
    const gathering = face.animate([
      { transform: "none", opacity: 1 },
      { transform: "translate(9%, 6%) rotate(7deg) scale(.9)", opacity: 0 },
    ], { duration: 200, easing: "ease-in" });
    gatherAnimation = gathering;
    await gathering.finished.catch(() => {});
    if (gatherAnimation !== gathering) return;
    gatherAnimation = undefined;
  }
  deal();
  again.disabled = chatButton.disabled = false;
  backButtons[0].focus();
});
chatButton.addEventListener("click", openChat);
function resetChatButton() {
  if (handoffTimer !== undefined) {
    window.clearTimeout(handoffTimer);
    handoffTimer = undefined;
    pendingText = undefined;
  }
  chatButton.disabled = again.disabled = false;
  responses.disabled = false;
  storyMode.disabled = false;
  chatButton.removeAttribute("aria-busy");
  chatLabel.textContent = defaultChatLabel;
}
if (embedded) {
  const leaveTable = () => window.parent.postMessage({ type: "wanfeng-tarot:close" }, location.origin);
  closeGame.addEventListener("click", leaveTable);
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.isComposing) {
      event.preventDefault();
      leaveTable();
    }
  });
  window.addEventListener("message", event => {
    if (event.source !== window.parent || event.origin !== location.origin) return;
    if (live) {
      const data = event.data;
      if (data?.type === "wanfeng-tarot:turn-result" && liveTurn && data.id === liveTurn.id
          && ["sent", "draft", "busy", "error"].includes(data.status)) finishLiveTurn(data.status);
      // The live table shares the chat's screen. Reopening it keeps the current face.
      return;
    }
    if (event.data?.type === "wanfeng-tarot:resume") {
      // Reopening can interrupt the previous round's collect animation.
      gatherAnimation?.cancel();
      gatherAnimation = undefined;
      resetChatButton();
      if (layoutId === "single") {
        if (activeCard) deal();
        backButtons[0].focus();
      } else {
        const next = layoutCards.indexOf(null);
        board.children[Math.max(next, 0)].focus({ preventScroll: true });
      }
      return;
    }
    if (event.data?.type !== "wanfeng-tarot:result" || handoffTimer === undefined) return;
    if (event.data.ok === true) resetChatButton(); // The host closes the overlay on success.
    else if (event.data.ok === false) handoffFailed();
  });
}
if (!live) window.addEventListener("pageshow", resetChatButton);
deal();
if (live) selectLayout("river");
