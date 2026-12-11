const drawPositions = new Map([
  ["单牌", ["这一张"]],
  ["时间之河", ["来时的路", "此刻", "下一步"]],
  ["心事罗盘", ["放不下的事", "手边的支持", "卡住的地方", "可以试的一步"]],
]);
// The live table ends each message with one of these lines (see tarot.js).
const liveEndings = new Map([
  ["想带着这件事翻牌。", "ask"],
  ["接着刚才的话聊聊这张牌。", "flip"],
  ["把这几张连起来看看。", "together"],
  ["这局先到这儿。", "close"],
]);
const surfaceSelector = ".markdown-prose, .whitespace-pre-wrap";
const captionClass = "wanfeng-draw-caption";

// Positions must be known and listed in table order, as the live table writes them.
function revealedOn(roles, line) {
  const entries = /^桌上已翻：(.+)$/.exec(line ?? "")?.[1].split("、");
  if (!entries) return null;
  let lastPosition = -1;
  for (const entry of entries) {
    const pair = /^(.+) · ([\u3400-\u9fff]+)$/.exec(entry);
    const position = pair ? roles.indexOf(pair[1]) : -1;
    if (position <= lastPosition) return null;
    lastPosition = position;
  }
  return entries;
}

// A caption stands in for the message only when every line is one the live
// table writes. Anything else, such as words typed around a card, stays visible.
export function liveCaption(lines) {
  if (lines[0] !== "【晚风塔罗】") return null;
  const asked = /^想问的事：(.+)$/.exec(lines[1] ?? "")?.[1];
  const rest = lines.slice(asked ? 2 : 1);
  const kind = liveEndings.get(rest.at(-1));
  if (rest[0] !== "玩法：边抽边聊" || !kind) return null;
  const body = rest.slice(1, -1);
  if (kind === "ask") return asked && !body.length ? "想问：" + asked : null;
  const spread = /^牌阵：(.+)$/.exec(body[0] ?? "")?.[1];
  const roles = drawPositions.get(spread);
  if (!roles) return null;
  if (kind === "flip") {
    if (body.length !== 6) return null;
    const flip = /^刚翻开：(.+) · ([\u3400-\u9fff]+)$/.exec(body[1]);
    const progress = /^本局进度：([1-4])\/([1-4])$/.exec(body[4]);
    const revealed = revealedOn(roles, body[5]);
    if (!flip || !/^画面：\S/.test(body[2]) || !/^牌义：\S/.test(body[3]) || !progress || !revealed) return null;
    if (Number(progress[2]) !== roles.length || Number(progress[1]) !== revealed.length
        || !revealed.includes(flip[1] + " · " + flip[2])) return null;
    return "翻到 " + flip[2] + " · " + flip[1] + "　" + spread + " " + progress[1] + "/" + progress[2];
  }
  const revealed = body.length === 2 ? revealedOn(roles, body[1]) : null;
  if (!revealed) return null;
  if (kind === "together") {
    return roles.length > 1 && revealed.length === roles.length ? "连起来看看　" + spread : null;
  }
  return "这局到这儿　" + spread;
}

function drawCaption(surface) {
  if (!surface.textContent.trimStart().startsWith("【晚风塔罗】")) return null;
  if (surface.querySelector("a, img, video, audio, code, pre, button, li, strong, em")) return null;
  // Open WebUI can render the same message as plain text, paragraphs, or soft breaks.
  const copy = surface.cloneNode(true);
  copy.querySelectorAll("br").forEach(node => node.replaceWith("\n"));
  copy.querySelectorAll("p").forEach(node => node.append("\n"));
  return liveCaption(copy.textContent.split(/\r?\n/).map(line => line.trim()).filter(Boolean));
}

export function installDrawCaptions() {
  if (document.getElementById("wanfeng-draw-captions-style")) return;
  const style = document.createElement("style");
  style.id = "wanfeng-draw-captions-style";
  style.textContent = `
    .wanfeng-draw-caption {display:inline-flex;align-items:center;gap:.55em;color:inherit;font:inherit;font-size:.88rem;text-align:start;cursor:pointer}
    .wanfeng-draw-caption::after {content:"";width:.42em;height:.42em;border:solid currentColor;border-width:0 1px 1px 0;transform:rotate(45deg);opacity:.65}
    .wanfeng-draw-caption[aria-expanded="true"]::after {transform:rotate(225deg)}
    .wanfeng-draw-caption[aria-expanded="false"] + :is(.markdown-prose,.whitespace-pre-wrap) {display:none!important}
  `;
  document.head.append(style);

  function refresh(row) {
    if (!row.isConnected || !row.closest("[data-main-chat-pane]")) return;
    const body = row.querySelector(".chat-user");
    const surface = body?.querySelector(surfaceSelector);
    let button = row.querySelector("." + captionClass);
    const caption = surface && !body.querySelector(":scope > .overflow-x-auto > *") && drawCaption(surface);
    if (!caption) {
      button?.remove();
      return;
    }
    if (button?.nextElementSibling === surface && button.textContent === caption) return;
    if (!button) {
      button = document.createElement("button");
      button.type = "button";
      button.className = captionClass;
      button.title = "查看完整翻牌记录";
    }
    button.textContent = caption;
    button.setAttribute("aria-expanded", "false");
    surface.before(button);
  }

  document.addEventListener("click", event => {
    const button = event.target.closest?.("." + captionClass);
    if (!button) return;
    const expanded = button.getAttribute("aria-expanded") === "false";
    button.setAttribute("aria-expanded", String(expanded));
    button.title = expanded ? "收起翻牌记录" : "查看完整翻牌记录";
  });

  document.querySelectorAll("[data-main-chat-pane] .user-message").forEach(refresh);
  new MutationObserver(records => {
    const rows = new Set();
    for (const record of records) {
      const target = record.target.nodeType === Node.ELEMENT_NODE ? record.target : record.target.parentElement;
      const row = target?.closest(".user-message");
      if (row) {
        rows.add(row);
      } else if (!target?.closest(".chat-assistant")) {
        for (const node of record.addedNodes) {
          if (node.nodeType !== Node.ELEMENT_NODE) continue;
          if (node.matches(".user-message")) rows.add(node);
          else node.querySelectorAll(".user-message").forEach(item => rows.add(item));
        }
      }
    }
    rows.forEach(refresh);
  }).observe(document.body, {subtree: true, childList: true, characterData: true});
}
