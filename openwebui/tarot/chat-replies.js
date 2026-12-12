// Open WebUI 0.13.5 renders the same message differently during streaming,
// after a tool call, and when loading older, Markdown-only conversations.
const replySelector = ".chat-assistant #response-content-container";
const rowSelector = '[id^="message-"]';
const groupSelector = 'div[id*="-detail-group-"], div[id$="-detail-group"]';
const toolSelector = 'div[id$="-tool-call"], div[id$="-tc"]';
const skillRead = /\b(?:list_available_skills|view_skill|read_skill_file|grep_skill_files)\b/;
const thoughtHeading = /^(?:正在思考|思考用[时時]|思考時間|思考(?:[过過]程)?$|已思考|Thinking\b|Thought\b)/i;

function isWanfeng(row) {
  // The composer may have switched models since this particular reply.
  const avatar = row.querySelector(".assistant-message-profile-image");
  const model = avatar?.src && new URL(avatar.src).searchParams.get("id");
  return model ? model === "wanfeng" : row.querySelector("#response-message-model-name")?.textContent.trim() === "晚风";
}

function isInternal(block, legacy) {
  // Collapsible has an empty id. In Markdown the same component can also
  // be an ordinary <details>, so keep those unless the heading is a thought.
  if (block.matches('div[id=""].w-full')) {
    const heading = block.querySelector(":scope > button[aria-expanded]");
    if (!heading) return false;
    return !legacy || !!heading.querySelector(".shimmer") || thoughtHeading.test(heading.textContent.trim());
  }
  const tool = block.matches(toolSelector);
  if (!tool && !block.matches(groupSelector)) return false;
  if (block.querySelector(".tool-call-allow-button, .tool-call-deny-button")) return false;
  const toggle = block.querySelector('[role="button"][aria-expanded]');
  if (!toggle) return false;
  // A translated skill label carries the original tool name in its title.
  // Groups containing only consecutive thoughts have no tool names at all.
  const title = toggle.querySelector("span[title]")?.title;
  return skillRead.test(title || toggle.textContent)
    || (!tool && !title && toggle.querySelectorAll("span").length === 1);
}

function updateDetails(output) {
  let hasAnswer = false;
  for (const item of output.children) {
    const markdown = item.classList.contains("markdown-prose");
    // Never descend into expanded reasoning to look for the first reply token.
    for (const block of markdown ? item.childNodes : [item]) {
      if (block.nodeType !== Node.ELEMENT_NODE) {
        if (block.nodeType === Node.TEXT_NODE && block.data.trim()) hasAnswer = true;
        continue;
      }
      const internal = isInternal(block, markdown);
      block.toggleAttribute("data-wanfeng-internal", internal);
      if (internal) continue;
      hasAnswer = true;
      // Approval controls must remain usable even if the same group also
      // contains reasoning. Hide only the internal items when opened.
      if (block.matches(groupSelector)) {
        for (const detail of block.querySelectorAll(`div[id=""].w-full, ${toolSelector}`)) {
          detail.toggleAttribute("data-wanfeng-internal", isInternal(detail, false));
        }
      }
    }
  }
  return hasAnswer;
}

function addWaitingLabel(cursor) {
  const label = document.createElement("span");
  label.className = "wanfeng-wait";
  label.setAttribute("role", "status");
  const dots = document.createElement("span");
  dots.setAttribute("aria-hidden", "true");
  dots.append(document.createElement("i"), document.createElement("i"), document.createElement("i"));
  label.append("在听呢", dots);
  cursor.before(label);
}

function refresh(row) {
  if (!row?.isConnected || !row.closest("[data-main-chat-pane]")) return;
  const reply = row.querySelector(replySelector);
  if (!reply?.firstElementChild) return;
  if (!isWanfeng(row)) {
    reply.querySelectorAll("[data-wanfeng-internal]").forEach(node => node.removeAttribute("data-wanfeng-internal"));
    reply.querySelector(".wanfeng-wait")?.remove();
    return;
  }
  const answered = updateDetails(reply.firstElementChild);
  // The native cursor's parent disappears on completion, cancellation or error.
  // Keep the label inside it and outside the Markdown copied by the user.
  const cursor = reply.querySelector(":scope > div > .animate-cursor-pulse");
  const label = reply.querySelector(":scope > div > .wanfeng-wait");
  if (!cursor || answered) label?.remove();
  else if (!label) addWaitingLabel(cursor);
}

export function installReplyDisplay() {
  if (document.getElementById("wanfeng-reply-style")) return;
  const style = document.createElement("style");
  style.id = "wanfeng-reply-style";
  style.textContent = `
    .chat-assistant [data-wanfeng-internal], .wanfeng-wait + .animate-cursor-pulse { display: none !important; }
    .wanfeng-wait {
      display: inline-flex; align-items: baseline; gap: .32em; user-select: none;
      color: #646c76; font-size: .9rem; font-weight: 400;
    }
    .dark .wanfeng-wait { color: #b5bbc3; }
    .wanfeng-wait span { display: inline-flex; gap: .22em; }
    .wanfeng-wait i { height: .22em; width: .22em; border-radius: 50%; background: currentColor; }
    @media (prefers-reduced-motion: no-preference) {
      .wanfeng-wait i { animation: wanfeng-breathe 1.8s ease-in-out infinite; }
      .wanfeng-wait i:nth-child(2) { animation-delay: .18s; }
      .wanfeng-wait i:nth-child(3) { animation-delay: .36s; }
      @keyframes wanfeng-breathe { 0%, 70%, 100% { opacity: .35; } 35% { opacity: 1; } }
    }
  `;
  document.head.append(style);

  // Run before paint, including on history navigation and regeneration.
  document.querySelectorAll(replySelector).forEach(reply => refresh(reply.closest(rowSelector)));
  new MutationObserver(records => {
    const rows = new Set();
    for (const {target, addedNodes} of records) {
      const element = target.nodeType === Node.ELEMENT_NODE ? target : target.parentElement;
      const row = element?.closest(rowSelector);
      if (row) {
        rows.add(row);
        continue;
      }
      for (const node of addedNodes) {
        if (node.nodeType !== Node.ELEMENT_NODE) continue;
        node.querySelectorAll(replySelector).forEach(reply => rows.add(reply.closest(rowSelector)));
      }
    }
    rows.forEach(refresh);
  }).observe(document.body, {subtree: true, childList: true, characterData: true, attributeFilter: ["src", "title"]});
}
